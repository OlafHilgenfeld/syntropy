import os
from unittest.mock import Mock

import pytest

pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QFont, QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsLineItem, QGraphicsPathItem

import m1_controller as m1
from core.repro import generate_state
from core.rules import RULES_STD
from core.state_model import GameState
from m1_desktop.app import GameWindow
from m1_desktop.cards import CardItem, digit_path


LEFT = Qt.MouseButton.LeftButton
NO_BUTTON = Qt.MouseButton.NoButton
PRESS = QEvent.Type.MouseButtonPress
MOVE = QEvent.Type.MouseMove
RELEASE = QEvent.Type.MouseButtonRelease
PERFECT = (
    (0, 0), (0, 1), (0, 2), (0, 3), (0, 4), (2, 4), (3, 0), (3, 1), (3, 2), (3, 3)
)
SOLVED = PERFECT[:6] + PERFECT[6:][::-1]


@pytest.fixture(scope="module")
def qt_app():
    with pytest.MonkeyPatch.context() as environment:
        if "QT_QPA_PLATFORM" not in os.environ:
            environment.setenv("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
        yield app


@pytest.fixture
def open_window(qt_app):
    windows = []

    def show(controller):
        window = GameWindow(controller)
        windows.append(window)
        window.show()
        assert QTest.qWaitForWindowExposed(window, 3000)
        return window

    yield show
    for window in windows:
        window.close()
    qt_app.processEvents()


@pytest.fixture
def game(open_window, monkeypatch):
    controller = m1.GameController(seed_source=iter((101, 42)).__next__)
    submit = Mock(wraps=controller.submit_move)
    monkeypatch.setattr(controller, "submit_move", submit)
    return open_window(controller), controller, submit


def _row(view):
    return sorted(
        (item for item in view.scene().items() if isinstance(item, CardItem)),
        key=lambda card: card.x(),
    )


def _rect(view, index):
    card = _row(view)[index]
    return card.mapRectToScene(card.rect())


def _gap(view, index):
    first = _rect(view, 0)
    last = _rect(view, len(_row(view)) - 1)
    half_gap = (_rect(view, 1).left() - first.right()) / 2
    x = last.right() + half_gap if index == len(_row(view)) else _rect(view, index).left() - half_gap
    return QPointF(x, first.center().y())


def _mouse(view, kind, point):
    viewport = view.viewport()
    local = view.mapFromScene(point)
    QApplication.sendEvent(
        viewport,
        QMouseEvent(
            kind, QPointF(local), QPointF(viewport.mapToGlobal(local)),
            NO_BUTTON if kind == MOVE else LEFT,
            NO_BUTTON if kind == RELEASE else LEFT,
            Qt.KeyboardModifier.NoModifier,
        ),
    )


def _select(view, first, last, *, reverse=False):
    y = _rect(view, 0).top() - 34
    left = QPointF(_gap(view, first).x(), y)
    right = QPointF(_gap(view, last + 1).x(), y)
    start, end = (right, left) if reverse else (left, right)
    end.setY(_rect(view, 0).bottom() + 10)
    _mouse(view, PRESS, start)
    _mouse(view, MOVE, end)
    _mouse(view, RELEASE, end)
    assert _selected(view) == list(range(first, last + 1))


def _selected(view):
    return [
        index for index, card in enumerate(_row(view))
        if card.pen().style() != Qt.PenStyle.NoPen
    ]


def _assert_marker(view, gap):
    marker, = [item for item in view.scene().items() if isinstance(item, QGraphicsLineItem)]
    assert marker.isVisible() == (gap is not None)
    if gap is not None:
        assert marker.line().x1() == marker.line().x2() == _gap(view, gap).x()
        assert marker.line().y1() == _rect(view, 0).top()
        assert marker.line().y2() == _rect(view, 0).bottom()


def _drag(view, start, gap):
    _mouse(view, PRESS, _rect(view, start).center())
    _mouse(view, MOVE, _gap(view, gap))
    _mouse(view, RELEASE, _gap(view, gap))


def _reorder(cards, start, length, target):
    rest = cards[:start] + cards[start + length:]
    return rest[:target] + cards[start:start + length] + rest[target:]


def _assert_game(window, controller, cards, moves, status=m1.GameStatus.PLAYING):
    assert tuple(card.identity for card in _row(window.cards)) == cards
    assert window.move_count.text() == f"Züge: {moves}"
    assert window.game_status.text() == status.value
    assert window.cards.state == controller.current_view()
    assert window.cards.state.revision == moves


def test_random_start_draws_ten_distinct_unsolved_cards(open_window):
    controller = m1.GameController()
    assert controller.current_view() is None
    window = open_window(controller)
    state = controller.current_view()
    assert len(state.visible_cards) == len(set(state.visible_cards)) == 10
    assert all(0 <= color <= 3 and 0 <= value <= 7 for color, value in state.visible_cards)
    assert controller._features.eval_many(
        controller._game.state, ("a_is_solved", "a_is_perfect")
    ) == {"a_is_solved": 0, "a_is_perfect": 0}
    _assert_game(window, controller, state.visible_cards, 0)
    assert window.new_game_button.isVisible()


@pytest.mark.parametrize(
    "start,length,gap,target",
    [(1, 1, 6, 5), (2, 3, 1, 1), (2, 3, 8, 5), (9, 1, 0, 0), (4, 1, 10, 9)],
)
def test_drop_moves_entire_block_once_and_keeps_row_stable_until_release(
    game, start, length, gap, target
):
    window, controller, submit = game
    view = window.cards
    origin = view.state
    if length > 1:
        _select(view, start, start + length - 1, reverse=(gap < start))
    initial_items = _row(view)
    initial_positions = [card.pos() for card in initial_items]

    _mouse(view, PRESS, _rect(view, start + length - 1).center())
    _mouse(view, MOVE, _gap(view, gap))
    _assert_marker(view, gap)
    assert _row(view) == initial_items
    assert [card.pos() for card in initial_items] == initial_positions
    _assert_game(window, controller, origin.visible_cards, 0)
    submit.assert_not_called()
    _mouse(view, RELEASE, _gap(view, gap))

    submit.assert_called_once_with(start, length, target, origin.game_id, origin.revision)
    _assert_game(window, controller, _reorder(origin.visible_cards, start, length, target), 1)
    assert _selected(view) == []
    _assert_marker(view, None)


@pytest.mark.parametrize("gap", [2, 3, 5, "above", "below", "outside"])
def test_invalid_drop_and_no_op_preserve_selected_block(game, gap):
    window, controller, submit = game
    view = window.cards
    origin = view.state
    _select(view, 2, 4)
    _mouse(view, PRESS, _rect(view, 3).center())
    _mouse(view, MOVE, _gap(view, 7))
    _assert_marker(view, 7)
    if isinstance(gap, int):
        invalid = _gap(view, gap)
    elif gap == "outside":
        invalid = view.mapToScene(-30, 140)
    else:
        rect = _rect(view, 0)
        invalid = QPointF(_gap(view, 7).x(), rect.top() - 5 if gap == "above" else rect.bottom() + 5)
    _mouse(view, MOVE, invalid)
    _assert_marker(view, None)
    _mouse(view, RELEASE, invalid)

    submit.assert_not_called()
    _assert_game(window, controller, origin.visible_cards, 0)
    assert _selected(view) == [2, 3, 4]
    _assert_marker(view, None)


def test_whole_row_has_no_valid_gap_and_free_click_clears_selection(game):
    window, controller, submit = game
    view = window.cards
    origin = view.state
    _select(view, 0, 9, reverse=True)
    _mouse(view, PRESS, _rect(view, 3).center())
    for gap in (0, 5, 10):
        _mouse(view, MOVE, _gap(view, gap))
        _assert_marker(view, None)
    _mouse(view, RELEASE, _gap(view, 10))
    assert _selected(view) == list(range(10))

    free = _gap(view, 5) + QPointF(0, _rect(view, 0).height())
    QTest.mouseClick(view.viewport(), LEFT, pos=view.mapFromScene(free))
    assert _selected(view) == []
    submit.assert_not_called()
    _assert_game(window, controller, origin.visible_cards, 0)


@pytest.mark.parametrize("abort", [False, True])
def test_drag_from_unselected_card_switches_to_single_card(game, abort):
    window, controller, submit = game
    view = window.cards
    origin = view.state
    _select(view, 1, 3)
    _mouse(view, PRESS, _rect(view, 5).center())
    _mouse(view, MOVE, _gap(view, 1))
    assert _selected(view) == []
    _assert_marker(view, 1)
    end = _gap(view, 1)
    if abort:
        end.setY(_rect(view, 0).bottom() + 5)
    _mouse(view, RELEASE, end)
    assert _selected(view) == []
    if abort:
        submit.assert_not_called()
        _assert_game(window, controller, origin.visible_cards, 0)
    else:
        submit.assert_called_once_with(5, 1, 1, origin.game_id, origin.revision)
        _assert_game(window, controller, _reorder(origin.visible_cards, 5, 1, 1), 1)


@pytest.mark.parametrize("mirrored_start", [False, True])
def test_complete_player_order_after_each_mirror_transition(open_window, monkeypatch, mirrored_start):
    raw_cards = generate_state(101, None).seq
    hand = raw_cards if mirrored_start else raw_cards[::-1]
    monkeypatch.setattr(m1, "generate_state", lambda seed, config: GameState.from_hand(hand, rules=RULES_STD))
    controller = m1.GameController(seed_source=lambda: 101)
    window = open_window(controller)
    _assert_game(window, controller, hand, 0)
    assert controller._game.mirror_flag is mirrored_start

    # Six moves and flag transitions from SYNTROPY_M1_MIRROR_FLAG_PRUEFUNG.md.
    moves = [(2, 2, 4), (9, 1, 0), (3, 2, 5), (0, 1, 9), (0, 2, 8), (8, 2, 0)]
    flags = [False, True, True, False, True, False]
    expected = hand
    for number, ((start, length, target), flag) in enumerate(zip(moves, flags), start=1):
        if mirrored_start:
            start, target = 10 - length - start, 10 - length - target
        if length > 1:
            _select(window.cards, start, start + length - 1)
        _drag(window.cards, start, target + length if target > start else target)
        expected = _reorder(expected, start, length, target)
        _assert_game(window, controller, expected, number)
        assert controller._game.mirror_flag is (flag ^ mirrored_start)


@pytest.mark.parametrize("mirrored", [False, True])
@pytest.mark.parametrize("status,goal", [(m1.GameStatus.SOLVED, SOLVED), (m1.GameStatus.PERFECT, PERFECT)])
def test_terminal_status_priority_lockout_and_restart(open_window, monkeypatch, mirrored, status, goal):
    starting = _reorder(goal, 0, 1, 2)
    hand = starting[::-1] if mirrored else starting
    monkeypatch.setattr(m1, "generate_state", lambda seed, config: GameState.from_hand(hand, rules=RULES_STD))
    controller = m1.GameController(seed_source=lambda: 101)
    submit = Mock(wraps=controller.submit_move)
    monkeypatch.setattr(controller, "submit_move", submit)
    window = open_window(controller)
    old_id = window.cards.state.game_id

    _drag(window.cards, 7 if mirrored else 2, 10 if mirrored else 0)
    expected = goal[::-1] if mirrored else goal
    _assert_game(window, controller, expected, 1, status)
    submit.assert_called_once()
    assert window.game_status.isVisible()
    _drag(window.cards, 0, 10)
    _assert_marker(window.cards, None)
    submit.assert_called_once()
    _assert_game(window, controller, expected, 1, status)

    QTest.mouseClick(window.new_game_button, LEFT)
    _assert_game(window, controller, hand, 0)
    assert window.cards.state.game_id != old_id


def test_restart_during_drag_clears_selection_and_ignores_late_release(game):
    window, controller, submit = game
    view = window.cards
    _drag(view, 0, 10)
    _select(view, 2, 4)
    origin = view.state
    end = _gap(view, 7)
    _mouse(view, PRESS, _rect(view, 3).center())
    _mouse(view, MOVE, end)
    _assert_marker(view, 7)

    QTest.mouseClick(window.new_game_button, LEFT)
    _mouse(view, RELEASE, end)
    view.move_requested.emit(origin, 2, 3, 4)
    submit.assert_called_once()
    _assert_game(window, controller, generate_state(42, None).seq, 0)
    assert view.state.game_id != origin.game_id
    assert _selected(view) == []
    _assert_marker(view, None)


def test_duplicate_release_and_delayed_action_cannot_commit_again(game):
    window, controller, submit = game
    view = window.cards
    origin = view.state
    _drag(view, 0, 10)
    _mouse(view, RELEASE, _gap(view, 10))
    view.move_requested.emit(origin, 0, 1, 9)

    submit.assert_called_once_with(0, 1, 9, origin.game_id, origin.revision)
    _assert_game(window, controller, origin.visible_cards[1:] + origin.visible_cards[:1], 1)


def test_delayed_response_cannot_overwrite_restart(game, monkeypatch):
    window, controller, submit = game

    def commit_then_restart(*args):
        response = submit(*args)
        QTest.mouseClick(window.new_game_button, LEFT)
        return response

    monkeypatch.setattr(controller, "submit_move", commit_then_restart)
    _drag(window.cards, 0, 10)

    submit.assert_called_once()
    _assert_game(window, controller, generate_state(42, None).seq, 0)


def test_older_revision_in_response_cannot_overwrite_visible_state(game, monkeypatch):
    window, controller, submit = game
    older = window.cards.state
    _drag(window.cards, 0, 10)
    current = window.cards.state
    monkeypatch.setattr(controller, "submit_move", lambda *args: older)
    _drag(window.cards, 0, 10)

    _assert_game(window, controller, current.visible_cards, 1)
    assert window.error.isVisible()


@pytest.mark.parametrize("committed", [False, True])
def test_uncertain_move_recovers_by_reading_once_without_repeating(game, monkeypatch, committed):
    window, controller, submit = game
    view = window.cards
    origin = view.state

    def lose_response(*args):
        if committed:
            assert submit(*args) is not None
        raise TimeoutError("response lost")

    uncertain = Mock(side_effect=lose_response)
    read = Mock(wraps=controller.current_view)
    monkeypatch.setattr(controller, "submit_move", uncertain)
    monkeypatch.setattr(controller, "current_view", read)
    _select(view, 2, 4)
    _drag(view, 3, 8)

    uncertain.assert_called_once_with(2, 3, 5, origin.game_id, origin.revision)
    read.assert_called_once_with()
    expected = _reorder(origin.visible_cards, 2, 3, 5) if committed else origin.visible_cards
    _assert_game(window, controller, expected, int(committed))
    assert _selected(view) == ([] if committed else [2, 3, 4])
    assert window.error.isVisible()
    assert ("Spielstand aktualisiert" in window.error.text()) is committed


def test_failed_restart_keeps_confirmed_game_playable(game, monkeypatch):
    window, controller, submit = game
    _drag(window.cards, 0, 10)
    current = window.cards.state
    monkeypatch.setattr(controller, "new_game", Mock(side_effect=RuntimeError("draw failed")))
    QTest.mouseClick(window.new_game_button, LEFT)
    _assert_game(window, controller, current.visible_cards, 1)
    assert window.error.isVisible()

    _drag(window.cards, 9, 0)
    assert submit.call_count == 2
    _assert_game(window, controller, current.visible_cards[-1:] + current.visible_cards[:-1], 2)
    assert not window.error.isVisible()


def test_rendered_cards_match_palette_and_visible_digit_geometry(open_window, monkeypatch):
    hand = ((0, 0), (1, 4), (2, 1), (3, 6), (0, 3), (1, 7), (2, 5), (3, 2), (0, 4), (1, 1))
    monkeypatch.setattr(m1, "generate_state", lambda seed, config: GameState.from_hand(hand, rules=RULES_STD))
    controller = m1.GameController(seed_source=lambda: 101)
    window = open_window(controller)
    _assert_game(window, controller, hand, 0)
    view = window.cards
    palette = (
        ((88, 0, 0), (243, 243, 243)),
        ((128, 108, 0), (245, 245, 245)),
        ((0, 108, 88), (241, 241, 241)),
        ((0, 0, 128), (242, 242, 242)),
    )
    font = QFont("Helvetica Neue")
    font.setPixelSize(100)
    font.setWeight(QFont.Weight.DemiBold)
    image = QImage(view.viewport().size(), QImage.Format.Format_RGB32)
    view.viewport().render(image)
    for card in _row(view):
        digit, = card.childItems()
        assert isinstance(digit, QGraphicsPathItem)
        assert digit.path() == digit_path(card.identity[1] + 1, font)
        left, top = view.mapFromScene(card.scenePos()).toTuple()
        width, height = card.rect().size().toSize().toTuple()
        background, foreground = palette[card.identity[0]]
        assert image.pixelColor(left + 3, top + 3).getRgb()[:3] == background

        bright_pixels = []
        solid_foreground = False
        for y in range(height):
            for x in range(width):
                rgb = image.pixelColor(left + x, top + y).getRgb()[:3]
                if min(rgb) > 160:
                    bright_pixels.append((x, y))
                    solid_foreground |= rgb == foreground
        assert solid_foreground
        xs, ys = zip(*bright_pixels)
        assert max(ys) - min(ys) + 1 == pytest.approx(height * 0.60, abs=2)
        assert (min(xs) + max(xs) + 1) / 2 == pytest.approx(width / 2, abs=1.5)
        assert (min(ys) + max(ys) + 1) / 2 == pytest.approx(height / 2, abs=1.5)
