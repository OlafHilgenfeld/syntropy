import random

import numpy as np

from core.state_model import GameState
from policies.canonical_wrapper import CanonicalPolicyWrapper
from policies.fast_numpy.move_basis import (
    build_fastpath_move_basis,
    build_fastpath_move_metadata,
    build_fastpath_next_state_matrix,
)
from policies.policy import Policy, PolicyContext
from policies.utils import select_min_lexicographic


def _dist_to_perfect_batch(next_states: np.ndarray, n_colors: int) -> np.ndarray:
    _ = n_colors
    colors = next_states[:, :, 0].astype(np.int32, copy=False)
    values = next_states[:, :, 1].astype(np.int32, copy=False)
    n = int(colors.shape[1])
    dist = np.zeros(int(colors.shape[0]), dtype=np.int32)
    for left in range(n):
        for right in range(left + 1, n):
            color_left = colors[:, left]
            color_right = colors[:, right]
            value_left = values[:, left]
            value_right = values[:, right]
            inverted = (color_left > color_right) | (
                (color_left == color_right) & (value_left > value_right)
            )
            dist += inverted.astype(np.int32, copy=False)
    return dist.astype(np.float64, copy=False)


class GreedyEffortNumpyPolicy(Policy):
    """GreedyEffort fast path using NumPy candidate-state scoring on canonical policy states."""

    policy_id: str = "greedy_effort_numpy"

    def __init__(self, n_cards: int = 32) -> None:
        self.n_cards = int(n_cards)
        self._canonical_wrapper = CanonicalPolicyWrapper(self._select_move_canonical)

    def policy_params(self) -> dict[str, object]:
        return {
            "n_cards": int(self.n_cards),
        }

    def _select_move_canonical(
        self, state_canonical: GameState, rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        _ = context
        if state_canonical.seq and bool(state_canonical.seq[-1] < state_canonical.seq[0]):
            raise AssertionError("GreedyEffortNumpyPolicy core requires canonical state input.")

        n_tokens = int(len(state_canonical.seq))
        if n_tokens != int(self.n_cards):
            raise ValueError(
                f"GreedyEffortNumpyPolicy configured for n_cards={self.n_cards}, got state with {n_tokens} tokens."
            )

        basis = build_fastpath_move_basis(state_canonical)
        if not basis.moves:
            return None

        metadata = build_fastpath_move_metadata(state_canonical, basis)
        matrix = build_fastpath_next_state_matrix(state_canonical, metadata)
        next_states = np.asarray(matrix.next_states_in_order, dtype=np.int16)

        dist = _dist_to_perfect_batch(next_states, n_colors=int(state_canonical.rules.n_colors))
        effort = np.asarray(
            [
                float(abs(int(move["dst_idx"]) - int(move["src_idx"])) * int(move["length"]))
                for move in basis.moves
            ],
            dtype=np.float64,
        )

        min_dist = float(np.min(dist))
        dist_mask = np.isclose(dist, min_dist, rtol=1e-12, atol=1e-12)

        min_effort = float(np.min(effort[dist_mask]))
        effort_mask = np.isclose(effort, min_effort, rtol=1e-12, atol=1e-12)

        candidate_indices = np.flatnonzero(dist_mask & effort_mask)
        scored: list[tuple[tuple[float, ...], dict[str, int]]] = []
        for idx in candidate_indices:
            scored.append(((float(dist[int(idx)]), float(effort[int(idx)])), basis.moves[int(idx)]))

        return select_min_lexicographic(scored, rng, state=state_canonical)

    def select_move(
        self, state: GameState, legal_moves: list[dict[str, int]], rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        _ = legal_moves
        selected = self._canonical_wrapper.select_move(state_real=state, rng=rng, context=context)
        if selected is None:
            return None
        if not isinstance(selected, dict):
            raise AssertionError("GreedyEffortNumpyPolicy expected dict move from canonical wrapper.")
        return selected
