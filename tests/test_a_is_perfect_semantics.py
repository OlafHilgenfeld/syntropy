from core import rules
from core.state_model import GameState
from features import ALL_FEATURES, FeatureContext, FeatureRegistry, feature_ids, load_feature_metadata, register_feature_list
from features.a_features import ADistToPerfectLegacy, ADistToSolved, AIsPerfect


def _ctx() -> FeatureContext:
    """Return a canonical feature context for semantic assertions."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureContext(registry)


def _state(hand: list[tuple[int, int]]) -> GameState:
    """Return a state from an explicit token hand."""
    return GameState.from_hand(hand, rules=rules.RULES_STD, seed=0)


class _StrictCtx:
    """Provide deterministic resolve behavior and query tracing for unit semantics tests."""

    def __init__(self, values: dict[str, object]) -> None:
        """Store deterministic feature values for resolve calls."""
        self._values = dict(values)
        self.queried: list[str] = []

    def resolve(self, state: object, feature_id: str) -> object:
        """Return configured value for one feature id and track accesses."""
        _ = state
        self.queried.append(feature_id)
        if feature_id not in self._values:
            raise KeyError(feature_id)
        return self._values[feature_id]


def test_case_a_alignment_gate_blocks_perfect_and_zero_distance() -> None:
    """Validate that missing alignment blocks perfect and keeps distance positive."""
    ctx = _ctx()
    state = _state([(0, 3), (0, 2), (0, 1), (1, 3), (1, 2), (1, 1)])

    dist_to_solved = int(ctx.resolve(state, "a_dist_to_solved"))
    direction_consistency = int(ctx.resolve(state, "a_direction_consistency"))
    color_consistency = int(ctx.resolve(state, "a_color_consistency"))
    color_direction_aligned = int(ctx.resolve(state, "a_color_direction_aligned"))
    is_perfect = int(ctx.resolve(state, "a_is_perfect"))
    dist_to_perfect = int(ctx.resolve(state, "a_dist_to_perfect"))

    assert dist_to_solved == 0
    assert direction_consistency == 1
    assert color_consistency == 1
    assert color_direction_aligned == 0
    assert is_perfect == 0
    assert dist_to_perfect > 0


def test_case_b_all_four_conditions_define_perfect_and_zero_distance() -> None:
    """Validate that all four canonical gates imply perfect with zero perfect distance."""
    ctx = _ctx()
    state = _state([(0, 1), (0, 2), (1, 1), (1, 2)])

    dist_to_solved = int(ctx.resolve(state, "a_dist_to_solved"))
    direction_consistency = int(ctx.resolve(state, "a_direction_consistency"))
    color_consistency = int(ctx.resolve(state, "a_color_consistency"))
    color_direction_aligned = int(ctx.resolve(state, "a_color_direction_aligned"))
    is_perfect = int(ctx.resolve(state, "a_is_perfect"))
    dist_to_perfect = int(ctx.resolve(state, "a_dist_to_perfect"))

    assert dist_to_solved == 0
    assert direction_consistency == 1
    assert color_consistency == 1
    assert color_direction_aligned == 1
    assert is_perfect == 1
    assert dist_to_perfect == 0
    assert (is_perfect == 1) == (dist_to_perfect == 0)


def test_case_c_class_is_clustered_is_not_canonical_gatekeeper() -> None:
    """Validate that perfect semantics does not query class clustering as a gate."""
    values = {
        "a_segment_inconsistencies": [0, 0],
        "a_color_integrity_defect": 0,
        "a_color_consistency_defect": 0,
        "a_direction_consistency_defect": 0,
        "a_color_direction_alignment_defect": 0.0,
        "a_class_is_clustered": 0,
        "a_is_solved": 0,
        "a_dist_to_solved": 999,
        "a_dist_to_perfect": 0.0,
    }
    ctx_perfect = _StrictCtx(values)
    is_perfect = int(AIsPerfect().value(state=None, ctx=ctx_perfect))
    assert is_perfect == 1
    assert "a_class_is_clustered" not in ctx_perfect.queried
    assert "a_is_solved" not in ctx_perfect.queried
    assert "a_dist_to_solved" not in ctx_perfect.queried

    ctx_dist = _StrictCtx(values)
    dist_to_perfect_legacy = int(ADistToPerfectLegacy().value(state=None, ctx=ctx_dist))
    assert dist_to_perfect_legacy == 0
    assert "a_class_is_clustered" not in ctx_dist.queried
    assert "a_is_solved" not in ctx_dist.queried
    assert "a_dist_to_solved" not in ctx_dist.queried


def test_solved_boolean_and_distance_are_bi_conditionally_consistent() -> None:
    """Validate solved bool and solved distance satisfy zero-equivalence."""
    ctx = _ctx()
    states = [
        _state([(0, 1), (0, 2), (1, 1), (1, 2)]),
        _state([(0, 3), (0, 2), (0, 1), (1, 3), (1, 2), (1, 1)]),
        _state([(0, 2), (1, 1), (0, 1), (1, 2), (0, 3), (1, 3)]),
    ]

    for state in states:
        is_solved = int(ctx.resolve(state, "a_is_solved"))
        dist_to_solved = int(ctx.resolve(state, "a_dist_to_solved"))
        assert (is_solved == 1) == (dist_to_solved == 0)


def test_dist_to_solved_is_never_negative_on_representative_states() -> None:
    """Validate solved distance stays non-negative on representative canonical states."""
    ctx = _ctx()
    states = [
        _state([(0, 1), (0, 2), (1, 1), (1, 2)]),
        _state([(0, 3), (0, 2), (0, 1), (1, 3), (1, 2), (1, 1)]),
        _state([(0, 2), (1, 1), (0, 1), (1, 2), (0, 3), (1, 3)]),
    ]
    for state in states:
        assert int(ctx.resolve(state, "a_dist_to_solved")) >= 0


def test_solved_distance_no_longer_double_counts_historical_monotonic_defect() -> None:
    """Validate solved/perfect distances ignore historical monotonic-count double counting."""
    values = {
        "a_segment_inconsistencies": [1, 1],
        "a_color_integrity_defect": 0,
        "a_color_global_inconsistency_defects": {0: 1, 1: 1},
        "a_color_fragmentation_defects": {0: 0, 1: 0},
        "a_color_consistency_defect": 0,
        "a_direction_consistency_defect": 0,
        "a_color_direction_alignment_defect": 0.0,
        "a_num_monotonic_segments": 0,
    }
    ctx_solved = _StrictCtx(values)
    dist_to_solved = int(ADistToSolved().value(state=None, ctx=ctx_solved))
    assert dist_to_solved == 2
    assert "a_num_monotonic_segments" not in ctx_solved.queried

    ctx_perfect = _StrictCtx(values)
    dist_to_perfect_legacy = int(ADistToPerfectLegacy().value(state=None, ctx=ctx_perfect))
    assert dist_to_perfect_legacy == 2
    assert "a_num_monotonic_segments" not in ctx_perfect.queried


def test_total_inconsistencies_is_absent_from_active_feature_system() -> None:
    """Validate removed legacy feature id is absent from active registry and Python feature list."""
    metadata = load_feature_metadata()
    ids = set(str(fid) for fid in feature_ids(ALL_FEATURES))
    assert "a_total_inconsistencies" not in metadata
    assert "a_total_inconsistencies" not in ids


def test_local_solved_progress_is_not_perfect_progress_proxy() -> None:
    """Validate solved-progress alone is not a sufficient proxy for perfect-distance progress."""
    base_values = {
        "a_color_integrity_defect": 0,
        "a_color_fragmentation_defects": {0: 0, 1: 0},
        "a_num_monotonic_segments": 2,
        "a_color_consistency_defect": 0,
        "a_direction_consistency_defect": 0,
    }
    solved_but_not_perfect = _StrictCtx({
        **base_values,
        "a_segment_inconsistencies": [0, 0],
        "a_color_global_inconsistency_defects": {0: 0, 1: 0},
        "a_color_direction_alignment_defect": 1.0,
    })
    unsolved_but_aligned = _StrictCtx({
        **base_values,
        "a_segment_inconsistencies": [1, 0],
        "a_color_global_inconsistency_defects": {0: 1, 1: 0},
        "a_color_direction_alignment_defect": 0.0,
    })

    solved_dist_1 = int(ADistToSolved().value(state=None, ctx=unsolved_but_aligned))
    perfect_dist_1 = int(ADistToPerfectLegacy().value(state=None, ctx=unsolved_but_aligned))
    solved_dist_2 = int(ADistToSolved().value(state=None, ctx=solved_but_not_perfect))
    perfect_dist_2 = int(ADistToPerfectLegacy().value(state=None, ctx=solved_but_not_perfect))

    assert solved_dist_1 > solved_dist_2
    assert perfect_dist_1 == perfect_dist_2 == 1


def test_perfect_implies_solved_on_representative_states() -> None:
    """Validate the implication a_is_perfect => a_is_solved as logical consequence."""
    ctx = _ctx()
    states = [
        _state([(0, 1), (0, 2), (1, 1), (1, 2)]),
        _state([(0, 3), (0, 2), (0, 1), (1, 3), (1, 2), (1, 1)]),
        _state([(0, 2), (1, 1), (0, 1), (1, 2), (0, 3), (1, 3)]),
    ]

    for state in states:
        is_perfect = int(ctx.resolve(state, "a_is_perfect"))
        is_solved = int(ctx.resolve(state, "a_is_solved"))
        assert not (is_perfect == 1 and is_solved == 0)


def test_perfect_boolean_and_distance_are_bi_conditionally_consistent() -> None:
    """Validate perfect bool and perfect distance satisfy zero-equivalence."""
    ctx = _ctx()
    states = [
        _state([(0, 1), (0, 2), (1, 1), (1, 2)]),
        _state([(0, 3), (0, 2), (0, 1), (1, 3), (1, 2), (1, 1)]),
        _state([(0, 2), (1, 1), (0, 1), (1, 2), (0, 3), (1, 3)]),
    ]

    for state in states:
        is_perfect = int(ctx.resolve(state, "a_is_perfect"))
        dist_to_perfect = int(ctx.resolve(state, "a_dist_to_perfect"))
        assert (is_perfect == 1) == (dist_to_perfect == 0)
