import random

from core import mechanics as M
from core import rules
from core.mirror import mirror_move, mirror_seq
from core.policy_canonicalization import canonicalize
from core.state_model import Deck, GameState, Move
from features import ALL_FEATURES, FeatureEngine, FeatureRegistry, register_feature_list
from features.m_features import MMoveDirs, MMoveDistances
from policies.feature_push import FeaturePushPolicy
from policies import PolicyContext, RandomPolicy
from policies.greedy_disorder import GreedyDisorderPolicy
from policies.greedy_effort import GreedyEffortPolicy
from policies.policy import disorder_score, fine_sort_score, preview_move
from policies.two_phase import TwoPhasePolicy, two_phase_lex_score
from policies.utils import eval_move_dist_first, get_feature_engine
from solver import is_solved


def _feature_engine() -> FeatureEngine:
    """Return a feature engine with the canonical full feature registry."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureEngine(registry)


def _state_from_seq(seq: tuple[tuple[int, int], ...], seed: int) -> GameState:
    """Return a GameState initialized from one sequence and the standard ruleset."""
    return GameState.from_hand(seq, rules=rules.RULES_STD, seed=int(seed))


def _commit_move(state: GameState, move: dict[str, int]) -> None:
    """Apply one move dictionary to state and append the normalized move object."""
    new_seq, effect = M.apply_block_move(state.seq, move["block"], int(move["shift"]))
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
    state.commit(new_seq, move=committed)


def _build_state_with_history(seed: int, steps: int) -> GameState:
    """Return one deterministic state after applying random policy moves for fixed steps."""
    state = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=int(seed))
    rng = random.Random(int(seed) + 13)
    policy = RandomPolicy()
    context = PolicyContext(max_steps=int(steps))
    for _ in range(int(steps)):
        legal = state.legal_moves()
        if not legal:
            break
        move = policy.select_move(state=state, legal_moves=legal, rng=rng, context=context)
        if move is None:
            break
        _commit_move(state, move)
    return state


def _mirror_state_with_history(state: GameState) -> GameState:
    """Return a mirrored state with mirrored move history that commutes with mechanics."""
    if not state.move_history:
        return _state_from_seq(mirror_seq(state.seq), seed=int(state.seed or 0))

    initial_seq = state.move_history[0].before
    mirrored = _state_from_seq(mirror_seq(initial_seq), seed=int(state.seed or 0))
    for move in state.move_history:
        mirrored_move = mirror_move(move, n=len(move.before))
        assert isinstance(mirrored_move, Move)
        mirrored.commit(mirrored_move.after, move=mirrored_move)
    assert mirrored.seq == mirror_seq(state.seq)
    return mirrored


def _apply_successor(seq: tuple[tuple[int, int], ...], move: dict[str, int]) -> tuple[tuple[int, int], ...]:
    """Return the successor sequence for one move dictionary on one input sequence."""
    next_seq, _ = M.apply_block_move(seq, move["block"], int(move["shift"]))
    return next_seq


def test_solved_and_perfect_are_mirror_invariant() -> None:
    """Validate that solved and perfect status are invariant under chirality mirroring."""
    engine = _feature_engine()
    for seed in range(60):
        state = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=seed)
        mirrored_state = _state_from_seq(mirror_seq(state.seq), seed=seed)
        assert is_solved(state.seq) == is_solved(mirrored_state.seq)
        values = engine.eval_many(state, ["a_is_solved", "a_is_perfect"])
        mirrored_values = engine.eval_many(mirrored_state, ["a_is_solved", "a_is_perfect"])
        assert values["a_is_solved"] == mirrored_values["a_is_solved"]
        assert values["a_is_perfect"] == mirrored_values["a_is_perfect"]


def test_apply_move_commutes_with_mirror_transform() -> None:
    """Validate mechanics commutation mirror(apply(S,M)) == apply(mirror(S), mirror(M))."""
    for seed in range(30):
        state = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=seed)
        legal = state.legal_moves()
        if not legal:
            continue
        sampled = legal[:: max(1, len(legal) // 12)]
        for move in sampled:
            next_seq = _apply_successor(state.seq, move)
            mirrored_state_seq = mirror_seq(state.seq)
            mirrored_move = mirror_move(move, n=len(state.seq))
            assert isinstance(mirrored_move, dict)
            mirrored_next_seq = _apply_successor(mirrored_state_seq, mirrored_move)
            assert mirror_seq(next_seq) == mirrored_next_seq


def test_legal_move_space_is_symmetric_under_mirror() -> None:
    """Validate equality of mirrored successor sets between state and mirrored state."""
    for seed in range(35):
        state = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=seed)
        mirrored_state = _state_from_seq(mirror_seq(state.seq), seed=seed)
        legal = state.legal_moves()
        mirrored_legal = mirrored_state.legal_moves()

        mirrored_successors = {
            mirror_seq(_apply_successor(state.seq, move))
            for move in legal
        }
        mirror_state_successors = {
            _apply_successor(mirrored_state.seq, move)
            for move in mirrored_legal
        }
        assert mirrored_successors == mirror_state_successors


def test_direction_neutral_and_direction_sensitive_m_features() -> None:
    """Validate mirror invariance for neutral M-features and antisymmetry for signed M-features."""
    engine = _feature_engine()
    neutral_ids = [
        "m_blocksizes",
        "m_move_distances",
        "m_unique_tokens_touched",
    ]
    signed_ids = [
        "m_net_displacement",
    ]

    for seed in range(25):
        state = _build_state_with_history(seed=seed, steps=8)
        mirrored_state = _mirror_state_with_history(state)
        values = engine.eval_many(state, neutral_ids + signed_ids)
        mirrored_values = engine.eval_many(mirrored_state, neutral_ids + signed_ids)

        assert MMoveDirs().extract(state) == {"m_move_dirs": engine.eval(state, "m_move_dirs")}
        assert MMoveDistances().extract(state) == {"m_move_distances": values["m_move_distances"]}

        for fid in neutral_ids:
            assert values[fid] == mirrored_values[fid]
        for fid in signed_ids:
            assert mirrored_values[fid] == -values[fid]


def _policy_lex_score(policy: object, state: GameState, move: dict[str, int], context: PolicyContext) -> tuple[float, ...]:
    """Return the lexicographic score tuple used by one deterministic greedy policy."""
    engine = get_feature_engine()
    if isinstance(policy, GreedyDisorderPolicy):
        state_canonical, mirrored = canonicalize(state)
        move_canonical = mirror_move(move, n_tokens=len(state.seq)) if mirrored else dict(move)
        assert isinstance(move_canonical, dict)
        next_seq, _ = preview_move(state_canonical, move_canonical)
        return eval_move_dist_first(state=state_canonical, move=move_canonical, engine=engine, tiebreak=()) + (
            float(disorder_score(next_seq)),
        )
    if isinstance(policy, GreedyEffortPolicy):
        state_canonical, mirrored = canonicalize(state)
        move_canonical = mirror_move(move, n_tokens=len(state.seq)) if mirrored else dict(move)
        assert isinstance(move_canonical, dict)
        effort = float(abs(int(move_canonical["shift"])) * int(move_canonical["length"]))
        return eval_move_dist_first(state=state_canonical, move=move_canonical, engine=engine, tiebreak=()) + (effort,)
    if isinstance(policy, TwoPhasePolicy):
        state_canonical, mirrored = canonicalize(state)
        move_canonical = mirror_move(move, n_tokens=len(state.seq)) if mirrored else dict(move)
        assert isinstance(move_canonical, dict)
        return two_phase_lex_score(state=state_canonical, move=move_canonical, context=context, params=policy.params)
    if isinstance(policy, FeaturePushPolicy):
        state_canonical, mirrored = canonicalize(state)
        move_canonical = mirror_move(move, n_tokens=len(state.seq)) if mirrored else dict(move)
        assert isinstance(move_canonical, dict)
        return policy._move_score_on_canonical_state(state_canonical=state_canonical, move=move_canonical)
    raise AssertionError(f"Unsupported policy type for tie scoring: {type(policy)}")


def _find_tied_state(policy: object, context: PolicyContext) -> GameState:
    """Return one state where the policy has at least two lexicographically minimal moves."""
    for seed in range(120):
        state = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=seed)
        legal = state.legal_moves()
        if len(legal) < 2:
            continue
        scored = [(_policy_lex_score(policy=policy, state=state, move=move, context=context), move) for move in legal]
        best = min(score for score, _ in scored)
        tied = [move for score, move in scored if score == best]
        if len(tied) > 1:
            return state
    raise AssertionError(f"No tied state found for policy {policy.policy_id}")


def test_greedy_and_two_phase_tie_breaks_are_mirror_neutral() -> None:
    """Validate mirror-equivalent tie-break distributions for greedy and two-phase policies."""
    policies = [
        GreedyDisorderPolicy(),
        GreedyEffortPolicy(),
        TwoPhasePolicy(),
        FeaturePushPolicy(
            primary_feature="a_dist_to_perfect",
            primary_mode="min",
            secondary_features=("a_dist_to_solved",),
            secondary_modes=("min",),
            candidate_fraction=0.5,
        ),
    ]
    context = PolicyContext(max_steps=10)

    for policy in policies:
        state = _find_tied_state(policy=policy, context=context)
        mirrored_state = _state_from_seq(mirror_seq(state.seq), seed=int(state.seed or 0))
        legal = state.legal_moves()
        mirrored_legal = mirrored_state.legal_moves()
        assert legal
        assert mirrored_legal

        runs = 50
        counts_a: dict[tuple[tuple[int, int], ...], int] = {}
        counts_b: dict[tuple[tuple[int, int], ...], int] = {}
        for rng_seed in range(runs):
            chosen = policy.select_move(
                state=state,
                legal_moves=legal,
                rng=random.Random(rng_seed),
                context=context,
            )
            mirrored_chosen = policy.select_move(
                state=mirrored_state,
                legal_moves=mirrored_legal,
                rng=random.Random(rng_seed),
                context=context,
            )
            assert chosen is not None
            assert mirrored_chosen is not None
            next_seq = mirror_seq(_apply_successor(state.seq, chosen))
            mirrored_next_seq = _apply_successor(mirrored_state.seq, mirrored_chosen)
            counts_a[next_seq] = counts_a.get(next_seq, 0) + 1
            counts_b[mirrored_next_seq] = counts_b.get(mirrored_next_seq, 0) + 1

        assert set(counts_a) == set(counts_b)
        max_count_gap = max(abs(counts_a[key] - counts_b[key]) for key in counts_a)
        assert max_count_gap <= 36


def test_random_policy_mirror_runs_keep_event_flags_aligned() -> None:
    """Validate mirrored random-policy runs keep solved/perfect events aligned per step."""
    engine = _feature_engine()
    policy = RandomPolicy()
    context = PolicyContext(max_steps=9)

    for seed in range(20):
        state = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=seed)
        mirrored_state = _state_from_seq(mirror_seq(state.seq), seed=seed)
        rng_a = random.Random(seed + 101)
        rng_b = random.Random(seed + 101)

        for step in range(1, context.max_steps + 1):
            legal = state.legal_moves()
            mirrored_legal = mirrored_state.legal_moves()
            if not legal or not mirrored_legal:
                break

            move = policy.select_move(state=state, legal_moves=legal, rng=rng_a, context=context)
            mirrored_move = policy.select_move(
                state=mirrored_state,
                legal_moves=mirrored_legal,
                rng=rng_b,
                context=context,
            )
            assert move is not None
            assert mirrored_move is not None

            _commit_move(state, move)
            _commit_move(mirrored_state, mirrored_move)
            values = engine.eval_many(state, ["a_is_solved", "a_is_perfect"])
            mirrored_values = engine.eval_many(mirrored_state, ["a_is_solved", "a_is_perfect"])
            assert values["a_is_solved"] == mirrored_values["a_is_solved"]
            assert values["a_is_perfect"] == mirrored_values["a_is_perfect"]
            assert state.moves == mirrored_state.moves == step


def test_random_policy_net_displacement_is_unbiased_in_mean() -> None:
    """Validate random-policy paired mirror residuals of m_net_displacement collapse to zero."""
    engine = _feature_engine()
    residuals: list[float] = []
    for seed in range(100):
        state = _build_state_with_history(seed=seed, steps=9)
        mirrored_state = _mirror_state_with_history(state)
        x = float(engine.eval_many(state, ["m_net_displacement"])["m_net_displacement"])
        y = float(engine.eval_many(mirrored_state, ["m_net_displacement"])["m_net_displacement"])
        residuals.append(float(x + y))
    mean_residual = sum(residuals) / len(residuals)
    assert abs(mean_residual) < 1e-9
    assert max(abs(value) for value in residuals) < 1e-9
