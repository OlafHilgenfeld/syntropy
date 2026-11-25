import random

import pytest

from core import rules
from core.mirror import mirror_seq
from core.state_model import Deck, GameState
from policies.fast_numpy import GreedyEffortNumpyPolicy
from policies.greedy_effort import GreedyEffortPolicy
from policies.policy import PolicyContext


def _state(seed: int, cards: int = 32) -> GameState:
    deck = Deck.standard(rules.RULES_STD)
    return GameState.new_hand(deck, rules=rules.RULES_STD, cards=cards, seed=seed)


def test_greedy_effort_numpy_core_rejects_non_canonical_state() -> None:
    policy = GreedyEffortNumpyPolicy(n_cards=32)
    context = PolicyContext(max_steps=16)
    state = _state(10)
    mirrored = GameState.from_hand(mirror_seq(state.seq), rules=state.rules, seed=state.seed)
    if not mirrored.seq or not bool(mirrored.seq[-1] < mirrored.seq[0]):
        return
    with pytest.raises(AssertionError):
        _ = policy._select_move_canonical(mirrored, rng=random.Random(1), context=context)


def test_greedy_effort_numpy_matches_baseline_on_canonical_states() -> None:
    baseline = GreedyEffortPolicy()
    fast = GreedyEffortNumpyPolicy(n_cards=32)
    context = PolicyContext(max_steps=16)

    checked = 0
    for seed in range(12):
        state = _state(seed)
        if state.seq and bool(state.seq[-1] < state.seq[0]):
            continue
        checked += 1
        move_baseline = baseline.select_move(state=state, legal_moves=[], rng=random.Random(seed), context=context)
        move_fast = fast.select_move(state=state, legal_moves=[], rng=random.Random(seed), context=context)
        assert move_baseline == move_fast

    assert checked >= 3


def test_greedy_effort_numpy_requires_configured_card_count() -> None:
    policy = GreedyEffortNumpyPolicy(n_cards=32)
    context = PolicyContext(max_steps=16)
    state = _state(3, cards=10)
    with pytest.raises(ValueError, match="n_cards=32"):
        _ = policy.select_move(state=state, legal_moves=[], rng=random.Random(3), context=context)
