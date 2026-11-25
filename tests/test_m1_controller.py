from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import FrozenInstanceError
from threading import Event, get_ident

import pytest

from core.policy_canonicalization import CanonicalHistoryEntry
from core.repro import generate_state
from core.rules import RULES_STD
from core.state_model import GameState
import m1_controller as m1


PERFECT_HAND = (
    (0, 0), (0, 1), (0, 2), (0, 3), (0, 4), (2, 4), (3, 0), (3, 1), (3, 2), (3, 3)
)
SOLVED_HAND = PERFECT_HAND[:6] + PERFECT_HAND[6:][::-1]


def _submit(controller, view, start, length, target):
    return controller.submit_move(start, length, target, view.game_id, view.revision)


def _move_cards(cards, start, length, target):
    # Independent reference in the coordinates received by the GUI.
    remaining = list(cards)
    block = remaining[start:start + length]
    del remaining[start:start + length]
    remaining[target:target] = block
    return tuple(remaining)


@pytest.mark.parametrize("seed, mirror_flag", [(13, True), (56, False)])
def test_new_game_draws_from_standard_deck_and_rejects_terminal_hands(monkeypatch, seed, mirror_flag):
    attempts = []

    def draw(candidate_seed, config):
        attempts.append(candidate_seed)
        assert config == {"cards": 10, "rules": RULES_STD}
        if candidate_seed == 0:
            return GameState.from_hand(PERFECT_HAND[::-1], rules=RULES_STD)
        return generate_state(candidate_seed, config)

    monkeypatch.setattr(m1, "generate_state", draw)
    controller = m1.GameController(seed_source=iter((22729, 0, seed)).__next__)
    view = controller.new_game()

    assert attempts == [22729, 0, seed]
    assert view.visible_cards == generate_state(seed, None).seq
    assert len(view.visible_cards) == len(set(view.visible_cards)) == 10
    assert set(view.visible_cards) <= {(color, value) for color in range(4) for value in range(8)}
    assert len({color for color, _ in view.visible_cards}) == 3
    assert type(view.visible_cards) is tuple
    assert all(type(card) is tuple for card in view.visible_cards)
    assert controller._game.mirror_flag is mirror_flag
    assert controller._game.state.move_history == []
    assert view.status is m1.GameStatus.PLAYING
    assert view.move_count == view.revision == 0
    assert isinstance(view.game_id, str) and view.game_id
    with pytest.raises(FrozenInstanceError):
        view.revision = 1


@pytest.mark.parametrize("restart", [False, True])
def test_exhausted_start_attempts_leave_the_game_unchanged(restart):
    seed = 101 if restart else 22729
    controller = m1.GameController(seed_source=lambda: seed)
    if restart:
        view = controller.new_game()
        assert _submit(controller, view, 2, 2, 4) is not None
    installed = controller._game
    original = deepcopy(installed)
    seed = 22729

    with pytest.raises(RuntimeError, match="No playable M1 hand"):
        controller.new_game()

    assert controller._game is installed
    assert controller._game == original


def test_start_exception_leaves_previous_game_playable():
    controller = m1.GameController(seed_source=iter((101, 22729)).__next__)
    view = controller.new_game()
    installed = controller._game

    with pytest.raises(StopIteration):
        controller.new_game()

    assert controller._game is installed
    assert controller._game.view() == view
    assert _submit(controller, view, 0, 1, 9) is not None


