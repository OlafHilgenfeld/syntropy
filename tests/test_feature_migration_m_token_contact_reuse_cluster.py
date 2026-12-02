import math
import random

from core import mechanics as M
from core import rules
from core.mirror import mirror_move, mirror_seq
from core.state_model import Deck, GameState, Move
from features import ALL_FEATURES, FeatureContext, FeatureEngine, FeatureRegistry, load_feature_metadata, register_feature_list
from policies import PolicyContext, RandomPolicy


TOKEN_FEATURES = ["m_repetition_rate_token_use", "m_unique_tokens_touched"]


def _feature_context() -> FeatureContext:
    """Return one fresh context over the canonical feature registry."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureContext(registry)


def _feature_engine() -> FeatureEngine:
    """Return one feature engine over the canonical feature registry."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureEngine(registry)


def _state_with_history(seed: int, steps: int) -> GameState:
    """Return one deterministic rollout state with committed move history."""
    state = GameState.new_hand(Deck.standard(rules.RULES_STD), rules=rules.RULES_STD, cards=10, seed=int(seed))
    rng = random.Random(int(seed) + 53)
    policy = RandomPolicy()
    context = PolicyContext(max_steps=int(steps))
    for _ in range(int(steps)):
        legal = state.legal_moves()
        if not legal:
            break
        move = policy.select_move(state=state, legal_moves=legal, rng=rng, context=context)
        if move is None:
            break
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
    return state


def _mirror_state_with_history(state: GameState) -> GameState:
    """Return mirrored replay state while preserving temporal move index order."""
    if not state.move_history:
        return GameState.from_hand(mirror_seq(state.seq), rules=state.rules, seed=state.seed)
    initial = state.move_history[0].before
    mirrored = GameState.from_hand(mirror_seq(initial), rules=state.rules, seed=state.seed)
    for move in state.move_history:
        mirrored_move = mirror_move(move, n=len(move.before))
        assert isinstance(mirrored_move, Move)
        mirrored.commit(mirrored_move.after, move=mirrored_move)
    return mirrored


def _transition_one_runs_as_move_runs(flags: list[int]) -> list[int]:
    """Return move-run lengths from maximal 1-runs in one transition flag sequence."""
    out: list[int] = []
    current = 0
    for flag in flags:
        if int(flag) == 1:
            current += 1
        elif current > 0:
            out.append(int(current + 1))
            current = 0
    if current > 0:
        out.append(int(current + 1))
    return out


def test_token_reuse_matches_explicit_canonical_history_semantics() -> None:
    """Check token reuse and the number of unique tokens on canonical history."""
    ctx = _feature_context()
    state = _state_with_history(seed=91, steps=9)

    sets_ = [set(s) for s in ctx.resolve(state, "m_move_tokens_sets")]

    overlap_flags = [1 if (sets_[i - 1] & sets_[i]) else 0 for i in range(1, len(sets_))]
    expected_repetition_runs = _transition_one_runs_as_move_runs(overlap_flags)
    expected_reuse = float(sum(expected_repetition_runs) / len(sets_)) if sets_ else 0.0
    seen = set()
    for token_set in sets_:
        seen |= token_set
    expected_unique = int(len(seen))

    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_token_use")] == expected_repetition_runs
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_token_use")), expected_reuse, rel_tol=1e-9, abs_tol=1e-9)
    assert int(ctx.resolve(state, "m_unique_tokens_touched")) == expected_unique


def test_token_reuse_is_mirror_invariant_per_declared_symmetry() -> None:
    """Check that token reuse and the number of unique tokens are mirror-invariant."""
    engine = _feature_engine()
    state = _state_with_history(seed=1, steps=9)
    mirrored = _mirror_state_with_history(state)
    left = engine.eval_many(state, TOKEN_FEATURES)
    right = engine.eval_many(mirrored, TOKEN_FEATURES)

    assert math.isclose(float(left["m_repetition_rate_token_use"]), float(right["m_repetition_rate_token_use"]), rel_tol=1e-9, abs_tol=1e-9)
    assert int(left["m_unique_tokens_touched"]) == int(right["m_unique_tokens_touched"])


def test_token_reuse_register_deps_and_layers_are_consistent() -> None:
    """Check token reuse and unique-token dependencies and layers in the register."""
    metadata = load_feature_metadata()
    assert tuple(metadata["m_repetition_rate_token_use"].deps) == ("m_repetition_run_lengths_token_use", "m_move_tokens_sets")
    assert tuple(metadata["m_unique_tokens_touched"].deps) == ("m_move_tokens_sets",)
    assert metadata["m_repetition_rate_token_use"].layer == "structure"
    assert metadata["m_unique_tokens_touched"].layer == "structure"
