import copy
import random
from dataclasses import dataclass

from . import mechanics as M
from . import rules
from . import state_model as C
from .log_schema import canonical_move_for_log, canonical_state_for_semantics, move_to_log_dict, state_id_from_seq, state_payloads_for_log
from features import A_FEATURES, ALL_FEATURES, FeatureEngine, FeatureRegistry, active_feature_ids, feature_ids, register_feature_list


@dataclass(frozen=True)
class SessionEvent:
    """Represent one normalized session event row before JSONL serialization."""

    log_format_version: int
    semantic_state: str
    feature_semantics: str
    state_id: str
    canonical_state: dict[str, object]
    display_state: dict[str, object]
    mirror_flag: bool
    seed: int
    move: dict[str, object] | None
    display_move: dict[str, object] | None
    feature_values_before: dict[str, object]
    feature_values_after: dict[str, object]
    solved_event: bool
    perfect_event: bool
    steps: int
    meta_metrics: dict[str, object]

    def to_dict(self) -> dict[str, object]:
        """Return the event in JSONL-compatible dictionary form."""
        return {
            "log_format_version": self.log_format_version,
            "semantic_state": self.semantic_state,
            "feature_semantics": self.feature_semantics,
            "state_id": self.state_id,
            "canonical_state": self.canonical_state,
            "display_state": self.display_state,
            "mirror_flag": self.mirror_flag,
            "seed": self.seed,
            "move": self.move,
            "display_move": self.display_move,
            "feature_values_before": self.feature_values_before,
            "feature_values_after": self.feature_values_after,
            "solved_event": self.solved_event,
            "perfect_event": self.perfect_event,
            "steps": self.steps,
            "meta_metrics": self.meta_metrics,
        }


@dataclass(frozen=True)
class SessionResult:
    """Represent the stable return payload for one deterministic session run."""

    state_id: str
    seed: int
    steps: int
    solved: bool
    perfect: bool
    events: list[SessionEvent]

    def to_dict(self) -> dict[str, object]:
        """Return the session result in backward-compatible dictionary form."""
        return {
            "state_id": self.state_id,
            "seed": self.seed,
            "steps": self.steps,
            "solved": self.solved,
            "perfect": self.perfect,
            "events": [event.to_dict() for event in self.events],
        }


_GLOBAL_SEED: int | None = None
_GLOBAL_RNG: random.Random | None = None
_FEATURE_ENGINE: FeatureEngine | None = None
_ALL_FEATURE_IDS: list[str] = active_feature_ids(ALL_FEATURES)
_A_FEATURE_IDS: list[str] = list(feature_ids(A_FEATURES))


def set_global_seed(seed: int) -> int:
    """Set global deterministic RNG state and return the normalized seed."""
    global _GLOBAL_SEED, _GLOBAL_RNG
    _GLOBAL_SEED = int(seed)
    _GLOBAL_RNG = random.Random(_GLOBAL_SEED)
    random.seed(_GLOBAL_SEED)
    return _GLOBAL_SEED


def get_rng() -> random.Random:
    """Return the initialized process-global RNG instance."""
    if _GLOBAL_RNG is None:
        raise RuntimeError("RNG is not initialized. Call set_global_seed(seed) first.")
    return _GLOBAL_RNG


def _get_feature_engine() -> FeatureEngine:
    """Build and cache the feature engine used for per-step extraction."""
    global _FEATURE_ENGINE
    if _FEATURE_ENGINE is None:
        reg = FeatureRegistry()
        register_feature_list(reg, ALL_FEATURES)
        _FEATURE_ENGINE = FeatureEngine(reg)
    return _FEATURE_ENGINE


def _default_config(config: dict[str, object] | None) -> dict[str, object]:
    """Merge optional runtime config with canonical reproducibility defaults."""
    cfg = dict(config or {})
    cfg.setdefault("cards", 10)
    cfg.setdefault("max_steps", 16)
    cfg.setdefault("rules", rules.RULES_STD)
    return cfg


def _compute_feature_dump(state: C.GameState) -> dict[str, object]:
    """Evaluate all registered features on the canonical semantic state."""
    engine = _get_feature_engine()
    state_canonical, _mirror_flag = canonical_state_for_semantics(state)
    return engine.eval_many(state_canonical, _ALL_FEATURE_IDS)


def _solved_and_perfect(feature_dump: dict[str, object]) -> tuple[bool, bool]:
    """Extract solved and perfect flags from a computed feature dump."""
    solved = bool(feature_dump.get("a_is_solved", 0))
    perfect = bool(feature_dump.get("a_is_perfect", 0))
    return solved, perfect