@pytest.mark.parametrize("mirrored_start", [False, True])
def test_complete_player_order_and_history_across_all_mirror_transitions(monkeypatch, mirrored_start):
    raw_cards = generate_state(101, None).seq
    start_cards = raw_cards if mirrored_start else raw_cards[::-1]
    monkeypatch.setattr(
        m1, "generate_state", lambda seed, config: GameState.from_hand(start_cards, rules=RULES_STD)
    )
    controller = m1.GameController(seed_source=lambda: 101)
    view = controller.new_game()
    assert view.visible_cards == start_cards
    assert controller._game.mirror_flag is mirrored_start
    game_id = view.game_id

    # The documented six moves from SYNTROPY_M1_MIRROR_FLAG_PRUEFUNG.md.
    moves = [(2, 2, 4), (9, 1, 0), (3, 2, 5), (0, 1, 9), (0, 2, 8), (8, 2, 0)]
    flags = [False, True, True, False, True, False]
    for number, ((start, length, target), flag) in enumerate(zip(moves, flags), start=1):
        previous = controller._game
        old_history = previous.state.move_history.copy()
        if mirrored_start:
            start, target = 10 - length - start, 10 - length - target
        expected_cards = _move_cards(view.visible_cards, start, length, target)
        view = _submit(controller, view, start, length, target)

        assert view is not None
        assert view.visible_cards == expected_cards
        assert view.status is m1.GameStatus.PLAYING
        assert view.game_id == game_id
        assert view.revision == view.move_count == number
        current = controller._game
        assert current.mirror_flag is (flag ^ mirrored_start)
        assert current.state.seq == min(expected_cards, expected_cards[::-1])
        assert previous.state.move_history == old_history
        assert current.state.move_history[:-1] == old_history
        assert len(current.state.move_history) == number
        entry = current.state.move_history[-1]
        assert isinstance(entry, CanonicalHistoryEntry)
        assert entry.mirrored_from_real is False
        assert entry.n_tokens == 10
        move = entry.move_canonical
        canonical_start, canonical_target = start, target
        if previous.mirror_flag:
            canonical_start, canonical_target = 10 - length - start, 10 - length - target
        assert (move.src_idx, move.dst_idx, move.length) == (canonical_start, canonical_target, length)
        assert move.block == tuple(range(canonical_start + 1, canonical_start + length + 1))
        assert move.n == number
        assert move.before == previous.state.seq
        assert move.after == _move_cards(previous.state.seq, canonical_start, length, canonical_target)


@pytest.mark.parametrize(
    "move",
    [
        (2, 2, 2), (0, 10, 0), (0, 10, 1),
        (-1, 1, 0), (10, 1, 0), (9, 2, 0), (0, 0, 1), (0, -1, 1), (0, 11, 1),
        (2, 2, -1), (2, 2, 9), (True, 1, 0), (0, True, 2), (0, 1, True),
        (1.0, 1, 0), (0, "1", 2), (0, 1, None),
    ],
)
def test_invalid_move_preserves_published_game(move):
    controller = m1.GameController(seed_source=lambda: 101)
    view = _submit(controller, controller.new_game(), 0, 1, 9)
    installed = controller._game
    original = deepcopy(installed)

    assert _submit(controller, view, *move) is None
    assert controller._game is installed
    assert controller._game == original


@pytest.mark.parametrize("mirrored", [False, True])
@pytest.mark.parametrize(
    "expected_status, goal",
    [(m1.GameStatus.SOLVED, SOLVED_HAND), (m1.GameStatus.PERFECT, PERFECT_HAND)],
)
def test_terminal_status_priority_lockout_and_restart(monkeypatch, mirrored, expected_status, goal):
    start = _move_cards(goal, 0, 1, 2)
    hand = start[::-1] if mirrored else start
    monkeypatch.setattr(
        m1, "generate_state", lambda seed, config: GameState.from_hand(hand, rules=RULES_STD)
    )
    controller = m1.GameController(seed_source=lambda: 101)
    initial = controller.new_game()

    move = (7, 1, 9) if mirrored else (2, 1, 0)
    view = _submit(controller, initial, *move)

    assert view is not None
    assert view.visible_cards == (goal[::-1] if mirrored else goal)
    assert view.status is expected_status
    assert view.move_count == view.revision == 1
    installed = controller._game
    original = deepcopy(installed)
    flags = controller._features.eval_many(installed.state, ("a_is_solved", "a_is_perfect"))
    assert flags == {"a_is_solved": 1, "a_is_perfect": int(expected_status is m1.GameStatus.PERFECT)}
    assert _submit(controller, view, 0, 1, 9) is None
    assert controller._game is installed
    assert controller._game == original

    restarted = controller.new_game()
    assert restarted.visible_cards == initial.visible_cards
    assert restarted.game_id != initial.game_id
    assert restarted.status is m1.GameStatus.PLAYING
    assert restarted.move_count == restarted.revision == 0
    assert controller._game.state.move_history == []


