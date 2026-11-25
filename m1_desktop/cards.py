"""M1 card rendering and mouse gestures adapted from the PySide6 prototype."""

from bisect import bisect_right

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QTransform,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
)

from core.domain_types import Token
from m1_controller import GameStatus, GameViewState


CARD_WIDTH = 72
CARD_HEIGHT = 108
CARD_GAP = 12
CARD_COUNT = 10
CARD_STYLE = (
    ((88, 0, 0), (243, 243, 243)),
    ((128, 108, 0), (245, 245, 245)),
    ((0, 108, 88), (241, 241, 241)),
    ((0, 0, 128), (242, 242, 242)),
)


def digit_path(value: int, font: QFont) -> QPainterPath:
    path = QPainterPath()
    path.addText(0, 0, font, str(value))
    path.setFillRule(Qt.FillRule.WindingFill)
    scale = CARD_HEIGHT * 0.60 / path.boundingRect().height()
    path = QTransform.fromScale(scale, scale).map(path)
    path.translate(QPointF(CARD_WIDTH / 2, CARD_HEIGHT / 2) - path.boundingRect().center())
    return path


class CardItem(QGraphicsRectItem):
    def __init__(self, identity: Token, digit: QPainterPath) -> None:
        super().__init__(0, 0, CARD_WIDTH, CARD_HEIGHT)
        self.identity = identity
        background, foreground = CARD_STYLE[identity[0]]
        self.setPen(QPen(Qt.PenStyle.NoPen))
        self.setBrush(QColor(*background))
        number = QGraphicsPathItem(digit, self)
        number.setPen(QPen(Qt.PenStyle.NoPen))
        number.setBrush(QColor(*foreground))


