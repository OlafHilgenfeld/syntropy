from dataclasses import dataclass

from . import common as C


def _canonical_seq_from_state(state: object) -> list[object]:
    """Return canonical state token sequence used as primary A-feature semantic input."""
    return list(C._seq_from_state(state))


def _canonical_rank_seq_from_state(state: object) -> list[object]:
    """Return the current canonical token sequence for rank-order A-features."""
    return list(C._seq_from_state(state))


def _target_rank_by_token(seq: list[object]) -> dict[object, int]:
    """Return lexicographic target rank for each unique token in one sequence."""
    if len(set(seq)) != len(seq):
        raise ValueError("Rank-based A-features require stable unique token identities.")
    return {token: int(idx) for idx, token in enumerate(sorted(seq))}


def _rank_sequence(seq: list[object]) -> list[int]:
    """Return current token order translated into lexicographic target ranks."""
    rank_by_token = _target_rank_by_token(seq)
    return [int(rank_by_token[token]) for token in seq]


def _rank_inversion_count(seq: list[object]) -> int:
    """Return count of all inverted token pairs relative to lexicographic order."""
    ranks = _rank_sequence(seq)
    return int(C._inversions(ranks))


def _rank_displacement_sum(seq: list[object]) -> int:
    """Return sum of absolute token-position deviations from lexicographic order."""
    rank_by_token = _target_rank_by_token(seq)
    total = 0
    for current_idx, token in enumerate(seq):
        total += abs(int(current_idx) - int(rank_by_token[token]))
    return int(total)


def _monotone_subsequence_defect(values: list[int] | tuple[int, ...]) -> int:
    """Return count of values outside the best strict increasing or decreasing subsequence."""
    n = int(len(values))
    if n <= 1:
        return 0
    lis = [1 for _ in values]
    lds = [1 for _ in values]
    for idx in range(n):
        for prev in range(idx):
            if int(values[prev]) < int(values[idx]):
                lis[idx] = max(int(lis[idx]), int(lis[prev]) + 1)
            if int(values[prev]) > int(values[idx]):
                lds[idx] = max(int(lds[idx]), int(lds[prev]) + 1)
    return int(n - max(max(lis), max(lds)))


def _contiguous_run_count(values: object) -> int:
    """Return number of contiguous runs in one ordered sequence."""
    if not values:
        return 0
    runs = 1
    previous = values[0]
    for value in values[1:]:
        if value != previous:
            runs += 1
            previous = value
    return int(runs)


def _strict_order_defect(values: list[int]) -> int:
    """Return 0 for strict monotone color order and 1 otherwise."""
    if len(values) < 2:
        return 0
    increasing = bool(C._is_strictly_increasing(values))
    decreasing = bool(C._is_strictly_decreasing(values))
    return 0 if (increasing or decreasing) else 1


def _color_orientation_score(segment_colors: list[int]) -> float:
    """Return signed global orientation of canonical segment-color sequence in [-1.0, 1.0].

    Schwach interpretierbar, solange a_color_integrity_defect > 0 gilt.
    """
    up = 0
    down = 0
    for idx in range(len(segment_colors) - 1):
        left = int(segment_colors[idx])
        right = int(segment_colors[idx + 1])
        if right > left:
            up += 1
        elif right < left:
            down += 1
    total = up + down
    if total == 0:
        return 0.0
    return float((up - down) / total)


def _resolved_direction_votes(
    segment_colors: list[int], segment_directions: list[str]
) -> tuple[int, int]:
    """Return counts of resolved color-directions as (up_count, down_count)."""
    counts_by_color: dict[int, int] = {}
    direction_by_color: dict[int, str] = {}
    for color, direction in zip(segment_colors, segment_directions):
        color_id = int(color)
        counts_by_color[color_id] = int(counts_by_color.get(color_id, 0) + 1)
        if color_id not in direction_by_color:
            direction_by_color[color_id] = str(direction)

    up = 0
    down = 0
    for color_id, count in counts_by_color.items():
        if int(count) != 1:
            continue
        direction = str(direction_by_color[color_id])
        if direction == "up":
            up += 1
        elif direction == "down":
            down += 1
    return int(up), int(down)


