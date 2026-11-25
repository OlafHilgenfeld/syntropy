"""Tests for the role-coordinate compression report pipeline."""

import json
import math

import pytest

from analysis.role_coordinate_compression_report import (
    build_coordinates,
    build_item,
    build_roles,
    build_summary,
    entropy,
    run_pipeline,
    validate_item,
)


def source_payload(nodes: list[tuple[str, int, int, int]], max_distance: int = 9) -> dict[str, object]:
    """Return one small direct-role source payload."""
    role_nodes = []
    reverse_links = []
    state_count = sum(count for _role_id, _dP, _dR, count in nodes)
    for role_id, dP, dR, count in nodes:
        role_nodes.append(
            {
                "role_id": role_id,
                "count": count,
                "distance_pairs_present": [[dP, dR]],
                "contains_perfect": dP == 0,
                "contains_reverse_perfect": dR == 0,
                "is_bidirectional_middle_role": dP == dR,
                "role_signature": [dP, dR],
            }
        )
        reverse_links.append(
            {
                "source_role_id": role_id,
                "target_role_id": role_id,
                "reverse_pair_count": count,
                "is_self_reverse_role": True,
            }
        )
    return {
        "metadata": {
            "N": 4,
            "state_count": state_count,
            "role_node_count": len(role_nodes),
            "distance_histogram_from_perfect": {"0": 1, str(max_distance): state_count - 1},
        },
        "role_nodes": role_nodes,
        "reverse_links": reverse_links,
    }


def test_farthest_uses_largest_equal_distance_and_sums_states() -> None:
    """Mark all roles at the largest equal distance and sum their states."""
    payload = source_payload(
        [
            ("role_a", 1, 1, 3),
            ("role_b", 3, 3, 5),
            ("role_c", 3, 3, 7),
            ("role_d", 8, 2, 11),
        ],
        max_distance=8,
    )
    item = build_item(payload, "fixture.json")
    summary = item["summary"]

    assert summary["farthest_equal_distance"] == 3
    assert summary["farthest_state_count"] == 12
    assert summary["farthest_role_count"] == 2
    assert summary["farthest_coordinate_count"] == 1


def test_larger_non_diagonal_role_is_not_farthest() -> None:
    """Do not mark a larger non-diagonal dP role as farthest."""
    payload = source_payload([("diagonal", 2, 2, 4), ("larger_dp", 8, 1, 9)], max_distance=8)
    roles = build_roles(payload, "fixture.json")

    assert next(role for role in roles if role.role_id == "diagonal").is_farthest_role
    assert not next(role for role in roles if role.role_id == "larger_dp").is_farthest_role


def test_no_equal_distance_candidates() -> None:
    """Return no farthest records when no role lies on the diagonal."""
    item = build_item(source_payload([("left", 2, 1, 4), ("right", 1, 2, 4)]), "fixture.json")
    summary = item["summary"]

    assert summary["farthest_equal_distance"] is None
    assert summary["farthest_state_count"] == 0
    assert summary["farthest_role_count"] == 0
    assert summary["farthest_coordinate_count"] == 0


def test_max_distance_stays_separate_from_farthest_equal_distance() -> None:
    """Keep source max distance separate from equal-distance farthest distance."""
    item = build_item(source_payload([("diagonal", 2, 2, 4), ("off_diagonal", 9, 1, 4)], max_distance=9), "fixture.json")

    assert item["summary"]["max_distance"] == 9
    assert item["summary"]["farthest_equal_distance"] == 2


def test_entropy_and_normalized_entropy() -> None:
    """Calculate natural-log entropy from role and coordinate distributions."""
    item = build_item(source_payload([("left", 1, 1, 5), ("right", 2, 2, 5)]), "fixture.json")

    assert entropy([5, 5], 10) == pytest.approx(math.log(2))
    assert item["summary"]["role_entropy_normalized"] == pytest.approx(1.0)


def test_degenerate_coordinate_is_explicit() -> None:
    """Mark multiple roles on one coordinate as a degeneration."""
    roles = build_roles(source_payload([("a", 2, 2, 3), ("b", 2, 2, 7)]), "fixture.json")
    coordinates = build_coordinates(roles)

    assert len(coordinates) == 1
    assert coordinates[0].is_degenerate
    assert coordinates[0].role_count == 2
    assert coordinates[0].state_count == 10


def test_validation_rejects_wrong_farthest_state_count() -> None:
    """Reject a summary whose farthest state count is not the role sum."""
    payload = source_payload([("a", 2, 2, 3), ("b", 3, 1, 7)])
    roles = build_roles(payload, "fixture.json")
    coordinates = build_coordinates(roles)
    summary = build_summary(payload, roles, coordinates, "fixture.json")
    broken = summary.__class__(**{**summary.__dict__, "farthest_state_count": 99})

    result = validate_item(broken, roles, coordinates)

    assert not result.valid
    assert "farthest state count differs from role sum" in result.errors


def test_role_must_be_distance_homogeneous() -> None:
    """Reject source roles with multiple distance pairs."""
    payload = source_payload([("a", 1, 1, 3)])
    payload["role_nodes"][0]["distance_pairs_present"] = [[1, 1], [2, 2]]

    with pytest.raises(ValueError, match="not dP/dR-homogeneous"):
        build_item(payload, "fixture.json")


def test_pipeline_writes_and_reloads_required_exports(tmp_path) -> None:
    """Write and reload all required exports from artificial source files."""
    source_dir = tmp_path / "sources"
    output_dir = tmp_path / "output"
    source_dir.mkdir()
    for n in (1, 2):
        payload = source_payload([(f"role_{n}", n, n, math.factorial(n))], max_distance=n)
        payload["metadata"]["N"] = n
        (source_dir / f"realstate_role_graph_direct_n{n}.json").write_text(json.dumps(payload), encoding="utf-8")

    result = run_pipeline(source_dir, output_dir, (1, 2))

    assert result["n_values"] == [1, 2]
    assert len(result["output_paths"]) == 9
    detail = json.loads((output_dir / "role_coordinate_compression_detail.json").read_text(encoding="utf-8"))
    assert sorted(detail["items"]) == ["1", "2"]
    assert all(detail["items"][key]["validation"]["valid"] for key in detail["items"])
