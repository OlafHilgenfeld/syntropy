import hashlib
import json
import math
import random

from core import mechanics as M
from core import rules
from core.mirror import mirror_move, mirror_seq
from core.policy_canonicalization import canonicalize
from core.state_model import Deck, GameState, Move
from features import (
    ALL_FEATURES,
    FeatureEngine,
    FeatureRegistry,
    feature_ids,
    load_feature_metadata,
    register_feature_list,
)
from policies import PolicyContext, RandomPolicy


def _public_metadata() -> dict[str, object]:
    """Return metadata entries for public (non-internal) features only."""
    global _PUBLIC_METADATA_CACHE
    if _PUBLIC_METADATA_CACHE is None:
        metadata = load_feature_metadata()
        _PUBLIC_METADATA_CACHE = {fid: spec for fid, spec in metadata.items() if not bool(spec.internal_only)}
    return _PUBLIC_METADATA_CACHE


_PUBLIC_METADATA_CACHE: dict[str, object] | None = None
CANONICAL_INPUT_FEATURES = {"a_dist_to_perfect", "a_is_perfect", "a_rank_displacement_sum"}


def iter_feature_names() -> list[str]:
    """Return a stable sorted list of public registered feature names."""
    public_ids = set(_public_metadata().keys())
    return sorted(str(fid) for fid in feature_ids(ALL_FEATURES) if str(fid) in public_ids)


def expected_mirror_property(feature_name: str) -> str:
    """Return symmetry_class from canonical metadata for one public feature identifier."""
    metadata = _public_metadata()
    fid = str(feature_name)
    if fid not in metadata:
        raise AssertionError(f"Missing public metadata entry for feature {fid!r}")
    return str(metadata[fid].symmetry_class)


def state_from_seed(seed: int) -> GameState:
    """Create a deterministic initial game state for one seed via the canonical generator."""
    deck = Deck.standard(rules.RULES_STD)
    return GameState.new_hand(deck, rules=rules.RULES_STD, cards=10, seed=int(seed))


def mirror_state(state: GameState) -> GameState:
    """Return the mirrored state with mirrored sequence and preserved metadata fields."""
    return GameState.from_hand(mirror_seq(state.seq), rules=state.rules, seed=state.seed)


