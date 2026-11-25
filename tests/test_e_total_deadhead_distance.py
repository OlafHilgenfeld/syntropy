from dataclasses import dataclass

from features import ALL_FEATURES, FeatureContext, FeatureRegistry, register_feature_list


@dataclass(frozen=True)
class _MoveStub:
    """Store one minimal move payload with source and destination indices."""

    src_idx: int
    dst_idx: int


@dataclass(frozen=True)
class _StateStub:
    """Store one minimal state payload that exposes canonical move history."""

    move_history: list[_MoveStub]


def _feature_context() -> FeatureContext:
    """Return one fresh feature context over canonical feature registry."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureContext(registry)


def test_e_total_deadhead_distance_is_zero_for_empty_history() -> None:
    """Validate deadhead distance is zero when canonical move history is empty."""
    ctx = _feature_context()
    state = _StateStub(move_history=[])
    assert int(ctx.resolve(state, "e_total_deadhead_distance")) == 0


def test_e_total_deadhead_distance_is_zero_for_single_move() -> None:
    """Validate deadhead distance is zero when only one canonical move exists."""
    ctx = _feature_context()
    state = _StateStub(move_history=[_MoveStub(src_idx=3, dst_idx=7)])
    assert int(ctx.resolve(state, "e_total_deadhead_distance")) == 0


def test_e_total_deadhead_distance_matches_two_move_example() -> None:
    """Validate deadhead distance for two moves equals abs(src_2 - dst_1)."""
    ctx = _feature_context()
    state = _StateStub(
        move_history=[
            _MoveStub(src_idx=1, dst_idx=7),
            _MoveStub(src_idx=2, dst_idx=5),
        ]
    )
    assert int(ctx.resolve(state, "e_total_deadhead_distance")) == 5


def test_e_total_deadhead_distance_matches_multi_move_sum() -> None:
    """Validate deadhead distance sums canonical per-transition gaps across all moves."""
    ctx = _feature_context()
    state = _StateStub(
        move_history=[
            _MoveStub(src_idx=0, dst_idx=5),
            _MoveStub(src_idx=2, dst_idx=9),
            _MoveStub(src_idx=4, dst_idx=1),
            _MoveStub(src_idx=8, dst_idx=3),
        ]
    )
    assert int(ctx.resolve(state, "e_total_deadhead_distance")) == 15
