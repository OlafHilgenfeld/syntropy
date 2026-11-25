import random
import math

from core import state_model as C
from policies.fast_numpy.move_basis import (
    build_fastpath_move_basis,
    build_fastpath_move_metadata,
    build_fastpath_next_state_matrix,
)

from .canonical_wrapper import CanonicalPolicyWrapper
from .policy import Policy, PolicyContext, uniform_choose
from .utils import eval_feature_value, get_feature_engine, select_min_lexicographic, top_candidates_by_fraction


def _mode_key(feature_value: float, mode: str) -> float:
    """Convert one raw feature value into a minimization key for min or max mode."""
    normalized_mode = str(mode).lower()
    if normalized_mode == "min":
        return float(feature_value)
    if normalized_mode == "max":
        return float(-feature_value)
    raise ValueError(f"Unsupported mode: {mode!r}")


def _float_is_close(left: float, right: float) -> bool:
    """Return whether two finite feature values match under deterministic tolerance."""
    if not (math.isfinite(float(left)) and math.isfinite(float(right))):
        return float(left) == float(right)
    return bool(math.isclose(float(left), float(right), rel_tol=1e-12, abs_tol=1e-12))


def _to_float_or_inf(value: object) -> float:
    """Return a finite float value or +inf for invalid feature outputs."""
    try:
        converted = float(value)
    except (TypeError, ValueError):
        return float("inf")
    if converted != converted:
        return float("inf")
    return float(converted)


def _move_from_fastpath_result(
    state_canonical: C.GameState,
    move: dict[str, int],
    next_seq: tuple[tuple[int, int], ...],
) -> C.Move:
    """Build one canonical Move object from FastPath metadata and next-state output."""
    src_idx = int(move["src_idx"])
    length = int(move["length"])
    before = tuple(state_canonical.seq)
    return C.Move(
        block=move["block"],
        shift=int(move["shift"]),
        n=int(state_canonical.moves) + 1,
        src_idx=src_idx,
        dst_idx=int(move["dst_idx"]),
        length=length,
        tokens=tuple(before[src_idx : src_idx + length]),
        before=before,
        after=tuple(next_seq),
    )


def _next_state_from_fastpath_result(
    state_canonical: C.GameState,
    move: dict[str, int],
    next_seq: tuple[tuple[int, int], ...],
) -> C.GameState:
    """Return a next GameState materialized from FastPath output without mechanics replay."""
    next_state = C.GameState(
        seq=tuple(state_canonical.seq),
        rules=state_canonical.rules,
        cards=state_canonical.cards,
        seed=state_canonical.seed,
        moves=int(state_canonical.moves),
        move_history=list(state_canonical.move_history),
    )
    next_state.commit(tuple(next_seq), move=_move_from_fastpath_result(state_canonical, move, next_seq))
    return next_state


def _current_feature_value(state: C.GameState, feature_id: str) -> float:
    """Resolve one feature value for the current state through the shared feature engine."""
    engine = get_feature_engine()
    try:
        return _to_float_or_inf(engine.eval_many(state, [str(feature_id)]).get(str(feature_id)))
    except Exception:
        return float("inf")


def _next_feature_values(
    state_canonical: C.GameState,
    feature_ids: tuple[str, ...],
) -> list[tuple[dict[str, int], dict[str, float]]]:
    """Resolve requested feature values for every FastPath next state."""
    basis = build_fastpath_move_basis(state_canonical)
    if not basis.moves:
        return []
    metadata = build_fastpath_move_metadata(state_canonical, basis)
    matrix = build_fastpath_next_state_matrix(state_canonical, metadata)
    engine = get_feature_engine()
    rows: list[tuple[dict[str, int], dict[str, float]]] = []
    ordered_features = tuple(str(feature_id) for feature_id in feature_ids)
    for move, next_seq in zip(basis.moves, matrix.next_states_in_order):
        next_state = _next_state_from_fastpath_result(state_canonical, move, next_seq)
        try:
            raw_values = engine.eval_many(next_state, ordered_features)
        except Exception:
            raw_values = {}
        values = {feature_id: _to_float_or_inf(raw_values.get(feature_id)) for feature_id in ordered_features}
        rows.append((dict(move), values))
    return rows


def _moves_with_min_value(
    rows: list[tuple[dict[str, int], dict[str, float]]],
    feature_id: str,
) -> list[tuple[dict[str, int], dict[str, float]]]:
    """Return rows whose feature value is minimal among all rows."""
    if not rows:
        return []
    min_value = min(values[str(feature_id)] for _move, values in rows)
    return [(move, values) for move, values in rows if _float_is_close(values[str(feature_id)], min_value)]


