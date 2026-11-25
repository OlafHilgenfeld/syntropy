import hashlib
import json

from . import domain_types as T
from .mirror import mirror_move, mirror_seq
from .policy_canonicalization import canonicalize
from .state_model import GameState, Move


LOG_FORMAT_VERSION = 2
SEMANTIC_STATE = "canonical"
LEGACY_SEMANTIC_STATE = "legacy_raw"


def state_id_from_seq(seq: T.Hand) -> str:
    """Create a stable state hash identifier from token sequence content."""
    payload = json.dumps([[int(tok[0]), int(tok[1])] for tok in seq], separators=(",", ":"))
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def seq_to_log(seq: T.Hand) -> list[list[int]]:
    """Convert one token sequence into deterministic JSON-compatible pairs."""
    return [[int(tok[0]), int(tok[1])] for tok in seq]


def seq_from_log(raw_seq: object) -> T.Hand:
    """Convert a logged token sequence into the internal tuple representation."""
    if not isinstance(raw_seq, list):
        raise ValueError("seq_from_log: expected list sequence.")
    return tuple((int(item[0]), int(item[1])) for item in raw_seq)


def move_to_log_dict(move: Move | dict[str, object] | None) -> dict[str, object] | None:
    """Convert an optional move object or dictionary into compact log representation."""
    if move is None:
        return None

    if isinstance(move, dict):
        block = move.get("block")
        shift = move.get("shift")
        src_idx = move.get("src_idx")
        dst_idx = move.get("dst_idx")
        length = move.get("length")
        n = move.get("n")
        tokens = move.get("tokens", [])
    else:
        block = move.block
        shift = move.shift
        src_idx = move.src_idx
        dst_idx = move.dst_idx
        length = move.length
        n = move.n
        tokens = move.tokens

    block_value: object
    if isinstance(block, tuple):
        block_value = [int(idx) for idx in block]
    else:
        block_value = int(block)

    return {
        "block": block_value,
        "shift": int(shift),
        "n": int(n),
        "src_idx": int(src_idx),
        "dst_idx": int(dst_idx),
        "length": int(length),
        "tokens": [[int(tok[0]), int(tok[1])] for tok in tokens],
    }


def canonical_state_for_semantics(state: GameState) -> tuple[GameState, bool]:
    """Return the canonical state that is authoritative for runner semantics."""
    return canonicalize(state)


def canonical_move_for_log(move_real: Move | dict[str, object] | None, mirrored_before: bool, n_tokens: int) -> dict[str, object] | None:
    """Return the canonical move representation for a v2 semantic log row."""
    if move_real is None:
        return None
    canonical_move = mirror_move(move_real, n_tokens=int(n_tokens)) if bool(mirrored_before) else move_real
    return move_to_log_dict(canonical_move)


def state_payloads_for_log(state: GameState) -> dict[str, object]:
    """Return canonical primary and display-derived state payloads for one log row."""
    state_canonical, mirror_flag = canonical_state_for_semantics(state)
    canonical_seq = tuple(state_canonical.seq)
    display_seq = mirror_seq(canonical_seq) if mirror_flag else canonical_seq
    return {
        "state_id": state_id_from_seq(canonical_seq),
        "canonical_state": {
            "state_id": state_id_from_seq(canonical_seq),
            "seq": seq_to_log(canonical_seq),
        },
        "display_state": {
            "state_id": state_id_from_seq(display_seq),
            "seq": seq_to_log(display_seq),
            "derived_from": "canonical_state_mirror" if mirror_flag else "canonical_state",
        },
        "mirror_flag": bool(mirror_flag),
        "semantic_state": SEMANTIC_STATE,
        "log_format_version": LOG_FORMAT_VERSION,
        "feature_semantics": SEMANTIC_STATE,
    }


def log_format_version(row: dict[str, object]) -> int:
    """Return normalized log-format version, treating missing versions as legacy v1."""
    raw = row.get("log_format_version", 1)
    return int(raw)


def is_legacy_log_row(row: dict[str, object]) -> bool:
    """Return whether a row belongs to the legacy raw log format."""
    return log_format_version(row) == 1


def display_seq_from_row(row: dict[str, object]) -> T.Hand:
    """Return the human-display sequence for either a legacy or v2 log row."""
    version = log_format_version(row)
    if version == LOG_FORMAT_VERSION:
        canonical = row.get("canonical_state")
        if not isinstance(canonical, dict) or "seq" not in canonical:
            raise ValueError("display_seq_from_row: v2 row missing canonical_state.seq.")
        seq = seq_from_log(canonical["seq"])
        if bool(row.get("mirror_flag", False)):
            return mirror_seq(seq)
        return seq
    if version == 1:
        features = row.get("feature_values_after") or {}
        if not isinstance(features, dict):
            raise ValueError("display_seq_from_row: legacy row missing feature_values_after.")
        colors = features.get("a_seq_colors")
        values = features.get("a_seq_values")
        if colors is None or values is None:
            raise ValueError("display_seq_from_row: legacy row has no a_seq_colors/a_seq_values.")
        if len(colors) != len(values):
            raise ValueError("display_seq_from_row: legacy colors and values differ in length.")
        return tuple((int(color), int(value)) for color, value in zip(colors, values))
    raise ValueError(f"display_seq_from_row: unsupported log_format_version={version!r}.")
