import random

from core import mechanics as M
from core import rules
from core.mirror import mirror_move, mirror_seq
from core.state_model import Deck, GameState, Move
from features.m_features import move_net_displacement
from policies import PolicyContext, RandomPolicy


def _run_random_fixed_steps(seq0: tuple[tuple[int, int], ...], seed: int, steps: int) -> GameState:
    """Run RandomPolicy for fixed steps from seq0 and return the final committed state."""
    state = GameState.from_hand(seq0, rules=rules.RULES_STD, seed=int(seed))
    policy = RandomPolicy()
    context = PolicyContext(max_steps=int(steps))
    rng = random.Random(int(seed))
    for _ in range(int(steps)):
        legal_moves = state.legal_moves()
        if not legal_moves:
            break
        selected = policy.select_move(state=state, legal_moves=legal_moves, rng=rng, context=context)
        if selected is None:
            break
        next_seq, effect = M.apply_block_move(state.seq, selected["block"], int(selected["shift"]))
        move = Move(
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
        state.commit(next_seq, move=move)
    return state


def _legacy_random_select(state: GameState, rng: random.Random) -> dict[str, int] | None:
    """Return one legacy random selection from real-state legal moves."""
    legal = state.legal_moves()
    if not legal:
        return None
    return dict(legal[rng.randrange(len(legal))])


def _move_key(move: dict[str, int]) -> tuple[int, int, int, int, tuple[int, ...]]:
    """Return deterministic comparable key for one move dictionary."""
    return (
        int(move["src_idx"]),
        int(move["dst_idx"]),
        int(move["length"]),
        int(move["shift"]),
        tuple(int(x) for x in move["block"]),
    )


def test_random_policy_is_mirror_equivariant_for_60_seeds() -> None:
    """Validate RandomPolicy yields mirrored final states for paired mirrored starts and equal seeds."""
    steps = 10
    for seed in range(60):
        seq = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=seed).seq
        mirrored_seq = mirror_seq(seq)
        left = _run_random_fixed_steps(seq0=seq, seed=seed, steps=steps)
        right = _run_random_fixed_steps(seq0=mirrored_seq, seed=seed, steps=steps)
        assert right.seq == mirror_seq(left.seq)


def test_random_policy_pair_residual_is_zero_for_60_seeds() -> None:
    """Validate m_net_displacement pair residual x + x_mirror equals zero for paired random runs."""
    steps = 10
    residuals: list[int] = []
    for seed in range(60):
        seq = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=seed).seq
        mirrored_seq = mirror_seq(seq)
        left = _run_random_fixed_steps(seq0=seq, seed=seed, steps=steps)
        right = _run_random_fixed_steps(seq0=mirrored_seq, seed=seed, steps=steps)
        x = int(sum(int(move_net_displacement(move)) for move in left.move_history))
        xm = int(sum(int(move_net_displacement(move)) for move in right.move_history))
        residuals.append(int(x + xm))
    assert sum(residuals) == 0
    assert max(abs(r) for r in residuals) == 0


def test_random_policy_alt_new_selection_distribution_is_unbiased() -> None:
    """Validate migrated RandomPolicy preserves legacy move-selection distribution on mirrored states."""
    policy = RandomPolicy()
    context = PolicyContext(max_steps=8)
    state = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=17)
    # Keep one mirrored orientation to ensure wrapper canonicalization path is exercised.
    mirrored = GameState.from_hand(mirror_seq(state.seq), rules=state.rules, seed=state.seed)
    legal = mirrored.legal_moves()
    if not legal:
        return

    draws = 800
    counts_legacy: dict[tuple[int, int, int, int, tuple[int, ...]], int] = {}
    counts_migrated: dict[tuple[int, int, int, int, tuple[int, ...]], int] = {}
    for draw_seed in range(draws):
        legacy_move = _legacy_random_select(mirrored, random.Random(draw_seed))
        modern_move = policy.select_move(
            state=mirrored, legal_moves=legal, rng=random.Random(draw_seed), context=context
        )
        assert legacy_move is not None
        assert modern_move is not None
        counts_legacy[_move_key(legacy_move)] = counts_legacy.get(_move_key(legacy_move), 0) + 1
        counts_migrated[_move_key(modern_move)] = counts_migrated.get(_move_key(modern_move), 0) + 1

    keys = set(counts_legacy) | set(counts_migrated)
    tv_distance = 0.0
    for key in keys:
        p = float(counts_legacy.get(key, 0)) / float(draws)
        q = float(counts_migrated.get(key, 0)) / float(draws)
        tv_distance += abs(p - q)
    tv_distance *= 0.5
    assert tv_distance <= 0.08


def test_random_policy_mirror_selection_distribution_is_equivariant() -> None:
    """Validate selection distributions commute with mirroring under migrated RandomPolicy."""
    policy = RandomPolicy()
    context = PolicyContext(max_steps=8)
    base = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=23)
    mirrored = GameState.from_hand(mirror_seq(base.seq), rules=base.rules, seed=base.seed)
    legal_left = base.legal_moves()
    legal_right = mirrored.legal_moves()
    if not legal_left or not legal_right:
        return

    draws = 1000
    counts_left: dict[tuple[int, int, int, int, tuple[int, ...]], int] = {}
    counts_right: dict[tuple[int, int, int, int, tuple[int, ...]], int] = {}
    for draw_seed in range(draws):
        left_move = policy.select_move(state=base, legal_moves=legal_left, rng=random.Random(draw_seed), context=context)
        right_move = policy.select_move(
            state=mirrored, legal_moves=legal_right, rng=random.Random(draw_seed), context=context
        )
        assert left_move is not None
        assert right_move is not None
        mirrored_left = mirror_move(left_move, n_tokens=len(base.seq))
        assert isinstance(mirrored_left, dict)
        counts_left[_move_key(mirrored_left)] = counts_left.get(_move_key(mirrored_left), 0) + 1
        counts_right[_move_key(right_move)] = counts_right.get(_move_key(right_move), 0) + 1

    keys = set(counts_left) | set(counts_right)
    tv_distance = 0.0
    for key in keys:
        p = float(counts_left.get(key, 0)) / float(draws)
        q = float(counts_right.get(key, 0)) / float(draws)
        tv_distance += abs(p - q)
    tv_distance *= 0.5
    assert tv_distance <= 0.08
