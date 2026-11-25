from dataclasses import dataclass

from core.mirror import mirror_move, mirror_seq
from core.state_model import GameState, Move


@dataclass(frozen=True)
class CanonicalHistoryEntry:
    """Store one canonical policy-history move plus real-orientation mirror metadata."""

    move_canonical: Move | dict[str, object]
    mirrored_from_real: bool
    n_tokens: int


def canonicalize(state: GameState) -> tuple[GameState, bool]:
    """Return the canonical state plus the display-orientation mirror flag."""
    if not state.seq:
        canonical_state = GameState(
            seq=tuple(),
            rules=state.rules,
            cards=state.cards,
            seed=state.seed,
            moves=state.moves,
            move_history=_canonicalize_history(state.move_history),
        )
        return canonical_state, False

    mirrored = bool(state.seq[-1] < state.seq[0])
    canonical_seq = mirror_seq(state.seq) if mirrored else tuple(state.seq)
    canonical_state = GameState(
        seq=canonical_seq,
        rules=state.rules,
        cards=state.cards,
        seed=state.seed,
        moves=state.moves,
        move_history=_canonicalize_history(state.move_history),
    )
    return canonical_state, mirrored


def _canonicalize_history(move_history: list[Move]) -> list[CanonicalHistoryEntry]:
    """Return canonical policy-history entries while preserving per-step real orientation metadata."""
    canonical_history: list[CanonicalHistoryEntry] = []
    for move in move_history:
        if isinstance(move, CanonicalHistoryEntry):
            canonical_history.append(move)
            continue
        mirrored_from_real = _is_mirrored_seq(move.before)
        n_tokens = len(move.before)
        move_canonical = (
            mirror_move(move, n_tokens=n_tokens) if mirrored_from_real else move
        )
        canonical_history.append(
            CanonicalHistoryEntry(
                move_canonical=move_canonical,
                mirrored_from_real=mirrored_from_real,
                n_tokens=n_tokens,
            )
        )
    return canonical_history


def _is_mirrored_seq(seq: tuple[tuple[int, int], ...]) -> bool:
    """Return whether a sequence uses mirrored orientation under the V1 first-vs-last rule."""
    if not seq:
        return False
    return bool(seq[-1] < seq[0])
