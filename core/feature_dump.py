import hashlib
import json

from .log_schema import LEGACY_SEMANTIC_STATE, LOG_FORMAT_VERSION, SEMANTIC_STATE, log_format_version

LEGACY_FEATURE_NAME_MAP = {
    "a_block_classes": "a_segment_classes",
    "a_block_colors": "a_segment_colors",
    "a_block_directions": "a_segment_directions",
    "a_block_inconsistencies": "a_segment_inconsistencies",
    "a_block_lengths": "a_segment_lengths",
    "a_block_values": "a_segment_values",
    "a_color_blocks": "a_color_segments",
    "a_num_class_blocks": "a_num_class_segments",
    "a_num_color_blocks": "a_num_color_segments",
    "a_num_monotonic_blocks": "a_num_monotonic_segments",
    "m_blocksize_sequence": "m_blocksizes",
    "m_move_lengths": "m_blocksizes",
    "m_move_srcs": "m_sources",
    "m_move_dsts": "m_destinations",
    "m_direction_run_lengths": "m_repetition_run_lengths_direction",
    "m_distance_repetition_runs": "m_repetition_run_lengths_distance",
    "m_consecutive_overlap_run_lengths": "m_repetition_run_lengths_token_use",
    "m_token_reuse_rate": "m_repetition_rate_token_use",
    "m_adjacent_to_last_move_rate": "m_repetition_rate_token_use_adjacent",
}


def _to_jsonable(value: object) -> object:
    """Convert nested runtime values into deterministic JSON-safe primitives."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value

    if isinstance(value, dict):
        return {str(k): _to_jsonable(v) for k, v in value.items()}

    if isinstance(value, (list, tuple)):
        return [_to_jsonable(v) for v in value]

    if isinstance(value, set):
        converted = [_to_jsonable(v) for v in value]
        converted.sort(key=lambda x: json.dumps(x, sort_keys=True, separators=(",", ":")))
        return converted

    cls = value.__class__
    return f"{cls.__module__}.{cls.__name__}"


def _normalize_feature_names(feature_values: object) -> object:
    """Normalize legacy feature-name keys to canonical names for dump compatibility."""
    if not isinstance(feature_values, dict):
        return feature_values

    normalized = dict(feature_values)
    for legacy_name, canonical_name in LEGACY_FEATURE_NAME_MAP.items():
        if canonical_name not in normalized and legacy_name in normalized:
            normalized[canonical_name] = normalized[legacy_name]
        normalized.pop(legacy_name, None)
    return normalized


def _config_hash(config: dict[str, object] | None) -> str:
    """Hash normalized config content to fingerprint dump generation settings."""
    normalized = _to_jsonable(config or {})
    payload = json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def read_jsonl(path: str) -> list[dict[str, object]]:
    """Read a JSONL file into a list of parsed dictionary rows."""
    rows: list[dict[str, object]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _validate_log_rows_have_one_format(log_rows: list[dict[str, object]]) -> int:
    """Return the single log-format version or raise for mixed/unsupported input."""
    versions = {log_format_version(row) for row in log_rows}
    if len(versions) != 1:
        raise ValueError(f"build_feature_dump: mixed log_format_version values are unsupported: {sorted(versions)}")
    version = int(next(iter(versions)))
    if version not in (1, LOG_FORMAT_VERSION):
        raise ValueError(f"build_feature_dump: unsupported log_format_version={version}.")
    return version


def _validate_v2_row(row: dict[str, object]) -> None:
    """Validate that one v2 row carries canonical semantic state fields."""
    if row.get("semantic_state") != SEMANTIC_STATE:
        raise ValueError("build_feature_dump: v2 row must declare semantic_state='canonical'.")
    if row.get("feature_semantics") != SEMANTIC_STATE:
        raise ValueError("build_feature_dump: v2 row must declare feature_semantics='canonical'.")
    if not isinstance(row.get("canonical_state"), dict):
        raise ValueError("build_feature_dump: v2 row missing canonical_state.")
    if "mirror_flag" not in row:
        raise ValueError("build_feature_dump: v2 row missing mirror_flag.")


def build_feature_dump(log_rows: list[dict[str, object]], config: dict[str, object] | None) -> dict[str, object]:
    """Build a normalized feature-dump payload from ordered JSONL log rows."""
    if not log_rows:
        raise ValueError("build_feature_dump: expected at least one JSONL row.")

    version = _validate_log_rows_have_one_format(log_rows)
    init = log_rows[0]
    if init.get("steps") != 0 or init.get("move") is not None:
        raise ValueError("build_feature_dump: first row must be INIT event (steps=0, move=null).")
    if version == LOG_FORMAT_VERSION:
        for row in log_rows:
            _validate_v2_row(row)

    seed = int(init["seed"])
    session_id = init.get("session_id")
    state_id = init["state_id"]
    semantic_state = SEMANTIC_STATE if version == LOG_FORMAT_VERSION else LEGACY_SEMANTIC_STATE

    records: list[dict[str, object]] = []
    for row in log_rows:
        record = {
            "steps": int(row["steps"]),
            "move": row.get("move"),
            "feature_values_after": _normalize_feature_names(row["feature_values_after"]),
        }
        if version == LOG_FORMAT_VERSION:
            record["canonical_state"] = row.get("canonical_state")
            record["display_state"] = row.get("display_state")
            record["mirror_flag"] = bool(row.get("mirror_flag", False))
            record["display_move"] = row.get("display_move")
        records.append(record)

    return {
        "log_format_version": int(version),
        "semantic_state": semantic_state,
        "feature_semantics": semantic_state,
        "seed": seed,
        "session_id": session_id,
        "state_id": state_id,
        "config_hash": _config_hash(config),
        "records": records,
    }


def write_feature_dump(path: str, feature_dump: dict[str, object]) -> None:
    """Serialize a feature-dump dictionary as a single JSON line."""
    serialized = json.dumps(
        _to_jsonable(feature_dump),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(serialized + "\n")
