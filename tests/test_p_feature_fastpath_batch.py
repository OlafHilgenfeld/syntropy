from itertools import permutations

import numpy as np
import pytest

from features import FeatureEngine, FeatureRegistry, evaluate_p_features_batch, register_feature_list
from features.p_features import P_FEATURES, P_FEATURE_NAMES


def _p_engine() -> FeatureEngine:
    """Return a feature engine containing only the canonical P-feature core."""
    registry = FeatureRegistry()
    register_feature_list(registry, P_FEATURES)
    return FeatureEngine(registry)


def _assert_batch_matches_scalar(states: np.ndarray) -> None:
    """Assert every batch value equals the scalar FeatureEngine reference."""
    batch = evaluate_p_features_batch(states)
    engine = _p_engine()
    assert tuple(batch) == P_FEATURE_NAMES
    for row_index, state in enumerate(states):
        expected = engine.eval_many(state.tolist(), P_FEATURE_NAMES)
        for feature_name in P_FEATURE_NAMES:
            assert int(batch[feature_name][row_index]) == expected[feature_name]


@pytest.mark.parametrize("n", range(1, 8))
def test_batch_matches_scalar_exhaustively_through_n7(n: int) -> None:
    """Validate exhaustive batch equivalence for every permutation through n=7."""
    states = np.asarray(list(permutations(range(1, n + 1))), dtype=np.int64)
    _assert_batch_matches_scalar(states)


@pytest.mark.parametrize("n", [8, 9, 10])
def test_batch_matches_scalar_on_deterministic_larger_samples(n: int) -> None:
    """Validate batch equivalence on deterministic samples for larger permutations."""
    rng = np.random.default_rng(20260621 + n)
    states = np.stack([rng.permutation(n) + 1 for _ in range(200)])
    _assert_batch_matches_scalar(states)


def test_batch_output_contract_and_empty_batch() -> None:
    """Validate exact keys, shapes, dtypes, row order, and supported empty batches."""
    states = np.asarray([[1, 3, 2], [3, 2, 1]], dtype=np.int16)
    result = evaluate_p_features_batch(states)
    assert tuple(result) == P_FEATURE_NAMES
    assert all(values.shape == (2,) for values in result.values())
    assert all(values.dtype == np.int64 for values in result.values())
    assert result["p_breakpoints_to_P"].tolist() == [2, 2]
    assert result["p_breakpoints_to_R"].tolist() == [1, 0]

    empty_result = evaluate_p_features_batch(np.empty((0, 4), dtype=np.int64))
    assert tuple(empty_result) == P_FEATURE_NAMES
    assert all(values.shape == (0,) for values in empty_result.values())
    assert all(values.dtype == np.int64 for values in empty_result.values())


@pytest.mark.parametrize(
    "states",
    [
        [1, 2, 3],
        np.asarray([1, 2, 3]),
        np.asarray([[[1, 2, 3]]]),
        np.asarray([[1.0, 2.0, 3.0]]),
        np.asarray([[True, False]]),
        np.empty((1, 0), dtype=np.int64),
        np.empty((0, 0), dtype=np.int64),
        np.asarray([[1, 1, 2]]),
        np.asarray([[1, 2, 4]]),
        np.asarray([[0, 1, 2]]),
    ],
)
def test_batch_rejects_invalid_inputs(states: object) -> None:
    """Validate batch inputs are strict two-dimensional integer permutations of 1..n."""
    with pytest.raises(ValueError):
        evaluate_p_features_batch(states)


def test_batch_preserves_reverse_symmetry_without_quotienting() -> None:
    """Validate P/R reverse symmetry while retaining both concrete RealState rows."""
    rng = np.random.default_rng(20260621)
    states = np.stack([rng.permutation(9) + 1 for _ in range(250)])
    forward = evaluate_p_features_batch(states)
    reverse = evaluate_p_features_batch(states[:, ::-1])
    pairs = (
        ("p_breakpoints_to_P", "p_breakpoints_to_R"),
        ("p_adjacency_preservation_to_P", "p_adjacency_preservation_to_R"),
        ("p_block_count_to_P", "p_block_count_to_R"),
        ("p_longest_increasing_block", "p_longest_decreasing_block"),
        ("p_num_increasing_runs", "p_num_decreasing_runs"),
        ("p_longest_increasing_run", "p_longest_decreasing_run"),
    )
    for p_name, r_name in pairs:
        np.testing.assert_array_equal(forward[p_name], reverse[r_name])
        np.testing.assert_array_equal(forward[r_name], reverse[p_name])
