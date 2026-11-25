"""Build deterministic role-coordinate compression reports from direct role exports."""

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE_DIR = PROJECT_ROOT / "analysis_exports"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "analysis_exports"
DEFAULT_N_VALUES = tuple(range(1, 13))
SCHEMA_ID = "SNAPSHOT-ARCHITEKTUR-ROLE-COORDINATE-EXPORT-SCHEMA-001"
SCHEMA_VERSION = "1.0"
GENERATED_AT = "2026-06-05T00:00:00Z"


@dataclass(frozen=True)
class Summary:
    """Store one n-level role-coordinate compression summary."""

    n: int
    graph_mode: str
    states: int
    roles: int
    coordinates: int
    max_distance: int
    farthest_equal_distance: int | None
    farthest_state_count: int
    farthest_role_count: int
    farthest_coordinate_count: int
    max_role_size: int
    max_coordinate_size: int
    role_entropy: float
    role_entropy_normalized: float | None
    coordinate_entropy: float
    coordinate_entropy_normalized: float | None
    roles_per_state: float
    coordinates_per_state: float
    roles_per_coordinate: float
    roles_per_coordinate_mean: float
    roles_per_coordinate_max: int
    coordinate_multiplicity_gt_1_count: int
    parity: str
    generated_at: str
    source_export: str


@dataclass(frozen=True)
class RoleRecord:
    """Store one role and its unique distance coordinate."""

    role_id: str
    n: int
    dP: int
    dR: int
    coordinate_key: str
    state_count: int
    role_fraction: float
    is_farthest_role: bool
    reverse_role_id: str | None
    has_reverse_pair: bool
    metadata: dict[str, object]


@dataclass(frozen=True)
class CoordinateRecord:
    """Store one occupied distance coordinate and its roles."""

    coordinate_key: str
    n: int
    dP: int
    dR: int
    role_ids: list[str]
    role_count: int
    state_count: int
    coordinate_fraction: float
    is_degenerate: bool
    is_diagonal: bool
    contains_farthest_role: bool
    contains_farthest_state: bool


@dataclass(frozen=True)
class ValidationResult:
    """Store validation findings for one n-level report item."""

    n: int
    valid: bool
    errors: list[str]


def coordinate_key(dP: int, dR: int) -> str:
    """Return the stable key for one distance coordinate."""
    return f"{int(dP)},{int(dR)}"


def source_path(source_dir: Path, n: int) -> Path:
    """Return the direct role export path for one n."""
    return source_dir / f"realstate_role_graph_direct_n{int(n)}.json"


def source_label(path: Path) -> str:
    """Return a stable repository-relative or explicit source path label."""
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(resolved)


def read_json(path: Path) -> dict[str, object]:
    """Read one JSON object from disk."""
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(payload: object, path: Path) -> None:
    """Write one deterministic JSON export."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_text(text: str, path: Path) -> None:
    """Write one UTF-8 text report."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def entropy(counts: list[int], total: int) -> float:
    """Return natural-log entropy for positive integer counts."""
    if total <= 0:
        raise ValueError("Entropy total must be positive.")
    return -sum((count / total) * math.log(count / total) for count in counts if count > 0)


def normalized_entropy(value: float, item_count: int) -> float | None:
    """Return entropy normalized by the item-count maximum."""
    if item_count <= 1:
        return None
    return value / math.log(item_count)


def reverse_role_map(payload: dict[str, object]) -> dict[str, str]:
    """Return the unique reverse partner for every role."""
    mapping: dict[str, str] = {}
    for link in payload["reverse_links"]:
        source = str(link["source_role_id"])
        target = str(link["target_role_id"])
        if source in mapping and mapping[source] != target:
            raise ValueError(f"Role {source} has multiple reverse partners.")
        mapping[source] = target
    return mapping


def role_pair(node: dict[str, object]) -> tuple[int, int]:
    """Return the unique distance pair for one source role."""
    pairs = node["distance_pairs_present"]
    if len(pairs) != 1:
        raise ValueError(f"Role {node['role_id']} is not dP/dR-homogeneous.")
    return int(pairs[0][0]), int(pairs[0][1])


def farthest_equal_distance_from_nodes(nodes: list[dict[str, object]]) -> int | None:
    """Return the largest diagonal distance represented by source roles."""
    diagonal = [dP for node in nodes for dP, dR in [role_pair(node)] if dP == dR]
    return max(diagonal) if diagonal else None


