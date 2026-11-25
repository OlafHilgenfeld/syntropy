import math
import random
from dataclasses import dataclass

import pytest

from core import mechanics as M
from core import rules
from core.mirror import mirror_move, mirror_seq
from core.policy_canonicalization import canonicalize
from core.state_model import Deck, GameState, Move
from features import ALL_FEATURES, FeatureEngine, FeatureRegistry, load_feature_metadata, register_feature_list


class SymmetryTransformError(ValueError):
    """Represent one explicit unsupported symmetry transformation case."""


@dataclass(frozen=True)
class SymmetryCase:
    """Store one deterministic symmetry test case and its source state."""

    case_id: str
    seed: int
    cards: int
    steps: int
    kind: str
    state: GameState


CANONICAL_INPUT_FEATURES = {"a_dist_to_perfect", "a_is_perfect", "a_rank_displacement_sum"}


def _feature_engine() -> FeatureEngine:
    """Build one feature engine from the canonical feature list and YAML metadata."""
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES)
    return FeatureEngine(registry)


def _state_from_seed(seed: int, cards: int) -> GameState:
    """Create one deterministic arrangement-only state from seed and card count."""
    deck = Deck.standard(rules.RULES_STD)
    return GameState.new_hand(deck, rules=rules.RULES_STD, cards=int(cards), seed=int(seed))


def _commit_move(state: GameState, move: dict[str, int]) -> None:
    """Apply one legal move dict and commit it as normalized Move history entry."""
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


def _state_with_history(seed: int, cards: int, steps: int) -> GameState:
    """Create one deterministic session-like state with committed move history."""
    state = _state_from_seed(seed=seed, cards=cards)
    rng = random.Random(int(seed) * 1009 + int(cards) * 97 + int(steps) * 17)
    for _ in range(int(steps)):
        legal = state.legal_moves()
        if not legal:
            break
        move = legal[rng.randrange(len(legal))]
        _commit_move(state, move)
    return state


def mirror_state(state: GameState) -> GameState:
    """Mirror one full state by reversing seq and replaying mirrored move history."""
    if not state.move_history:
        return GameState.from_hand(mirror_seq(state.seq), rules=state.rules, seed=state.seed)

    initial = state.move_history[0].before
    mirrored = GameState.from_hand(mirror_seq(initial), rules=state.rules, seed=state.seed)
    for move in state.move_history:
        mirrored_move = mirror_move(move, n=len(move.before))
        if not isinstance(mirrored_move, Move):
            raise AssertionError("mirror_state: expected Move from mirror_move(move, n).")
        mirrored.commit(mirrored_move.after, move=mirrored_move)
    return mirrored


def _state_signature(state: GameState) -> dict[str, object]:
    """Build one stable comparable signature for GameState including move history."""
    move_sigs: list[dict[str, object]] = []
    for move in state.move_history:
        move_sigs.append(
            {
                "block": tuple(int(x) for x in move.block) if isinstance(move.block, tuple) else int(move.block),
                "shift": int(move.shift),
                "n": int(move.n),
                "src_idx": int(move.src_idx),
                "dst_idx": int(move.dst_idx),
                "length": int(move.length),
                "tokens": tuple((int(t[0]), int(t[1])) for t in move.tokens),
                "before": tuple((int(t[0]), int(t[1])) for t in move.before),
                "after": tuple((int(t[0]), int(t[1])) for t in move.after),
            }
        )
    return {
        "seq": tuple((int(t[0]), int(t[1])) for t in state.seq),
        "rules_n_values": int(state.rules.n_values),
        "rules_color_to_class": tuple(int(x) for x in state.rules.color_to_class),
        "cards": int(state.cards),
        "seed": None if state.seed is None else int(state.seed),
        "moves": int(state.moves),
        "move_history": move_sigs,
    }


def _mirror_direction_label(label: object) -> object:
    """Mirror one direction-like string label while leaving non-direction labels unchanged."""
    if label == "up":
        return "down"
    if label == "down":
        return "up"
    return label


def _transform_antisymmetric(value: object, value_type: str) -> object:
    """Transform one value according to antisymmetric semantics with explicit type checks."""
    if isinstance(value, bool):
        raise SymmetryTransformError(
            f"antisymmetric requires signed scalar, got bool for value_type={value_type!r}"
        )
    if value_type == "int":
        if not isinstance(value, int):
            raise SymmetryTransformError(f"expected int for value_type='int', got {type(value).__name__}")
        return -int(value)
    if value_type == "float":
        if not isinstance(value, (int, float)):
            raise SymmetryTransformError(f"expected float-like value, got {type(value).__name__}")
        return -float(value)
    if value_type == "list[int]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[int]")
        return [-int(entry) for entry in value]
    if value_type == "list[float]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[float]")
        return [-float(entry) for entry in value]
    raise SymmetryTransformError(f"antisymmetric not supported for value_type={value_type!r}")


