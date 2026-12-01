from core import rules
from core.mirror import mirror_seq
from core.state_model import Deck, GameState
from features import ALL_FEATURES, FeatureContext, FeatureEngine, FeatureRegistry, load_feature_metadata, register_feature_list
from features.e_features import ETotalWork


ALL_E_FEATURES = [
    "e_move_work_units",
    "e_num_moves",
    "e_total_deadhead_distance",
    "e_total_work",
]


def _feature_context() -> FeatureContext:
    """Return one fresh context over canonical feature registry."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureContext(registry)


def _feature_engine() -> FeatureEngine:
    """Return one feature engine over canonical feature registry."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureEngine(registry)


def _canonical_state(seed: int) -> GameState:
    """Return one deterministic canonical game state from standard generator."""
    return GameState.new_hand(deck=Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=int(seed))


def _state_from_seq(seq: tuple[tuple[int, int], ...], seed: int) -> GameState:
    """Return one game state created directly from one sequence."""
    return GameState.from_hand(seq, rules=rules.RULES_STD, seed=int(seed))


def test_e_num_moves_matches_canonical_move_count() -> None:
    """Check move count against the canonical block-size sequence."""
    ctx = _feature_context()
    state = _canonical_state(seed=311)

    lengths = [int(length) for length in ctx.resolve(state, "m_blocksizes")]

    assert ctx.resolve(state, "e_num_moves") == len(lengths)


def test_e_work_matches_canonical_distance_and_block_size() -> None:
    """Check work against canonical distances and block sizes."""
    ctx = _feature_context()
    state = _canonical_state(seed=313)

    distances = [int(distance) for distance in ctx.resolve(state, "m_move_distances")]
    lengths = [int(length) for length in ctx.resolve(state, "m_blocksizes")]
    expected_work_units = [int(distance) * int(length) for distance, length in zip(distances, lengths, strict=True)]
    expected_total_work = int(sum(expected_work_units))

    assert [int(value) for value in ctx.resolve(state, "e_move_work_units")] == expected_work_units
    assert int(ctx.resolve(state, "e_total_work")) == int(expected_total_work)
    assert ETotalWork().extract(state) == {"e_total_work": expected_total_work}


def test_e_total_deadhead_distance_matches_move_link_semantics() -> None:
    """Validate deadhead distance equals sum(abs(src_{i+1} - dst_i)) on canonical history."""
    ctx = _feature_context()
    state = _canonical_state(seed=314)
    destinations = [int(value) for value in ctx.resolve(state, "m_destinations")]
    sources = [int(value) for value in ctx.resolve(state, "m_sources")]
    n = min(len(destinations), len(sources))
    expected = int(sum(abs(int(sources[i]) - int(destinations[i - 1])) for i in range(1, n))) if n > 1 else 0
    assert int(ctx.resolve(state, "e_total_deadhead_distance")) == expected


def test_register_contains_the_documented_e_features() -> None:
    metadata = load_feature_metadata()
    assert {feature_id for feature_id, spec in metadata.items() if spec.axis == "E"} == set(ALL_E_FEATURES)


def test_e4_rest_and_target_metrics_are_consistent() -> None:
    """Validate E4 rest metrics and migration constraints are consistent."""
    ctx = _feature_context()
    metadata = load_feature_metadata()
    state = _canonical_state(seed=317)

    work_units = [int(value) for value in ctx.resolve(state, "e_move_work_units")]
    assert int(ctx.resolve(state, "e_total_work")) == int(sum(work_units))

    assert "e_move_lengths" not in metadata


def test_e_features_follow_declared_mirror_symmetry_invariance() -> None:
    """Validate all migrated E features stay mirror-invariant as declared."""
    engine = _feature_engine()
    state = _canonical_state(seed=319)
    mirrored = _state_from_seq(mirror_seq(state.seq), seed=319)

    left = engine.eval_many(state, ALL_E_FEATURES)
    right = engine.eval_many(mirrored, ALL_E_FEATURES)

    for feature_name in ALL_E_FEATURES:
        left_value = left[feature_name]
        right_value = right[feature_name]
        if isinstance(left_value, list):
            assert [int(value) for value in right_value] == [int(value) for value in left_value]
        else:
            assert int(right_value) == int(left_value)


def test_e_register_dependencies_layers_and_symmetry_are_consistent() -> None:
    """Validate E register deps, layers and symmetry classes stay canonical-consistent."""
    metadata = load_feature_metadata()

    assert tuple(metadata["e_num_moves"].deps) == ("m_blocksizes",)

    assert tuple(metadata["e_total_deadhead_distance"].deps) == ("m_destinations", "m_sources")
    assert tuple(metadata["e_move_work_units"].deps) == ("m_move_distances", "m_blocksizes")
    assert tuple(metadata["e_total_work"].deps) == ("e_move_work_units",)

    for feature_name in ALL_E_FEATURES:
        assert metadata[feature_name].layer == "structure"
        assert str(metadata[feature_name].symmetry_class) == "invariant"
