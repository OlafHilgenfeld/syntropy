import random

from core import state_model as C

from .canonical_wrapper import CanonicalPolicyWrapper
from .policy import Policy, PolicyContext, effort_score_from_move
from .utils import eval_move_dist_first, get_feature_engine, select_min_lexicographic


def greedy_effort_lex_score(state: C.GameState, move: dict[str, int]) -> tuple[float, ...]:
    """Return the greedy-effort lexicographic score tuple for one state and legal move."""
    engine = get_feature_engine()
    return eval_move_dist_first(state=state, move=move, engine=engine, tiebreak=()) + (
        float(effort_score_from_move(move)),
    )


class GreedyEffortPolicy(Policy):
    """Legacy slow-path reference: minimize dist-to-perfect first and effort as deterministic tie-break."""

    policy_id: str = "greedy_effort"

    def __init__(self) -> None:
        """Initialize the canonical wrapper used for pilot migration of this policy only."""
        self._canonical_wrapper = CanonicalPolicyWrapper(self._select_move_canonical)

    def _select_move_canonical(
        self, state_canonical: C.GameState, rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one canonical-orientation move minimizing (dist_to_perfect, effort_cost)."""
        _ = context
        # Soft guard: policy core must only receive canonical state views from wrapper.
        if state_canonical.seq and bool(state_canonical.seq[-1] < state_canonical.seq[0]):
            raise AssertionError("GreedyEffortPolicy core requires canonical state input.")
        legal_moves = state_canonical.legal_moves()
        scored: list[tuple[tuple[float, ...], dict[str, int]]] = []
        for move in legal_moves:
            scored.append((greedy_effort_lex_score(state=state_canonical, move=move), move))
        return select_min_lexicographic(scored, rng, state=state_canonical)

    def select_move(
        self, state: C.GameState, legal_moves: list[dict[str, int]], rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one real-orientation move selected via canonical wrapper for pilot migration."""
        _ = legal_moves
        selected = self._canonical_wrapper.select_move(state_real=state, rng=rng, context=context)
        if selected is None:
            return None
        if not isinstance(selected, dict):
            raise AssertionError("GreedyEffortPolicy expected dict move from canonical wrapper.")
        return selected