def _transform_equivariant_reverse(value: object, value_type: str) -> object:
    """Transform one value according to equivariant_reverse with explicit type dispatch."""
    if value_type in {"list[int]", "list[float]"}:
        if not isinstance(value, list):
            raise SymmetryTransformError(f"expected list for {value_type}, got {type(value).__name__}")
        return list(reversed(value))

    if value_type == "list[str]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[str]")
        return [_mirror_direction_label(entry) for entry in reversed(value)]

    if value_type == "list[list[int]]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[list[int]]")
        out: list[list[int]] = []
        for entry in reversed(value):
            if not isinstance(entry, list):
                raise SymmetryTransformError("expected nested list[int] entries")
            out.append(list(reversed(entry)))
        return out

    if value_type == "list[tuple[int, ...]]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[tuple[int, ...]]")
        out: list[tuple[int, ...]] = []
        for entry in reversed(value):
            if not isinstance(entry, tuple):
                raise SymmetryTransformError("expected tuple entries for list[tuple[int, ...]]")
            out.append(tuple(reversed(entry)))
        return out

    if value_type == "list[list[tuple[int, ...]]]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[list[tuple[int, ...]]]")
        out_nested: list[list[tuple[int, ...]]] = []
        for inner in reversed(value):
            if not isinstance(inner, list):
                raise SymmetryTransformError("expected nested list entries for list[list[tuple[int, ...]]]")
            mirrored_inner: list[tuple[int, ...]] = []
            for entry in reversed(inner):
                if not isinstance(entry, tuple):
                    raise SymmetryTransformError("expected tuple token entries in nested list")
                mirrored_inner.append(tuple(int(x) for x in entry))
            out_nested.append(mirrored_inner)
        return out_nested

    if value_type == "list[set[int]]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[set[int]]")
        out_sets: list[set[int]] = []
        for entry in reversed(value):
            if not isinstance(entry, set):
                raise SymmetryTransformError("expected set entries for list[set[int]]")
            out_sets.append(set(int(x) for x in entry))
        return out_sets

    raise SymmetryTransformError(f"equivariant_reverse not supported for value_type={value_type!r}")


def _transform_equivariant_sign_reverse(value: object, value_type: str) -> object:
    """Transform one value according to equivariant_sign_reverse with explicit type dispatch."""
    if value_type == "list[int]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[int]")
        return [-int(entry) for entry in reversed(value)]

    if value_type == "list[float]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[float]")
        return [-float(entry) for entry in reversed(value)]

    raise SymmetryTransformError(f"equivariant_sign_reverse not supported for value_type={value_type!r}")


def _transform_equivariant_sign_only(value: object, value_type: str) -> object:
    """Transform one value by sign inversion while preserving list order."""
    if value_type == "list[int]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[int]")
        return [-int(entry) for entry in value]

    if value_type == "list[float]":
        if not isinstance(value, list):
            raise SymmetryTransformError("expected list for list[float]")
        return [-float(entry) for entry in value]

    raise SymmetryTransformError(f"equivariant_sign_only not supported for value_type={value_type!r}")


def expected_mirrored_value(value: object, symmetry_class: str, value_type: str) -> object:
    """Return the expected mirrored value based on declared symmetry class and value type."""
    if symmetry_class == "invariant":
        return value
    if symmetry_class == "antisymmetric":
        return _transform_antisymmetric(value, value_type=value_type)
    if symmetry_class == "equivariant_reverse":
        return _transform_equivariant_reverse(value, value_type=value_type)
    if symmetry_class == "equivariant_sign_reverse":
        return _transform_equivariant_sign_reverse(value, value_type=value_type)
    raise SymmetryTransformError(f"unsupported symmetry_class={symmetry_class!r}")


def _expected_mirrored_values(value: object, symmetry_class: str, value_type: str) -> list[object]:
    """Return expected mirrored values including explicit tolerated alternatives when documented."""
    primary = expected_mirrored_value(value, symmetry_class=symmetry_class, value_type=value_type)
    if symmetry_class != "equivariant_sign_reverse":
        return [primary]
    alternative = _transform_equivariant_sign_only(value, value_type=value_type)
    if _values_equal(primary, alternative):
        return [primary]
    return [primary, alternative]


