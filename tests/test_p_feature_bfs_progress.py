import json

from analysis.build_realstate_role_graph_direct import bfs_distance_array
from analysis.move_graph_worker import factorial_weights, validate_fastpath_rows


def test_bfs_progress_reports_layer_and_next_layer_estimate(capsys: object) -> None:
    """Validate verbose BFS progress contains one simple estimate per completed layer."""
    n = 4
    rows, _basis, _metadata, _matrix = validate_fastpath_rows(n)
    distances = bfs_distance_array(
        n,
        rows,
        factorial_weights(n),
        tuple(range(n)),
        "numpy",
        verbose=True,
    )

    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert events
    assert distances.shape == (24,)
    assert [event["depth"] for event in events] == list(range(1, len(events) + 1))
    assert all(event["N"] == n for event in events)
    assert all(event["layer_seconds"] >= 0 for event in events)
    assert all(event["estimated_seconds_to_next_layer"] >= 0 for event in events)
    assert events[-1]["estimated_seconds_to_next_layer"] == 0.0
