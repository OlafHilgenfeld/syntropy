import copy
import json
import os
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

from core import mechanics as M
from core import rules
from core import state_model as C
from core.log_schema import canonical_move_for_log, canonical_state_for_semantics, move_to_log_dict, state_id_from_seq, state_payloads_for_log
from core.session_logging import SessionLogger
from features import A_FEATURES, ALL_FEATURES, FeatureEngine, FeatureRegistry, active_feature_ids, feature_ids, register_feature_list
from policies import Policy, PolicyContext, default_policies, policy_catalog

from .delta_analysis import write_analysis_outputs


@dataclass(frozen=True)
class PolicyPhase1Spec:
    """Define deterministic runtime settings for policy-based Phase 1 delta analysis."""

    seed_start: int = 0
    seed_count: int = 100
    seeds: list[int] | None = None
    config: dict[str, object] | None = None
    out_dir: str = "artifacts/phase1_policy"
    max_sessions: int = 100
    max_workers: int | None = None
    logger_mode: str = "w"
    policy_ids: list[str] | None = None
    observed_features: list[str] | None = None


_FEATURE_ENGINE: FeatureEngine | None = None
_ALL_FEATURE_IDS: list[str] = active_feature_ids(ALL_FEATURES)
_A_FEATURE_IDS: list[str] = list(feature_ids(A_FEATURES))
_DEFAULT_OBSERVED_FEATURES: tuple[str, ...] = ("a_dist_to_perfect",)


def _get_feature_engine() -> FeatureEngine:
    """Build and cache the feature engine used for deterministic policy session feature extraction."""
    global _FEATURE_ENGINE
    if _FEATURE_ENGINE is None:
        registry = FeatureRegistry()
        register_feature_list(registry, ALL_FEATURES)
        _FEATURE_ENGINE = FeatureEngine(registry)
    return _FEATURE_ENGINE


def _default_config(config: dict[str, object] | None) -> dict[str, object]:
    """Merge optional runtime policy config with canonical defaults used in Phase 1."""
    cfg = dict(config or {})
    cfg.setdefault("cards", 10)
    cfg.setdefault("max_steps", 16)
    cfg.setdefault("rules", rules.RULES_STD)
    return cfg


def _resolve_seeds(spec: PolicyPhase1Spec) -> list[int]:
    """Resolve deterministic seed list from explicit seeds or generated seed range."""
    if spec.seeds is None:
        raw = [spec.seed_start + idx for idx in range(spec.seed_count)]
    else:
        raw = [int(seed) for seed in spec.seeds]

    deduped = sorted(set(raw))
    return deduped[: int(spec.max_sessions)]


def _resolve_policies(spec: PolicyPhase1Spec) -> list[Policy]:
    """Resolve requested policy objects in deterministic order from the default policy registry."""
    available_default = {policy.policy_id: policy for policy in default_policies()}
    available_all = {policy.policy_id: policy for policy in policy_catalog()}
    cfg = _default_config(spec.config)
    cards = int(cfg["cards"])
    if cards <= 1:
        raise ValueError(f"run_policy_phase1: cards must be >= 2 for policy execution, got {cards}.")
    if spec.policy_ids is None:
        ids = sorted(available_default.keys())
    else:
        ids = [str(pid) for pid in spec.policy_ids]

    resolved: list[Policy] = []
    missing: list[str] = []
    for pid in ids:
        if pid not in available_all:
            missing.append(pid)
            continue
        resolved.append(_instantiate_policy_for_cards(policy_id=pid, cards=cards))

    if missing:
        raise ValueError(f"run_policy_phase1: unknown policy ids: {sorted(missing)}")

    return resolved


def _resolve_policy_by_id(policy_id: str, cards: int) -> Policy:
    """Resolve one policy object by stable policy identifier."""
    available = {policy.policy_id: policy for policy in policy_catalog()}
    if policy_id not in available:
        raise ValueError(f"run_policy_phase1: unknown policy id: {policy_id!r}")
    return _instantiate_policy_for_cards(policy_id=policy_id, cards=cards)


