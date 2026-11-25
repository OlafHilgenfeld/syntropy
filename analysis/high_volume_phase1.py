import json
import os
from dataclasses import dataclass

from core.repro import run_session
from core.session_logging import SessionLogger

from .delta_analysis import analyze_deltas, write_analysis_outputs


@dataclass(frozen=True)
class HighVolumePhase1Spec:
    """Define deterministic runtime settings for high-volume Phase 1 delta analysis."""

    seed_start: int = 0
    seed_count: int = 1000
    seeds: list[int] | None = None
    config: dict[str, object] | None = None
    out_dir: str = "artifacts/phase1_high_volume"
    max_sessions: int = 1000
    logger_mode: str = "w"
    stability_top_n: int = 20
    min_sample_target: int = 10_000


def _resolve_seeds(spec: HighVolumePhase1Spec) -> list[int]:
    """Resolve, normalize, and cap deterministic seeds from explicit list or seed range."""
    if spec.seeds is None:
        resolved = [spec.seed_start + i for i in range(spec.seed_count)]
    else:
        resolved = [int(seed) for seed in spec.seeds]

    deduped = sorted(set(resolved))
    return deduped[: int(spec.max_sessions)]


def _config_for_run(spec: HighVolumePhase1Spec) -> dict[str, object]:
    """Build one stable run configuration dictionary for every session execution."""
    cfg = dict(spec.config or {})
    return cfg