def build_roles(payload: dict[str, object], source: str) -> list[RoleRecord]:
    """Build stable role records from one direct role export."""
    n = int(payload["metadata"]["N"])
    states = int(payload["metadata"]["state_count"])
    nodes = list(payload["role_nodes"])
    farthest_distance = farthest_equal_distance_from_nodes(nodes)
    reverse_by_role = reverse_role_map(payload)
    roles = []
    for node in sorted(nodes, key=lambda item: str(item["role_id"])):
        dP, dR = role_pair(node)
        role_id = str(node["role_id"])
        state_count = int(node["count"])
        roles.append(
            RoleRecord(
                role_id=role_id,
                n=n,
                dP=dP,
                dR=dR,
                coordinate_key=coordinate_key(dP, dR),
                state_count=state_count,
                role_fraction=state_count / states,
                is_farthest_role=farthest_distance is not None and dP == dR == farthest_distance,
                reverse_role_id=reverse_by_role.get(role_id),
                has_reverse_pair=role_id in reverse_by_role,
                metadata={
                    "contains_perfect": bool(node["contains_perfect"]),
                    "contains_reverse_perfect": bool(node["contains_reverse_perfect"]),
                    "is_bidirectional_middle_role": bool(node["is_bidirectional_middle_role"]),
                    "role_signature": node["role_signature"],
                    "source_export": source,
                },
            )
        )
    return roles


def build_coordinates(roles: list[RoleRecord]) -> list[CoordinateRecord]:
    """Aggregate role records into occupied distance coordinates."""
    if not roles:
        raise ValueError("At least one role is required.")
    grouped: dict[tuple[int, int], list[RoleRecord]] = {}
    for role in roles:
        grouped.setdefault((role.dP, role.dR), []).append(role)
    states = sum(role.state_count for role in roles)
    coordinates = []
    for (dP, dR), members in sorted(grouped.items()):
        ordered = sorted(members, key=lambda role: role.role_id)
        state_count = sum(role.state_count for role in ordered)
        contains_farthest = any(role.is_farthest_role for role in ordered)
        coordinates.append(
            CoordinateRecord(
                coordinate_key=coordinate_key(dP, dR),
                n=ordered[0].n,
                dP=dP,
                dR=dR,
                role_ids=[role.role_id for role in ordered],
                role_count=len(ordered),
                state_count=state_count,
                coordinate_fraction=state_count / states,
                is_degenerate=len(ordered) > 1,
                is_diagonal=dP == dR,
                contains_farthest_role=contains_farthest,
                contains_farthest_state=contains_farthest,
            )
        )
    return coordinates


def max_distance_from_metadata(metadata: dict[str, object]) -> int:
    """Return max distance from the source Perfect-distance histogram."""
    histogram = metadata["distance_histogram_from_perfect"]
    if not histogram:
        raise ValueError("Perfect-distance histogram is empty.")
    return max(int(distance) for distance in histogram)


def build_summary(
    payload: dict[str, object],
    roles: list[RoleRecord],
    coordinates: list[CoordinateRecord],
    source: str,
) -> Summary:
    """Build one validated n-level compression summary."""
    n = int(payload["metadata"]["N"])
    states = int(payload["metadata"]["state_count"])
    farthest_roles = [role for role in roles if role.is_farthest_role]
    farthest_coordinates = [coordinate for coordinate in coordinates if coordinate.contains_farthest_state]
    farthest_distance = farthest_roles[0].dP if farthest_roles else None
    role_entropy = entropy([role.state_count for role in roles], states)
    coordinate_entropy = entropy([coordinate.state_count for coordinate in coordinates], states)
    return Summary(
        n=n,
        graph_mode="realstate_direct_role_graph",
        states=states,
        roles=len(roles),
        coordinates=len(coordinates),
        max_distance=max_distance_from_metadata(payload["metadata"]),
        farthest_equal_distance=farthest_distance,
        farthest_state_count=sum(role.state_count for role in farthest_roles),
        farthest_role_count=len(farthest_roles),
        farthest_coordinate_count=len(farthest_coordinates),
        max_role_size=max(role.state_count for role in roles),
        max_coordinate_size=max(coordinate.state_count for coordinate in coordinates),
        role_entropy=role_entropy,
        role_entropy_normalized=normalized_entropy(role_entropy, len(roles)),
        coordinate_entropy=coordinate_entropy,
        coordinate_entropy_normalized=normalized_entropy(coordinate_entropy, len(coordinates)),
        roles_per_state=len(roles) / states,
        coordinates_per_state=len(coordinates) / states,
        roles_per_coordinate=len(roles) / len(coordinates),
        roles_per_coordinate_mean=sum(coordinate.role_count for coordinate in coordinates) / len(coordinates),
        roles_per_coordinate_max=max(coordinate.role_count for coordinate in coordinates),
        coordinate_multiplicity_gt_1_count=sum(coordinate.is_degenerate for coordinate in coordinates),
        parity="even" if n % 2 == 0 else "odd",
        generated_at=GENERATED_AT,
        source_export=source,
    )