def _direction_orientation_score(segment_colors: list[int], segment_directions: list[str]) -> float:
    """Return signed orientation of resolved global color directions in [-1.0, 1.0].

    Schwach interpretierbar, solange a_direction_unresolved_defect > 0 gilt.
    """
    up, down = _resolved_direction_votes(segment_colors, segment_directions)
    total = int(up + down)
    if total == 0:
        return 0.0
    return float((up - down) / total)


# ─────────────────────────────
# BASIS (Leaf) – gemeinsame Vorverarbeitung
# Diese Features sind dafür da, teure / wiederholte Helper-Calls nur 1× pro Step zu machen.
# ─────────────────────────────

@dataclass
class ASeqColors:
    name: str = "a_seq_colors"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        seq = _canonical_seq_from_state(state)
        return [int(C._token_color(t)) for t in seq]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class ASeqValues:
    name: str = "a_seq_values"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        seq = _canonical_seq_from_state(state)
        return [int(C._token_value(t)) for t in seq]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class AColorBlocks:
    name: str = "a_color_segments"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        seq = _canonical_seq_from_state(state)
        return C._color_blocks(seq)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class ABlockColors:
    name: str = "a_segment_colors"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        blocks = ctx.resolve(state, "a_color_segments")
        return [int(C._token_color(b[0])) for b in blocks] if blocks else []

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ABlockValues:
    name: str = "a_segment_values"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        blocks = ctx.resolve(state, "a_color_segments")
        out = []
        for b in blocks:
            out.append([int(C._token_value(t)) for t in b])
        return out

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


# ─────────────────────────────
# Bestehende A-Features (teilweise zu Non-Leaf umgebaut)
# ─────────────────────────────

@dataclass
class ANumColors:
    name: str = "a_num_colors"

    def value(self, state: object, ctx: object) -> object:
        """Return count of unique colors on canonical token-color sequence."""
        colors = ctx.resolve(state, "a_seq_colors")
        uniq = C._unique_preserve_order(colors)
        return int(len(uniq))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ANumColorBlocks:
    name: str = "a_num_color_segments"

    def value(self, state: object, ctx: object) -> object:
        """Return number of canonical contiguous color blocks."""
        blocks = ctx.resolve(state, "a_color_segments")
        return int(len(blocks))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ABlockLengths:
    name: str = "a_segment_lengths"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        blocks = ctx.resolve(state, "a_color_segments")
        return [int(len(b)) for b in blocks]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ABlockInconsistencies:
    name: str = "a_segment_inconsistencies"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        block_vals = ctx.resolve(state, "a_segment_values")
        return [C._block_inconsistency(vals) for vals in block_vals]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AColorFragmentationDefects:
    name: str = "a_color_fragmentation_defects"

    def value(self, state: object, ctx: object) -> object:
        """Return surplus segment count per color as color fragmentation defects."""
        segment_colors = ctx.resolve(state, "a_segment_colors")
        counts: dict[int, int] = {}
        for color in segment_colors:
            color_id = int(color)
            counts[color_id] = int(counts.get(color_id, 0) + 1)
        return {color: int(counts[color] - 1) for color in sorted(counts)}

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AColorGlobalInconsistencyDefects:
    name: str = "a_color_global_inconsistency_defects"

    def value(self, state: object, ctx: object) -> object:
        """Return LIS/LDS global order defects per color on extracted color sequences."""
        colors = ctx.resolve(state, "a_seq_colors")
        values = ctx.resolve(state, "a_seq_values")
        values_by_color: dict[int, list[int]] = {}
        for idx, color in enumerate(colors):
            color_id = int(color)
            values_by_color.setdefault(color_id, []).append(int(values[idx]))
        return {
            color: int(_monotone_subsequence_defect(values_by_color[color]))
            for color in sorted(values_by_color)
        }

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}