class CardView(QGraphicsView):
    move_requested = Signal(object, int, int, int)

    def __init__(self) -> None:
        scene = QGraphicsScene()
        super().__init__()
        scene.setParent(self)
        self.setScene(scene)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QColor("#202631"))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        font = QFont("Helvetica Neue")
        font.setPixelSize(100)
        font.setWeight(QFont.Weight.DemiBold)
        self._digits = {value: digit_path(value, font) for value in range(1, 9)}
        self._state: GameViewState | None = None
        self._cards: list[CardItem] = []

        row_width = CARD_COUNT * (CARD_WIDTH + CARD_GAP) - CARD_GAP
        self._row = QRectF(36, 80, row_width, CARD_HEIGHT)
        self._drop_area = self._row.adjusted(-24, 0, 24, 0)
        self._selection_area = QRectF(self._drop_area.left(), 24, self._drop_area.width(), 44)
        self._centers = [
            self._card_left(index) + CARD_WIDTH / 2 for index in range(CARD_COUNT)
        ]
        scene.setSceneRect(0, 0, row_width + 72, self._row.bottom() + 52)
        self.setMinimumSize(scene.sceneRect().size().toSize())

        accent = QColor("#78caff")
        self._selection_pen = QPen(accent, 3)
        self._no_pen = QPen(Qt.PenStyle.NoPen)
        self._marquee = scene.addRect(QRectF(), QPen(accent, 1), QColor(120, 202, 255, 54))
        self._marker = scene.addLine(0, 0, 0, 0, QPen(accent, 3))
        for overlay in (self._marquee, self._marker):
            overlay.setZValue(1)
            overlay.hide()

        self._selection: range | None = None
        self._press: QPointF | None = None
        self._selecting = False
        self._moving: range | None = None
        self._dragging = False
        self._drag_state: GameViewState | None = None

    @property
    def state(self) -> GameViewState | None:
        return self._state

    def show_state(self, state: GameViewState) -> None:
        self.cancel_gesture()
        self._selection = None
        scene = self.scene()
        for card in self._cards:
            scene.removeItem(card)
        self._cards = []
        for index, token in enumerate(state.visible_cards):
            card = CardItem(token, self._digits[token[1] + 1])
            card.setPos(self._card_left(index), self._row.top())
            scene.addItem(card)
            self._cards.append(card)
        self._state = state

    def cancel_gesture(self) -> None:
        self._marker.hide()
        self._marquee.hide()
        self._press = None
        self._selecting = False
        self._moving = None
        self._dragging = False
        self._drag_state = None

    def _card_left(self, index: int) -> float:
        return self._row.left() + index * (CARD_WIDTH + CARD_GAP)

    def _card_index_at(self, position: QPointF) -> int | None:
        if self._row.contains(position):
            for index, card in enumerate(self._cards):
                if card.rect().contains(card.mapFromScene(position)):
                    return index
        return None

    def _set_selection(self, selection: range | None) -> None:
        if selection == self._selection:
            return
        self._selection = selection
        for index, card in enumerate(self._cards):
            selected = selection is not None and index in selection
            card.setPen(self._selection_pen if selected else self._no_pen)

    def _update_selection(self, start_x: float, end_x: float) -> None:
        left, right = sorted((start_x, end_x))
        left = max(left, self._selection_area.left())
        right = min(right, self._selection_area.right())
        self._marquee.setRect(
            left, self._selection_area.top(), right - left, self._selection_area.height()
        )
        self._marquee.setVisible(left < right)
        covered = [
            index for index, card in enumerate(self._cards)
            if max(left, card.x()) < min(right, card.x() + CARD_WIDTH)
        ]
        self._set_selection(range(covered[0], covered[-1] + 1) if covered else None)

    def _insertion_gap(self, position: QPointF, moving: range) -> int | None:
        if not self._drop_area.contains(position):
            return None
        if not self.viewport().rect().contains(self.mapFromScene(position)):
            return None
        gap = bisect_right(self._centers, position.x())
        if moving.start <= gap <= moving.stop:
            return None
        return gap

    def _update_marker(self, position: QPointF, moving: range) -> None:
        gap = self._insertion_gap(position, moving)
        if gap is None:
            self._marker.hide()
            return
        x = self._card_left(gap) - CARD_GAP / 2
        self._marker.setLine(x, self._row.top(), x, self._row.bottom())
        self._marker.show()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        self.cancel_gesture()
        if self._state is None or self._state.status is not GameStatus.PLAYING:
            event.accept()
            return

        self._press = self.mapToScene(event.position().toPoint())
        index = self._card_index_at(self._press)
        self._selecting = self._selection_area.contains(self._press)
        if index is not None:
            if self._selection is not None and index in self._selection:
                self._moving = self._selection
            else:
                self._moving = range(index, index + 1)
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.mousePressEvent(event)
        else:
            super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._press is None or not event.buttons() & Qt.MouseButton.LeftButton:
            super().mouseMoveEvent(event)
            return

        position = self.mapToScene(event.position().toPoint())
        delta = position - self._press
        threshold = QApplication.startDragDistance()
        if self._selecting and (self._dragging or abs(delta.x()) >= threshold):
            self._dragging = True
            self._update_selection(self._press.x(), position.x())
        elif self._moving is not None and (self._dragging or delta.manhattanLength() >= threshold):
            if not self._dragging:
                # The drop must use the snapshot on which the drag began.
                self._drag_state = self._state
                if self._moving != self._selection:
                    self._set_selection(None)
            self._dragging = True
            self._update_marker(position, self._moving)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._press is None:
            super().mouseReleaseEvent(event)
            return

        position = self.mapToScene(event.position().toPoint())
        moving = self._moving
        origin = self._drag_state
        gap = None
        if self._dragging:
            if self._selecting:
                self._update_selection(self._press.x(), position.x())
            elif moving is not None:
                gap = self._insertion_gap(position, moving)
        elif moving is None and self._card_index_at(position) is None:
            if (position - self._press).manhattanLength() < QApplication.startDragDistance():
                self._set_selection(None)

        self.cancel_gesture()
        event.accept()
        if gap is not None and moving is not None and origin is not None:
            remaining_index = gap - len(moving) if gap > moving.stop else gap
            self.move_requested.emit(origin, moving.start, len(moving), remaining_index)
