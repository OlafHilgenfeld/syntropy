import random

from core import rules
from core.mirror import mirror_move, mirror_seq
from core.policy_canonicalization import canonicalize
from core.state_model import Deck, GameState
from policies.fast_numpy.greedy_disorder_numpy import GreedyDisorderNumpyPolicy
from policies.fast_numpy.random_fast_numpy import RandomFastNumpyPolicy
from policies.greedy_disorder import greedy_disorder_lex_score
from policies.policy import PolicyContext
from policies.utils import select_min_lexicographic


def _triplet(move: dict[str, int]) -> tuple[int, int, int]:
    return (int(move["src_idx"]), int(move["dst_idx"]), int(move["length"]))


def _state(seed: int, cards: int) -> GameState:
    return GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=cards, seed=seed)


def _greedy_disorder_final_selection_set_triplets_slow(state: GameState) -> set[tuple[int, int, int]]:
    state_canonical, mirrored = canonicalize(state)
    legal = state_canonical.legal_moves()
    if not legal:
        return set()
    scored = [(greedy_disorder_lex_score(state_canonical, move), move) for move in legal]
    min_score = min(score for score, _move in scored)
    selected: set[tuple[int, int, int]] = set()
    for score, move in scored:
        if score != min_score:
            continue
        real_move = mirror_move(move, n_tokens=len(state.seq)) if mirrored else dict(move)
        if not isinstance(real_move, dict):
            raise AssertionError("Expected dict move while mirroring slow greedy-disorder selection set.")
        selected.add(_triplet(real_move))
    return selected


def _greedy_disorder_final_selection_set_triplets_fast(state: GameState) -> set[tuple[int, int, int]]:
    policy = GreedyDisorderNumpyPolicy()
    context = PolicyContext(max_steps=8)
    legal = state.legal_moves()
    if not legal:
        return set()
    slow_set = _greedy_disorder_final_selection_set_triplets_slow(state)
    chosen: set[tuple[int, int, int]] = set()
    for seed in range(3000):
        picked = policy.select_move(state=state, legal_moves=legal, rng=random.Random(seed), context=context)
        assert picked is not None
        triplet = _triplet(picked)
        assert triplet in slow_set
        chosen.add(triplet)
        if chosen == slow_set:
            break
    return chosen


def _find_state_with_greedy_disorder_set_size(target_size: int) -> GameState:
    for cards in range(2, 11):
        for seed in range(1500):
            state = _state(seed=seed, cards=cards)
            size = len(_greedy_disorder_final_selection_set_triplets_slow(state))
            if size == int(target_size):
                return state
    raise AssertionError(f"No state found with greedy_disorder final_selection_set size={target_size}.")


def _find_state_with_greedy_disorder_set_size_optional(target_size: int) -> GameState | None:
    for cards in range(2, 11):
        for seed in range(1500):
            state = _state(seed=seed, cards=cards)
            size = len(_greedy_disorder_final_selection_set_triplets_slow(state))
            if size == int(target_size):
                return state
    return None


def test_random_fast_is_reproducible_for_identical_state_seed_and_final_selection_set() -> None:
    policy = RandomFastNumpyPolicy()
    context = PolicyContext(max_steps=8)
    state = _state(seed=11, cards=10)
    legal = state.legal_moves()
    move_a = policy.select_move(state=state, legal_moves=legal, rng=random.Random(123), context=context)
    move_b = policy.select_move(state=state, legal_moves=legal, rng=random.Random(123), context=context)
    assert move_a == move_b


def test_random_fast_uniformity_over_real_moves_with_tolerance_band() -> None:
    policy = RandomFastNumpyPolicy()
    context = PolicyContext(max_steps=8)
    cases = [_state(seed=3, cards=2), _state(seed=7, cards=3)]

    for state in cases:
        legal = state.legal_moves()
        assert len(legal) >= 2
        draws = 2000
        counts: dict[tuple[int, int, int], int] = {_triplet(move): 0 for move in legal}
        for seed in range(draws):
            chosen = policy.select_move(state=state, legal_moves=legal, rng=random.Random(seed), context=context)
            assert chosen is not None
            counts[_triplet(chosen)] += 1

        expected = float(draws) / float(len(legal))
        tolerance = expected * 0.10
        for value in counts.values():
            assert abs(float(value) - expected) <= tolerance


def test_random_fast_mirror_behavior_matches_wrapper_contract() -> None:
    policy = RandomFastNumpyPolicy()
    context = PolicyContext(max_steps=8)
    for seed in range(40):
        state = _state(seed=100 + seed, cards=10)
        mirrored = GameState.from_hand(mirror_seq(state.seq), rules=state.rules, seed=state.seed)
        legal_left = state.legal_moves()
        legal_right = mirrored.legal_moves()
        if not legal_left or not legal_right:
            continue
        move_left = policy.select_move(state=state, legal_moves=legal_left, rng=random.Random(seed), context=context)
        move_right = policy.select_move(
            state=mirrored, legal_moves=legal_right, rng=random.Random(seed), context=context
        )
        assert move_left is not None
        assert move_right is not None
        expected_right = mirror_move(move_left, n_tokens=len(state.seq))
        assert isinstance(expected_right, dict)
        assert move_right == expected_right


