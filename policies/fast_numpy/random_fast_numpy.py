import random

from core.state_model import GameState
from policies.canonical_wrapper import CanonicalPolicyWrapper
from policies.fast_numpy.move_basis import build_fastpath_move_basis
from policies.policy import Policy, PolicyContext, uniform_choose


class RandomFastNumpyPolicy(Policy):
    """Random fast path over the exact legal-move final_selection_set."""

    policy_id: str = "random_fast_numpy"

    def __init__(self) -> None:
        self._canonical_wrapper = CanonicalPolicyWrapper(self._select_move_canonical)

    def _select_move_canonical(
        self, state_canonical: GameState, rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        _ = context
        if state_canonical.seq and bool(state_canonical.seq[-1] < state_canonical.seq[0]):
            raise AssertionError("RandomFastNumpyPolicy core requires canonical state input.")

        basis = build_fastpath_move_basis(state_canonical)
        if not basis.moves:
            return None
        return uniform_choose(list(basis.moves), rng)

    def select_move(
        self, state: GameState, legal_moves: list[dict[str, int]], rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        _ = legal_moves
        selected = self._canonical_wrapper.select_move(state_real=state, rng=rng, context=context)
        if selected is None:
            return None
        if not isinstance(selected, dict):
            raise AssertionError("RandomFastNumpyPolicy expected dict move from canonical wrapper.")
        return selected
