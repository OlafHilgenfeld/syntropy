from dataclasses import dataclass
from . import common as C


def _move_payload(move_entry: object) -> object:
    """Return the underlying move payload for history entries with optional canonical wrappers."""
    payload = getattr(move_entry, "move_canonical", None)
    return payload if payload is not None else move_entry


def _reconstruct_signed_disp(move_entry: object) -> int:
    """Return deterministic signed displacement with optional pre-state mirror-context reconstruction."""
    payload = _move_payload(move_entry)
    signed_disp = int(C._move_signed_disp(payload))
    mirrored_from_real = bool(getattr(move_entry, "mirrored_from_real", False))
    return int(-signed_disp) if mirrored_from_real else int(signed_disp)


def _direction_from_signed_disp(signed_disp: int) -> int:
    """Return direction in {-1,1} from one signed displacement and fail fast on zero movement."""
    value = int(signed_disp)
    if value == 0:
        raise AttributeError("m_move_dirs: signed displacement 0 ist unzulässig (erwartet {-1,1}).")
    return 1 if value > 0 else -1


def move_net_displacement(move_entry: object) -> int:
    """Return one move contribution length * reconstructed signed displacement."""
    move_length = C._move_len(_move_payload(move_entry))
    if move_length is None:
        raise AttributeError("m_net_displacement: Move braucht length für Netto-Displacement.")
    return int(int(move_length) * _reconstruct_signed_disp(move_entry))


def _contact_sides(after: object, dst: int, move_length: int, color: object) -> tuple[bool, bool]:
    """Return left/right contact flags for one moved block in one AFTER sequence."""
    left_ok = (int(dst) - 1 >= 0 and int(C._token_color(after[int(dst) - 1])) == int(color))
    right_ok = (int(dst) + int(move_length) < len(after) and int(C._token_color(after[int(dst) + int(move_length)])) == int(color))
    return bool(left_ok), bool(right_ok)


def _overlap_flags(token_sets: list[set[object]]) -> list[int]:
    """Return overlap indicator flags for consecutive token-set pairs."""
    if len(token_sets) < 2:
        return []
    flags: list[int] = []
    previous = token_sets[0]
    for current in token_sets[1:]:
        flags.append(1 if (previous & current) else 0)
        previous = current
    return flags


def _repetition_run_lengths(values: list[object]) -> list[int]:
    """Return run lengths >=2 for consecutive equal elements in one sequence."""
    if not values:
        return []

    run_lengths: list[int] = []
    run_length = 1
    previous = values[0]
    for current in values[1:]:
        if current == previous:
            run_length += 1
        else:
            if run_length >= 2:
                run_lengths.append(int(run_length))
            run_length = 1
            previous = current
    if run_length >= 2:
        run_lengths.append(int(run_length))
    return run_lengths


def _repetition_rate_from_runs(run_lengths: list[int], seq_length: int) -> float:
    """Return repetition-rate as sum(run_lengths) divided by sequence length."""
    length = int(seq_length)
    if length <= 0:
        return 0.0
    return float(sum(int(run) for run in run_lengths) / length)


def _token_use_sequence(token_sets: list[set[object]]) -> list[int]:
    """Return per-transition token-use flags indicating overlap with previous move tokens."""
    return _overlap_flags(token_sets)


def _adjacent_neighbor_tokens(after: list[object], dst: int, move_length: int) -> set[object]:
    """Return neighboring tokens directly left/right of one moved block in one AFTER sequence."""
    neighbors: set[object] = set()
    left_idx = int(dst) - 1
    right_idx = int(dst) + int(move_length)
    if left_idx >= 0:
        neighbors.add(after[left_idx])
    if right_idx < len(after):
        neighbors.add(after[right_idx])
    return neighbors


def _token_use_adjacent_sequence(
    afters: list[list[object]],
    destinations: list[int],
    blocksizes: list[int],
    token_sets: list[set[object]],
) -> list[int]:
    """Return per-transition flags for using tokens adjacent to the previous moved block."""
    n = min(len(afters), len(destinations), len(blocksizes), len(token_sets))
    if n < 2:
        return []

    flags: list[int] = []
    for i in range(1, n):
        neighbors = _adjacent_neighbor_tokens(
            after=afters[i - 1],
            dst=int(destinations[i - 1]),
            move_length=int(blocksizes[i - 1]),
        )
        flags.append(1 if (neighbors & set(token_sets[i])) else 0)
    return flags