def _feature_engine() -> FeatureEngine:
    """Return a feature engine initialized with the canonical registry of all features."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureEngine(registry)


def _state_id(seq: tuple[tuple[int, int], ...]) -> str:
    """Return a stable sequence hash identifier for compact failure reporting."""
    payload = json.dumps([[int(t[0]), int(t[1])] for t in seq], separators=(",", ":"))
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def _is_numeric(value: object) -> bool:
    """Return whether one value can be treated as finite numeric for tolerant comparison."""
    try:
        converted = float(value)
    except (TypeError, ValueError):
        return False
    return bool(math.isfinite(converted))


def _mirror_property_holds(prop: str, left: object, right: object) -> tuple[bool, float | None]:
    """Return whether one mirror property holds for a pair of values plus residual when numeric."""
    if str(prop) == "invariant":
        if _is_numeric(left) and _is_numeric(right):
            l = float(left)
            r = float(right)
            residual = float(l - r)
            return bool(math.isclose(l, r, rel_tol=1e-9, abs_tol=1e-9)), residual
        return bool(left == right), None

    if str(prop) == "antisymmetric":
        if _is_numeric(left) and _is_numeric(right):
            l = float(left)
            r = float(right)
            residual = float(l + r)
            return bool(math.isclose(l, -r, rel_tol=1e-9, abs_tol=1e-9)), residual
        if isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)):
            return bool(_equivariant_sign_only_value(left) == right), None
        return False, None

    if str(prop) == "equivariant_reverse":
        return bool(_equivariant_reverse_value(left) == right), None
    if str(prop) == "equivariant_sign_reverse":
        return bool(
            _equivariant_sign_reverse_value(left) == right
            or _equivariant_sign_only_value(left) == right
        ), None

    raise AssertionError(f"Unknown mirror property: {prop!r}")


def _is_token_tuple(value: object) -> bool:
    """Return whether a tuple value should be treated as one atomic token pair."""
    return (
        isinstance(value, tuple)
        and len(value) == 2
        and isinstance(value[0], int)
        and isinstance(value[1], int)
    )


def _mirror_scalar(value: object) -> object:
    """Return mirrored scalar counterpart for directional labels and leave other scalars unchanged."""
    if value == "up":
        return "down"
    if value == "down":
        return "up"
    return value


def _equivariant_reverse_value(value: object) -> object:
    """Return the expected mirror image for reverse-equivariant feature values."""
    if isinstance(value, list):
        return [_equivariant_reverse_value(v) for v in reversed(value)]
    if isinstance(value, tuple):
        if _is_token_tuple(value):
            return value
        return tuple(_equivariant_reverse_value(v) for v in reversed(value))
    return _mirror_scalar(value)


def _equivariant_sign_reverse_value(value: object) -> object:
    """Return the expected mirror image for sign-reverse-equivariant feature values."""
    if isinstance(value, list):
        return [_equivariant_sign_reverse_value(v) for v in reversed(value)]
    if isinstance(value, tuple):
        if _is_token_tuple(value):
            return value
        return tuple(_equivariant_sign_reverse_value(v) for v in reversed(value))
    if isinstance(value, (int, float)):
        return -value
    return _mirror_scalar(value)


def _equivariant_sign_only_value(value: object) -> object:
    """Return the expected mirror image for sign-only-equivariant sequence representations."""
    if isinstance(value, list):
        return [_equivariant_sign_only_value(v) for v in value]
    if isinstance(value, tuple):
        if _is_token_tuple(value):
            return value
        return tuple(_equivariant_sign_only_value(v) for v in value)
    if isinstance(value, (int, float)):
        return -value
    return _mirror_scalar(value)


def _canonicalize_numeric_sequence(values: list[int] | tuple[int, ...]) -> tuple[int, ...]:
    """Return lexicographically canonical orientation for a one-dimensional integer sequence."""
    seq = tuple(int(v) for v in values)
    rev = tuple(reversed(seq))
    return seq if seq <= rev else rev


def _dist_signature(state: GameState, engine: FeatureEngine) -> tuple[int, int, int, int]:
    """Return canonicalized solved-distance signature components used by distance features."""
    values = engine.eval_many(
        state,
        [
            "a_segment_inconsistencies",
            "a_num_color_segments",
            "a_num_colors",
            "a_num_monotonic_segments",
        ],
    )
    incs = values["a_segment_inconsistencies"]
    if isinstance(incs, list):
        canonical_incs = _canonicalize_numeric_sequence(incs)
    elif isinstance(incs, tuple):
        canonical_incs = _canonicalize_numeric_sequence(incs)
    else:
        raise AssertionError("a_segment_inconsistencies must be a list[int] or tuple[int, ...].")
    return (
        int(sum(canonical_incs)),
        int(values["a_num_color_segments"]),
        int(values["a_num_colors"]),
        int(values["a_num_monotonic_segments"]),
    )


def _commit_move(state: GameState, move: dict[str, int]) -> None:
    """Apply one legal move dictionary to state and append normalized move metadata."""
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


def _state_with_history(seed: int, steps: int) -> GameState:
    """Return one deterministic rollout state with committed move history after fixed random steps."""
    state = state_from_seed(seed)
    rng = random.Random(int(seed) + 17)
    policy = RandomPolicy()
    context = PolicyContext(max_steps=int(steps))
    for _ in range(int(steps)):
        legal = state.legal_moves()
        if not legal:
            break
        selected = policy.select_move(state=state, legal_moves=legal, rng=rng, context=context)
        if selected is None:
            break
        _commit_move(state, selected)
    return state


def _mirror_state_with_history(state: GameState) -> GameState:
    """Return mirrored replay state by mirroring each committed move in sequence order."""
    if not state.move_history:
        return mirror_state(state)
    initial = state.move_history[0].before
    mirrored = GameState.from_hand(mirror_seq(initial), rules=state.rules, seed=state.seed)
    for move in state.move_history:
        mirrored_move = mirror_move(move, n=len(move.before))
        assert isinstance(mirrored_move, Move)
        mirrored.commit(mirrored_move.after, move=mirrored_move)
    return mirrored


def _first_mirror_property_failure(
    seeds: range,
    left_state_fn: object,
    right_state_fn: object,
) -> dict[str, object] | None:
    """Return the first mirror-property failure payload for all features across seeded states."""
    engine = _feature_engine()
    names = iter_feature_names()
    for seed in seeds:
        left = left_state_fn(int(seed))
        right = right_state_fn(left)
        left_values = engine.eval_many(left, names)
        right_values = engine.eval_many(right, names)
        left_canonical, _ = canonicalize(left)
        right_canonical, _ = canonicalize(right)
        canonical_left_values = engine.eval_many(left_canonical, sorted(CANONICAL_INPUT_FEATURES))
        canonical_right_values = engine.eval_many(right_canonical, sorted(CANONICAL_INPUT_FEATURES))
        for feature_name in names:
            prop = expected_mirror_property(feature_name)
            v_left = left_values[feature_name]
            v_right = right_values[feature_name]
            if feature_name in CANONICAL_INPUT_FEATURES:
                v_left = canonical_left_values[feature_name]
                v_right = canonical_right_values[feature_name]
            ok, residual = _mirror_property_holds(prop=prop, left=v_left, right=v_right)
            if not ok:
                return {
                    "seed": int(seed),
                    "state_id": _state_id(tuple(left.seq)),
                    "feature_name": feature_name,
                    "property": prop,
                    "value_left": v_left,
                    "value_right": v_right,
                    "residual": residual,
                }
    return None


def test_all_features_mirror_properties_on_initial_states() -> None:
    """Validate all registered features against expected mirror properties on deterministic initial states."""
    failure = _first_mirror_property_failure(
        seeds=range(100),
        left_state_fn=lambda seed: state_from_seed(seed),
        right_state_fn=lambda state: mirror_state(state),
    )
    assert failure is None, failure


def test_all_features_mirror_properties_on_rollout_states() -> None:
    """Validate declared non-invariant mirror properties on short rollout states with move history."""
    engine = _feature_engine()
    names = [name for name in iter_feature_names() if expected_mirror_property(name) != "invariant"]
    for seed in range(60):
        left = _state_with_history(seed=seed, steps=6)
        right = _mirror_state_with_history(left)
        left_values = engine.eval_many(left, names)
        right_values = engine.eval_many(right, names)
        for feature_name in names:
            prop = expected_mirror_property(feature_name)
            ok, residual = _mirror_property_holds(prop, left_values[feature_name], right_values[feature_name])
            assert ok, {
                "seed": int(seed),
                "state_id": _state_id(tuple(left.seq)),
                "feature_name": feature_name,
                "property": prop,
                "value_left": left_values[feature_name],
                "value_right": right_values[feature_name],
                "residual": residual,
            }


def test_m_net_displacement_is_antisymmetric_on_rollout_states() -> None:
    """Validate m_net_displacement antisymmetry explicitly on mirrored rollout-state pairs."""
    engine = _feature_engine()
    for seed in range(80):
        left = _state_with_history(seed=seed, steps=8)
        right = _mirror_state_with_history(left)
        left_value = engine.eval_many(left, ["m_net_displacement"])["m_net_displacement"]
        right_value = engine.eval_many(right, ["m_net_displacement"])["m_net_displacement"]
        ok, residual = _mirror_property_holds("antisymmetric", left_value, right_value)
        assert ok, {
            "seed": int(seed),
            "state_id": _state_id(tuple(left.seq)),
            "feature_name": "m_net_displacement",
            "property": "antisymmetric",
            "value_left": left_value,
            "value_right": right_value,
            "residual": residual,
        }


def test_a_block_list_features_are_reverse_equivariant() -> None:
    """Validate explicit reverse-equivariant behavior for a_segment_classes and a_segment_colors."""
    engine = _feature_engine()
    for seed in range(100):
        left = state_from_seed(seed)
        right = mirror_state(left)
        values_left = engine.eval_many(left, ["a_segment_classes", "a_segment_colors"])
        values_right = engine.eval_many(right, ["a_segment_classes", "a_segment_colors"])
        assert _equivariant_reverse_value(values_left["a_segment_classes"]) == values_right["a_segment_classes"]
        assert _equivariant_reverse_value(values_left["a_segment_colors"]) == values_right["a_segment_colors"]


def test_dist_features_are_mirror_invariant_with_canonical_signature() -> None:
    """Validate a_dist_to_solved and a_dist_to_perfect stay mirror invariant with canonicalized inputs."""
    engine = _feature_engine()
    for seed in range(100):
        left = state_from_seed(seed)
        right = mirror_state(left)
        assert _dist_signature(left, engine) == _dist_signature(right, engine)
        left_canonical, _ = canonicalize(left)
        right_canonical, _ = canonicalize(right)
        dist_left = engine.eval_many(left_canonical, ["a_dist_to_solved", "a_dist_to_perfect", "a_rank_displacement_sum"])
        dist_right = engine.eval_many(right_canonical, ["a_dist_to_solved", "a_dist_to_perfect", "a_rank_displacement_sum"])
        assert int(dist_left["a_dist_to_solved"]) == int(dist_right["a_dist_to_solved"])
        assert int(dist_left["a_dist_to_perfect"]) == int(dist_right["a_dist_to_perfect"])
        assert int(dist_left["a_rank_displacement_sum"]) == int(dist_right["a_rank_displacement_sum"])