@dataclass
class AColorConsistency:
    name: str = "a_color_consistency"

    def value(self, state: object, ctx: object) -> object:
        """Return 1 iff canonical color-order defect is zero."""
        defect = float(ctx.resolve(state, "a_color_consistency_defect"))
        return 1 if defect == 0.0 else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ABlockDirections:
    name: str = "a_segment_directions"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        block_vals = ctx.resolve(state, "a_segment_values")
        dirs = []
        for vals in block_vals:
            if len(vals) < 2:
                dirs.append("flat")
            elif C._is_strictly_increasing(vals):
                dirs.append("up")
            elif C._is_strictly_decreasing(vals):
                dirs.append("down")
            else:
                dirs.append("mixed")
        return dirs

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ADirectionConsistency:
    name: str = "a_direction_consistency"

    def value(self, state: object, ctx: object) -> object:
        """Return 1 iff direction consistency defect is zero."""
        defect = int(ctx.resolve(state, "a_direction_consistency_defect"))
        return 1 if defect == 0 else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AColorDirectionAligned:
    name: str = "a_color_direction_aligned"

    def value(self, state: object, ctx: object) -> object:
        """Return whether canonical block directions align with global color order."""
        block_colors = ctx.resolve(state, "a_segment_colors")
        dirs = ctx.resolve(state, "a_segment_directions")

        if len(block_colors) < 2:
            return 1

        inc = C._is_strictly_increasing(block_colors)
        dec = C._is_strictly_decreasing(block_colors)
        if inc == dec:
            return 0

        required = "up" if inc else "down"
        for d in dirs:
            if d == "flat":
                continue
            if d == "mixed":
                return 0
            if d != required:
                return 0
        return 1

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ANumMonotonicBlocks:
    name: str = "a_num_monotonic_segments"

    def value(self, state: object, ctx: object) -> object:
        """Return count of canonical blocks with monotone or flat value order."""
        dirs = ctx.resolve(state, "a_segment_directions")
        return int(sum(1 for d in dirs if d in ("up", "down", "flat")))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AColorIntegrityDefect:
    name: str = "a_color_integrity_defect"

    def value(self, state: object, ctx: object) -> object:
        """Return color fragmentation defect as surplus canonical color segments."""
        num_segments = int(ctx.resolve(state, "a_num_color_segments"))
        num_colors = int(ctx.resolve(state, "a_num_colors"))
        return int(max(num_segments - num_colors, 0))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AColorConsistencyDefect:
    name: str = "a_color_consistency_defect"

    def value(self, state: object, ctx: object) -> object:
        """Return canonical color-order defect without counting color fragmentation magnitude.

        Schwach interpretierbar, solange a_color_integrity_defect > 0 gilt.
        """
        block_colors = [int(color) for color in ctx.resolve(state, "a_segment_colors")]
        first_order = [int(color) for color in C._unique_preserve_order(block_colors)]
        last_index_by_color: dict[int, int] = {}
        for idx, color in enumerate(block_colors):
            last_index_by_color[int(color)] = int(idx)
        last_order = [
            int(color)
            for color, _ in sorted(last_index_by_color.items(), key=lambda item: int(item[1]))
        ]
        return int(min(_strict_order_defect(first_order), _strict_order_defect(last_order)))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ADirectionUnresolvedDefect:
    name: str = "a_direction_unresolved_defect"

    def value(self, state: object, ctx: object) -> object:
        """Return count of colors that still appear in multiple canonical segments."""
        block_colors = [int(color) for color in ctx.resolve(state, "a_segment_colors")]
        counts_by_color: dict[int, int] = {}
        for color in block_colors:
            counts_by_color[color] = int(counts_by_color.get(color, 0) + 1)
        return int(sum(1 for count in counts_by_color.values() if int(count) > 1))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ADirectionPluralityDefect:
    name: str = "a_direction_plurality_defect"

    def value(self, state: object, ctx: object) -> object:
        """Return minority count among resolved global color directions.

        Schwach interpretierbar, solange a_direction_unresolved_defect > 0 gilt.
        """
        block_colors = [int(color) for color in ctx.resolve(state, "a_segment_colors")]
        block_directions = [str(direction) for direction in ctx.resolve(state, "a_segment_directions")]
        up, down = _resolved_direction_votes(block_colors, block_directions)
        return int(min(up, down))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ADirectionConsistencyDefect:
    name: str = "a_direction_consistency_defect"

    def value(self, state: object, ctx: object) -> object:
        """Return direction defect as unresolved plus plurality defect components."""
        unresolved = int(ctx.resolve(state, "a_direction_unresolved_defect"))
        plurality = int(ctx.resolve(state, "a_direction_plurality_defect"))
        return int(unresolved + plurality)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AColorOrientationScore:
    name: str = "a_color_orientation_score"

    def value(self, state: object, ctx: object) -> object:
        """Return global color orientation score in [-1.0, 1.0].

        Schwach interpretierbar, solange a_color_integrity_defect > 0 gilt.
        """
        block_colors = [int(color) for color in ctx.resolve(state, "a_segment_colors")]
        return float(_color_orientation_score(block_colors))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ADirectionOrientationScore:
    name: str = "a_direction_orientation_score"

    def value(self, state: object, ctx: object) -> object:
        """Return resolved global direction orientation score in [-1.0, 1.0].

        Schwach interpretierbar, solange a_direction_unresolved_defect > 0 gilt.
        """
        block_colors = [int(color) for color in ctx.resolve(state, "a_segment_colors")]
        block_directions = [str(direction) for direction in ctx.resolve(state, "a_segment_directions")]
        return float(_direction_orientation_score(block_colors, block_directions))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AColorDirectionAlignmentDefect:
    name: str = "a_color_direction_alignment_defect"

    def value(self, state: object, ctx: object) -> object:
        """Return alignment defect between color and resolved direction orientation.

        Schwach interpretierbar, solange color/direction orientation schwach ausgeprägt bleibt.
        """
        color_score = float(ctx.resolve(state, "a_color_orientation_score"))
        direction_score = float(ctx.resolve(state, "a_direction_orientation_score"))
        return float(1.0 - max(0.0, float(color_score * direction_score)))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AColorDirectionAntialigned:
    name: str = "a_color_direction_antialigned"

    def value(self, state: object, ctx: object) -> object:
        """Return 1 exactly for strict antialignment under defect-free color and direction order."""
        color_score = float(ctx.resolve(state, "a_color_orientation_score"))
        direction_score = float(ctx.resolve(state, "a_direction_orientation_score"))
        color_defect = int(ctx.resolve(state, "a_color_consistency_defect"))
        direction_defect = int(ctx.resolve(state, "a_direction_consistency_defect"))

        strong_color = abs(color_score) >= 1.0
        strong_direction = abs(direction_score) >= 1.0
        if not (strong_color and strong_direction):
            return 0
        if float(color_score * direction_score) >= 0.0:
            return 0
        if color_defect != 0 or direction_defect != 0:
            return 0
        return 1

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AAlignmentStrength:
    name: str = "a_alignment_strength"

    def value(self, state: object, ctx: object) -> object:
        """Return absolute joint orientation strength independent of alignment sign.

        Schwach interpretierbar: beschreibt eine graduelle Tendenz ohne harte Stabilitätsgrenze.
        """
        color_score = float(ctx.resolve(state, "a_color_orientation_score"))
        direction_score = float(ctx.resolve(state, "a_direction_orientation_score"))
        return float(abs(color_score) * abs(direction_score))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AColorDirectionAlignmentQuality:
    name: str = "a_color_direction_alignment_quality"

    def value(self, state: object, ctx: object) -> object:
        """Return composite alignment quality with reduced weight for antialignment."""
        color_score = float(ctx.resolve(state, "a_color_orientation_score"))
        direction_score = float(ctx.resolve(state, "a_direction_orientation_score"))
        beta = 0.5
        product = float(color_score * direction_score)
        return float(max(0.0, product) + beta * max(0.0, -product))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