def _transition_one_run_lengths_as_move_runs(flags: list[int]) -> list[int]:
    """Return move-run lengths from maximal 1-runs in one transition-flag sequence."""
    if not flags:
        return []
    out: list[int] = []
    current = 0
    for flag in flags:
        if int(flag) == 1:
            current += 1
            continue
        if current > 0:
            out.append(int(current + 1))
            current = 0
    if current > 0:
        out.append(int(current + 1))
    return out


# ─────────────────────────────
# BASIS (Leaf) – gemeinsame Vorverarbeitung über move_history
# ─────────────────────────────

@dataclass
class MMoveDirs:
    name: str = "m_move_dirs"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        signed_disps = ctx.resolve(state, "m_move_signed_disps")
        return [_direction_from_signed_disp(int(disp)) for disp in signed_disps]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MBlocksizes:
    name: str = "m_blocksizes"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        out = []
        for m in mh:
            ln = C._move_len(m)
            if ln is None:
                raise AttributeError("m_blocksizes: Move braucht length.")
            out.append(int(ln))
        return out

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MMoveDistances:
    name: str = "m_move_distances"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        signed_disps = ctx.resolve(state, "m_move_signed_disps")
        return [int(abs(disp)) for disp in signed_disps]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MMoveSignedDisps:
    name: str = "m_move_signed_disps"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        return [_reconstruct_signed_disp(move_entry) for move_entry in mh]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MSources:
    name: str = "m_sources"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        srcs = [C._move_src(_move_payload(move_entry)) for move_entry in mh]
        if any(s is None for s in srcs):
            # hart, weil viele Features davon abhängen
            raise AttributeError("m_sources: Move braucht src_idx.")
        return [int(s) for s in srcs]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MDestinations:
    name: str = "m_destinations"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        dsts = [C._move_dst(_move_payload(move_entry)) for move_entry in mh]
        if any(d is None for d in dsts):
            raise AttributeError("m_destinations: Move braucht dst_idx.")
        return [int(d) for d in dsts]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MMoveIntervalsBefore:
    name: str = "m_move_intervals_before"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        out = []
        for move_entry in mh:
            a, b = C._move_interval_before(_move_payload(move_entry))
            out.append((int(a), int(b)))
        return out

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MMoveCentersBefore:
    name: str = "m_move_centers_before"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        return [float(C._move_center_before(_move_payload(move_entry))) for move_entry in mh]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MMoveTokensSets:
    name: str = "m_move_tokens_sets"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        return [set(C._move_tokens(_move_payload(move_entry))) for move_entry in mh]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MMoveFirstTokenColors:
    name: str = "m_move_first_token_colors"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        out = []
        for move_entry in mh:
            toks = C._move_tokens(_move_payload(move_entry))
            if not toks:
                out.append(None)
            else:
                out.append(int(C._token_color(toks[0])))
        return out

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MMoveBefores:
    name: str = "m_move_befores"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        out = []
        for move_entry in mh:
            before = C._move_before(_move_payload(move_entry))
            if before is None:
                raise AttributeError("m_move_befores: Move braucht before.")
            out.append(list(before))
        return out

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class MMoveAfters:
    name: str = "m_move_afters"

    def value(self, state: object) -> object:
        """Return the computed result for `value`."""
        mh = C._move_history(state)
        out = []
        for move_entry in mh:
            after = C._move_after(_move_payload(move_entry))
            if after is None:
                raise AttributeError("m_move_afters: Move braucht after.")
            out.append(list(after))
        return out

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


# ─────────────────────────────
# ABGELEITET (Non-Leaf) – Movement-Features
# ─────────────────────────────