def _instantiate_policy_for_cards(policy_id: str, cards: int) -> Policy:
    """Instantiate one policy and bind explicit card-count config where required by fast-path kernels."""
    available = {policy.policy_id: policy for policy in policy_catalog()}
    if policy_id not in available:
        raise ValueError(f"run_policy_phase1: unknown policy id: {policy_id!r}")
    if int(cards) <= 1:
        raise ValueError(f"run_policy_phase1: cards must be >= 2 for policy instantiation, got {int(cards)}.")

    prototype = available[policy_id]
    cls = type(prototype)
    if str(policy_id) == "greedy_effort_numpy":
        return cls(n_cards=int(cards))
    try:
        return cls()
    except TypeError:
        return prototype


def _compute_feature_dump(state: C.GameState) -> dict[str, object]:
    """Compute all registered feature values for one canonical semantic state."""
    engine = _get_feature_engine()
    state_canonical, _mirror_flag = canonical_state_for_semantics(state)
    return engine.eval_many(state_canonical, _ALL_FEATURE_IDS)


def _solved_and_perfect(feature_dump: dict[str, object]) -> tuple[bool, bool]:
    """Extract solved and perfect event flags from one feature dump dictionary."""
    solved = bool(feature_dump.get("a_is_solved", 0))
    perfect = bool(feature_dump.get("a_is_perfect", 0))
    return solved, perfect


def _to_float_or_none(value: object) -> float | None:
    """Convert a numeric-like value to finite float and return None for invalid values."""
    try:
        converted = float(value)
    except (TypeError, ValueError):
        return None
    if converted != converted:
        return None
    return converted


def _mean(values: list[float]) -> float | None:
    """Return arithmetic mean for numeric values or None for empty input."""
    if not values:
        return None
    return float(sum(values) / len(values))


def _episode_feature_behavior(events: list[dict[str, object]], observed_features: list[str]) -> dict[str, object]:
    """Compute per-episode feature behavior metrics from event after-feature snapshots."""
    after_dumps: list[dict[str, object]] = []
    for event in events:
        after = event.get("feature_values_after")
        if isinstance(after, dict):
            after_dumps.append(after)

    feature_summary: dict[str, dict[str, object]] = {}
    for feature_id in observed_features:
        samples: list[float] = []
        for dump in after_dumps:
            value = _to_float_or_none(dump.get(feature_id))
            if value is None:
                continue
            samples.append(value)
        feature_summary[feature_id] = {
            "mean": _mean(samples),
            "min": (float(min(samples)) if samples else None),
            "max": (float(max(samples)) if samples else None),
            "final": (float(samples[-1]) if samples else None),
            "count": int(len(samples)),
        }

    dist_stats = feature_summary.get("a_dist_to_perfect")
    if dist_stats is None:
        dist_stats = {
            "mean": None,
            "min": None,
            "final": None,
        }
    return {
        "dist_to_perfect": {
            "mean": dist_stats["mean"],
            "min": dist_stats["min"],
            "final": dist_stats["final"],
        },
        "observed_features": feature_summary,
    }


def _resolve_observed_features(spec: PolicyPhase1Spec) -> list[str]:
    """Resolve deterministic observed feature list for policy feature behavior reporting."""
    if spec.observed_features is None:
        base = list(_DEFAULT_OBSERVED_FEATURES)
    else:
        base = [str(fid) for fid in spec.observed_features]

    if "a_dist_to_perfect" not in base:
        base.insert(0, "a_dist_to_perfect")

    deduped: list[str] = []
    seen: set[str] = set()
    for fid in base:
        if fid in seen:
            continue
        seen.add(fid)
        deduped.append(fid)
    return deduped