# ─────────────────────────────
# Klassen-Features
# ─────────────────────────────

@dataclass
class ASeqClasses:
    name: str = "a_seq_classes"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        seq = _canonical_seq_from_state(state)
        rules = C._rules_from_state(state)
        return [int(C._class_of_token(t, rules)) for t in seq]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class ABlockClasses:
    name: str = "a_segment_classes"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        rules = C._rules_from_state(state)
        block_colors = ctx.resolve(state, "a_segment_colors")
        return [int(rules.class_of_color(int(c))) for c in block_colors]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ANumClassBlocks:
    name: str = "a_num_class_segments"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        classes = ctx.resolve(state, "a_seq_classes")
        return int(_contiguous_run_count(classes))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AClassIsClustered:
    name: str = "a_class_is_clustered"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        classes = ctx.resolve(state, "a_seq_classes")
        if not classes:
            return 1

        distinct = C._unique_preserve_order(classes)
        blocks = ctx.resolve(state, "a_num_class_segments")
        return 1 if blocks == len(distinct) else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AClassAlternating:
    name: str = "a_class_alternating"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        classes = ctx.resolve(state, "a_segment_classes")
        if len(classes) < 2:
            return 1
        ok = all(classes[i] != classes[i + 1] for i in range(len(classes) - 1))
        return 1 if ok else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AClassPalindrome:
    name: str = "a_class_palindrome"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        classes = ctx.resolve(state, "a_segment_classes")
        return 1 if classes == list(reversed(classes)) else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AClassConsistency:
    name: str = "a_class_consistency"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        block_colors = ctx.resolve(state, "a_segment_colors")
        block_classes = ctx.resolve(state, "a_segment_classes")

        if not block_colors:
            return 1

        # Colors per class in appearance order
        per_class = {}
        for c, k in zip(block_colors, block_classes):
            per_class.setdefault(k, []).append(int(c))

        directions = []
        for k, cols in per_class.items():
            if len(cols) < 2:
                continue
            inc = C._is_strictly_increasing(cols)
            dec = C._is_strictly_decreasing(cols)
            if not (inc or dec):
                return 0
            directions.append("up" if inc else "down")

        if not directions:
            return 1

        return 1 if len(set(directions)) == 1 else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