@dataclass
class MDirChanges:
    name: str = "m_dir_changes"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        dirs = ctx.resolve(state, "m_move_dirs")
        if len(dirs) < 2:
            return 0
        ch = sum(1 for i in range(1, len(dirs)) if dirs[i] != dirs[i - 1])
        return int(ch)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MLongestDirRun:
    name: str = "m_longest_dir_run"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        run_lengths = ctx.resolve(state, "m_repetition_run_lengths_direction")
        return int(max(run_lengths) if run_lengths else 0)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRunLengthsDirection:
    name: str = "m_repetition_run_lengths_direction"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        dirs = ctx.resolve(state, "m_move_dirs")
        return _repetition_run_lengths([int(direction) for direction in dirs])

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRateDirection:
    name: str = "m_repetition_rate_direction"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        run_lengths = [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_direction")]
        dirs = [int(direction) for direction in ctx.resolve(state, "m_move_dirs")]
        return _repetition_rate_from_runs(run_lengths, len(dirs))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MDirectionRunVariance:
    name: str = "m_direction_run_variance"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        run_lengths = ctx.resolve(state, "m_repetition_run_lengths_direction")
        return float(C._variance(run_lengths))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MDirectionPeriodicity:
    name: str = "m_direction_periodicity"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        dirs = ctx.resolve(state, "m_move_dirs")
        period, strength = C._periodicity_score(dirs)
        return {"period": int(period), "strength": float(strength)}

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRunLengthsTokenUse:
    name: str = "m_repetition_run_lengths_token_use"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        sets_ = ctx.resolve(state, "m_move_tokens_sets")
        flags = _token_use_sequence([set(tokens) for tokens in sets_])
        return _transition_one_run_lengths_as_move_runs(flags)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRunLengthsTokenUseAdjacent:
    name: str = "m_repetition_run_lengths_token_use_adjacent"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        afters = ctx.resolve(state, "m_move_afters")
        destinations = ctx.resolve(state, "m_destinations")
        blocksizes = ctx.resolve(state, "m_blocksizes")
        token_sets = ctx.resolve(state, "m_move_tokens_sets")
        flags = _token_use_adjacent_sequence(
            afters=afters,
            destinations=[int(destination) for destination in destinations],
            blocksizes=[int(size) for size in blocksizes],
            token_sets=[set(tokens) for tokens in token_sets],
        )
        return _transition_one_run_lengths_as_move_runs(flags)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRunLengthsBlocksize:
    name: str = "m_repetition_run_lengths_blocksize"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        sizes = ctx.resolve(state, "m_blocksizes")
        return _repetition_run_lengths([int(size) for size in sizes])

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRateBlocksize:
    name: str = "m_repetition_rate_blocksize"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        run_lengths = [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_blocksize")]
        sizes = [int(size) for size in ctx.resolve(state, "m_blocksizes")]
        return _repetition_rate_from_runs(run_lengths, len(sizes))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRunLengthsDistance:
    name: str = "m_repetition_run_lengths_distance"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        dists = ctx.resolve(state, "m_move_distances")
        return _repetition_run_lengths([int(distance) for distance in dists])

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRateDistance:
    name: str = "m_repetition_rate_distance"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        run_lengths = [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_distance")]
        dists = [int(distance) for distance in ctx.resolve(state, "m_move_distances")]
        return _repetition_rate_from_runs(run_lengths, len(dists))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRateTokenUseAdjacent:
    name: str = "m_repetition_rate_token_use_adjacent"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        run_lengths = [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_token_use_adjacent")]
        move_count = int(len(ctx.resolve(state, "m_move_tokens_sets")))
        return _repetition_rate_from_runs(run_lengths, move_count)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MBlocksizeHist:
    name: str = "m_blocksize_hist"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        sizes = ctx.resolve(state, "m_blocksizes")
        hist = {}
        for ln in sizes:
            hist[ln] = hist.get(ln, 0) + 1
        return hist

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MMeanBlocksize:
    name: str = "m_mean_blocksize"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        sizes = ctx.resolve(state, "m_blocksizes")
        return float(sum(sizes) / len(sizes)) if sizes else 0.0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MBlocksizeVariance:
    name: str = "m_blocksize_variance"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        sizes = ctx.resolve(state, "m_blocksizes")
        return float(C._variance(sizes))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRateTokenUse:
    name: str = "m_repetition_rate_token_use"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        run_lengths = [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_token_use")]
        move_count = int(len(ctx.resolve(state, "m_move_tokens_sets")))
        return _repetition_rate_from_runs(run_lengths, move_count)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRunLengthsDestination:
    name: str = "m_repetition_run_lengths_destination"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        destinations = ctx.resolve(state, "m_destinations")
        blocksizes = ctx.resolve(state, "m_blocksizes")
        sequence = [(int(destinations[i]), int(blocksizes[i])) for i in range(min(len(destinations), len(blocksizes)))]
        return _repetition_run_lengths(sequence)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRateDestination:
    name: str = "m_repetition_rate_destination"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        run_lengths = [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_destination")]
        destinations = ctx.resolve(state, "m_destinations")
        blocksizes = ctx.resolve(state, "m_blocksizes")
        seq_len = min(len(destinations), len(blocksizes))
        return _repetition_rate_from_runs(run_lengths, seq_len)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRunLengthsSource:
    name: str = "m_repetition_run_lengths_source"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        sources = ctx.resolve(state, "m_sources")
        blocksizes = ctx.resolve(state, "m_blocksizes")
        sequence = [(int(sources[i]), int(blocksizes[i])) for i in range(min(len(sources), len(blocksizes)))]
        return _repetition_run_lengths(sequence)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MRepetitionRateSource:
    name: str = "m_repetition_rate_source"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        run_lengths = [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_source")]
        sources = ctx.resolve(state, "m_sources")
        blocksizes = ctx.resolve(state, "m_blocksizes")
        seq_len = min(len(sources), len(blocksizes))
        return _repetition_rate_from_runs(run_lengths, seq_len)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MUniqueTokensTouched:
    name: str = "m_unique_tokens_touched"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        sets_ = ctx.resolve(state, "m_move_tokens_sets")
        touched = set()
        for s in sets_:
            touched |= s
        return int(len(touched))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MDirBalance:
    name: str = "m_dir_balance"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        dirs = ctx.resolve(state, "m_move_dirs")
        if not dirs:
            return 0.0
        positive_mode = sum(1 for d in dirs if int(d) == 1)
        negative_mode = sum(1 for d in dirs if int(d) == -1)
        return float((positive_mode - negative_mode) / len(dirs))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MNetDisplacement:
    name: str = "m_net_displacement"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        signed_disps = ctx.resolve(state, "m_move_signed_disps")
        lengths = ctx.resolve(state, "m_blocksizes")
        n = min(len(signed_disps), len(lengths))
        return int(sum(int(signed_disps[i]) * int(lengths[i]) for i in range(n)))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MContactMoves:
    name: str = "m_contact_moves"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        afters = ctx.resolve(state, "m_move_afters")
        dsts = ctx.resolve(state, "m_destinations")
        lens = ctx.resolve(state, "m_blocksizes")
        cols = ctx.resolve(state, "m_move_first_token_colors")

        n = min(len(afters), len(dsts), len(lens), len(cols))
        if n == 0:
            return 0.0

        hits = 0
        for i in range(n):
            after = afters[i]
            dst = int(dsts[i])
            ln = int(lens[i])
            c = cols[i]
            if c is None:
                continue

            left_ok, right_ok = _contact_sides(after=after, dst=dst, move_length=ln, color=c)

            if left_ok or right_ok:
                hits += 1

        return float(hits / n)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MDoubleContactMoves:
    name: str = "m_double_contact_moves"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        afters = ctx.resolve(state, "m_move_afters")
        dsts = ctx.resolve(state, "m_destinations")
        lens = ctx.resolve(state, "m_blocksizes")
        cols = ctx.resolve(state, "m_move_first_token_colors")

        n = min(len(afters), len(dsts), len(lens), len(cols))
        if n == 0:
            return 0.0

        hits = 0
        for i in range(n):
            after = afters[i]
            dst = int(dsts[i])
            ln = int(lens[i])
            c = cols[i]
            if c is None:
                continue

            left_ok, right_ok = _contact_sides(after=after, dst=dst, move_length=ln, color=c)

            if left_ok and right_ok:
                hits += 1

        return float(hits / n)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


@dataclass
class MConnectionBreakQuality:
    name: str = "m_connection_break_quality"

    def value(self, state: object, ctx: object) -> object:
        """Return the computed result for `value`."""
        befores = ctx.resolve(state, "m_move_befores")
        afters = ctx.resolve(state, "m_move_afters")

        terminal = 0
        append_phase = 0
        provisional = 0

        n = min(len(befores), len(afters))
        for i in range(n):
            before = befores[i]
            after = afters[i]

            pre_pairs = C._adjacency_pairs(before)
            post_pairs = C._adjacency_pairs(after)
            broken = pre_pairs - post_pairs

            for (p, q) in broken:
                # Kategorie via Blockkontext in BEFORE
                l, r = C._color_block_bounds(before, p)
                block = before[l:r + 1]
                vals = [C._token_value(t) for t in block]

                strict_up = all(vals[k] < vals[k + 1] for k in range(len(vals) - 1)) if len(vals) > 1 else True
                strict_down = all(vals[k] > vals[k + 1] for k in range(len(vals) - 1)) if len(vals) > 1 else True
                is_terminal_block = strict_up or strict_down

                # Kante des Blocks?
                at_edge = (p == l) or (q == r)

                if is_terminal_block:
                    terminal += 1
                elif at_edge:
                    append_phase += 1
                else:
                    provisional += 1

        total = terminal + append_phase + provisional
        return {
            "terminal": int(terminal),
            "append_phase": int(append_phase),
            "provisional": int(provisional),
            "terminal_ratio": float(terminal / total) if total else 0.0,
        }

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_m(state, self.name)}


# ─────────────────────────────
# Registry-Liste
# ─────────────────────────────

M_FEATURES = [
    # Basis
    MMoveDirs(),
    MBlocksizes(),
    MMoveDistances(),
    MMoveSignedDisps(),
    MSources(),
    MDestinations(),
    MMoveIntervalsBefore(),
    MMoveCentersBefore(),
    MMoveTokensSets(),
    MMoveFirstTokenColors(),
    MMoveBefores(),
    MMoveAfters(),

    # Abgeleitet
    MDirChanges(),
    MLongestDirRun(),
    MRepetitionRunLengthsDirection(),
    MRepetitionRateDirection(),
    MDirectionRunVariance(),
    MDirectionPeriodicity(),
    MRepetitionRunLengthsTokenUse(),
    MRepetitionRunLengthsTokenUseAdjacent(),
    MRepetitionRunLengthsBlocksize(),
    MRepetitionRateBlocksize(),
    MRepetitionRunLengthsDistance(),
    MRepetitionRateDistance(),
    MRepetitionRateTokenUseAdjacent(),
    MBlocksizeHist(),
    MMeanBlocksize(),
    MBlocksizeVariance(),
    MRepetitionRateTokenUse(),
    MRepetitionRunLengthsDestination(),
    MRepetitionRateDestination(),
    MRepetitionRunLengthsSource(),
    MRepetitionRateSource(),
    MUniqueTokensTouched(),
    MDirBalance(),
    MNetDisplacement(),
    MContactMoves(),
    MDoubleContactMoves(),
    MConnectionBreakQuality(),
]


# ─────────────────────────────
# Optional: extract()-Support für Non-Leaf-Features via Engine (lazy singleton)
# ─────────────────────────────


_M_ENGINE = None

def _get_m_engine() -> object:
    """Return the computed result for `_get_m_engine`."""
    global _M_ENGINE
    if _M_ENGINE is None:
        from .feature_engine import FeatureEngine, FeatureRegistry, register_feature_list

        reg = FeatureRegistry()
        register_feature_list(reg, M_FEATURES)
        _M_ENGINE = FeatureEngine(reg)
    return _M_ENGINE


def _eval_m(state: object, fid: object) -> object:
    """Return the computed result for `_eval_m`."""
    return _get_m_engine().eval(state, fid)