def test_missing_invalid_duplicate_and_late_versions_are_rejected():
    controller = m1.GameController(seed_source=lambda: 101)
    assert controller.submit_move(0, 1, 9, "unstarted", 0) is None
    first = controller.new_game()
    assert controller.submit_move(0, 1, 9, None, 0) is None
    for revision in (-1, False, 0.0, "0", 1):
        assert controller.submit_move(0, 1, 9, first.game_id, revision) is None
    assert controller._game.view() == first

    # Simulate a lost response by discarding the first successful result.
    controller.submit_move(0, 1, 9, first.game_id, first.revision)
    installed = controller._game
    assert _submit(controller, first, 0, 1, 9) is None
    assert controller._game is installed
    assert installed.view().move_count == installed.view().revision == 1
    assert installed.view().visible_cards == _move_cards(first.visible_cards, 0, 1, 9)

    restarted = controller.new_game()
    assert restarted.visible_cards == first.visible_cards
    assert restarted.game_id != first.game_id
    installed = controller._game
    assert _submit(controller, first, 0, 1, 9) is None  # Same revision and hand, old ID.
    assert controller._game is installed
    assert installed.view() == restarted
    assert installed.state.move_history == []


@pytest.mark.parametrize("failure_point", ["apply_block_move", "commit", "canonicalize", "eval_many", "mirror_seq"])
def test_prepublication_exception_preserves_nonempty_original_history(monkeypatch, failure_point):
    controller = m1.GameController(seed_source=lambda: 101)
    view = _submit(controller, controller.new_game(), 2, 2, 4)
    installed = controller._game
    original = deepcopy(installed)
    commit = GameState.commit

    def fail(*args, **kwargs):
        raise RuntimeError(failure_point)

    def commit_then_fail(candidate, new_seq, move):
        commit(candidate, new_seq, move)
        fail()

    with monkeypatch.context() as patch:
        if failure_point == "commit":
            patch.setattr(GameState, "commit", commit_then_fail)
        elif failure_point == "eval_many":
            patch.setattr(controller._features, "eval_many", fail)
        else:
            patch.setattr(m1, failure_point, fail)
        with pytest.raises(RuntimeError, match=failure_point):
            _submit(controller, view, 3, 2, 5)

    assert controller._game is installed
    assert controller._game == original
    assert controller._game.view() == view
    retried = _submit(controller, view, 3, 2, 5)
    assert retried is not None and retried.move_count == retried.revision == 2


@pytest.mark.parametrize("restart", [False, True])
def test_prepared_move_is_discarded_after_concurrent_publication(monkeypatch, restart):
    controller = m1.GameController(seed_source=lambda: 101)
    start = controller.new_game()
    view = start if restart else _submit(controller, start, 2, 2, 4)
    installed = controller._game
    original = deepcopy(installed)
    candidate_ready = Event()
    allow_publication = Event()
    canonicalize = m1.canonicalize
    main_thread = get_ident()

    def pause_after_canonicalizing(state):
        result = canonicalize(state)
        if get_ident() != main_thread:
            candidate_ready.set()
            assert allow_publication.wait(timeout=10)
        return result

    monkeypatch.setattr(m1, "canonicalize", pause_after_canonicalizing)
    with ThreadPoolExecutor(max_workers=1) as executor:
        pending = executor.submit(_submit, controller, view, 3, 2, 5)
        try:
            assert candidate_ready.wait(timeout=10)
            assert controller._game is installed
            assert installed == original
            winner = controller.new_game() if restart else _submit(controller, view, 3, 2, 5)
            published = controller._game
        finally:
            allow_publication.set()
        assert pending.result(timeout=10) is None

    assert controller._game is published
    assert installed == original
    assert winner is not None and published.view() == winner
    if restart:
        assert winner.game_id != view.game_id
        assert winner.visible_cards == view.visible_cards
        assert winner.move_count == winner.revision == 0
    else:
        assert winner.game_id == view.game_id
        assert winner.visible_cards == _move_cards(view.visible_cards, 3, 2, 5)
        assert winner.move_count == winner.revision == 2
    assert len(published.state.move_history) == winner.move_count
