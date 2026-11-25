import json
import os


REQUIRED_FIELDS = (
    "log_format_version",
    "semantic_state",
    "feature_semantics",
    "state_id",
    "canonical_state",
    "mirror_flag",
    "seed",
    "move",
    "feature_values_before",
    "feature_values_after",
    "solved_event",
    "perfect_event",
    "steps",
    "meta_metrics",
)


def _to_jsonable(value: object) -> object:
    """Recursively normalize values into deterministic JSON-compatible structures."""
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

    return repr(value)


class SessionLogger:
    """Append validated session events as JSONL rows."""

    def __init__(self, path: str, mode: str = "w", session_id: str | int | None = None) -> None:
        """Initialize a JSONL sink and optionally prepare file truncation for write mode."""
        if mode not in ("w", "a"):
            raise ValueError(f"SessionLogger: unsupported mode={mode!r}, expected 'w' or 'a'.")

        self.path = path
        self.mode = mode
        self.session_id = session_id
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

        if self.mode == "w":
            with open(self.path, "w", encoding="utf-8"):
                pass
        # mode="a": multiple sessions can share one JSONL file; separate via INIT rows or session_id.

    def log(self, event_dict: dict[str, object]) -> None:
        """Validate and append one normalized event dictionary to the JSONL file."""
        missing = [k for k in REQUIRED_FIELDS if k not in event_dict]
        if missing:
            raise ValueError(f"SessionLogger: missing required fields: {missing}")

        payload = dict(event_dict)
        if self.session_id is not None:
            payload["session_id"] = self.session_id

        normalized = _to_jsonable(payload)
        line = json.dumps(normalized, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