def _moves_with_max_value(
    rows: list[tuple[dict[str, int], dict[str, float]]],
    feature_id: str,
) -> list[tuple[dict[str, int], dict[str, float]]]:
    """Return rows whose feature value is maximal among all rows."""
    if not rows:
        return []
    max_value = max(values[str(feature_id)] for _move, values in rows)
    return [(move, values) for move, values in rows if _float_is_close(values[str(feature_id)], max_value)]


def _moves_with_strict_a_progress(
    rows: list[tuple[dict[str, int], dict[str, float]]],
    a_feature_id: str,
    current_a_value: float,
) -> list[tuple[dict[str, int], dict[str, float]]]:
    """Return rows whose A-distance value strictly decreases versus the current state."""
    return [(move, values) for move, values in rows if float(values[str(a_feature_id)]) < float(current_a_value)]


def _move_dicts(rows: list[tuple[dict[str, int], dict[str, float]]]) -> list[dict[str, int]]:
    """Return copied move dictionaries from scored rows."""
    return [dict(move) for move, _values in rows]


class FeaturePushPolicy(Policy):
    """Select moves by lexicographically optimizing configured primary and secondary features."""

    policy_id: str = "feature_push"

    def __init__(
        self,
        primary_feature: str,
        primary_mode: str = "min",
        secondary_features: tuple[str, ...] = (),
        secondary_modes: tuple[str, ...] = (),
        candidate_fraction: float = 1.0,
        policy_id: str | None = None,
    ) -> None:
        """Initialize deterministic feature-pushing strategy parameters."""
        if secondary_modes and len(secondary_modes) != len(secondary_features):
            raise ValueError("secondary_modes length must match secondary_features length.")
        self.primary_feature = str(primary_feature)
        self.primary_mode = str(primary_mode).lower()
        self.secondary_features = tuple(str(fid) for fid in secondary_features)
        if secondary_modes:
            self.secondary_modes = tuple(str(mode).lower() for mode in secondary_modes)
        else:
            self.secondary_modes = tuple("min" for _ in self.secondary_features)
        self.candidate_fraction = float(candidate_fraction)
        if policy_id is not None:
            self.policy_id = str(policy_id)
        self._canonical_wrapper = CanonicalPolicyWrapper(self._select_move_canonical)

    def policy_params(self) -> dict[str, object]:
        """Return deterministic JSON-safe policy configuration details."""
        return {
            "primary_feature": self.primary_feature,
            "primary_mode": self.primary_mode,
            "secondary_features": list(self.secondary_features),
            "secondary_modes": list(self.secondary_modes),
            "candidate_fraction": float(self.candidate_fraction),
        }

    def _move_score(self, state: C.GameState, move: dict[str, int]) -> tuple[float, ...]:
        """Compute lexicographic move score tuple for configured features and modes."""
        engine = get_feature_engine()
        primary_value = eval_feature_value(state=state, move=move, feature_id=self.primary_feature, engine=engine)
        score = [_mode_key(primary_value, self.primary_mode)]
        for feature_id, mode in zip(self.secondary_features, self.secondary_modes):
            value = eval_feature_value(state=state, move=move, feature_id=feature_id, engine=engine)
            score.append(_mode_key(value, mode))
        return tuple(score)

    def _move_score_on_canonical_state(self, state_canonical: C.GameState, move: dict[str, int]) -> tuple[float, ...]:
        """Compute feature-push lex score on canonical policy-decision state view."""
        return self._move_score(state=state_canonical, move=move)

    def _select_move_canonical(
        self, state_canonical: C.GameState, rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one canonical-orientation lexicographic best move from configured feature candidates."""
        _ = context
        # Soft guard: policy core must only receive canonical state views from wrapper.
        if state_canonical.seq and bool(state_canonical.seq[-1] < state_canonical.seq[0]):
            raise AssertionError("FeaturePushPolicy core requires canonical state input.")
        legal_moves = state_canonical.legal_moves()
        scored: list[tuple[tuple[float, ...], dict[str, int]]] = []
        for move in legal_moves:
            scored.append((self._move_score_on_canonical_state(state_canonical, move), move))

        shortlisted = top_candidates_by_fraction(scored, candidate_fraction=self.candidate_fraction)
        if not shortlisted:
            return None
        shortlisted_scored: list[tuple[tuple[float, ...], dict[str, int]]] = []
        for score, move in scored:
            if move in shortlisted:
                shortlisted_scored.append((score, move))
        return select_min_lexicographic(shortlisted_scored, rng, state=state_canonical)

    def select_move(
        self, state: C.GameState, legal_moves: list[dict[str, int]], rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one real-orientation move selected via canonical wrapper migration path."""
        _ = legal_moves
        selected = self._canonical_wrapper.select_move(state_real=state, rng=rng, context=context)
        if selected is None:
            return None
        if not isinstance(selected, dict):
            raise AssertionError("FeaturePushPolicy expected dict move from canonical wrapper.")
        return selected


class DiagnosticFeaturePushPolicy(Policy):
    """Select diagnostic feature-pusher moves through the canonical FastPath policy stack."""

    policy_id: str = "feature_push_diagnostic"

    def __init__(self, policy_id: str, target_feature: str, kind: str) -> None:
        """Initialize one named diagnostic feature-pusher policy."""
        self.policy_id = str(policy_id)
        self.target_feature = str(target_feature)
        self.kind = str(kind)
        self._canonical_wrapper = CanonicalPolicyWrapper(self._select_move_canonical)

    def policy_params(self) -> dict[str, object]:
        """Return deterministic JSON-safe diagnostic policy configuration details."""
        return {
            "target_feature": self.target_feature,
            "kind": self.kind,
        }

    def final_selection_set(self, state_canonical: C.GameState) -> list[dict[str, int]]:
        """Return the explicit final_selection_set for one canonical state."""
        if self.kind == "a_dist_to_solved":
            return self._final_selection_set_a_dist_to_solved(state_canonical)
        if self.kind == "repetition_rate":
            return self._final_selection_set_repetition_rate(state_canonical)
        if self.kind == "delta_minimizer":
            return self._final_selection_set_delta_minimizer(state_canonical)
        raise ValueError(f"Unsupported diagnostic feature-pusher kind: {self.kind!r}")

    def _final_selection_set_a_dist_to_solved(self, state_canonical: C.GameState) -> list[dict[str, int]]:
        """Return moves minimizing next a_dist_to_solved while requiring strict solved-distance progress."""
        current_value = _current_feature_value(state_canonical, "a_dist_to_solved")
        rows = _next_feature_values(state_canonical, ("a_dist_to_solved",))
        best_rows = _moves_with_min_value(rows, "a_dist_to_solved")
        progress_rows = _moves_with_strict_a_progress(best_rows, "a_dist_to_solved", current_value)
        return _move_dicts(progress_rows)

    def _final_selection_set_repetition_rate(self, state_canonical: C.GameState) -> list[dict[str, int]]:
        """Return moves maximizing repetition rate and then minimizing next a_dist_to_perfect."""
        if _is_initial_repetition_move(state_canonical):
            return self._final_selection_set_a_dist_to_solved(state_canonical)

        current_a_value = _current_feature_value(state_canonical, "a_dist_to_perfect")
        rows = _next_feature_values(state_canonical, (self.target_feature, "a_dist_to_perfect"))
        progress_rows = _moves_with_strict_a_progress(rows, "a_dist_to_perfect", current_a_value)
        if not progress_rows:
            return []
        repetition_rows = _moves_with_max_value(rows, self.target_feature)
        best_a_rows = _moves_with_min_value(repetition_rows, "a_dist_to_perfect")
        return _move_dicts(best_a_rows)

    def _final_selection_set_delta_minimizer(self, state_canonical: C.GameState) -> list[dict[str, int]]:
        """Return A-improving moves minimizing target-feature delta and then a_dist_to_perfect."""
        current_a_value = _current_feature_value(state_canonical, "a_dist_to_perfect")
        current_target_value = _current_feature_value(state_canonical, self.target_feature)
        rows = _next_feature_values(state_canonical, (self.target_feature, "a_dist_to_perfect"))
        progress_rows = _moves_with_strict_a_progress(rows, "a_dist_to_perfect", current_a_value)
        if not progress_rows:
            return []
        min_delta = min(values[self.target_feature] - current_target_value for _move, values in progress_rows)
        delta_rows = [
            (move, values)
            for move, values in progress_rows
            if _float_is_close(values[self.target_feature] - current_target_value, min_delta)
        ]
        best_a_rows = _moves_with_min_value(delta_rows, "a_dist_to_perfect")
        return _move_dicts(best_a_rows)

    def _select_move_canonical(
        self, state_canonical: C.GameState, rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one move selected uniformly from the explicit final_selection_set."""
        _ = context
        if state_canonical.seq and bool(state_canonical.seq[-1] < state_canonical.seq[0]):
            raise AssertionError("DiagnosticFeaturePushPolicy core requires canonical state input.")
        final_selection_set = self.final_selection_set(state_canonical)
        return uniform_choose(final_selection_set, rng)

    def select_move(
        self, state: C.GameState, legal_moves: list[dict[str, int]], rng: random.Random, context: PolicyContext
    ) -> dict[str, int] | None:
        """Return one real-orientation diagnostic move or None when no progress is available."""
        _ = legal_moves
        selected = self._canonical_wrapper.select_move(state_real=state, rng=rng, context=context)
        if selected is None:
            return None
        if not isinstance(selected, dict):
            raise AssertionError("DiagnosticFeaturePushPolicy expected dict move from canonical wrapper.")
        return selected


def _is_initial_repetition_move(state: C.GameState) -> bool:
    """Return whether repetition semantics should fall back to initial A-distance selection."""
    return int(state.moves) <= 0 or len(state.move_history) <= 0


def make_minimizer_policy(
    feature_id: str, tiebreak: tuple[str, ...] = (), candidate_fraction: float = 1.0, policy_id: str | None = None
) -> FeaturePushPolicy:
    """Create a feature-push policy minimizing one primary feature with optional min tie-break features."""
    return FeaturePushPolicy(
        primary_feature=str(feature_id),
        primary_mode="min",
        secondary_features=tuple(str(fid) for fid in tiebreak),
        secondary_modes=tuple("min" for _ in tiebreak),
        candidate_fraction=float(candidate_fraction),
        policy_id=policy_id,
    )


def make_maximizer_policy(
    feature_id: str, tiebreak: tuple[str, ...] = (), candidate_fraction: float = 1.0, policy_id: str | None = None
) -> FeaturePushPolicy:
    """Create a feature-push policy maximizing one primary feature with optional min tie-break features."""
    return FeaturePushPolicy(
        primary_feature=str(feature_id),
        primary_mode="max",
        secondary_features=tuple(str(fid) for fid in tiebreak),
        secondary_modes=tuple("min" for _ in tiebreak),
        candidate_fraction=float(candidate_fraction),
        policy_id=policy_id,
    )


def make_feature_push_a_dist_to_solved_policy() -> DiagnosticFeaturePushPolicy:
    """Create the diagnostic policy that minimizes next a_dist_to_solved."""
    return DiagnosticFeaturePushPolicy(
        policy_id="feature_push_a_dist_to_solved",
        target_feature="a_dist_to_solved",
        kind="a_dist_to_solved",
    )


def make_feature_push_e_total_deadhead_distance_policy() -> DiagnosticFeaturePushPolicy:
    """Create the diagnostic policy that minimizes e_total_deadhead_distance delta under A progress."""
    return DiagnosticFeaturePushPolicy(
        policy_id="feature_push_e_total_deadhead_distance",
        target_feature="e_total_deadhead_distance",
        kind="delta_minimizer",
    )


def make_feature_push_m_unique_tokens_touched_policy() -> DiagnosticFeaturePushPolicy:
    """Create the diagnostic policy that minimizes m_unique_tokens_touched delta under A progress."""
    return DiagnosticFeaturePushPolicy(
        policy_id="feature_push_m_unique_tokens_touched",
        target_feature="m_unique_tokens_touched",
        kind="delta_minimizer",
    )


def make_feature_push_m_repetition_rate_direction_policy() -> DiagnosticFeaturePushPolicy:
    """Create the diagnostic policy that maximizes m_repetition_rate_direction after the initial move."""
    return DiagnosticFeaturePushPolicy(
        policy_id="feature_push_m_repetition_rate_direction",
        target_feature="m_repetition_rate_direction",
        kind="repetition_rate",
    )


def make_feature_push_m_repetition_rate_blocksize_policy() -> DiagnosticFeaturePushPolicy:
    """Create the diagnostic policy that maximizes m_repetition_rate_blocksize after the initial move."""
    return DiagnosticFeaturePushPolicy(
        policy_id="feature_push_m_repetition_rate_blocksize",
        target_feature="m_repetition_rate_blocksize",
        kind="repetition_rate",
    )


def make_feature_push_m_repetition_rate_token_use_policy() -> DiagnosticFeaturePushPolicy:
    """Create the diagnostic policy that maximizes m_repetition_rate_token_use after the initial move."""
    return DiagnosticFeaturePushPolicy(
        policy_id="feature_push_m_repetition_rate_token_use",
        target_feature="m_repetition_rate_token_use",
        kind="repetition_rate",
    )


def diagnostic_feature_push_policies() -> list[DiagnosticFeaturePushPolicy]:
    """Return all explicit-only diagnostic feature-pusher policies."""
    return [
        make_feature_push_a_dist_to_solved_policy(),
        make_feature_push_e_total_deadhead_distance_policy(),
        make_feature_push_m_unique_tokens_touched_policy(),
        make_feature_push_m_repetition_rate_direction_policy(),
        make_feature_push_m_repetition_rate_blocksize_policy(),
        make_feature_push_m_repetition_rate_token_use_policy(),
    ]