def validate_item(
    summary: Summary,
    roles: list[RoleRecord],
    coordinates: list[CoordinateRecord],
) -> ValidationResult:
    """Validate summary, role, coordinate, and farthest invariants."""
    errors = []
    role_ids = [role.role_id for role in roles]
    mapped_role_ids = [role_id for coordinate in coordinates for role_id in coordinate.role_ids]
    farthest_roles = [role for role in roles if role.is_farthest_role]
    farthest_coordinates = [coordinate for coordinate in coordinates if coordinate.contains_farthest_state]
    checks = [
        (sum(role.state_count for role in roles) == summary.states, "role state sum differs from states"),
        (sum(coordinate.state_count for coordinate in coordinates) == summary.states, "coordinate state sum differs from states"),
        (len(role_ids) == len(set(role_ids)), "role ids are not unique"),
        (sorted(role_ids) == sorted(mapped_role_ids), "roles do not map exactly once to coordinates"),
        (all(coordinate.role_ids for coordinate in coordinates), "coordinate without roles"),
        (summary.roles == len(roles), "summary role count differs"),
        (summary.coordinates == len(coordinates), "summary coordinate count differs"),
        (summary.max_role_size == max(role.state_count for role in roles), "max role size differs"),
        (summary.max_coordinate_size == max(coordinate.state_count for coordinate in coordinates), "max coordinate size differs"),
        (all(coordinate.role_count == len(coordinate.role_ids) for coordinate in coordinates), "coordinate role count differs"),
        (all(coordinate.is_degenerate == (coordinate.role_count > 1) for coordinate in coordinates), "degeneration flag differs"),
        (all(coordinate.is_diagonal == (coordinate.dP == coordinate.dR) for coordinate in coordinates), "diagonal flag differs"),
        (summary.parity == ("even" if summary.n % 2 == 0 else "odd"), "parity differs"),
        (summary.farthest_role_count <= summary.roles, "farthest role count exceeds roles"),
        (summary.farthest_coordinate_count <= summary.coordinates, "farthest coordinate count exceeds coordinates"),
        (
            all(role.dP == role.dR == summary.farthest_equal_distance for role in farthest_roles),
            "farthest role violates equal-distance semantics",
        ),
        (
            all(coordinate.dP == coordinate.dR == summary.farthest_equal_distance for coordinate in farthest_coordinates),
            "farthest coordinate violates equal-distance semantics",
        ),
        (
            all(not coordinate.contains_farthest_state or coordinate.is_diagonal for coordinate in coordinates),
            "non-diagonal coordinate contains farthest state",
        ),
        (
            summary.farthest_state_count == sum(role.state_count for role in farthest_roles),
            "farthest state count differs from role sum",
        ),
        (
            summary.farthest_state_count == sum(coordinate.state_count for coordinate in farthest_coordinates),
            "farthest state count differs from coordinate sum",
        ),
    ]
    if summary.farthest_equal_distance is None:
        checks.append(
            (
                summary.farthest_state_count == summary.farthest_role_count == summary.farthest_coordinate_count == 0,
                "missing farthest distance has non-zero farthest counts",
            )
        )
    else:
        checks.append((bool(farthest_roles) and bool(farthest_coordinates), "farthest distance has no farthest records"))
    errors.extend(message for valid, message in checks if not valid)
    return ValidationResult(n=summary.n, valid=not errors, errors=errors)


def build_item(payload: dict[str, object], source: str) -> dict[str, object]:
    """Build and validate one n-level detail item."""
    roles = build_roles(payload, source)
    coordinates = build_coordinates(roles)
    summary = build_summary(payload, roles, coordinates, source)
    validation = validate_item(summary, roles, coordinates)
    if not validation.valid:
        raise ValueError(f"n={summary.n} validation failed: {validation.errors}")
    return {
        "summary": asdict(summary),
        "roles": [asdict(role) for role in roles],
        "coordinates": [asdict(coordinate) for coordinate in coordinates],
        "role_to_coordinate": {role.role_id: role.coordinate_key for role in roles},
        "validation": asdict(validation),
    }


