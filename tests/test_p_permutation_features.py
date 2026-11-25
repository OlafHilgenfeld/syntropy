import pytest

from core import rules
from core.state_model import Deck, GameState
from features import ALL_FEATURES, FeatureEngine, FeatureRegistry, load_feature_metadata, register_feature_list
from features.p_features import P_FEATURES


P_FEATURE_IDS = (
    "p_adjacency_preservation_to_P",
    "p_adjacency_preservation_to_R",
    "p_block_count_to_P",
    "p_block_count_to_R",
    "p_breakpoints_to_P",
    "p_breakpoints_to_R",
    "p_longest_decreasing_block",
    "p_longest_decreasing_run",
    "p_longest_increasing_block",
    "p_longest_increasing_run",
    "p_num_decreasing_runs",
    "p_num_increasing_runs",
)


def _p_engine() -> FeatureEngine:
    """Return a feature engine containing only Perfect-Permutation features."""
    registry = FeatureRegistry()
    register_feature_list(registry, P_FEATURES)
    return FeatureEngine(registry)


def _all_engine() -> FeatureEngine:
    """Return a feature engine containing the complete canonical feature set."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureEngine(registry)


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        (
            [1, 2, 3, 4, 5],
            {
                "p_adjacency_preservation_to_P": 4,
                "p_adjacency_preservation_to_R": 0,
                "p_block_count_to_P": 1,
                "p_block_count_to_R": 5,
                "p_breakpoints_to_P": 0,
                "p_breakpoints_to_R": 4,
                "p_longest_decreasing_block": 1,
                "p_longest_decreasing_run": 1,
                "p_longest_increasing_block": 5,
                "p_longest_increasing_run": 5,
                "p_num_decreasing_runs": 5,
                "p_num_increasing_runs": 1,
            },
        ),
        (
            [5, 4, 3, 2, 1],
            {
                "p_adjacency_preservation_to_P": 0,
                "p_adjacency_preservation_to_R": 4,
                "p_block_count_to_P": 5,
                "p_block_count_to_R": 1,
                "p_breakpoints_to_P": 4,
                "p_breakpoints_to_R": 0,
                "p_longest_decreasing_block": 5,
                "p_longest_decreasing_run": 5,
                "p_longest_increasing_block": 1,
                "p_longest_increasing_run": 1,
                "p_num_decreasing_runs": 1,
                "p_num_increasing_runs": 5,
            },
        ),
        (
            [6, 7, 8, 9, 10, 1, 2, 3, 4, 5],
            {
                "p_adjacency_preservation_to_P": 8,
                "p_adjacency_preservation_to_R": 0,
                "p_block_count_to_P": 2,
                "p_block_count_to_R": 10,
                "p_breakpoints_to_P": 1,
                "p_breakpoints_to_R": 9,
                "p_longest_decreasing_block": 1,
                "p_longest_decreasing_run": 2,
                "p_longest_increasing_block": 5,
                "p_longest_increasing_run": 5,
                "p_num_decreasing_runs": 9,
                "p_num_increasing_runs": 2,
            },
        ),
        (
            [1, 2, 3, 9, 10, 4, 5, 6, 7, 8],
            {
                "p_adjacency_preservation_to_P": 7,
                "p_adjacency_preservation_to_R": 0,
                "p_block_count_to_P": 3,
                "p_block_count_to_R": 10,
                "p_breakpoints_to_P": 2,
                "p_breakpoints_to_R": 9,
                "p_longest_decreasing_block": 1,
                "p_longest_decreasing_run": 2,
                "p_longest_increasing_block": 5,
                "p_longest_increasing_run": 5,
                "p_num_decreasing_runs": 9,
                "p_num_increasing_runs": 2,
            },
        ),
        (
            [1, 3, 5, 7, 9, 2, 4, 6, 8, 10],
            {
                "p_adjacency_preservation_to_P": 0,
                "p_adjacency_preservation_to_R": 0,
                "p_block_count_to_P": 10,
                "p_block_count_to_R": 10,
                "p_breakpoints_to_P": 9,
                "p_breakpoints_to_R": 9,
                "p_longest_decreasing_block": 1,
                "p_longest_decreasing_run": 2,
                "p_longest_increasing_block": 1,
                "p_longest_increasing_run": 5,
                "p_num_decreasing_runs": 9,
                "p_num_increasing_runs": 2,
            },
        ),
        (
            [9, 7, 5, 3, 1, 10, 8, 6, 4, 2],
            {
                "p_adjacency_preservation_to_P": 0,
                "p_adjacency_preservation_to_R": 0,
                "p_block_count_to_P": 10,
                "p_block_count_to_R": 10,
                "p_breakpoints_to_P": 9,
                "p_breakpoints_to_R": 9,
                "p_longest_decreasing_block": 1,
                "p_longest_decreasing_run": 5,
                "p_longest_increasing_block": 1,
                "p_longest_increasing_run": 2,
                "p_num_decreasing_runs": 2,
                "p_num_increasing_runs": 9,
            },
        ),
        (
            [1, 4, 3, 2, 5, 7, 6],
            {
                "p_adjacency_preservation_to_P": 0,
                "p_adjacency_preservation_to_R": 3,
                "p_block_count_to_P": 7,
                "p_block_count_to_R": 4,
                "p_breakpoints_to_P": 6,
                "p_breakpoints_to_R": 3,
                "p_longest_decreasing_block": 3,
                "p_longest_decreasing_run": 3,
                "p_longest_increasing_block": 1,
                "p_longest_increasing_run": 3,
                "p_num_decreasing_runs": 4,
                "p_num_increasing_runs": 4,
            },
        ),
    ],
)
def test_p_permutation_features_match_block_and_run_semantics(
    state: list[int], expected: dict[str, int]
) -> None:
    """Validate all P-feature values on canonical permutation examples."""
    assert _p_engine().eval_many(state, P_FEATURE_IDS) == expected


@pytest.mark.parametrize(
    "state",
    [
        [1, 3, 5, 7, 9],
        [0, 1, 2, 3],
        [1, 1, 2],
        ["1", "2", "3"],
        [],
    ],
)
def test_p_features_reject_invalid_direct_permutation_inputs(state: object) -> None:
    """Validate direct P-feature inputs must be strict integer permutations of 1..n."""
    with pytest.raises(ValueError):
        _p_engine().eval(state, "p_num_increasing_runs")


def test_p_axis_is_registered_without_changing_existing_axes() -> None:
    """Validate the new P axis is registered while A/M/E metadata remains present."""
    metadata = load_feature_metadata()
    axes = {meta.axis for meta in metadata.values()}
    assert {"A", "M", "E", "P"}.issubset(axes)
    for feature_id in P_FEATURE_IDS:
        assert metadata[feature_id].axis == "P"
        assert metadata[feature_id].internal_only is True
        assert metadata[feature_id].symmetry_class == "unclassified"


def test_p_features_accept_state_objects_via_existing_seq_extraction() -> None:
    """Validate state.seq token identities are interpreted as their lexicographic 1..n permutation."""
    state = GameState.new_hand(
        deck=Deck.standard(rules.RULES_STD),
        rules=rules.RULES_STD,
        cards=10,
        seed=123,
    )
    values = _all_engine().eval_many(state, P_FEATURE_IDS)
    assert set(values) == set(P_FEATURE_IDS)
    assert all(isinstance(value, int) for value in values.values())
