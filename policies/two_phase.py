import random
from dataclasses import dataclass

from core import state_model as C

from .canonical_wrapper import CanonicalPolicyWrapper
from .policy import Policy, PolicyContext, disorder_score, fine_sort_score, preview_move
from .utils import eval_move_dist_first, get_feature_engine, select_min_lexicographic


@dataclass(frozen=True)
class TwoPhaseParams:
    """Store deterministic thresholds for switching between structure and fine-sort phases."""

    phase_ratio: float = 0.4


def two_phase_fraction(state: C.GameState, context: PolicyContext) -> float:
    """Return the deterministic phase fraction used to switch TwoPhase secondary score mode."""
    if context.max_steps <= 0:
        return 1.0
    return float(state.moves / context.max_steps)


def two_phase_lex_score(
    state: C.GameState, move: dict[str, int], context: PolicyContext, params: TwoPhaseParams
) -> tuple[float, ...]:
    """Return the TwoPhase lexicographic score tuple for one state, move, and context."""
    phase_fraction = two_phase_fraction(state=state, context=context)
    next_seq, _effect = preview_move(state, move)
    if phase_fraction < float(params.phase_ratio):
        phase_score = disorder_score(next_seq)
    else:
        phase_score = fine_sort_score(next_seq)
    engine = get_feature_engine()
    return eval_move_dist_first(state=state, move=move, engine=engine, tiebreak=()) + (float(phase_score),)


class TwoPhasePolicy(Policy):
    """Select moves with dist-first ordering and phase-dependent secondary tie-break score."""

    policy_id: str = "two_phase"

    def __init__(self, params: TwoPhaseParams | None = None) -> None:
        """Initialize two-phase policy with deterministic phase transition parameters."""
        self.params = params or TwoPhaseParams()
        self._canonical_wrapper = CanonicalPolicyWrapper(self._select_move_canonical)

    def policy_params(self) -> dict[str, object]:
        """Return JSON-safe parameter values used by this two-phase policy."""
        return {
            "phase_ratio": float(self.params.phase_ratio),
        }

    def select_move(
        self, state: C.GameState, legal_moves: list[dict[str, int]], rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one real-orientation move selected via canonical wrapper migration path."""
        _ = legal_moves
        selected = self._canonical_wrapper.select_move(state_real=state, rng=rng, context=context)
        if selected is None:
            return None
        if not isinstance(selected, dict):
            raise AssertionError("TwoPhasePolicy expected dict move from canonical wrapper.")
        return selected

    def _select_move_canonical(
        self, state_canonical: C.GameState, rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one canonical-orientation move minimizing (dist_to_perfect, phase_score)."""
        # Soft guard: policy core must only receive canonical state views from wrapper.
        if state_canonical.seq and bool(state_canonical.seq[-1] < state_canonical.seq[0]):
            raise AssertionError("TwoPhasePolicy core requires canonical state input.")
        legal_moves = state_canonical.legal_moves()
        scored: list[tuple[tuple[float, ...], dict[str, int]]] = []
        for move in legal_moves:
            lex = two_phase_lex_score(state=state_canonical, move=move, context=context, params=self.params)
            scored.append((lex, move))
        return select_min_lexicographic(scored, rng, state=state_canonical)
