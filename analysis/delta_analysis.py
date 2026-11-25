import json
import math
import os
from dataclasses import dataclass


EPSILON = 1e-12
SIGNAL_NONZERO_RATIO_MIN = 0.05
SIGNAL_MEDIAN_ABS_MIN = 0.0
SIGNAL_Q95_ABS_MIN = 0.0

VERY_SMALL_MAX = 0.01
SMALL_MAX = 0.1
MEDIUM_MAX = 1.0
HEAVY_TAIL_RATIO_MIN = 10.0


@dataclass(frozen=True)
class DeltaAnalysisResult:
    """Store computed delta-analysis outputs in one structured immutable payload."""

    signal_features: list[str]
    statistics: dict[str, dict[str, float | int]]
    scale_overview: dict[str, list[str]]
    dataset_summary: dict[str, int | dict[str, int]]

    def to_dict(self) -> dict[str, object]:
        """Return analysis values as a backward-compatible dictionary payload."""
        return {
            "signal_features": self.signal_features,
            "statistics": self.statistics,
            "scale_overview": self.scale_overview,
            "dataset_summary": self.dataset_summary,
        }


def _is_valid_number(value: object) -> bool:
    """Return True only for finite numeric scalars excluding booleans."""
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


def _read_jsonl(path: str) -> list[dict[str, object]]:
    """Read non-empty JSONL rows from disk into dictionaries."""
    rows: list[dict[str, object]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _quantile(values: list[float], q: float) -> float:
    """Compute a linear-interpolated empirical quantile for numeric values."""
    if not values:
        return 0.0

    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return ordered[0]

    pos = (len(ordered) - 1) * float(q)
    low = int(math.floor(pos))
    high = int(math.ceil(pos))
    if low == high:
        return ordered[low]

    weight = pos - low
    return ordered[low] + (ordered[high] - ordered[low]) * weight


def _summarize_abs_deltas(abs_deltas: list[float]) -> dict[str, float | int]:
    """Summarize absolute deltas into robust distribution statistics."""
    count = len(abs_deltas)
    if count == 0:
        return {
            "sample_count": 0,
            "delta_nonzero_ratio": 0.0,
            "median_abs_delta": 0.0,
            "iqr_abs_delta": 0.0,
            "q95_abs_delta": 0.0,
            "q99_abs_delta": 0.0,
            "tail_ratio": 0.0,
        }

    nonzero_count = sum(1 for v in abs_deltas if v != 0.0)
    median_abs = _quantile(abs_deltas, 0.5)
    q25 = _quantile(abs_deltas, 0.25)
    q75 = _quantile(abs_deltas, 0.75)
    q95 = _quantile(abs_deltas, 0.95)
    q99 = _quantile(abs_deltas, 0.99)

    return {
        "sample_count": int(count),
        "delta_nonzero_ratio": float(nonzero_count / count),
        "median_abs_delta": float(median_abs),
        "iqr_abs_delta": float(q75 - q25),
        "q95_abs_delta": float(q95),
        "q99_abs_delta": float(q99),
        "tail_ratio": float(q99 / max(median_abs, EPSILON)),
    }


def _extract_abs_deltas(rows: list[dict[str, object]]) -> dict[str, list[float]]:
    """Extract per-feature absolute before/after deltas from session log rows."""
    per_feature: dict[str, list[float]] = {}
    for row in rows:
        if int(row.get("steps", 0)) == 0:
            continue

        before = row.get("feature_values_before") or {}
        after = row.get("feature_values_after") or {}
        keys = set(before.keys()) | set(after.keys())

        for feature_name in keys:
            before_value = before.get(feature_name)
            after_value = after.get(feature_name)
            if not (_is_valid_number(before_value) and _is_valid_number(after_value)):
                continue

            delta = float(after_value) - float(before_value)
            per_feature.setdefault(feature_name, []).append(abs(delta))

    return per_feature


def _summarize_dataset(
    log_count: int, total_moves: int, statistics: dict[str, dict[str, float | int]]
) -> dict[str, int | dict[str, int]]:
    """Build dataset-level metadata from processed logs and feature statistics."""
    per_feature_sample_count: dict[str, int] = {}
    for feature_name in sorted(statistics.keys()):
        per_feature_sample_count[feature_name] = int(statistics[feature_name]["sample_count"])

    return {
        "total_sessions": int(log_count),
        "total_moves": int(total_moves),
        "per_feature_sample_count": per_feature_sample_count,
    }


def _is_signal_feature(stat: dict[str, float | int]) -> bool:
    """Classify whether a feature passes minimum signal thresholds."""
    return (
        stat["delta_nonzero_ratio"] > SIGNAL_NONZERO_RATIO_MIN
        and stat["median_abs_delta"] > SIGNAL_MEDIAN_ABS_MIN
        and stat["q95_abs_delta"] > SIGNAL_Q95_ABS_MIN
    )


def _scale_bucket(stat: dict[str, float | int]) -> str:
    """Assign a feature to one canonical magnitude bucket based on summary stats."""
    if stat["tail_ratio"] >= HEAVY_TAIL_RATIO_MIN:
        return "heavy_tail"

    median_abs = stat["median_abs_delta"]
    if median_abs <= VERY_SMALL_MAX:
        return "very_small"
    if median_abs <= SMALL_MAX:
        return "small"
    if median_abs <= MEDIUM_MAX:
        return "medium"
    return "large"


def analyze_deltas(log_paths: list[str] | tuple[str, ...]) -> dict[str, object]:
    """Aggregate delta statistics across logs and return signal and scale summaries."""
    normalized_paths = [str(path) for path in log_paths]
    aggregated: dict[str, list[float]] = {}
    total_moves = 0
    for path in normalized_paths:
        rows = _read_jsonl(path)
        total_moves += sum(1 for row in rows if int(row.get("steps", 0)) > 0)
        per_file = _extract_abs_deltas(rows)
        for feature_name, values in per_file.items():
            aggregated.setdefault(feature_name, []).extend(values)

    statistics: dict[str, dict[str, float | int]] = {}
    for feature_name in sorted(aggregated.keys()):
        statistics[feature_name] = _summarize_abs_deltas(aggregated[feature_name])

    signal_features = [name for name in sorted(statistics.keys()) if _is_signal_feature(statistics[name])]

    scale_overview = {
        "very_small": [],
        "small": [],
        "medium": [],
        "large": [],
        "heavy_tail": [],
    }
    for name in sorted(statistics.keys()):
        scale_overview[_scale_bucket(statistics[name])].append(name)

    dataset_summary = _summarize_dataset(
        log_count=len(normalized_paths),
        total_moves=total_moves,
        statistics=statistics,
    )

    result = DeltaAnalysisResult(
        signal_features=signal_features,
        statistics=statistics,
        scale_overview=scale_overview,
        dataset_summary=dataset_summary,
    )
    return result.to_dict()


def write_analysis_outputs(
    log_paths: list[str] | tuple[str, ...], out_dir: str = "artifacts/phase1"
) -> dict[str, object]:
    """Write delta-analysis artifacts to disk and return output file paths plus data."""
    result = analyze_deltas(log_paths)
    os.makedirs(out_dir, exist_ok=True)

    stats_path = os.path.join(out_dir, "delta_statistics.json")
    signal_path = os.path.join(out_dir, "signal_features.json")
    scale_path = os.path.join(out_dir, "scale_overview.json")

    with open(stats_path, "w", encoding="utf-8") as f:
        payload = {
            "dataset_summary": result["dataset_summary"],
            "statistics": result["statistics"],
        }
        f.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")

    with open(signal_path, "w", encoding="utf-8") as f:
        payload = {
            "dataset_summary": result["dataset_summary"],
            "signal_features": result["signal_features"],
        }
        f.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")

    with open(scale_path, "w", encoding="utf-8") as f:
        payload = {
            "dataset_summary": result["dataset_summary"],
            "scale_overview": result["scale_overview"],
        }
        f.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")

    return {
        "delta_statistics_path": stats_path,
        "signal_features_path": signal_path,
        "scale_overview_path": scale_path,
        "analysis": result,
    }