# ─────────────────────────────
# Richtungs-Muster-Features
# ─────────────────────────────

@dataclass
class ADirAlternating:
    name: str = "a_dir_alternating"

    def value(self, state: object, ctx: object) -> object:
        """Return whether canonical block directions alternate strictly up/down."""
        dirs = ctx.resolve(state, "a_segment_directions")
        if len(dirs) < 2:
            return 1
        if any(d not in ("up", "down") for d in dirs):
            return 0
        ok = all(dirs[i] != dirs[i + 1] for i in range(len(dirs) - 1))
        return 1 if ok else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ADirPalindrome:
    name: str = "a_dir_palindrome"

    def value(self, state: object, ctx: object) -> object:
        """Return whether canonical block directions form a palindrome."""
        dirs = ctx.resolve(state, "a_segment_directions")
        if any(d not in ("up", "down") for d in dirs):
            return 0
        return 1 if dirs == list(reversed(dirs)) else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


# ─────────────────────────────
# Kompositum / "Perfekt"
# ─────────────────────────────
def _solved_component_defects(state: object, ctx: object) -> dict[str, int]:
    """Return global color-based solved-component defect magnitudes."""
    global_incons = ctx.resolve(state, "a_color_global_inconsistency_defects")
    fragmentation = ctx.resolve(state, "a_color_fragmentation_defects")

    defects = {
        "color_global_inconsistency": int(sum(int(x) for x in global_incons.values())),
        "color_fragmentation": int(sum(int(x) for x in fragmentation.values())),
    }
    return defects


def _legacy_solved_component_defects(state: object, ctx: object) -> dict[str, int]:
    """Return historical segment-local solved-component defect magnitudes."""
    incs = ctx.resolve(state, "a_segment_inconsistencies")
    color_integrity = int(ctx.resolve(state, "a_color_integrity_defect"))

    defects = {
        "segment_inconsistency": int(sum(int(x) for x in incs)),
        "color_integrity": int(color_integrity),
    }
    return defects


def _solved_component_flags(state: object, ctx: object) -> dict[str, int]:
    """Return solved-component boolean flags derived from solved defects."""
    defects = _solved_component_defects(state, ctx)
    return {name: int(value == 0) for name, value in defects.items()}