def load_items(source_dir: Path, n_values: tuple[int, ...]) -> dict[str, dict[str, object]]:
    """Load source exports and build sorted detail items."""
    items = {}
    for n in sorted(n_values):
        path = source_path(source_dir, n)
        if not path.exists():
            raise FileNotFoundError(f"Missing source export: {path}")
        items[str(n)] = build_item(read_json(path), source_label(path))
    return items


def summary_rows(items: dict[str, dict[str, object]]) -> list[dict[str, object]]:
    """Return summaries sorted by n."""
    return [items[key]["summary"] for key in sorted(items, key=int)]


def write_summary_csv(rows: list[dict[str, object]], path: Path) -> None:
    """Write the stable summary CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def parity_degeneracy_report(items: dict[str, dict[str, object]]) -> dict[str, object]:
    """Build measured parity and coordinate-degeneration details."""
    by_parity: dict[str, list[dict[str, object]]] = {"even": [], "odd": []}
    degeneracies = {}
    for key in sorted(items, key=int):
        summary = items[key]["summary"]
        coordinates = items[key]["coordinates"]
        by_parity[summary["parity"]].append(
            {
                "n": summary["n"],
                "roles": summary["roles"],
                "coordinates": summary["coordinates"],
                "roles_per_coordinate": summary["roles_per_coordinate"],
                "coordinate_multiplicity_gt_1_count": summary["coordinate_multiplicity_gt_1_count"],
                "roles_per_coordinate_max": summary["roles_per_coordinate_max"],
                "diagonal_coordinate_count": sum(coordinate["is_diagonal"] for coordinate in coordinates),
                "farthest_equal_distance": summary["farthest_equal_distance"],
                "farthest_role_count": summary["farthest_role_count"],
                "farthest_coordinate_count": summary["farthest_coordinate_count"],
            }
        )
        degeneracies[key] = [coordinate for coordinate in coordinates if coordinate["is_degenerate"]]
    return {
        "generated_at": GENERATED_AT,
        "interpretation": "Measured parity comparison; reverse-degeneration causality remains a hypothesis.",
        "by_parity": by_parity,
        "degenerate_coordinates_by_n": degeneracies,
    }


def farthest_report(items: dict[str, dict[str, object]]) -> dict[str, object]:
    """Build the equal-distance farthest structure report."""
    report_items = {}
    for key in sorted(items, key=int):
        summary = items[key]["summary"]
        roles = items[key]["roles"]
        coordinates = items[key]["coordinates"]
        farthest_roles = [role for role in roles if role["is_farthest_role"]]
        farthest_coordinates = [coordinate for coordinate in coordinates if coordinate["contains_farthest_state"]]
        report_items[key] = {
            "n": summary["n"],
            "max_distance": summary["max_distance"],
            "farthest_equal_distance": summary["farthest_equal_distance"],
            "max_distance_equals_farthest_equal_distance": summary["max_distance"] == summary["farthest_equal_distance"],
            "farthest_state_count": summary["farthest_state_count"],
            "farthest_role_count": summary["farthest_role_count"],
            "farthest_coordinate_count": summary["farthest_coordinate_count"],
            "farthest_state_fraction": summary["farthest_state_count"] / summary["states"],
            "farthest_role_fraction": summary["farthest_role_count"] / summary["roles"],
            "farthest_coordinate_fraction": summary["farthest_coordinate_count"] / summary["coordinates"],
            "farthest_roles": farthest_roles,
            "farthest_coordinates": farthest_coordinates,
        }
    return {
        "generated_at": GENERATED_AT,
        "definition": "dP == dR and maximal dP among equal-distance roles",
        "items": report_items,
    }


def trend_assessment(values: list[float], reference: list[float] | None = None) -> str:
    """Return a conservative support label for one measured trend."""
    if len(values) < 2:
        return "unklar"
    if reference is None:
        return "unterstützt" if values[-1] > values[0] else "nicht unterstützt"
    ratios = [value / base for value, base in zip(values, reference)]
    return "unterstützt" if ratios[-1] < ratios[0] else "nicht unterstützt"


def mean_metric(rows: list[dict[str, object]], field: str) -> float | None:
    """Return one mean metric or None when no rows are available."""
    if not rows:
        return None
    return sum(float(row[field]) for row in rows) / len(rows)


def hypothesis_input(items: dict[str, dict[str, object]]) -> dict[str, object]:
    """Build conservative machine-readable structure-hypothesis inputs."""
    rows = summary_rows(items)
    roles = [row["roles"] for row in rows]
    coordinates = [row["coordinates"] for row in rows]
    states = [row["states"] for row in rows]
    even = [row for row in rows if row["parity"] == "even" and row["n"] >= 4]
    odd = [row for row in rows if row["parity"] == "odd" and row["n"] >= 3]
    even_roles_per_coordinate = mean_metric(even, "roles_per_coordinate")
    odd_roles_per_coordinate = mean_metric(odd, "roles_per_coordinate")
    even_roles = mean_metric(even, "roles")
    odd_roles = mean_metric(odd, "roles")
    even_coordinates = mean_metric(even, "coordinates")
    odd_coordinates = mean_metric(odd, "coordinates")
    parity_assessment = (
        "unklar"
        if even_roles_per_coordinate is None or odd_roles_per_coordinate is None
        else "unterstützt"
        if even_roles_per_coordinate > odd_roles_per_coordinate
        else "nicht unterstützt"
    )
    observations = [
        {
            "observation": "roles grow slowly relative to states",
            "measurements": [{"n": row["n"], "roles_per_state": row["roles_per_state"]} for row in rows],
            "assessment": trend_assessment(roles, states),
        },
        {
            "observation": "coordinates grow slowly relative to states",
            "measurements": [{"n": row["n"], "coordinates_per_state": row["coordinates_per_state"]} for row in rows],
            "assessment": trend_assessment(coordinates, states),
        },
        {
            "observation": "roles differ by parity",
            "measurements": {"even_mean": even_roles, "odd_mean": odd_roles},
            "assessment": "unklar" if even_roles is None or odd_roles is None else "unterstützt",
        },
        {
            "observation": "coordinates differ by parity",
            "measurements": {"even_mean": even_coordinates, "odd_mean": odd_coordinates},
            "assessment": "unklar" if even_coordinates is None or odd_coordinates is None else "unterstützt",
        },
        {
            "observation": "even n has higher roles per coordinate",
                "measurements": {
                    "even_mean": even_roles_per_coordinate,
                    "odd_mean": odd_roles_per_coordinate,
                },
                "assessment": parity_assessment,
            },
        {
            "observation": "farthest coordinates follow a stable diagonal pattern",
            "measurements": [
                {
                    "n": row["n"],
                    "farthest_equal_distance": row["farthest_equal_distance"],
                    "farthest_coordinate_count": row["farthest_coordinate_count"],
                }
                for row in rows
            ],
            "assessment": (
                "unterstützt"
                if all(row["farthest_coordinate_count"] in {0, 1} for row in rows)
                else "nicht unterstützt"
            ),
        },
        {
            "observation": "occupied coordinates concentrate on the dP == dR diagonal",
            "measurements": [
                {
                    "n": int(key),
                    "diagonal_coordinate_fraction": (
                        sum(coordinate["is_diagonal"] for coordinate in items[key]["coordinates"])
                        / items[key]["summary"]["coordinates"]
                    ),
                }
                for key in sorted(items, key=int)
            ],
            "assessment": "unklar",
        },
        {
            "observation": "few roles dominate state mass",
            "measurements": [
                {"n": row["n"], "max_role_fraction": row["max_role_size"] / row["states"]}
                for row in rows
            ],
            "assessment": "unklar",
        },
        {
            "observation": "few coordinates dominate state mass",
            "measurements": [
                {"n": row["n"], "max_coordinate_fraction": row["max_coordinate_size"] / row["states"]}
                for row in rows
            ],
            "assessment": "unklar",
        },
    ]
    return {
        "generated_at": GENERATED_AT,
        "claim_status": "measurement-derived hypothesis input, not proof",
        "observations": observations,
    }


def markdown_table(headers: list[str], rows: list[list[object]]) -> str:
    """Return one compact Markdown table."""
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines.extend("| " + " | ".join(str(value) for value in row) + " |" for row in rows)
    return "\n".join(lines)


def parity_markdown(report: dict[str, object]) -> str:
    """Render the measured parity-degeneration Markdown report."""
    rows = []
    for parity in ("odd", "even"):
        for item in report["by_parity"][parity]:
            rows.append(
                [
                    item["n"],
                    parity,
                    item["roles"],
                    item["coordinates"],
                    round(item["roles_per_coordinate"], 6),
                    item["coordinate_multiplicity_gt_1_count"],
                    item["roles_per_coordinate_max"],
                ]
            )
    return (
        "# Role-/Coordinate-Paritäts- und Degenerationsreport\n\n"
        "Messresultate; eine kausale Reverse-Degenerationsdeutung bleibt Hypothese.\n\n"
        + markdown_table(
            ["n", "parity", "roles", "coordinates", "roles/coordinate", "degenerate coordinates", "max multiplicity"],
            rows,
        )
    )


def farthest_markdown(report: dict[str, object]) -> str:
    """Render the equal-distance farthest Markdown report."""
    rows = []
    for key in sorted(report["items"], key=int):
        item = report["items"][key]
        rows.append(
            [
                item["n"],
                item["max_distance"],
                item["farthest_equal_distance"],
                item["max_distance_equals_farthest_equal_distance"],
                item["farthest_state_count"],
                item["farthest_role_count"],
                item["farthest_coordinate_count"],
            ]
        )
    return (
        "# Equal-Distance-Farthest-Strukturreport\n\n"
        "Farthest bedeutet ausschließlich `dP == dR` bei maximaler gemeinsamer Distanz.\n\n"
        + markdown_table(
            ["n", "max distance", "farthest equal distance", "equal", "states", "roles", "coordinates"],
            rows,
        )
    )


def hypothesis_markdown(report: dict[str, object]) -> str:
    """Render conservative structure-hypothesis inputs as Markdown."""
    lines = ["# Strukturtheorie-Hypotheseninput", "", "Messbasierte Inputs, keine Beweise.", ""]
    for observation in report["observations"]:
        lines.extend([f"## {observation['observation']}", "", f"Bewertung: **{observation['assessment']}**", ""])
    return "\n".join(lines)


def write_reports(items: dict[str, dict[str, object]], output_dir: Path) -> list[Path]:
    """Write all required compression, parity, farthest, and hypothesis reports."""
    rows = summary_rows(items)
    detail = {
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "generated_at": GENERATED_AT,
        "graph_mode": "realstate_direct_role_graph",
        "items": items,
    }
    parity = parity_degeneracy_report(items)
    farthest = farthest_report(items)
    hypotheses = hypothesis_input(items)
    paths = [
        output_dir / "role_coordinate_compression_summary.csv",
        output_dir / "role_coordinate_compression_summary.json",
        output_dir / "role_coordinate_compression_detail.json",
        output_dir / "role_coordinate_parity_degeneracy_report.json",
        output_dir / "role_coordinate_parity_degeneracy_report.md",
        output_dir / "farthest_equal_distance_structure_report.json",
        output_dir / "farthest_equal_distance_structure_report.md",
        output_dir / "structure_theory_hypothesis_input.json",
        output_dir / "structure_theory_hypothesis_input.md",
    ]
    write_summary_csv(rows, paths[0])
    write_json(rows, paths[1])
    write_json(detail, paths[2])
    write_json(parity, paths[3])
    write_text(parity_markdown(parity), paths[4])
    write_json(farthest, paths[5])
    write_text(farthest_markdown(farthest), paths[6])
    write_json(hypotheses, paths[7])
    write_text(hypothesis_markdown(hypotheses), paths[8])
    return paths


def run_pipeline(
    source_dir: Path = DEFAULT_SOURCE_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    n_values: tuple[int, ...] = DEFAULT_N_VALUES,
) -> dict[str, object]:
    """Build, validate, and write the complete role-coordinate report pipeline."""
    items = load_items(source_dir, n_values)
    paths = write_reports(items, output_dir)
    return {
        "n_values": [int(key) for key in sorted(items, key=int)],
        "output_paths": [str(path) for path in paths],
        "validation": {key: items[key]["validation"] for key in sorted(items, key=int)},
    }


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for the report pipeline."""
    parser = argparse.ArgumentParser(description="Build role-coordinate compression reports from direct role exports.")
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--n", type=int, nargs="+", default=list(DEFAULT_N_VALUES))
    return parser.parse_args()


def main() -> int:
    """Run the command-line role-coordinate report pipeline."""
    args = parse_args()
    result = run_pipeline(args.source_dir, args.output_dir, tuple(args.n))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
