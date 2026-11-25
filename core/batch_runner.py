import os

from .feature_dump import build_feature_dump, read_jsonl, write_feature_dump
from .repro import run_session
from .session_logging import SessionLogger


def _normalize_seeds(seeds: list[int] | tuple[int, ...]) -> list[int]:
    """Normalize, sort, and deduplicate integer seeds for deterministic batch order."""
    normalized = [int(seed) for seed in seeds]
    sorted_seeds = sorted(normalized)
    if len(set(sorted_seeds)) != len(sorted_seeds):
        raise ValueError("run_batch: duplicate seeds are not supported.")
    return sorted_seeds


def run_batch(
    seeds: list[int] | tuple[int, ...], config: dict[str, object] | None, out_dir: str, logger_mode: str = "w"
) -> dict[str, object]:
    """Run sessions for all seeds, write logs and dumps, and return a summary payload."""
    if logger_mode not in ("w", "a"):
        raise ValueError(f"run_batch: unsupported logger_mode={logger_mode!r}, expected 'w' or 'a'.")

    sorted_seeds = _normalize_seeds(seeds)
    os.makedirs(out_dir, exist_ok=True)

    sessions: list[dict[str, object]] = []
    for seed in sorted_seeds:
        log_path = os.path.join(out_dir, f"session_seed{seed}.jsonl")
        dump_path = os.path.join(out_dir, f"dump_seed{seed}.json")

        logger = SessionLogger(log_path, mode=logger_mode)
        result = run_session(seed=seed, config=config, logger=logger)

        rows = read_jsonl(log_path)
        feature_dump = build_feature_dump(rows, config=config)
        write_feature_dump(dump_path, feature_dump)

        sessions.append(
            {
                "seed": seed,
                "state_id": result["state_id"],
                "steps": int(result["steps"]),
                "solved": bool(result["solved"]),
                "perfect": bool(result["perfect"]),
                "log_path": log_path,
                "dump_path": dump_path,
            }
        )

    return {
        "out_dir": out_dir,
        "logger_mode": logger_mode,
        "seeds": sorted_seeds,
        "session_count": len(sessions),
        "sessions": sessions,
    }
