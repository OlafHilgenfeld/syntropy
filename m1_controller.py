"""M1 game commands and immutable snapshots for the desktop view."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import Enum
from secrets import randbits
from threading import Lock
from uuid import uuid4

from core.domain_types import Hand
from core.mechanics import apply_block_move
from core.mirror import mirror_move, mirror_seq
from core.policy_canonicalization import canonicalize
from core.repro import generate_state
from core.rules import RULES_STD
from core.state_model import GameState, Move
from features import ALL_FEATURES, FeatureEngine, FeatureRegistry, register_feature_list


_START_ATTEMPTS = 100


class GameStatus(Enum):
    PLAYING = "PLAYING"
    SOLVED = "SOLVED"
    PERFECT = "PERFECT"


@dataclass(frozen=True, slots=True)
class GameViewState:
    visible_cards: Hand
    move_count: int
    status: GameStatus
    game_id: str
    revision: int


@dataclass(frozen=True)
class _Game:
    state: GameState
    mirror_flag: bool
    status: GameStatus
    game_id: str
    revision: int

    def view(self) -> GameViewState:
        cards = mirror_seq(self.state.seq) if self.mirror_flag else self.state.seq
        return GameViewState(cards, self.state.moves, self.status, self.game_id, self.revision)


class GameController:
    """Prepare transitions in isolation and publish one complete game at a time."""

    def __init__(self, *, seed_source: Callable[[], int] | None = None) -> None:
        registry = FeatureRegistry()
        register_feature_list(registry, ALL_FEATURES)
        self._features = FeatureEngine(registry)
        self._seed_source = seed_source
        self._lock = Lock()
        self._game: _Game | None = None

    def new_game(self) -> GameViewState:
        """Publish an unsolved hand or raise without replacing the current game."""
        for _ in range(_START_ATTEMPTS):
            seed = randbits(64) if self._seed_source is None else self._seed_source()
            raw_state = generate_state(seed, {"cards": 10, "rules": RULES_STD})
            state, mirror_flag = canonicalize(raw_state)
            status = self._status(state)
            if status is GameStatus.PLAYING:
                game = _Game(state, mirror_flag, status, uuid4().hex, revision=0)
                view = game.view()
                with self._lock:
                    self._game = game
                return view

        raise RuntimeError(f"No playable M1 hand drawn in {_START_ATTEMPTS} attempts")

    def current_view(self) -> GameViewState | None:
        """Read the published snapshot without starting a game or replaying a move."""
        with self._lock:
            return self._game.view() if self._game is not None else None

    def submit_move(
        self,
        start_index: int,
        block_length: int,
        insertion_index: int,
        game_id: str,
        revision: int,
    ) -> GameViewState | None:
        """Apply a visible block move whose target indexes the remaining cards."""
        with self._lock:
            game = self._game
        if game is None or game.status is not GameStatus.PLAYING:
            return None
        if not isinstance(game_id, str) or not isinstance(revision, int) or isinstance(revision, bool):
            return None
        if game_id != game.game_id or revision != game.revision:
            return None
        if any(
            not isinstance(index, int) or isinstance(index, bool)
            for index in (start_index, block_length, insertion_index)
        ):
            return None

        state = game.state
        n_cards = len(state.seq)
        last_index = n_cards - block_length
        if (
            not 1 <= block_length <= n_cards
            or not 0 <= start_index <= last_index
            or not 0 <= insertion_index <= last_index
            or start_index == insertion_index
        ):
            return None

        if game.mirror_flag:
            mirrored = mirror_move(
                {"src_idx": start_index, "dst_idx": insertion_index, "length": block_length},
                n_tokens=n_cards,
            )
            start_index = mirrored["src_idx"]
            insertion_index = mirrored["dst_idx"]

        block = tuple(range(start_index + 1, start_index + block_length + 1))
        new_seq, effect = apply_block_move(state.seq, block, insertion_index - start_index)
        move = Move(n=state.moves + 1, **effect)
        candidate = replace(state, move_history=state.move_history.copy())
        candidate.commit(new_seq, move)
        canonical, mirrored_after = canonicalize(candidate)
        next_game = _Game(
            canonical,
            game.mirror_flag ^ mirrored_after,
            self._status(canonical),
            game.game_id,
            game.revision + 1,
        )
        view = next_game.view()

        with self._lock:
            # Every publication replaces the object, including a restart with the same hand.
            if self._game is not game:
                return None
            self._game = next_game
        return view

    def _status(self, state: GameState) -> GameStatus:
        flags = self._features.eval_many(state, ("a_is_solved", "a_is_perfect"))
        if flags["a_is_perfect"]:
            return GameStatus.PERFECT
        if flags["a_is_solved"]:
            return GameStatus.SOLVED
        return GameStatus.PLAYING
