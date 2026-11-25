import random

from core import state_model as C

from .canonical_wrapper import CanonicalPolicyWrapper
from .policy import Policy, PolicyContext, uniform_choose


class RandomPolicy(Policy):
    """Legacy slow-path baseline: select uniformly random legal moves using only the seeded RNG."""

    policy_id: str = "random"

    def __init__(self, candidate_fraction: float = 0.2) -> None:
        """Initialize random policy parameters while preserving backward-compatible constructor."""
        self.candidate_fraction = float(candidate_fraction)
        self._canonical_wrapper = CanonicalPolicyWrapper(self._select_move_canonical)

    def _select_move_canonical(
        self, state_canonical: C.GameState, rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one uniformly sampled canonical legal move or None when none exists."""
        _ = context
        # Soft guard: policy core must only receive canonical state views from wrapper.
        if state_canonical.seq and bool(state_canonical.seq[-1] < state_canonical.seq[0]):
            raise AssertionError("RandomPolicy core requires canonical state input.")
        moves = state_canonical.legal_moves()
        if not moves:
            return None
        return uniform_choose(moves, rng)

    def policy_params(self) -> dict[str, object]:
        """Return deterministic parameter payload for session metadata."""
        return {
            "candidate_fraction": float(self.candidate_fraction),
        }

    def select_move(
        self, state: C.GameState, legal_moves: list[dict[str, int]], rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one uniformly sampled real-orientation move via canonical wrapper path."""
        _ = legal_moves
        selected = self._canonical_wrapper.select_move(state_real=state, rng=rng, context=context)
        if selected is None:
            return None
        if not isinstance(selected, dict):
            raise AssertionError("RandomPolicy expected dict move from canonical wrapper.")
        return selected