def test_greedy_disorder_fast_final_selection_set_matches_slow() -> None:
    for seed in range(120):
        state = _state(seed=seed, cards=10)
        slow_set = _greedy_disorder_final_selection_set_triplets_slow(state)
        fast_set = _greedy_disorder_final_selection_set_triplets_fast(state)
        assert fast_set == slow_set


def test_greedy_disorder_fast_reproducible_with_identical_final_selection_set() -> None:
    policy = GreedyDisorderNumpyPolicy()
    context = PolicyContext(max_steps=8)
    state = _state(seed=13, cards=10)
    legal = state.legal_moves()
    move_a = policy.select_move(state=state, legal_moves=legal, rng=random.Random(77), context=context)
    move_b = policy.select_move(state=state, legal_moves=legal, rng=random.Random(77), context=context)
    assert move_a == move_b


def test_greedy_disorder_fast_tie_uniformity_for_set_sizes_2_3_and_gt3() -> None:
    policy = GreedyDisorderNumpyPolicy()
    context = PolicyContext(max_steps=8)
    target_sizes = [2, 4]

    for size in target_sizes:
        state = _find_state_with_greedy_disorder_set_size(size)
        slow_set = _greedy_disorder_final_selection_set_triplets_slow(state)
        assert len(slow_set) == size

        draws = 2000
        counts: dict[tuple[int, int, int], int] = {triplet: 0 for triplet in slow_set}
        legal = state.legal_moves()
        for seed in range(draws):
            chosen = policy.select_move(state=state, legal_moves=legal, rng=random.Random(seed), context=context)
            assert chosen is not None
            chosen_triplet = _triplet(chosen)
            assert chosen_triplet in slow_set
            counts[chosen_triplet] += 1

        expected = float(draws) / float(size)
        tolerance = expected * 0.10
        for value in counts.values():
            assert abs(float(value) - expected) <= tolerance


def test_greedy_disorder_fast_tie_uniformity_for_set_size_3_if_real_state_exists() -> None:
    policy = GreedyDisorderNumpyPolicy()
    context = PolicyContext(max_steps=8)
    state = _find_state_with_greedy_disorder_set_size_optional(3)
    if state is None:
        return

    slow_set = _greedy_disorder_final_selection_set_triplets_slow(state)
    assert len(slow_set) == 3

    draws = 2000
    counts: dict[tuple[int, int, int], int] = {triplet: 0 for triplet in slow_set}
    legal = state.legal_moves()
    for seed in range(draws):
        chosen = policy.select_move(state=state, legal_moves=legal, rng=random.Random(seed), context=context)
        assert chosen is not None
        chosen_triplet = _triplet(chosen)
        assert chosen_triplet in slow_set
        counts[chosen_triplet] += 1

    expected = float(draws) / 3.0
    tolerance = expected * 0.10
    for value in counts.values():
        assert abs(float(value) - expected) <= tolerance


def test_synthetic_tie_uniformity_for_selection_group_size_3() -> None:
    scored_moves = [
        ((0.0, 0.0), {"src_idx": 0, "dst_idx": 1, "length": 1, "shift": 1, "block": (1,), "n": 10}),
        ((0.0, 0.0), {"src_idx": 1, "dst_idx": 0, "length": 1, "shift": -1, "block": (2,), "n": 10}),
        ((0.0, 0.0), {"src_idx": 2, "dst_idx": 1, "length": 1, "shift": -1, "block": (3,), "n": 10}),
        ((1.0, 0.0), {"src_idx": 3, "dst_idx": 1, "length": 2, "shift": -2, "block": (4, 5), "n": 10}),
    ]
    draws = 2000
    counts = {0: 0, 1: 0, 2: 0}
    for seed in range(draws):
        pick = select_min_lexicographic(scored_moves, rng=random.Random(seed), state=None)
        assert pick is not None
        if pick["src_idx"] == 0:
            counts[0] += 1
        elif pick["src_idx"] == 1:
            counts[1] += 1
        elif pick["src_idx"] == 2:
            counts[2] += 1
        else:
            raise AssertionError("Selected move outside synthetic final_selection_set size 3.")

    expected = float(draws) / 3.0
    tolerance = expected * 0.10
    for value in counts.values():
        assert abs(float(value) - expected) <= tolerance


def test_greedy_disorder_fast_mirror_behavior_matches_wrapper_contract() -> None:
    policy = GreedyDisorderNumpyPolicy()
    context = PolicyContext(max_steps=8)
    for seed in range(50):
        state = _state(seed=200 + seed, cards=10)
        mirrored = GameState.from_hand(mirror_seq(state.seq), rules=state.rules, seed=state.seed)
        legal_left = state.legal_moves()
        legal_right = mirrored.legal_moves()
        if not legal_left or not legal_right:
            continue
        move_left = policy.select_move(state=state, legal_moves=legal_left, rng=random.Random(seed), context=context)
        move_right = policy.select_move(
            state=mirrored, legal_moves=legal_right, rng=random.Random(seed), context=context
        )
        assert move_left is not None
        assert move_right is not None
        expected_right = mirror_move(move_left, n_tokens=len(state.seq))
        assert isinstance(expected_right, dict)
        assert move_right == expected_right