def _write_json(path: str, payload: dict[str, object]) -> None:
    """Write a deterministic single-line JSON document with stable key order."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")


def _write_stability_report(path: str, report: dict[str, object]) -> None:
    """Persist the computed stability report as deterministic JSON."""
    _write_json(path, report)


def _scale_map(scale_overview: dict[str, list[str]]) -> dict[str, str]:
    """Build a reverse feature-to-scale mapping from grouped scale buckets."""
    mapping: dict[str, str] = {}
    for scale_name, feature_names in scale_overview.items():
        for feature_name in feature_names:
            mapping[str(feature_name)] = str(scale_name)
    return mapping


def _top_signal_features(analysis: dict[str, object], top_n: int) -> list[str]:
    """Return top-N signal features ranked by median and upper-tail absolute deltas."""
    statistics = analysis.get("statistics") or {}
    signal_features = analysis.get("signal_features") or []

    ranked: list[tuple[float, float, str]] = []
    for feature_name in signal_features:
        stat = statistics.get(feature_name, {})
        median = float(stat.get("median_abs_delta", 0.0))
        q95 = float(stat.get("q95_abs_delta", 0.0))
        ranked.append((-median, -q95, str(feature_name)))

    ranked.sort()
    return [name for (_m, _q95, name) in ranked[: max(0, int(top_n))]]


def _jaccard(left: list[str], right: list[str]) -> float:
    """Compute Jaccard overlap for two feature lists while handling empty sets safely."""
    left_set = set(left)
    right_set = set(right)
    union = left_set | right_set
    if not union:
        return 1.0
    return float(len(left_set & right_set) / len(union))


def _safe_mean(values: list[float]) -> float:
    """Return arithmetic mean for numeric values or zero when the list is empty."""
    if not values:
        return 0.0
    return float(sum(values) / len(values))


def _safe_max(values: list[float]) -> float:
    """Return maximum numeric value or zero when the list is empty."""
    if not values:
        return 0.0
    return float(max(values))


def build_stability_report(
    first_analysis: dict[str, object], second_analysis: dict[str, object], top_n: int
) -> dict[str, object]:
    """Compare two delta-analysis outputs and summarize overlap, class drift, and stat deviations."""
    first_top = _top_signal_features(first_analysis, top_n=top_n)
    second_top = _top_signal_features(second_analysis, top_n=top_n)

    first_scale = _scale_map(first_analysis.get("scale_overview") or {})
    second_scale = _scale_map(second_analysis.get("scale_overview") or {})

    shared_features = sorted(set(first_scale.keys()) & set(second_scale.keys()))
    changed = [name for name in shared_features if first_scale[name] != second_scale[name]]

    first_stats = first_analysis.get("statistics") or {}
    second_stats = second_analysis.get("statistics") or {}
    shared_stat_features = sorted(set(first_stats.keys()) & set(second_stats.keys()))

    median_diffs: list[float] = []
    q95_diffs: list[float] = []
    q99_diffs: list[float] = []
    for feature_name in shared_stat_features:
        stat_a = first_stats[feature_name]
        stat_b = second_stats[feature_name]
        median_diffs.append(abs(float(stat_a.get("median_abs_delta", 0.0)) - float(stat_b.get("median_abs_delta", 0.0))))
        q95_diffs.append(abs(float(stat_a.get("q95_abs_delta", 0.0)) - float(stat_b.get("q95_abs_delta", 0.0))))
        q99_diffs.append(abs(float(stat_a.get("q99_abs_delta", 0.0)) - float(stat_b.get("q99_abs_delta", 0.0))))

    return {
        "top_n": int(top_n),
        "top_signal_feature_overlap": {
            "first": first_top,
            "second": second_top,
            "jaccard": _jaccard(first_top, second_top),
        },
        "scale_class_drift": {
            "shared_feature_count": len(shared_features),
            "changed_feature_count": len(changed),
            "changed_feature_ratio": (float(len(changed) / len(shared_features)) if shared_features else 0.0),
            "changed_features": changed,
        },
        "stat_deviation": {
            "shared_feature_count": len(shared_stat_features),
            "median_abs_delta_diff_mean": _safe_mean(median_diffs),
            "median_abs_delta_diff_max": _safe_max(median_diffs),
            "q95_abs_delta_diff_mean": _safe_mean(q95_diffs),
            "q95_abs_delta_diff_max": _safe_max(q95_diffs),
            "q99_abs_delta_diff_mean": _safe_mean(q99_diffs),
            "q99_abs_delta_diff_max": _safe_max(q99_diffs),
        },
    }


def run_phase1_high_volume(spec: HighVolumePhase1Spec) -> dict[str, object]:
    """Execute deterministic high-volume sessions, write analysis artifacts, and return run metadata."""
    seeds = _resolve_seeds(spec)
    run_cfg = _config_for_run(spec)

    out_dir = str(spec.out_dir)
    logs_dir = os.path.join(out_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)

    if spec.logger_mode not in ("w", "a"):
        raise ValueError(f"run_phase1_high_volume: unsupported logger_mode={spec.logger_mode!r}.")

    log_paths: list[str] = []
    sessions: list[dict[str, object]] = []
    total_moves = 0

    for seed in seeds:
        log_file_name = f"session_seed{seed}.jsonl"
        log_path = os.path.join(logs_dir, log_file_name)
        logger = SessionLogger(log_path, mode=spec.logger_mode, session_id=f"seed-{seed}")
        result = run_session(seed=int(seed), config=run_cfg, logger=logger)

        total_moves += int(result["steps"])
        log_paths.append(log_path)
        sessions.append(
            {
                "seed": int(seed),
                "session_id": f"seed-{seed}",
                "state_id": str(result["state_id"]),
                "steps": int(result["steps"]),
                "solved": bool(result["solved"]),
                "perfect": bool(result["perfect"]),
                "log_path": os.path.join("logs", log_file_name),
            }
        )

    analysis_outputs = write_analysis_outputs(log_paths=log_paths, out_dir=out_dir)

    split_idx = len(log_paths) // 2
    first_paths = log_paths[:split_idx]
    second_paths = log_paths[split_idx:]
    first_analysis = analyze_deltas(first_paths)
    second_analysis = analyze_deltas(second_paths)
    stability_report = build_stability_report(first_analysis, second_analysis, top_n=spec.stability_top_n)

    min_sample_observed = 0
    statistics = analysis_outputs["analysis"]["statistics"]
    if statistics:
        min_sample_observed = min(int(stat["sample_count"]) for stat in statistics.values())

    stability_path = os.path.join(out_dir, "stability_report.json")
    _write_stability_report(
        stability_path,
        {
            "seed_split": {
                "first_count": len(first_paths),
                "second_count": len(second_paths),
            },
            "sample_target": {
                "target_min_per_feature": int(spec.min_sample_target),
                "observed_min_per_feature": int(min_sample_observed),
                "target_met": bool(min_sample_observed >= int(spec.min_sample_target)),
            },
            "stability": stability_report,
        },
    )

    sessions_meta_path = os.path.join(out_dir, "sessions_meta.json")
    _write_json(
        sessions_meta_path,
        {
            "total_sessions": len(sessions),
            "total_moves": int(total_moves),
            "sessions": sessions,
        },
    )

    return {
        "out_dir": out_dir,
        "log_paths": log_paths,
        "sessions_meta_path": sessions_meta_path,
        "delta_statistics_path": analysis_outputs["delta_statistics_path"],
        "signal_features_path": analysis_outputs["signal_features_path"],
        "scale_overview_path": analysis_outputs["scale_overview_path"],
        "stability_report_path": stability_path,
        "analysis": analysis_outputs["analysis"],
        "stability_report": stability_report,
    }