def _aggregate_feature_behavior(sessions: list[dict[str, object]], observed_features: list[str]) -> dict[str, object]:
    """Aggregate policy-level solved/perfect rates and observed feature statistics across sessions."""
    total_sessions = len(sessions)
    if total_sessions <= 0:
        return {
            "session_count": 0,
            "perfect_rate": 0.0,
            "solved_rate": 0.0,
            "dist_mean_mean": None,
            "dist_final_mean": None,
            "feature_summary": {},
        }

    perfect_count = 0
    solved_count = 0
    dist_mean_values: list[float] = []
    dist_final_values: list[float] = []
    feature_acc: dict[str, dict[str, list[float]]] = {}
    for feature_id in observed_features:
        feature_acc[feature_id] = {"mean": [], "min": [], "max": [], "final": []}

    for session in sessions:
        if bool(session.get("perfect", False)):
            perfect_count += 1
        if bool(session.get("solved", False)):
            solved_count += 1

        episode_metrics = session.get("episode_metrics", {})
        if not isinstance(episode_metrics, dict):
            continue
        dist_stats = episode_metrics.get("dist_to_perfect", {})
        if isinstance(dist_stats, dict):
            dist_mean = _to_float_or_none(dist_stats.get("mean"))
            dist_final = _to_float_or_none(dist_stats.get("final"))
            if dist_mean is not None:
                dist_mean_values.append(dist_mean)
            if dist_final is not None:
                dist_final_values.append(dist_final)

        observed = episode_metrics.get("observed_features", {})
        if not isinstance(observed, dict):
            continue
        for feature_id in observed_features:
            raw_stats = observed.get(feature_id, {})
            if not isinstance(raw_stats, dict):
                continue
            for stat_name in ("mean", "min", "max", "final"):
                val = _to_float_or_none(raw_stats.get(stat_name))
                if val is not None:
                    feature_acc[feature_id][stat_name].append(val)

    feature_summary: dict[str, dict[str, object]] = {}
    for feature_id in observed_features:
        feature_summary[feature_id] = {
            "mean_mean": _mean(feature_acc[feature_id]["mean"]),
            "min_mean": _mean(feature_acc[feature_id]["min"]),
            "max_mean": _mean(feature_acc[feature_id]["max"]),
            "final_mean": _mean(feature_acc[feature_id]["final"]),
            "session_coverage": int(len(feature_acc[feature_id]["final"])),
        }

    return {
        "session_count": int(total_sessions),
        "perfect_rate": float(perfect_count / total_sessions),
        "solved_rate": float(solved_count / total_sessions),
        "dist_mean_mean": _mean(dist_mean_values),
        "dist_final_mean": _mean(dist_final_values),
        "feature_summary": feature_summary,
    }


def _build_move(state: C.GameState, move_input: dict[str, object]) -> tuple[C.Move, dict[str, object]]:
    """Apply one policy-selected move input and return committed move dataclass plus raw effect."""
    block = move_input["block"]
    shift = int(move_input["shift"])
    new_seq, effect = M.apply_block_move(state.seq, block, shift)

    move = C.Move(
        block=effect["block"],
        shift=effect["shift"],
        n=state.moves + 1,
        src_idx=effect["src_idx"],
        dst_idx=effect["dst_idx"],
        length=effect["length"],
        tokens=effect["tokens"],
        before=effect["before"],
        after=effect["after"],
    )
    state.commit(new_seq, move=move)
    return move, effect


