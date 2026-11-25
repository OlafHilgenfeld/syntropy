"""Desktop window and the boundary between Qt gestures and game commands."""

import logging
import sys

from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from m1_controller import GameController, GameStatus, GameViewState

from .cards import CardView


_LOG = logging.getLogger(__name__)


class GameWindow(QWidget):
    def __init__(self, controller: GameController) -> None:
        super().__init__()
        self._controller = controller
        self._starting = False
        self.setWindowTitle("SYNTROPY M1")

        self.cards = CardView()
        self.move_count = QLabel()
        self.game_status = QLabel()
        self.game_status.setStyleSheet("font-weight: bold; font-size: 18px;")
        self.new_game_button = QPushButton("Neues Spiel")
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.hide()

        toolbar = QHBoxLayout()
        toolbar.addWidget(self.game_status)
        toolbar.addWidget(self.move_count)
        toolbar.addStretch()
        toolbar.addWidget(self.new_game_button)
        layout = QVBoxLayout(self)
        layout.addLayout(toolbar)
        layout.addWidget(self.cards)
        layout.addWidget(self.error)

        self.cards.move_requested.connect(self._submit_move)
        self.new_game_button.clicked.connect(self._new_game)
        self._new_game()

    def _present(self, state: GameViewState) -> None:
        self.cards.show_state(state)
        self.move_count.setText(f"Züge: {state.move_count}")
        self.game_status.setText(state.status.value)
        self.error.hide()

    def _new_game(self) -> None:
        if self._starting:
            return
        self.cards.cancel_gesture()
        before = self.cards.state
        self._starting = True
        try:
            state = self._controller.new_game()
        except Exception:
            _LOG.exception("M1 new_game failed")
            self._refresh(before, "Neues Spiel konnte nicht bestätigt werden.")
        else:
            if self.cards.state is before:
                self._present(state)
        finally:
            self._starting = False

    def _submit_move(
        self, origin: GameViewState, start: int, length: int, insertion: int
    ) -> None:
        if self._starting or self.cards.state is not origin:
            return
        if origin.status is not GameStatus.PLAYING:
            return
        try:
            state = self._controller.submit_move(
                start, length, insertion, origin.game_id, origin.revision
            )
        except Exception:
            _LOG.exception("M1 submit_move failed")
            self._refresh(origin, "Zug konnte nicht bestätigt werden.")
            return

        if self.cards.state is not origin:
            return
        if state is None:
            self._refresh(origin)
        elif state.game_id == origin.game_id and state.revision == origin.revision + 1:
            self._present(state)
        else:
            self._refresh(origin, "Unerwartete Antwort auf den Zug.")

    def _refresh(self, before: GameViewState | None, message: str = "") -> None:
        """Recover from an uncertain command using only a fresh read."""
        if self.cards.state is not before:
            return
        try:
            state = self._controller.current_view()
        except Exception:
            _LOG.exception("M1 current_view failed")
            message = f"{message} Aktueller Spielstand konnte nicht abgefragt werden.".strip()
            state = None

        if self.cards.state is not before:
            return
        # A fresh controller read may also reveal a restart with a new opaque ID.
        if state is not None and (
            before is None or state.game_id != before.game_id or state.revision > before.revision
        ):
            self._present(state)
            if message:
                message += " Spielstand aktualisiert."
        if message:
            self.error.setText(message)
            self.error.show()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("SYNTROPY M1")
    try:
        controller = GameController()
    except Exception:
        _LOG.exception("M1 controller initialization failed")
        QMessageBox.critical(None, "SYNTROPY M1", "Die Anwendung konnte nicht gestartet werden.")
        return 1
    window = GameWindow(controller)
    window.show()
    return app.exec()