@dataclass
class AIsSolved:
    name: str = "a_is_solved"

    def value(self, state: object, ctx: object) -> object:
        """Return 1 iff all explicit solved components are defect-free."""
        flags = _solved_component_flags(state, ctx)
        return 1 if all(int(v) == 1 for v in flags.values()) else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ADistToSolved:
    name: str = "a_dist_to_solved"

    def value(self, state: object, ctx: object) -> object:
        """Return solved-distance as direct sum of explicit solved-component defects."""
        defects = _solved_component_defects(state, ctx)
        dist = int(sum(int(v) for v in defects.values()))
        return int(max(dist, 0))

    def extract(self, state: object) -> object:
        """Gibt das Feature-Ergebnis als Dict zurück."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ADistToPerfectLegacy:
    name: str = "a_dist_to_perfect_legacy"

    def value(self, state: object, ctx: object) -> object:
        """Return historical additive perfect-distance defect landscape."""
        solved_defects = _legacy_solved_component_defects(state, ctx)
        color_consistency = int(ctx.resolve(state, "a_color_consistency_defect"))
        direction_consistency = int(ctx.resolve(state, "a_direction_consistency_defect"))
        alignment_defect = float(ctx.resolve(state, "a_color_direction_alignment_defect"))

        dist = float(sum(float(v) for v in solved_defects.values()))
        dist += float(color_consistency + direction_consistency)
        dist += float(alignment_defect)
        return float(max(dist, 0.0))

    def extract(self, state: object) -> object:
        """Gibt das Feature-Ergebnis als Dict zurück."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ADistToPerfect:
    name: str = "a_dist_to_perfect"

    def value(self, state: object, ctx: object) -> object:
        """Return count of inverted token pairs relative to lexicographic perfect order."""
        _ = ctx
        seq = _canonical_rank_seq_from_state(state)
        return int(_rank_inversion_count(seq))

    def extract(self, state: object) -> object:
        """Gibt das Feature-Ergebnis als Dict zurück."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class ARankDisplacementSum:
    name: str = "a_rank_displacement_sum"

    def value(self, state: object, ctx: object) -> object:
        """Return absolute token-rank displacement sum relative to lexicographic order."""
        _ = ctx
        seq = _canonical_rank_seq_from_state(state)
        return int(_rank_displacement_sum(seq))

    def extract(self, state: object) -> object:
        """Gibt das Feature-Ergebnis als Dict zurück."""
        return {self.name: _eval_a(state, self.name)}


@dataclass
class AIsPerfect:
    name: str = "a_is_perfect"

    def value(self, state: object, ctx: object) -> object:
        """Return 1 iff all explicit perfect components are defect-free."""
        dist = float(ctx.resolve(state, "a_dist_to_perfect"))
        return 1 if dist == 0.0 else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_a(state, self.name)}


# ─────────────────────────────
# Feature-Liste (für dein Notebook / Registrierung)
# ─────────────────────────────

A_FEATURES = [
    # Basis
    ASeqColors(),
    ASeqValues(),
    AColorBlocks(),
    ABlockColors(),
    ABlockValues(),

    # Arrangement
    ANumColors(),
    ANumColorBlocks(),
    ABlockLengths(),
    ABlockInconsistencies(),
    AColorFragmentationDefects(),
    AColorGlobalInconsistencyDefects(),
    ABlockDirections(),
    ANumMonotonicBlocks(),
    AColorIntegrityDefect(),
    AColorConsistencyDefect(),
    ADirectionUnresolvedDefect(),
    ADirectionPluralityDefect(),
    ADirectionConsistencyDefect(),
    AColorOrientationScore(),
    ADirectionOrientationScore(),
    ADirectionConsistency(),
    AIsSolved(),
    ADistToSolved(),
    ADistToPerfectLegacy(),
    ADistToPerfect(),
    ARankDisplacementSum(),
    AColorConsistency(),
    AColorDirectionAligned(),
    AColorDirectionAlignmentDefect(),
    AColorDirectionAntialigned(),
    AAlignmentStrength(),
    AColorDirectionAlignmentQuality(),

    # Klassen
    ASeqClasses(),
    ABlockClasses(),
    ANumClassBlocks(),
    AClassIsClustered(),
    AClassConsistency(),
    AClassAlternating(),
    AClassPalindrome(),

    # Richtungs-Muster
    ADirAlternating(),
    ADirPalindrome(),

    # Kompositum
    AIsPerfect(),
]


# ─────────────────────────────
# Optional: extract()-Support für Non-Leaf-Features via Engine (lazy singleton)
# ─────────────────────────────


_A_ENGINE = None

def _get_a_engine() -> object:
    """Return the computed result for `_get_a_engine`."""
    global _A_ENGINE
    if _A_ENGINE is None:
        # Lazy import: vermeidet Import-Zyklen beim Laden des Moduls
        from .feature_engine import FeatureEngine, FeatureRegistry, register_feature_list

        reg = FeatureRegistry()
        register_feature_list(reg, A_FEATURES)
        _A_ENGINE = FeatureEngine(reg)
    return _A_ENGINE


def _eval_a(state: object, fid: object) -> object:
    """Return the computed result for `_eval_a`."""
    return _get_a_engine().eval(state, fid)