def run_session_with_policy(
    seed: int, config: dict[str, object] | None, policy: Policy, logger: SessionLogger | None = None
) -> dict[str, object]:
    """Run one deterministic policy-driven session and return canonical summary dictionary."""
    cfg = _default_config(config)
    max_steps = int(cfg["max_steps"])

    rng = random.Random(int(seed))

    deck = C.Deck.standard(cfg["rules"])
    state = C.GameState.new_hand(deck, rules=cfg["rules"], cards=int(cfg["cards"]), seed=int(seed))
    context = PolicyContext(max_steps=max_steps)

    events: list[dict[str, object]] = []
    prev_after_features: dict[str, object] | None = None

    init_features = _compute_feature_dump(state)
    solved_event, perfect_event = _solved_and_perfect(init_features)
    init_event = {
        **state_payloads_for_log(state),
        "seed": int(seed),
        "move": None,
        "display_move": None,
        "feature_values_before": copy.deepcopy(init_features),
        "feature_values_after": copy.deepcopy(init_features),
        "solved_event": bool(solved_event),
        "perfect_event": bool(perfect_event),
        "steps": 0,
        "policy_id": policy.policy_id,
        "meta_metrics": {
            "before_equals_prev_after": True,
            "a_features_logged": all(fid in init_features for fid in _A_FEATURE_IDS),
            "policy_params": policy.policy_params(),
        },
    }
    events.append(init_event)
    prev_after_features = init_event["feature_values_after"]

    if logger is not None:
        logger.log(init_event)

    uses_canonical_wrapper = bool(hasattr(policy, "_canonical_wrapper"))

    for step in range(1, max_steps + 1):
        _state_canonical_before, mirror_flag_before = canonical_state_for_semantics(state)
        before_features = _compute_feature_dump(state)
        _solved_before, perfect_before = _solved_and_perfect(before_features)
        if perfect_before:
            break

        legal_moves = [] if uses_canonical_wrapper else state.legal_moves()
        selected = policy.select_move(state, legal_moves, rng, context)
        if selected is None:
            break

        move, _effect = _build_move(state, selected)

        after_features = _compute_feature_dump(state)
        solved_event, perfect_event = _solved_and_perfect(after_features)

        event = {
            **state_payloads_for_log(state),
            "seed": int(seed),
            "move": canonical_move_for_log(move, mirrored_before=mirror_flag_before, n_tokens=len(move.before)),
            "display_move": move_to_log_dict(move),
            "feature_values_before": before_features,
            "feature_values_after": after_features,
            "solved_event": bool(solved_event),
            "perfect_event": bool(perfect_event),
            "steps": int(step),
            "policy_id": policy.policy_id,
            "meta_metrics": {
                "before_equals_prev_after": bool(before_features == prev_after_features),
                "policy_params": policy.policy_params(),
            },
        }
        events.append(event)
        prev_after_features = event["feature_values_after"]

        if logger is not None:
            logger.log(event)

        if perfect_event:
            break

    final_after = events[-1]["feature_values_after"]
    final_solved, final_perfect = _solved_and_perfect(final_after)
    return {
        "state_id": state_id_from_seq(canonical_state_for_semantics(state)[0].seq),
        "seed": int(seed),
        "steps": int(state.moves),
        "solved": bool(final_solved),
        "perfect": bool(final_perfect),
        "policy_id": policy.policy_id,
        "events": events,
    }


def _scale_map(scale_overview: dict[str, list[str]]) -> dict[str, str]:
    """Build reverse mapping from feature to scale bucket for pairwise drift comparisons."""
    mapping: dict[str, str] = {}
    for bucket, features in scale_overview.items():
        for feature in features:
            mapping[str(feature)] = str(bucket)
    return mapping


def _jaccard(a: set[str], b: set[str]) -> float:
    """Compute set Jaccard index with deterministic empty-union handling."""
    union = a | b
    if not union:
        return 1.0
    return float(len(a & b) / len(union))


def _policy_pairs(policy_ids: list[str]) -> list[tuple[str, str]]:
    """Return deterministic sorted policy-id pairs for pairwise comparison sections."""
    pairs: list[tuple[str, str]] = []
    ordered = sorted(policy_ids)
    for idx, left in enumerate(ordered):
        for right in ordered[idx + 1 :]:
            pairs.append((left, right))
    return pairs