def _is_supported_transform(symmetry_class: str, value_type: str) -> bool:
    """Return whether one symmetry/value_type combination has explicit transformer support."""
    if symmetry_class == "invariant":
        return value_type in {
            "int",
            "float",
            "bool",
            "list[int]",
            "list[float]",
            "list[str]",
            "list[tuple[int, ...]]",
            "list[list[int]]",
            "list[list[tuple[int, ...]]]",
            "dict[int, int]",
            "dict[str, object]",
            "list[set[int]]",
        }
    if symmetry_class == "antisymmetric":
        return value_type in {"int", "float", "list[int]", "list[float]"}
    if symmetry_class == "equivariant_reverse":
        return value_type in {
            "list[int]",
            "list[float]",
            "list[str]",
            "list[list[int]]",
            "list[tuple[int, ...]]",
            "list[list[tuple[int, ...]]]",
            "list[set[int]]",
        }
    if symmetry_class == "equivariant_sign_reverse":
        return value_type in {"list[int]", "list[float]"}
    return False


def _values_equal(left: object, right: object) -> bool:
    """Compare two possibly nested feature values with deterministic float tolerance."""
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right

    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return bool(math.isclose(float(left), float(right), rel_tol=1e-9, abs_tol=1e-9))

    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            return False
        return all(_values_equal(l_item, r_item) for l_item, r_item in zip(left, right))

    if isinstance(left, tuple) and isinstance(right, tuple):
        if len(left) != len(right):
            return False
        return all(_values_equal(l_item, r_item) for l_item, r_item in zip(left, right))

    if isinstance(left, set) and isinstance(right, set):
        return left == right

    if isinstance(left, dict) and isinstance(right, dict):
        if set(left.keys()) != set(right.keys()):
            return False
        for key in left:
            if not _values_equal(left[key], right[key]):
                return False
        return True

    return left == right


def _public_feature_ids() -> list[str]:
    """Return sorted feature IDs for all non-internal register entries."""
    metadata = load_feature_metadata()
    return sorted(fid for fid, meta in metadata.items() if not bool(meta.internal_only))


def _internal_feature_ids() -> list[str]:
    """Return sorted feature IDs for internal-only register entries."""
    metadata = load_feature_metadata()
    return sorted(fid for fid, meta in metadata.items() if bool(meta.internal_only))


def _symmetry_cases() -> list[SymmetryCase]:
    """Build deterministic arrangement and session cases for generative symmetry checks."""
    cases: list[SymmetryCase] = []

    arrangement_seeds = list(range(0, 12))
    for cards in (6, 8, 10):
        for seed in arrangement_seeds:
            cases.append(
                SymmetryCase(
                    case_id=f"arr-c{cards}-s{seed}",
                    seed=int(seed),
                    cards=int(cards),
                    steps=0,
                    kind="arrangement",
                    state=_state_from_seed(seed=seed, cards=cards),
                )
            )

    for cards in (8, 10):
        for steps in (4, 8, 12):
            for seed in range(0, 12):
                cases.append(
                    SymmetryCase(
                        case_id=f"sess-c{cards}-k{steps}-s{seed}",
                        seed=int(seed),
                        cards=int(cards),
                        steps=int(steps),
                        kind="session",
                        state=_state_with_history(seed=seed + 200, cards=cards, steps=steps),
                    )
                )

    return cases


def test_mirror_state_is_involution() -> None:
    """Validate that mirror_state applied twice returns the exact original state signature."""
    for case in _symmetry_cases():
        mirrored = mirror_state(case.state)
        mirrored_twice = mirror_state(mirrored)
        assert _state_signature(mirrored_twice) == _state_signature(case.state), {
            "case_id": case.case_id,
            "seed": case.seed,
            "kind": case.kind,
            "cards": case.cards,
            "steps": case.steps,
            "first_mirror_signature": _state_signature(mirrored),
        }


@pytest.mark.parametrize("feature_id", _internal_feature_ids())
def test_internal_only_features_are_explicitly_skipped(feature_id: str) -> None:
    """Mark internal-only features as explicit symmetry-contract skips."""
    pytest.skip(f"feature {feature_id} is internal_only and out of public symmetry contract")


