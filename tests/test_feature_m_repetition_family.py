import math
import random

from core import mechanics as M
from core import rules
from core.mirror import mirror_move, mirror_seq
from core.state_model import Deck, GameState, Move
from features import ALL_FEATURES, FeatureContext, FeatureEngine, FeatureRegistry, load_feature_metadata, register_feature_list
from policies import PolicyContext, RandomPolicy


REPETITION_FEATURES = ["m_repetition_run_lengths_token_use", "m_repetition_rate_token_use"]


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
    rng = random.Random(int(seed) + 101)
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


def test_m_repetition_features_follow_explicit_sequence_definitions() -> None:
    """Check token-use repetition against the overlap of successive moves."""
    ctx = _feature_context()
    state = _state_with_history(seed=141, steps=9)

    token_sets = [set(entry) for entry in ctx.resolve(state, "m_move_tokens_sets")]
    token_use = [1 if (token_sets[i - 1] & token_sets[i]) else 0 for i in range(1, len(token_sets))]
    expected_token_use_runs = _transition_one_runs_as_move_runs(token_use)
    expected_token_use_rate = float(sum(expected_token_use_runs) / len(token_sets)) if token_sets else 0.0
    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_token_use")] == expected_token_use_runs
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_token_use")), expected_token_use_rate, rel_tol=1e-9, abs_tol=1e-9)

def test_m_repetition_features_are_mirror_invariant() -> None:
    """Check that token-use repetition is invariant under global mirroring."""
    engine = _feature_engine()
    state = _state_with_history(seed=143, steps=9)
    mirrored = _mirror_state_with_history(state)
    left = engine.eval_many(state, REPETITION_FEATURES)
    right = engine.eval_many(mirrored, REPETITION_FEATURES)

    for feature_id in REPETITION_FEATURES:
        value_left = left[feature_id]
        value_right = right[feature_id]
        if isinstance(value_left, list):
            assert [int(x) for x in value_right] == [int(x) for x in value_left]
        else:
            assert math.isclose(float(value_right), float(value_left), rel_tol=1e-9, abs_tol=1e-9)


def test_m_repetition_register_dependencies_are_consistent() -> None:
    """Check token-use repetition dependencies and layers in the register."""
    metadata = load_feature_metadata()
    assert tuple(metadata["m_repetition_run_lengths_token_use"].deps) == ("m_move_tokens_sets",)
    assert tuple(metadata["m_repetition_rate_token_use"].deps) == ("m_repetition_run_lengths_token_use", "m_move_tokens_sets")
    for feature_id in REPETITION_FEATURES:
        assert metadata[feature_id].layer == "structure"


def test_token_use_run_lengths_follow_required_transition_examples() -> None:
    """Validate token_use transition examples map to required move-run lengths."""
    case_a = [1, 1, 0, 0, 0, 1]
    case_b = [0, 1, 1, 1, 0, 0, 0, 1, 1]
    assert _transition_one_runs_as_move_runs(case_a) == [3, 2]
    assert _transition_one_runs_as_move_runs(case_b) == [4, 3]


def test_token_use_transition_runs_ignore_zero_runs_regression() -> None:
    """Validate token_use transition runs never include 0-run contributions."""
    flags = [0, 0, 1, 0, 0, 1, 1, 0]
    assert _transition_one_runs_as_move_runs(flags) == [2, 3]
