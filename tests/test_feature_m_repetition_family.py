import math
import random

from core import mechanics as M
from core import rules
from core.mirror import mirror_move, mirror_seq
from core.state_model import Deck, GameState, Move
from features import ALL_FEATURES, FeatureContext, FeatureEngine, FeatureRegistry, load_feature_metadata, register_feature_list
from policies import PolicyContext, RandomPolicy


REPETITION_FEATURES = [
    "m_repetition_run_lengths_blocksize",
    "m_repetition_rate_blocksize",
    "m_repetition_run_lengths_direction",
    "m_repetition_rate_direction",
    "m_repetition_run_lengths_distance",
    "m_repetition_rate_distance",
    "m_repetition_run_lengths_token_use",
    "m_repetition_rate_token_use",
    "m_repetition_run_lengths_token_use_adjacent",
    "m_repetition_rate_token_use_adjacent",
    "m_repetition_run_lengths_destination",
    "m_repetition_rate_destination",
    "m_repetition_run_lengths_source",
    "m_repetition_rate_source",
]

MIRROR_INVARIANT_REPETITION_FEATURES = [
    "m_repetition_run_lengths_blocksize",
    "m_repetition_rate_blocksize",
    "m_repetition_run_lengths_direction",
    "m_repetition_rate_direction",
    "m_repetition_run_lengths_distance",
    "m_repetition_rate_distance",
    "m_repetition_run_lengths_token_use",
    "m_repetition_rate_token_use",
    "m_repetition_run_lengths_token_use_adjacent",
    "m_repetition_rate_token_use_adjacent",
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


def _repetition_run_lengths(values: list[object]) -> list[int]:
    """Return run lengths >=2 for one sequence under adjacent-equality definition."""
    if not values:
        return []
    out: list[int] = []
    run_length = 1
    for i in range(1, len(values)):
        if values[i] == values[i - 1]:
            run_length += 1
        else:
            if run_length >= 2:
                out.append(int(run_length))
            run_length = 1
    if run_length >= 2:
        out.append(int(run_length))
    return out


def _repetition_rate(values: list[object]) -> float:
    """Return repetition-rate as sum(run_lengths(values)) divided by len(values)."""
    if not values:
        return 0.0
    return float(sum(_repetition_run_lengths(values)) / len(values))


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
    """Validate repetition family values against explicit sequence formulas."""
    ctx = _feature_context()
    state = _state_with_history(seed=141, steps=9)

    blocksizes = [int(x) for x in ctx.resolve(state, "m_blocksizes")]
    dirs = [int(x) for x in ctx.resolve(state, "m_move_dirs")]
    dists = [int(x) for x in ctx.resolve(state, "m_move_distances")]
    sources = [int(x) for x in ctx.resolve(state, "m_sources")]
    destinations = [int(x) for x in ctx.resolve(state, "m_destinations")]
    token_sets = [set(entry) for entry in ctx.resolve(state, "m_move_tokens_sets")]
    afters = ctx.resolve(state, "m_move_afters")

    token_use = [1 if (token_sets[i - 1] & token_sets[i]) else 0 for i in range(1, len(token_sets))]
    token_use_adjacent: list[int] = []
    n = min(len(afters), len(destinations), len(blocksizes), len(token_sets))
    for i in range(1, n):
        prev_after = afters[i - 1]
        prev_dst = int(destinations[i - 1])
        prev_size = int(blocksizes[i - 1])
        neighbors = set()
        left_idx = prev_dst - 1
        right_idx = prev_dst + prev_size
        if left_idx >= 0:
            neighbors.add(prev_after[left_idx])
        if right_idx < len(prev_after):
            neighbors.add(prev_after[right_idx])
        token_use_adjacent.append(1 if (neighbors & token_sets[i]) else 0)

    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_blocksize")] == _repetition_run_lengths(blocksizes)
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_blocksize")), _repetition_rate(blocksizes), rel_tol=1e-9, abs_tol=1e-9)

    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_direction")] == _repetition_run_lengths(dirs)
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_direction")), _repetition_rate(dirs), rel_tol=1e-9, abs_tol=1e-9)

    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_distance")] == _repetition_run_lengths(dists)
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_distance")), _repetition_rate(dists), rel_tol=1e-9, abs_tol=1e-9)

    expected_token_use_runs = _transition_one_runs_as_move_runs(token_use)
    expected_token_use_rate = float(sum(expected_token_use_runs) / len(token_sets)) if token_sets else 0.0
    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_token_use")] == expected_token_use_runs
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_token_use")), expected_token_use_rate, rel_tol=1e-9, abs_tol=1e-9)

    expected_token_use_adjacent_runs = _transition_one_runs_as_move_runs(token_use_adjacent)
    expected_token_use_adjacent_rate = float(sum(expected_token_use_adjacent_runs) / len(token_sets)) if token_sets else 0.0
    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_token_use_adjacent")] == expected_token_use_adjacent_runs
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_token_use_adjacent")), expected_token_use_adjacent_rate, rel_tol=1e-9, abs_tol=1e-9)

    destination_pairs = [(destinations[i], blocksizes[i]) for i in range(min(len(destinations), len(blocksizes)))]
    source_pairs = [(sources[i], blocksizes[i]) for i in range(min(len(sources), len(blocksizes)))]
    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_destination")] == _repetition_run_lengths(destination_pairs)
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_destination")), _repetition_rate(destination_pairs), rel_tol=1e-9, abs_tol=1e-9)

    assert [int(x) for x in ctx.resolve(state, "m_repetition_run_lengths_source")] == _repetition_run_lengths(source_pairs)
    assert math.isclose(float(ctx.resolve(state, "m_repetition_rate_source")), _repetition_rate(source_pairs), rel_tol=1e-9, abs_tol=1e-9)


def test_m_repetition_features_are_mirror_invariant() -> None:
    """Validate repetition family remains invariant under global mirroring."""
    engine = _feature_engine()
    state = _state_with_history(seed=143, steps=9)
    mirrored = _mirror_state_with_history(state)
    left = engine.eval_many(state, MIRROR_INVARIANT_REPETITION_FEATURES)
    right = engine.eval_many(mirrored, MIRROR_INVARIANT_REPETITION_FEATURES)

    for feature_id in MIRROR_INVARIANT_REPETITION_FEATURES:
        value_left = left[feature_id]
        value_right = right[feature_id]
        if isinstance(value_left, list):
            assert [int(x) for x in value_right] == [int(x) for x in value_left]
        else:
            assert math.isclose(float(value_right), float(value_left), rel_tol=1e-9, abs_tol=1e-9)


def test_m_repetition_register_dependencies_are_consistent() -> None:
    """Validate repetition family dependencies and layers in canonical register metadata."""
    metadata = load_feature_metadata()
    assert tuple(metadata["m_repetition_run_lengths_blocksize"].deps) == ("m_blocksizes",)
    assert tuple(metadata["m_repetition_rate_blocksize"].deps) == ("m_repetition_run_lengths_blocksize", "m_blocksizes")
    assert tuple(metadata["m_repetition_run_lengths_direction"].deps) == ("m_move_dirs",)
    assert tuple(metadata["m_repetition_rate_direction"].deps) == ("m_repetition_run_lengths_direction", "m_move_dirs")
    assert tuple(metadata["m_repetition_run_lengths_distance"].deps) == ("m_move_distances",)
    assert tuple(metadata["m_repetition_rate_distance"].deps) == ("m_repetition_run_lengths_distance", "m_move_distances")
    assert tuple(metadata["m_repetition_run_lengths_token_use"].deps) == ("m_move_tokens_sets",)
    assert tuple(metadata["m_repetition_rate_token_use"].deps) == ("m_repetition_run_lengths_token_use", "m_move_tokens_sets")
    assert tuple(metadata["m_repetition_run_lengths_token_use_adjacent"].deps) == ("m_move_afters", "m_destinations", "m_blocksizes", "m_move_tokens_sets")
    assert tuple(metadata["m_repetition_rate_token_use_adjacent"].deps) == (
        "m_repetition_run_lengths_token_use_adjacent",
        "m_move_afters",
        "m_destinations",
        "m_blocksizes",
        "m_move_tokens_sets",
    )
    assert tuple(metadata["m_repetition_run_lengths_destination"].deps) == ("m_destinations", "m_blocksizes")
    assert tuple(metadata["m_repetition_rate_destination"].deps) == ("m_repetition_run_lengths_destination", "m_destinations", "m_blocksizes")
    assert tuple(metadata["m_repetition_run_lengths_source"].deps) == ("m_sources", "m_blocksizes")
    assert tuple(metadata["m_repetition_rate_source"].deps) == ("m_repetition_run_lengths_source", "m_sources", "m_blocksizes")

    for feature_id in REPETITION_FEATURES:
        assert metadata[feature_id].layer == "structure"
    assert str(metadata["m_repetition_run_lengths_destination"].symmetry_class) == "invariant"
    assert str(metadata["m_repetition_rate_destination"].symmetry_class) == "invariant"
    assert str(metadata["m_repetition_run_lengths_source"].symmetry_class) == "invariant"
    assert str(metadata["m_repetition_rate_source"].symmetry_class) == "invariant"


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