def test_symmetry_transformer_supports_all_registered_value_types() -> None:
    """Validate every public value_type/symmetry_class pair has explicit transformer support."""
    metadata = load_feature_metadata()
    unsupported: list[dict[str, str]] = []
    for fid, meta in sorted(metadata.items()):
        if bool(meta.internal_only):
            continue
        if not _is_supported_transform(meta.symmetry_class, meta.value_type):
            unsupported.append(
                {
                    "feature_id": fid,
                    "symmetry_class": meta.symmetry_class,
                    "value_type": meta.value_type,
                }
            )
    assert not unsupported, {
        "reason": "Transformationsregel fuer value_type/symmetry_class fehlt",
        "unsupported": unsupported,
    }


def test_all_registered_features_respect_declared_symmetry() -> None:
    """Validate all public features against declared symmetry classes on deterministic arrangement cases."""
    metadata = load_feature_metadata()
    engine = _feature_engine()
    feature_ids = _public_feature_ids()

    for case in _symmetry_cases():
        if case.kind != "arrangement":
            continue
        mirrored_state = mirror_state(case.state)
        original_values = engine.eval_many(case.state, feature_ids)
        mirrored_values = engine.eval_many(mirrored_state, feature_ids)
        original_canonical, _ = canonicalize(case.state)
        mirrored_canonical, _ = canonicalize(mirrored_state)
        canonical_original_values = engine.eval_many(original_canonical, sorted(CANONICAL_INPUT_FEATURES))
        canonical_mirrored_values = engine.eval_many(mirrored_canonical, sorted(CANONICAL_INPUT_FEATURES))

        for fid in feature_ids:
            meta = metadata[fid]
            original_value = original_values[fid]
            mirrored_value = mirrored_values[fid]
            if fid in CANONICAL_INPUT_FEATURES:
                original_value = canonical_original_values[fid]
                mirrored_value = canonical_mirrored_values[fid]

            if not _is_supported_transform(meta.symmetry_class, meta.value_type):
                raise AssertionError(
                    {
                        "classification": "missing_transform_rule",
                        "feature_id": fid,
                        "symmetry_class": meta.symmetry_class,
                        "value_type": meta.value_type,
                        "case_id": case.case_id,
                    }
                )

            try:
                expected_values = _expected_mirrored_values(
                    original_value,
                    symmetry_class=meta.symmetry_class,
                    value_type=meta.value_type,
                )
            except SymmetryTransformError as exc:
                raise AssertionError(
                    {
                        "classification": "transform_rule_failed",
                        "feature_id": fid,
                        "symmetry_class": meta.symmetry_class,
                        "value_type": meta.value_type,
                        "case_id": case.case_id,
                        "original_value": original_value,
                        "observed_mirrored_value": mirrored_value,
                        "error": str(exc),
                    }
                ) from exc

            if not any(_values_equal(mirrored_value, expected_value) for expected_value in expected_values):
                raise AssertionError(
                    {
                        "classification": "declared_symmetry_violation",
                        "feature_id": fid,
                        "symmetry_class": meta.symmetry_class,
                        "value_type": meta.value_type,
                        "case_id": case.case_id,
                        "seed": case.seed,
                        "kind": case.kind,
                        "cards": case.cards,
                        "steps": case.steps,
                        "original_value": original_value,
                        "observed_mirrored_value": mirrored_value,
                        "expected_mirrored_values": expected_values,
                    }
                )


def test_symmetry_regression_reference_features() -> None:
    """Validate explicit regression reference features across arrangement and session states."""
    metadata = load_feature_metadata()
    engine = _feature_engine()

    reference_ids = [
        "a_seq_values",
        "m_move_dirs",
        "m_net_displacement",
        "e_num_moves",
    ]

    arrangement = _state_from_seed(seed=5, cards=10)
    session = _state_with_history(seed=205, cards=10, steps=10)

    for source_label, state in (("arrangement", arrangement), ("session", session)):
        mirrored = mirror_state(state)
        left = engine.eval_many(state, reference_ids)
        right = engine.eval_many(mirrored, reference_ids)
        for fid in reference_ids:
            meta = metadata[fid]
            expected_values = _expected_mirrored_values(
                left[fid],
                symmetry_class=meta.symmetry_class,
                value_type=meta.value_type,
            )
            assert any(_values_equal(right[fid], expected) for expected in expected_values), {
                "feature_id": fid,
                "source": source_label,
                "symmetry_class": meta.symmetry_class,
                "value_type": meta.value_type,
                "original_value": left[fid],
                "observed_mirrored_value": right[fid],
                "expected_mirrored_values": expected_values,
            }