def generate_state(seed: int, config: dict[str, object] | None) -> C.GameState:
    """Generate one deterministic initial game state from seed and config."""
    cfg = _default_config(config)
    deck = C.Deck.standard(cfg["rules"])
    return C.GameState.new_hand(deck, rules=cfg["rules"], cards=int(cfg["cards"]), seed=int(seed))


def _next_move_input(state: C.GameState, rng: random.Random) -> tuple[int, int] | None:
    """Sample one legal move input for the current state or return None if unavailable."""
    n = len(state.seq)
    # mechanics.apply_block_move expects blk as concatenated 1-digit indices (e.g. 345).
    # Therefore source indices must stay within 1..9.
    max_src_domain = min(n, 9)
    if max_src_domain <= 0:
        return None

    block_max_len = min(3, max(1, max_src_domain))
    block_len = rng.randint(1, block_max_len)

    src_idx = rng.randint(0, max_src_domain - block_len)
    dst_min = 0
    dst_max = n - block_len

    legal_shifts = [d for d in range(dst_min - src_idx, dst_max - src_idx + 1) if d != 0]
    if not legal_shifts:
        return None

    shift = legal_shifts[rng.randrange(len(legal_shifts))]

    digits = "".join(str(i) for i in range(src_idx + 1, src_idx + block_len + 1))
    blk = int(digits)
    return blk, shift


def _apply_move(state: C.GameState, blk: int, shift: int) -> C.Move:
    """Apply one legal move to state and append its normalized move object."""
    new_seq, move_effect = M.apply_block_move(state.seq, blk, shift)

    mv = C.Move(
        block=move_effect["block"],
        shift=move_effect["shift"],
        n=state.moves + 1,
        src_idx=move_effect["src_idx"],
        dst_idx=move_effect["dst_idx"],
        length=move_effect["length"],
        tokens=move_effect["tokens"],
        before=move_effect["before"],
        after=move_effect["after"],
    )
    state.commit(new_seq, move=mv)
    return mv


def run_session(seed: int, config: dict[str, object] | None, logger: object | None = None) -> dict[str, object]:
    """Run one deterministic session and return canonical result and event payloads."""
    cfg = _default_config(config)
    seed = int(seed)

    set_global_seed(seed)
    rng = get_rng()

    state = generate_state(seed, cfg)

    events: list[SessionEvent] = []
    prev_after_features: dict[str, object] | None = None

    init_features = _compute_feature_dump(state)
    solved_event, perfect_event = _solved_and_perfect(init_features)

    init_event = SessionEvent(
        **state_payloads_for_log(state),
        seed=seed,
        move=None,
        display_move=None,
        feature_values_before=copy.deepcopy(init_features),
        feature_values_after=copy.deepcopy(init_features),
        solved_event=solved_event,
        perfect_event=perfect_event,
        steps=0,
        meta_metrics={
            "before_equals_prev_after": True,
            "a_features_logged": all(fid in init_features for fid in _A_FEATURE_IDS),
        },
    )
    events.append(init_event)
    prev_after_features = init_event.feature_values_after

    if logger is not None:
        logger.log(init_event.to_dict())

    for step in range(1, int(cfg["max_steps"]) + 1):
        _state_canonical_before, mirror_flag_before = canonical_state_for_semantics(state)
        before_features = _compute_feature_dump(state)
        _, is_perfect_before = _solved_and_perfect(before_features)
        if is_perfect_before:
            break

        move_input = _next_move_input(state, rng)
        if move_input is None:
            break

        blk, shift = move_input
        move = _apply_move(state, blk=blk, shift=shift)

        after_features = _compute_feature_dump(state)
        solved_event, perfect_event = _solved_and_perfect(after_features)

        move_event = SessionEvent(
            **state_payloads_for_log(state),
            seed=seed,
            move=canonical_move_for_log(move, mirrored_before=mirror_flag_before, n_tokens=len(move.before)),
            display_move=move_to_log_dict(move),
            feature_values_before=before_features,
            feature_values_after=after_features,
            solved_event=solved_event,
            perfect_event=perfect_event,
            steps=step,
            meta_metrics={
                "before_equals_prev_after": (before_features == prev_after_features),
            },
        )

        events.append(move_event)
        prev_after_features = move_event.feature_values_after

        if logger is not None:
            logger.log(move_event.to_dict())

        if perfect_event:
            break

    final_after = events[-1].feature_values_after
    final_solved, final_perfect = _solved_and_perfect(final_after)
    result = SessionResult(
        state_id=state_id_from_seq(canonical_state_for_semantics(state)[0].seq),
        seed=seed,
        steps=int(state.moves),
        solved=final_solved,
        perfect=final_perfect,
        events=events,
    )
    return result.to_dict()
