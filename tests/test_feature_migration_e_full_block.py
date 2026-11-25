from core import rules
from core.mirror import mirror_seq
from core.state_model import Deck, GameState
from features import ALL_FEATURES, FeatureContext, FeatureEngine, FeatureRegistry, load_feature_metadata, register_feature_list


E1_FEATURES = [
    "e_num_moves",
    "e_total_tokens_moved",
    "e_max_block_size",
    "e_num_block_moves",
    "e_num_single_moves",
]

E2_FEATURES = [
    "e_total_deadhead_distance",
    "e_total_distance",
    "e_max_single_distance",
    "e_move_work_units",
    "e_total_work",
]

E3_FEATURES: list[str] = []

E4_FEATURES = ["e_total_work"]

ALL_E_FEATURES = E1_FEATURES + [
    "e_total_deadhead_distance",
    "e_total_distance",
    "e_max_single_distance",
    "e_move_work_units",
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


def test_e1_basis_near_features_match_canonical_move_length_formulas() -> None:
    """Validate E1 basis-near features against canonical move-length formulas."""
    ctx = _feature_context()
    state = _canonical_state(seed=311)

    lengths = [int(length) for length in ctx.resolve(state, "m_blocksizes")]

    expected_num_moves = int(len(lengths))
    expected_total_tokens = int(sum(lengths))
    expected_max_block = int(max(lengths)) if lengths else 0
    expected_num_block_moves = int(sum(1 for length in lengths if length > 1))
    expected_num_single_moves = int(sum(1 for length in lengths if length == 1))

    assert int(ctx.resolve(state, "e_num_moves")) == int(expected_num_moves)
    assert int(ctx.resolve(state, "e_total_tokens_moved")) == int(expected_total_tokens)
    assert int(ctx.resolve(state, "e_max_block_size")) == int(expected_max_block)
    assert int(ctx.resolve(state, "e_num_block_moves")) == int(expected_num_block_moves)
    assert int(ctx.resolve(state, "e_num_single_moves")) == int(expected_num_single_moves)


def test_e2_derived_features_match_canonical_distance_and_work_formulas() -> None:
    """Validate E2 derived features against canonical distance and work formulas."""
    ctx = _feature_context()
    state = _canonical_state(seed=313)

    distances = [int(distance) for distance in ctx.resolve(state, "m_move_distances")]
    lengths = [int(length) for length in ctx.resolve(state, "m_blocksizes")]
    expected_work_units = [int(distance) * int(length) for distance, length in zip(distances, lengths, strict=True)]
    expected_total_distance = int(sum(distances))
    expected_max_single_distance = int(max(distances)) if distances else 0
    expected_total_work = int(sum(expected_work_units))

    assert int(ctx.resolve(state, "e_total_distance")) == int(expected_total_distance)
    assert int(ctx.resolve(state, "e_max_single_distance")) == int(expected_max_single_distance)
    assert [int(value) for value in ctx.resolve(state, "e_move_work_units")] == expected_work_units
    assert int(ctx.resolve(state, "e_total_work")) == int(expected_total_work)


def test_e_total_deadhead_distance_matches_move_link_semantics() -> None:
    """Validate deadhead distance equals sum(abs(src_{i+1} - dst_i)) on canonical history."""
    ctx = _feature_context()
    state = _canonical_state(seed=314)
    destinations = [int(value) for value in ctx.resolve(state, "m_destinations")]
    sources = [int(value) for value in ctx.resolve(state, "m_sources")]
    n = min(len(destinations), len(sources))
    expected = int(sum(abs(int(sources[i]) - int(destinations[i - 1])) for i in range(1, n))) if n > 1 else 0
    assert int(ctx.resolve(state, "e_total_deadhead_distance")) == expected


def test_e3_structural_quality_block_has_no_additional_remaining_features() -> None:
    """Validate E3 does not introduce extra structure/quality features beyond audited set."""
    metadata = load_feature_metadata()
    e_features = sorted([feature_id for feature_id, spec in metadata.items() if spec.axis == "E"])
    expected = sorted(
        [
            "e_max_block_size",
            "e_max_single_distance",
            "e_move_work_units",
            "e_num_block_moves",
            "e_num_moves",
            "e_num_single_moves",
            "e_total_deadhead_distance",
            "e_total_distance",
            "e_total_tokens_moved",
            "e_total_work",
        ]
    )
    assert e_features == expected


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
    assert tuple(metadata["e_total_tokens_moved"].deps) == ("m_blocksizes",)
    assert tuple(metadata["e_max_block_size"].deps) == ("m_blocksizes",)
    assert tuple(metadata["e_num_block_moves"].deps) == ("m_blocksizes",)
    assert tuple(metadata["e_num_single_moves"].deps) == ("m_blocksizes",)

    assert tuple(metadata["e_total_deadhead_distance"].deps) == ("m_destinations", "m_sources")
    assert tuple(metadata["e_total_distance"].deps) == ("m_move_distances",)
    assert tuple(metadata["e_max_single_distance"].deps) == ("m_move_distances",)
    assert tuple(metadata["e_move_work_units"].deps) == ("m_move_distances", "m_blocksizes")
    assert tuple(metadata["e_total_work"].deps) == ("e_move_work_units",)

    for feature_name in ALL_E_FEATURES:
        assert metadata[feature_name].layer == "structure"
        assert str(metadata[feature_name].symmetry_class) == "invariant"
