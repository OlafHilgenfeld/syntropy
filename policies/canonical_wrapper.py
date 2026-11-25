from core.mirror import mirror_move
from core.policy_canonicalization import canonicalize
from core.state_model import GameState, Move


class CanonicalPolicyWrapper:
    """Bridge authoritative real state to canonical policy-only decision state."""

    def __init__(self, policy_core: object) -> None:
        """Store one policy_core callable operating only on canonical states."""
        self._policy_core = policy_core

    def select_move(self, state_real: GameState, **policy_kwargs: object) -> dict[str, int] | Move | None:
        """Return real-orientation move while replay and logging remain authoritative on state_real."""
        state_canonical, mirrored = canonicalize(state_real)
        move_canonical = self._policy_core(state_canonical, **policy_kwargs)
        if move_canonical is None:
            return None
        if not mirrored:
            return move_canonical
        return mirror_move(move_canonical, n_tokens=len(state_real.seq))