def build_policy_comparison(analyses: dict[str, dict[str, object]]) -> dict[str, object]:
    """Build deterministic policy comparison report from per-policy analysis outputs."""
    policy_ids = sorted(analyses.keys())

    pairwise_signal_jaccard: dict[str, float] = {}
    pairwise_scale_drift: dict[str, dict[str, object]] = {}
    transition_counter: dict[str, int] = {}

    for left, right in _policy_pairs(policy_ids):
        left_signals = set(analyses[left]["signal_features"])
        right_signals = set(analyses[right]["signal_features"])
        pair_key = f"{left}__{right}"
        pairwise_signal_jaccard[pair_key] = _jaccard(left_signals, right_signals)

        left_map = _scale_map(analyses[left]["scale_overview"])
        right_map = _scale_map(analyses[right]["scale_overview"])
        shared = sorted(set(left_map.keys()) & set(right_map.keys()))
        changed = [fid for fid in shared if left_map[fid] != right_map[fid]]

        pairwise_scale_drift[pair_key] = {
            "shared_feature_count": len(shared),
            "changed_feature_count": len(changed),
            "changed_feature_ratio": (float(len(changed) / len(shared)) if shared else 0.0),
            "changed_features": changed,
        }

        for fid in changed:
            key = f"{fid}|{left_map[fid]}|{right_map[fid]}"
            transition_counter[key] = transition_counter.get(key, 0) + 1

    transition_items: list[dict[str, object]] = []
    for key, count in sorted(transition_counter.items(), key=lambda item: (-item[1], item[0])):
        feature, from_bucket, to_bucket = key.split("|", 2)
        transition_items.append(
            {
                "feature": feature,
                "from": from_bucket,
                "to": to_bucket,
                "count": int(count),
            }
        )

    relative_to_random: dict[str, dict[str, list[str]]] = {}
    if "random" in analyses:
        random_signals = set(analyses["random"]["signal_features"])
        for policy_id in policy_ids:
            if policy_id == "random":
                continue
            policy_signals = set(analyses[policy_id]["signal_features"])
            relative_to_random[policy_id] = {
                "new_signals": sorted(policy_signals - random_signals),
                "dropped_signals": sorted(random_signals - policy_signals),
            }

    return {
        "policy_ids": policy_ids,
        "pairwise_signal_jaccard": pairwise_signal_jaccard,
        "pairwise_scale_drift": pairwise_scale_drift,
        "top_bucket_transitions": transition_items,
        "relative_to_random": relative_to_random,
    }


def _write_json(path: str, payload: dict[str, object]) -> None:
    """Write deterministic one-line JSON payload to path using stable key ordering."""
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")


def _policy_seed_chunksize(seed_count: int) -> int:
    """Return a small practical chunksize for seed-level process-pool mapping."""
    if seed_count <= 0:
        return 1
    return min(4, int(seed_count))


def _is_pytest_xdist_worker() -> bool:
    """Return whether current process runs as pytest-xdist worker process."""
    return bool(str(os.environ.get("PYTEST_XDIST_WORKER", "")).strip())


def _resolve_policy_seed_workers(spec: PolicyPhase1Spec, seed_count: int) -> int | None:
    """Resolve process-pool worker count while avoiding nested parallel oversubscription."""
    if int(seed_count) <= 1:
        return 1
    if spec.max_workers is not None:
        workers = int(spec.max_workers)
        return 1 if workers <= 1 else workers
    if _is_pytest_xdist_worker():
        return 1
    return None


def _seed_result_sort_key(result: dict[str, object]) -> int:
    """Return deterministic integer seed key for ordering worker session outputs."""
    return int(result["seed"])


def _run_policy_seed_worker(
    seed: int,
    cfg: dict[str, object],
    policy_id: str,
    observed_features: list[str],
    log_path: str,
    logger_mode: str,
) -> dict[str, object]:
    """Run one policy session for one seed and return compact serializable metadata."""
    try:
        cards = int(cfg["cards"])
        policy = _resolve_policy_by_id(str(policy_id), cards=cards)
        logger = SessionLogger(log_path, mode=logger_mode, session_id=f"{policy.policy_id}-seed-{int(seed)}")
        result = run_session_with_policy(seed=int(seed), config=cfg, policy=policy, logger=logger)
        episode_metrics = _episode_feature_behavior(result["events"], observed_features=observed_features)
        return {
            "seed": int(seed),
            "state_id": str(result["state_id"]),
            "steps": int(result["steps"]),
            "solved": bool(result["solved"]),
            "perfect": bool(result["perfect"]),
            "policy_id": str(policy.policy_id),
            "log_path_abs": str(log_path),
            "log_path_rel": os.path.join("logs", os.path.basename(log_path)),
            "episode_metrics": episode_metrics,
        }
    except Exception as exc:
        raise RuntimeError(f"_run_policy_seed_worker failed for policy_id={policy_id!r}, seed={int(seed)}") from exc


