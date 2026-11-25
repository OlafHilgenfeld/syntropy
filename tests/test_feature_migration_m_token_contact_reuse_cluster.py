import math
import random

from core import mechanics as M
from core import rules
from core.mirror import mirror_move, mirror_seq
from core.state_model import Deck, GameState, Move
from features import ALL_FEATURES, FeatureContext, FeatureEngine, FeatureRegistry, load_feature_metadata, register_feature_list
from features import common as C
from policies import PolicyContext, RandomPolicy


CLUSTER_FEATURES = [
    "m_repetition_rate_token_use",
    "m_unique_tokens_touched",
    "m_contact_moves",
    "m_double_contact_moves",
    "m_repetition_run_lengths_distance",
]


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


def _contact_flags(after: object, dst: int, move_length: int, color: object) -> tuple[bool, bool]:
    """Return left/right equal-color contact flags for one moved block in one AFTER sequence."""
    left = int(dst) - 1 >= 0 and int(C._token_color(after[int(dst) - 1])) == int(color)
    right = int(dst) + int(move_length) < len(after) and int(C._token_color(after[int(dst) + int(move_length)])) == int(color)
    return bool(left), bool(right)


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


def test_token_contact_reuse_cluster_matches_explicit_canonical_history_semantics() -> None:
    """Validate cluster values equal explicit formulas on canonical history helper features."""
    ctx = _feature_context()
    state = _state_with_history(seed=91, steps=9)

    sets_ = [set(s) for s in ctx.resolve(state, "m_move_tokens_sets")]
    afters = ctx.resolve(state, "m_move_afters")
    dsts = [int(x) for x in ctx.resolve(state, "m_destinations")]
    lens = [int(x) for x in ctx.resolve(state, "m_blocksizes")]
    cols = ctx.resolve(state, "m_move_first_token_colors")
    dists = [int(x) for x in ctx.resolve(state, "m_move_distances")]

    overlap_flags = [1 if (sets_[i - 1] & sets_[i]) else 0 for i in range(1, len(sets_))]
    expected_repetition_runs = _transition_one_runs_as_move_runs(overlap_flags)
    expected_reuse = float(sum(expected_repetition_runs) / len(sets_)) if sets_ else 0.0
    seen = set()
    for token_set in sets_:
        seen |= token_set
    expected_unique = int(len(seen))

    n = min(len(afters), len(dsts), len(lens), len(cols))
    single_hits = 0
    double_hits = 0
    for i in range(n):
        color = cols[i]
        if color is None:
            continue
        left, right = _contact_flags(after=afters[i], dst=dsts[i], move_length=lens[i], color=color)
        if left or right:
            single_hits += 1
        if left and right:
            double_hits += 1
    expected_single = float(single_hits / n) if n else 0.0
    expected_double = float(double_hits / n) if n else 0.0

    expected_distance_runs: list[int] = []
    run_length = 1
    for i in range(1, len(dists)):
        if dists[i] == dists[i - 1]:
            run_length += 1
        else:
            if run_length >= 2:
                expected_distance_runs.append(int(run_length))
            run_length = 1
    if run_length >= 2:
        expected_distance_runs.append(int(run_length))

    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_token_use")] == expected_repetition_runs
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_token_use")), expected_reuse, rel_tol=1e-9, abs_tol=1e-9)
    assert int(ctx.resolve(state, "m_unique_tokens_touched")) == expected_unique
    assert math.isclose(float(ctx.resolve(state, "m_contact_moves")), expected_single, rel_tol=1e-9, abs_tol=1e-9)
    assert math.isclose(float(ctx.resolve(state, "m_double_contact_moves")), expected_double, rel_tol=1e-9, abs_tol=1e-9)
    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_distance")] == expected_distance_runs


def test_token_contact_reuse_cluster_is_mirror_invariant_per_declared_symmetry() -> None:
    """Validate cluster features remain invariant under global mirror transformation."""
    engine = _feature_engine()
    state = _state_with_history(seed=1, steps=9)
    mirrored = _mirror_state_with_history(state)
    left = engine.eval_many(state, CLUSTER_FEATURES)
    right = engine.eval_many(mirrored, CLUSTER_FEATURES)

    assert math.isclose(float(left["m_repetition_rate_token_use"]), float(right["m_repetition_rate_token_use"]), rel_tol=1e-9, abs_tol=1e-9)
    assert int(left["m_unique_tokens_touched"]) == int(right["m_unique_tokens_touched"])
    assert math.isclose(float(left["m_contact_moves"]), float(right["m_contact_moves"]), rel_tol=1e-9, abs_tol=1e-9)
    assert math.isclose(float(left["m_double_contact_moves"]), float(right["m_double_contact_moves"]), rel_tol=1e-9, abs_tol=1e-9)
    assert [int(x) for x in right["m_repetition_run_lengths_distance"]] == [int(x) for x in left["m_repetition_run_lengths_distance"]]


def test_token_contact_reuse_cluster_register_deps_and_layers_are_consistent() -> None:
    """Validate register deps/layers for token-contact-reuse cluster remain canonical and valid."""
    metadata = load_feature_metadata()
    assert tuple(metadata["m_repetition_rate_token_use"].deps) == ("m_repetition_run_lengths_token_use", "m_move_tokens_sets")
    assert tuple(metadata["m_unique_tokens_touched"].deps) == ("m_move_tokens_sets",)
    assert tuple(metadata["m_contact_moves"].deps) == (
        "m_move_afters",
        "m_destinations",
        "m_blocksizes",
        "m_move_first_token_colors",
    )
    assert tuple(metadata["m_double_contact_moves"].deps) == (
        "m_move_afters",
        "m_destinations",
        "m_blocksizes",
        "m_move_first_token_colors",
    )
    assert tuple(metadata["m_repetition_run_lengths_distance"].deps) == ("m_move_distances",)
    assert metadata["m_repetition_rate_token_use"].layer == "structure"
    assert metadata["m_unique_tokens_touched"].layer == "structure"
    assert metadata["m_contact_moves"].layer == "structure"
    assert metadata["m_double_contact_moves"].layer == "structure"
    assert metadata["m_repetition_run_lengths_distance"].layer == "structure"
