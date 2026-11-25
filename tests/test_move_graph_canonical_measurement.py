import math
import json

from analysis.move_graph_worker import (
    canonical_state,
    canonical_lehmer_rank_states,
    canonical_state_array,
    expected_canonical_state_count,
    expected_raw_legal_move_count,
    factorial_weights,
    lehmer_rank_states,
    random_permutation_states,
    run_measurement_for_n,
    run_measurements_by_n,
    unique_fastpath_rows_for_n,
    validate_raw_vs_deduped_successors_by_n,
)


def test_reverse_canonical_state_uses_lexicographic_minimum():
    assert canonical_state((0, 1, 2, 3)) == (0, 1, 2, 3)
    assert canonical_state((3, 2, 1, 0)) == (0, 1, 2, 3)
    assert canonical_state((2, 0, 1, 3)) == min((2, 0, 1, 3), (3, 1, 0, 2))


def test_expected_canonical_state_count_handles_n1_and_pairs():
    assert expected_canonical_state_count(1) == 1
    for n in range(2, 8):
        assert expected_canonical_state_count(n) == math.factorial(n) // 2


def test_unique_fastpath_rows_deduplicate_successor_transformations():
    expected_unique_counts = {1: 0, 2: 1, 3: 4, 4: 10, 10: 165, 12: 286}
    for n, expected_unique_count in expected_unique_counts.items():
        rows, unique_matrix = unique_fastpath_rows_for_n(n)
        assert rows.shape == (expected_unique_count, n)
        assert len(unique_matrix.next_states_in_order) == expected_unique_count
        assert expected_raw_legal_move_count(n) == {1: 0, 2: 2, 3: 8, 4: 20, 10: 330, 12: 572}[n]


def test_canonical_lehmer_rank_states_match_materialized_canonical_states():
    states = random_permutation_states(8, 200, seed=42)
    weights = factorial_weights(8)
    expected = lehmer_rank_states(canonical_state_array(states), weights, "numpy")
    assert (canonical_lehmer_rank_states(states, weights, "numpy") == expected).all()
    assert (canonical_lehmer_rank_states(states, weights, "numba_simple") == expected).all()


def test_raw_vs_deduped_successors_match_exhaustive_small_n():
    results = validate_raw_vs_deduped_successors_by_n(list(range(1, 6)), exhaustive_up_to_n=8)
    for n, result in results.items():
        assert result["mode"] == "exhaustive"
        assert result["checked_states"] == math.factorial(n)
        assert result["valid"] is True


def test_canonical_measurement_small_n_reaches_quotient_space():
    expected = {
        1: {"legal": 0, "unique": 0, "states": 1, "max_distance": 0, "histogram": {0: 1}},
        2: {"legal": 2, "unique": 1, "states": 1, "max_distance": 0, "histogram": {0: 1}},
        3: {"legal": 8, "unique": 4, "states": 3, "max_distance": 1, "histogram": {0: 1, 1: 2}},
        4: {"legal": 20, "unique": 10, "states": 12, "max_distance": 2, "histogram": {0: 1, 1: 10, 2: 1}},
    }
    for n, expected_values in expected.items():
        result = run_measurement_for_n(
            n,
            graph_mode="canonical",
            use_unique_next_state_matrix=True,
            validate_raw_vs_deduped=False,
            run_set_bfs_enabled=False,
            progress_interval_seconds=999.0,
        )
        assert result["completed"] is True
        assert result["graph_mode"] == "canonical"
        assert result["legal_move_count_raw"] == expected_values["legal"]
        assert result["unique_successor_row_count"] == expected_values["unique"]
        assert result["expected_canonical_states"] == expected_values["states"]
        assert result["reached_states"] == expected_values["states"]
        assert result["all_reached"] is True
        assert result["max_distance"] == expected_values["max_distance"]
        assert result["distance_histogram"] == expected_values["histogram"]
        assert result["reverse_distance_canonical"] == 0
        assert result["canonical_perfect_state"] == canonical_state(result["reverse_perfect_state"])
        assert result["matrix_used"] == "FastPathUniqueNextStateMatrix"


def test_run_measurements_by_n_exports_farthest_states_json(tmp_path):
    results, meta, _events = run_measurements_by_n(
        [3, 4],
        graph_mode="canonical",
        use_unique_next_state_matrix=True,
        validate_raw_vs_deduped=False,
        run_multiprocessing=False,
        run_set_bfs_enabled=False,
        progress_interval_seconds=999.0,
        export_farthest_states_json=True,
        farthest_states_output_dir=tmp_path,
    )
    assert meta["export_farthest_states_json"] is True
    for n, result in results.items():
        path = tmp_path / f"farthest_states_canonical_N{n}.json"
        assert result["farthest_states_json_path"] == str(path)
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["metadata"]["N"] == n
        assert payload["metadata"]["graph_mode"] == "canonical"
        assert payload["written_state_count"] == result["count_farthest_states"]
        assert payload["farthest_states"] == [list(state) for state in result["farthest_states_examples"]]


def test_real_measurement_small_reference_is_preserved():
    result = run_measurement_for_n(
        4,
        graph_mode="real",
        run_set_bfs_enabled=True,
        set_bfs_compare_max_n=4,
        progress_interval_seconds=999.0,
    )
    assert result["completed"] is True
    assert result["graph_mode"] == "real"
    assert result["legal_move_count_raw"] == 20
    assert result["expected_real_permutations"] == 24
    assert result["reached_states"] == 24
    assert result["max_distance"] == 3
    assert result["reverse_distance"] == 3
    assert result["matrix_used"] == "FastPathNextStateMatrix"
