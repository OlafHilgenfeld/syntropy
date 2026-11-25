import random

from core import state_model as C
from features import ALL_FEATURES, FeatureEngine, FeatureRegistry, register_feature_list

from .policy import preview_move, select_by_min_lexicographic_score

DIST_TO_PERFECT_FEATURE_ID = "a_dist_to_perfect"
_FEATURE_ENGINE: FeatureEngine | None = None


def get_feature_engine() -> FeatureEngine:
    """Return the shared feature engine used for move scoring."""
    global _FEATURE_ENGINE
    if _FEATURE_ENGINE is None:
        registry = FeatureRegistry()
        register_feature_list(registry, ALL_FEATURES)
        _FEATURE_ENGINE = FeatureEngine(registry)
    return _FEATURE_ENGINE


def _to_float_or_inf(value: object) -> float:
    """Convert one value to finite float and use +inf for missing or invalid inputs."""
    try:
        converted = float(value)
    except (TypeError, ValueError):
        return float("inf")
    if converted != converted:
        return float("inf")
    return converted


def _materialize_next_state(state: C.GameState, move: dict[str, int]) -> C.GameState:
    """Build the deterministic next state object including committed move history."""
    next_seq, effect = preview_move(state, move)
    next_state = C.GameState(
        seq=state.seq,
        rules=state.rules,
        cards=state.cards,
        seed=state.seed,
        moves=int(state.moves),
        move_history=list(state.move_history),
    )
    next_move = C.Move(
        block=effect["block"],
        shift=effect["shift"],
        n=state.moves + 1,
        src_idx=effect["src_idx"],
        dst_idx=effect["dst_idx"],
        length=effect["length"],
        tokens=effect["tokens"],
        before=effect["before"],
        after=effect["after"],
    )
    next_state.commit(next_seq, move=next_move)
    return next_state


def eval_feature_value(state: C.GameState, move: dict[str, int], feature_id: str, engine: FeatureEngine | None = None) -> float:
    """Evaluate one feature on the next state of a move and return +inf on evaluation failure."""
    active_engine = engine or get_feature_engine()
    next_state = _materialize_next_state(state, move)
    try:
        values = active_engine.eval_many(next_state, [str(feature_id)])
        return _to_float_or_inf(values.get(str(feature_id)))
    except Exception:
        return float("inf")


def eval_move_dist_first(
    state: C.GameState,
    move: dict[str, int],
    engine: FeatureEngine | None = None,
    tiebreak: tuple[str, ...] = (),
) -> tuple[float, ...]:
    """Evaluate one move lexicographically by dist-to-perfect and optional tie-break feature values."""
    active_engine = engine or get_feature_engine()
    next_state = _materialize_next_state(state, move)
    feature_ids_ordered = [DIST_TO_PERFECT_FEATURE_ID] + [str(fid) for fid in tiebreak]
    try:
        values = active_engine.eval_many(next_state, feature_ids_ordered)
    except Exception:
        values = {}
    scores = [_to_float_or_inf(values.get(fid)) for fid in feature_ids_ordered]
    return tuple(scores)


def select_min_lexicographic(
    scored_moves: list[tuple[tuple[float, ...], dict[str, int]]], rng: random.Random, state: C.GameState | None = None
) -> dict[str, int] | None:
    """Select one minimum lexicographic-score move using deterministic RNG tie-breaks."""
    return select_by_min_lexicographic_score(scored_moves, rng, state=state)


def top_candidates_by_fraction(
    scored_moves: list[tuple[tuple[float, ...], dict[str, int]]], candidate_fraction: float
) -> list[dict[str, int]]:
    """Return the top fraction of lexicographically sorted moves with deterministic cutoff behavior."""
    if not scored_moves:
        return []
    if candidate_fraction >= 1.0:
        return [dict(move) for _score, move in scored_moves]

    ordered = sorted(scored_moves, key=lambda item: item[0])
    total = len(ordered)
    fraction = max(0.0, float(candidate_fraction))
    count = int(total * fraction)
    if float(total * fraction) > float(count):
        count += 1
    count = min(total, max(1, count))
    return [dict(move) for _score, move in ordered[:count]]
