import random

from core import mechanics as M
from core import rules
from core.legal_moves import apply_move_to_seq
from core.mirror import mirror_move, mirror_seq
from core.policy_canonicalization import CanonicalHistoryEntry, canonicalize
from core.state_model import Deck, GameState, Move
from policies.canonical_wrapper import CanonicalPolicyWrapper
from policies.policy import PolicyContext


def _state_from_seed(seed: int, cards: int = 10) -> GameState:
    """Return one deterministic state from one seed and card count."""
    deck = Deck.standard(rules.RULES_STD)
    return GameState.new_hand(deck, rules=rules.RULES_STD, cards=int(cards), seed=int(seed))


def _first_legal_move_policy_core(state_canonical: GameState) -> dict[str, int] | None:
    """Return the first legal move from canonical policy input state."""
    legal = state_canonical.legal_moves()
    if not legal:
        return None
    return dict(legal[0])


def _seeded_first_move_policy_core(
    state_canonical: GameState, rng: random.Random, context: object
) -> dict[str, int] | None:
    """Return one deterministic legal move using wrapper-passed runtime kwargs."""
    _ = context
    legal = state_canonical.legal_moves()
    if not legal:
        return None
    return dict(legal[rng.randrange(len(legal))])


def _commit_first_legal_move(state: GameState) -> None:
    """Commit one deterministic legal move to build reproducible history-bearing states."""
    legal = state.legal_moves()
    if not legal:
        return
    move = dict(legal[0])
    next_seq, effect = M.apply_block_move(state.seq, move["block"], int(move["shift"]))
    committed = Move(
        block=effect["block"],
        shift=effect["shift"],
        n=state.moves + 1,
        src_idx=effect["src_idx"],
        dst_idx=effect["dst_idx"],
        length=effect["length"],
        tokens=effect["tokens"],
        before=effect["before"],
        after=effect["after"],
    )
    state.commit(next_seq, move=committed)


def _history_signature(state: GameState) -> tuple[tuple[int, int, int, int, int], ...]:
    """Return stable move-history signature used to assert no mutation of real state."""
    return tuple(
        (
            int(move.src_idx),
            int(move.dst_idx),
            int(move.length),
            int(move.shift),
            int(move.n),
        )
        for move in state.move_history
    )


def test_canonicalize_matches_mirrored_input_canonical_state() -> None:
    """Validate canonicalize yields the same canonical state for state and mirrored state inputs."""
    for seed in range(40):
        state = _state_from_seed(seed)
        mirrored_state = GameState.from_hand(mirror_seq(state.seq), rules=state.rules, seed=state.seed)
        canonical_left, mirrored_left = canonicalize(state)
        canonical_right, mirrored_right = canonicalize(mirrored_state)

        assert canonical_left == canonical_right
        assert mirrored_left == bool(state.seq[-1] < state.seq[0])
        assert mirrored_right == bool(mirrored_state.seq[-1] < mirrored_state.seq[0])
        assert isinstance(canonical_left.move_history, list)
        assert isinstance(canonical_right.move_history, list)


def test_mirror_move_is_involution_for_legal_move_dicts() -> None:
    """Validate mirror_move(mirror_move(move)) returns the original legal move dictionary."""
    for seed in range(30):
        state = _state_from_seed(seed)
        n_tokens = len(state.seq)
        legal = state.legal_moves()
        sampled = legal[:: max(1, len(legal) // 12)] if legal else []
        for move in sampled:
            mirrored_once = mirror_move(move, n_tokens=n_tokens)
            mirrored_twice = mirror_move(mirrored_once, n_tokens=n_tokens)
            assert isinstance(mirrored_twice, dict)
            assert mirrored_twice == move


def test_canonical_wrapper_returns_real_orientation_move() -> None:
    """Validate wrapper mirrors policy-core canonical move back into real orientation."""
    wrapper = CanonicalPolicyWrapper(policy_core=_first_legal_move_policy_core)
    for seed in range(40):
        state_canonical = _state_from_seed(seed)
        state_real = GameState.from_hand(mirror_seq(state_canonical.seq), rules=state_canonical.rules, seed=seed)
        move_real = wrapper.select_move(state_real)
        if move_real is None:
            continue
        assert isinstance(move_real, dict)

        policy_state, mirrored = canonicalize(state_real)
        move_canonical = _first_legal_move_policy_core(policy_state)
        assert move_canonical is not None
        expected_real = (
            mirror_move(move_canonical, n_tokens=len(state_real.seq))
            if mirrored
            else dict(move_canonical)
        )
        assert isinstance(expected_real, dict)
        assert move_real == expected_real

        next_real = apply_move_to_seq(state_real.seq, move_real)
        next_canonical = apply_move_to_seq(policy_state.seq, move_canonical)
        if mirrored:
            assert next_real == mirror_seq(next_canonical)
        else:
            assert next_real == next_canonical


def test_canonicalize_preserves_real_state_and_keeps_canonical_policy_history() -> None:
    """Validate canonicalize never mutates real state and keeps canonical policy-history entries."""
    state_real = _state_from_seed(77)
    for _ in range(3):
        _commit_first_legal_move(state_real)
    before_seq = tuple(state_real.seq)
    before_history_signature = _history_signature(state_real)
    before_history_len = len(state_real.move_history)

    state_canonical, _ = canonicalize(state_real)

    assert tuple(state_real.seq) == before_seq
    assert _history_signature(state_real) == before_history_signature
    assert len(state_real.move_history) == before_history_len

    assert len(state_canonical.move_history) == before_history_len
    for idx, entry in enumerate(state_canonical.move_history):
        assert isinstance(entry, CanonicalHistoryEntry)
        assert isinstance(entry.mirrored_from_real, bool)
        assert int(entry.n_tokens) == len(state_real.move_history[idx].before)


def test_wrapper_does_not_mutate_state_real() -> None:
    """Validate wrapper select_move leaves real state and real history unchanged."""
    wrapper = CanonicalPolicyWrapper(policy_core=_first_legal_move_policy_core)
    state_real = _state_from_seed(91)
    for _ in range(4):
        _commit_first_legal_move(state_real)
    before_seq = tuple(state_real.seq)
    before_history_signature = _history_signature(state_real)
    before_history_len = len(state_real.move_history)

    _ = wrapper.select_move(state_real)

    assert tuple(state_real.seq) == before_seq
    assert _history_signature(state_real) == before_history_signature
    assert len(state_real.move_history) == before_history_len


def test_wrapper_passes_runtime_kwargs_to_policy_core() -> None:
    """Validate wrapper forwards runtime kwargs such as rng/context into policy core."""
    wrapper = CanonicalPolicyWrapper(policy_core=_seeded_first_move_policy_core)
    context = PolicyContext(max_steps=8)
    state = _state_from_seed(33)
    mirrored = GameState.from_hand(mirror_seq(state.seq), rules=state.rules, seed=state.seed)

    left_move = wrapper.select_move(state_real=state, rng=random.Random(7), context=context)
    right_move = wrapper.select_move(state_real=mirrored, rng=random.Random(7), context=context)
    assert isinstance(left_move, dict)
    assert isinstance(right_move, dict)
    mirrored_left = mirror_move(left_move, n_tokens=len(state.seq))
    assert isinstance(mirrored_left, dict)
    assert right_move == mirrored_left