def run_policy_phase1(spec: PolicyPhase1Spec) -> dict[str, object]:
    """Run deterministic Phase 1 delta analysis for each policy and write pairwise comparison outputs."""
    seeds = _resolve_seeds(spec)
    policies = _resolve_policies(spec)
    cfg = _default_config(spec.config)
    observed_features = _resolve_observed_features(spec)

    out_dir = str(spec.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    if spec.logger_mode not in ("w", "a"):
        raise ValueError(f"run_policy_phase1: unsupported logger_mode={spec.logger_mode!r}.")

    analyses: dict[str, dict[str, object]] = {}
    behavior_reports: dict[str, dict[str, object]] = {}
    output_paths: dict[str, dict[str, str]] = {}

    for policy in policies:
        policy_dir = os.path.join(out_dir, policy.policy_id)
        logs_dir = os.path.join(policy_dir, "logs")
        os.makedirs(logs_dir, exist_ok=True)

        seed_worker_args: list[tuple[int, dict[str, object], str, list[str], str, str]] = []
        for seed in seeds:
            log_file_name = f"session_seed{seed}.jsonl"
            log_path = os.path.join(logs_dir, log_file_name)
            seed_worker_args.append(
                (
                    int(seed),
                    cfg,
                    str(policy.policy_id),
                    observed_features,
                    log_path,
                    str(spec.logger_mode),
                )
            )

        seed_results: list[dict[str, object]] = []
        worker_count = _resolve_policy_seed_workers(spec, len(seed_worker_args))
        if worker_count == 1:
            for args in seed_worker_args:
                seed_results.append(_run_policy_seed_worker(*args))
        else:
            chunk_size = _policy_seed_chunksize(len(seed_worker_args))
            executor_kwargs: dict[str, int] = {}
            if worker_count is not None:
                executor_kwargs["max_workers"] = int(worker_count)
            try:
                with ProcessPoolExecutor(**executor_kwargs) as executor:
                    for item in executor.map(_run_policy_seed_worker, *zip(*seed_worker_args), chunksize=chunk_size):
                        seed_results.append(item)
            except (PermissionError, NotImplementedError, OSError):
                for args in seed_worker_args:
                    seed_results.append(_run_policy_seed_worker(*args))

        seed_results.sort(key=_seed_result_sort_key)

        log_paths: list[str] = []
        sessions: list[dict[str, object]] = []
        for item in seed_results:
            log_paths.append(str(item["log_path_abs"]))
            sessions.append(
                {
                    "seed": int(item["seed"]),
                    "state_id": str(item["state_id"]),
                    "steps": int(item["steps"]),
                    "solved": bool(item["solved"]),
                    "perfect": bool(item["perfect"]),
                    "policy_id": str(item["policy_id"]),
                    "log_path": str(item["log_path_rel"]),
                    "episode_metrics": item["episode_metrics"],
                }
            )

        analysis_outputs = write_analysis_outputs(log_paths=log_paths, out_dir=policy_dir)
        analyses[policy.policy_id] = analysis_outputs["analysis"]
        behavior_report = _aggregate_feature_behavior(sessions=sessions, observed_features=observed_features)
        behavior_reports[policy.policy_id] = behavior_report

        sessions_meta_path = os.path.join(policy_dir, "sessions_meta.json")
        feature_behavior_path = os.path.join(policy_dir, "feature_behavior.json")
        _write_json(
            sessions_meta_path,
            {
                "policy_id": policy.policy_id,
                "total_sessions": len(sessions),
                "sessions": sessions,
            },
        )
        _write_json(
            feature_behavior_path,
            {
                "policy_id": policy.policy_id,
                "observed_features": observed_features,
                "summary": behavior_report,
            },
        )

        output_paths[policy.policy_id] = {
            "policy_dir": policy_dir,
            "delta_statistics_path": analysis_outputs["delta_statistics_path"],
            "signal_features_path": analysis_outputs["signal_features_path"],
            "scale_overview_path": analysis_outputs["scale_overview_path"],
            "sessions_meta_path": sessions_meta_path,
            "feature_behavior_path": feature_behavior_path,
        }

    comparison = build_policy_comparison(analyses)
    comparison_path = os.path.join(out_dir, "policy_comparison.json")
    _write_json(comparison_path, comparison)

    return {
        "out_dir": out_dir,
        "seed_count": len(seeds),
        "policy_ids": sorted([policy.policy_id for policy in policies]),
        "comparison_path": comparison_path,
        "outputs": output_paths,
        "comparison": comparison,
        "observed_features": observed_features,
        "feature_behavior": behavior_reports,
    }
