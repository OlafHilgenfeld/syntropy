import random

import numpy as np

from core.state_model import GameState
from policies.canonical_wrapper import CanonicalPolicyWrapper
from policies.fast_numpy.greedy_effort_numpy import _dist_to_perfect_batch
from policies.fast_numpy.move_basis import (
    build_fastpath_move_basis,
    build_fastpath_move_metadata,
    build_fastpath_next_state_matrix,
)
from policies.policy import Policy, PolicyContext, disorder_score
from policies.utils import select_min_lexicographic


class GreedyDisorderNumpyPolicy(Policy):
    """Greedy-disorder fast path preserving lexicographic (dist_to_perfect, disorder_score) semantics."""

    policy_id: str = "greedy_disorder_numpy"

    def __init__(self) -> None:
        self._canonical_wrapper = CanonicalPolicyWrapper(self._select_move_canonical)

    def _select_move_canonical(
        self, state_canonical: GameState, rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        _ = context
        if state_canonical.seq and bool(state_canonical.seq[-1] < state_canonical.seq[0]):
            raise AssertionError("GreedyDisorderNumpyPolicy core requires canonical state input.")

        basis = build_fastpath_move_basis(state_canonical)
        if not basis.moves:
            return None

        metadata = build_fastpath_move_metadata(state_canonical, basis)
        matrix = build_fastpath_next_state_matrix(state_canonical, metadata)

        next_states_array = np.asarray(matrix.next_states_in_order, dtype=np.int16)
        dist = _dist_to_perfect_batch(next_states_array, n_colors=int(state_canonical.rules.n_colors))
        disorder = np.asarray([float(disorder_score(seq)) for seq in matrix.next_states_in_order], dtype=np.float64)

        scored: list[tuple[tuple[float, ...], dict[str, int]]] = []
        for idx, move in enumerate(basis.moves):
            scored.append(((float(dist[idx]), float(disorder[idx])), move))
        return select_min_lexicographic(scored, rng, state=state_canonical)

    def select_move(
        self, state: GameState, legal_moves: list[dict[str, int]], rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        _ = legal_moves
        selected = self._canonical_wrapper.select_move(state_real=state, rng=rng, context=context)
        if selected is None:
            return None
        if not isinstance(selected, dict):
            raise AssertionError("GreedyDisorderNumpyPolicy expected dict move from canonical wrapper.")
        return selected
