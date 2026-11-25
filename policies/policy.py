import random
import math
from dataclasses import dataclass

from core import domain_types as T
from core import mechanics as M
from core import state_model as C
from core.mirror import canonical_seq, mirror_seq


@dataclass(frozen=True)
class PolicyContext:
    """Store immutable runtime context used by policy implementations."""

    max_steps: int


class Policy:
    """Define the minimal interface required for deterministic move selection policies."""

    policy_id: str = "base"

    def select_move(
        self, state: C.GameState, legal_moves: list[dict[str, int]], rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one move dictionary from legal moves or None when no move is available."""
        raise NotImplementedError

    def policy_params(self) -> dict[str, object]:
        """Return deterministic JSON-compatible policy parameters for event metadata."""
        return {}


def preview_move(state: C.GameState, move: dict[str, int]) -> tuple[T.Hand, dict[str, object]]:
    """Return simulated next sequence and move effect for one legal move dictionary."""
    new_seq, effect = M.apply_block_move(state.seq, move["block"], int(move["shift"]))
    return new_seq, effect


def select_by_min_score(
    scored_moves: list[tuple[float, dict[str, int]]], rng: random.Random, state: C.GameState | None = None
) -> dict[str, int] | None:
    """Select one minimum-score move with deterministic tie-break using the provided RNG."""
    if not scored_moves:
        return None

    min_score = min(score for score, _move in scored_moves)
    tied = [move for score, move in scored_moves if _score_is_close(score, min_score)]
    if len(tied) == 1:
        return dict(tied[0])

    if state is not None:
        return _select_uniform_over_canonical_nextstate_buckets(state=state, tied_moves=tied, rng=rng)
    return _select_uniform_over_symmetry_buckets(tied, rng)


def select_by_min_lexicographic_score(
    scored_moves: list[tuple[tuple[float, ...], dict[str, int]]], rng: random.Random, state: C.GameState | None = None
) -> dict[str, int] | None:
    """Select one minimum lexicographic-score move with deterministic RNG tie-breaks."""
    if not scored_moves:
        return None

    min_score = min(score for score, _move in scored_moves)
    tied = [move for score, move in scored_moves if _score_is_close(score, min_score)]
    if len(tied) == 1:
        return dict(tied[0])

    if state is not None:
        return _select_uniform_over_canonical_nextstate_buckets(state=state, tied_moves=tied, rng=rng)
    return _select_uniform_over_symmetry_buckets(tied, rng)


def uniform_choose(final_selection_set: list[dict[str, int]], rng: random.Random) -> dict[str, int] | None:
    """Choose uniformly over one final_selection_set of real move candidates."""
    if not final_selection_set:
        return None
    idx = rng.randrange(len(final_selection_set))
    return dict(final_selection_set[int(idx)])


def canonical_seq_key(seq: tuple[tuple[int, int], ...]) -> tuple[tuple[int, int], ...]:
    """Return the mirror-invariant canonical representative of seq."""
    return canonical_seq(seq)


def get_policy_moves(state: C.GameState) -> list[dict[str, int]]:
    """Return canonical ordered legal moves for policy usage."""
    return state.legal_moves()


def next_seq_for_move(state: C.GameState, move: dict[str, int]) -> tuple[tuple[int, int], ...]:
    """Return the next sequence obtained by applying one move to the given state."""
    next_seq, _ = M.apply_block_move(state.seq, move["block"], int(move["shift"]))
    return next_seq


def _symmetry_neutral_move_key(move: dict[str, int]) -> tuple[int, int, int, int]:
    """Return a deterministic move key that is invariant under left-right mirroring."""
    src_idx = int(move["src_idx"])
    dst_idx = int(move["dst_idx"])
    length = int(move["length"])
    n = int(move.get("n", max(src_idx, dst_idx) + length + 1))
    mirrored_src = int(n - length) - src_idx
    mirrored_dst = int(n - length) - dst_idx

    canonical_src = int(min(src_idx, mirrored_src))
    canonical_dst = int(min(dst_idx, mirrored_dst))
    return (
        int(length),
        int(abs(dst_idx - src_idx)),
        int(canonical_src),
        int(canonical_dst),
    )


def _float_is_close(a: float, b: float) -> bool:
    """Return whether two finite floats are equal up to deterministic comparison tolerance."""
    if not (math.isfinite(float(a)) and math.isfinite(float(b))):
        return float(a) == float(b)
    return bool(math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12))


def _score_is_close(score: float | tuple[float, ...], reference: float | tuple[float, ...]) -> bool:
    """Return whether one scalar or lexicographic score matches a reference score under tolerance."""
    if isinstance(score, tuple) and isinstance(reference, tuple):
        if len(score) != len(reference):
            return False
        return all(_float_is_close(float(a), float(b)) for a, b in zip(score, reference))
    if isinstance(score, tuple) or isinstance(reference, tuple):
        return False
    return _float_is_close(float(score), float(reference))


def _select_uniform_over_symmetry_buckets(tied_moves: list[dict[str, int]], rng: random.Random) -> dict[str, int]:
    """Select uniformly over all tied moves after deterministic symmetry-bucket flattening."""
    buckets: dict[tuple[int, int, int, int], list[dict[str, int]]] = {}
    for move in tied_moves:
        key = _symmetry_neutral_move_key(move)
        buckets.setdefault(key, []).append(move)

    ordered_keys = sorted(buckets.keys())
    flat_moves: list[dict[str, int]] = []
    for key in ordered_keys:
        ordered_bucket = sorted(buckets[key], key=_deterministic_move_sort_key)
        flat_moves.extend(ordered_bucket)
    picked = uniform_choose(flat_moves, rng)
    if picked is None:
        raise AssertionError("uniform_choose unexpectedly returned None for non-empty flat_moves.")
    return picked


def _select_uniform_over_canonical_nextstate_buckets(
    state: C.GameState, tied_moves: list[dict[str, int]], rng: random.Random
) -> dict[str, int]:
    """Select uniformly over all tied moves after deterministic canonical-nextstate flattening."""
    buckets: dict[
        tuple[tuple[int, int], ...],
        list[tuple[tuple[tuple[int, int], ...], dict[str, int]]],
    ] = {}
    for move in tied_moves:
        next_seq = next_seq_for_move(state=state, move=move)
        canonical = canonical_seq_key(next_seq)
        buckets.setdefault(canonical, []).append((next_seq, move))

    ordered_keys = sorted(buckets.keys())
    flat_moves: list[dict[str, int]] = []
    for key in ordered_keys:
        ordered_bucket = sorted(
            buckets[key],
            key=lambda item: (canonical_seq_key(item[0]), item[0], _deterministic_move_sort_key(item[1])),
        )
        flat_moves.extend(item[1] for item in ordered_bucket)
    picked = uniform_choose(flat_moves, rng)
    if picked is None:
        raise AssertionError("uniform_choose unexpectedly returned None for non-empty flat_moves.")
    return picked


def _deterministic_move_sort_key(move: dict[str, int]) -> tuple[int, int, int, tuple[int, ...], int, int]:
    """Return a deterministic total-order key for one move dictionary."""
    block = tuple(int(i) for i in move["block"])
    return (
        int(move["src_idx"]),
        int(move["length"]),
        int(move["dst_idx"]),
        block,
        int(move["shift"]),
        int(move.get("n", 0)),
    )


def color_blocks(seq: T.Hand) -> list[list[T.Token]]:
    """Split a sequence into maximal contiguous blocks by color identifier."""
    if not seq:
        return []

    blocks: list[list[T.Token]] = [[seq[0]]]
    current_color = int(seq[0][0])
    for token in seq[1:]:
        color = int(token[0])
        if color == current_color:
            blocks[-1].append(token)
        else:
            blocks.append([token])
            current_color = color
    return blocks


def block_inconsistency(values: list[int]) -> int:
    """Return direction-invariant local inconsistency count for one value sequence."""
    if len(values) < 2:
        return 0

    up_violations = 0
    down_violations = 0
    for idx in range(len(values) - 1):
        if values[idx] >= values[idx + 1]:
            up_violations += 1
        if values[idx] <= values[idx + 1]:
            down_violations += 1
    return int(min(up_violations, down_violations))


def disorder_score(seq: T.Hand) -> float:
    """Compute a simple local disorder score from block fragmentation and monotonic inconsistency."""
    blocks = color_blocks(seq)
    total_inconsistency = 0
    for block in blocks:
        vals = [int(token[1]) for token in block]
        total_inconsistency += block_inconsistency(vals)
    return float(len(blocks) + total_inconsistency)


def fine_sort_score(seq: T.Hand) -> float:
    """Compute a strict fine-sorting score that emphasizes residual per-block inconsistencies."""
    blocks = color_blocks(seq)
    total_inconsistency = 0
    for block in blocks:
        vals = [int(token[1]) for token in block]
        total_inconsistency += block_inconsistency(vals)
    return float(total_inconsistency)


def effort_score_from_move(move: dict[str, int]) -> float:
    """Compute simple effort cost as moved-token work units for one move dictionary."""
    return float(abs(int(move["shift"])) * int(move["length"]))
