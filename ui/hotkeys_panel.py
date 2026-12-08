"""Sección de atajos globales: grabar combinaciones y ver si están activas."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFocusEvent, QKeySequence
from PySide6.QtWidgets import (
    QGridLayout,
    QKeySequenceEdit,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from core.controller import AppController
from core.hotkeys import ACTIONS, HotkeyError, HotkeySettings, HotkeyStatus, parse_hotkey

_PS = QKeySequence.SequenceFormat.PortableText


class HotkeyEdit(QKeySequenceEdit):
    """Campo que graba una sola combinación y avisa al ganar o perder el foco."""

    focus_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMaximumSequenceLength(1)
        self.setClearButtonEnabled(True)

    def text(self) -> str:
        return self.keySequence().toString(_PS)

    def setText(self, text: str) -> None:  # noqa: N802
        self.setKeySequence(QKeySequence.fromString(text, _PS))

    def focusInEvent(self, event: QFocusEvent) -> None:  # noqa: N802
        super().focusInEvent(event)
        self.focus_changed.emit(True)

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802
        super().focusOutEvent(event)
        self.focus_changed.emit(False)


class HotkeysPanel(QWidget):
    """Va dentro de la sección «Atajos globales» de Ajustes (su «Restablecer» llama a reset)."""

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self.edits: dict[str, HotkeyEdit] = {}
        self.labels: dict[str, QLabel] = {}
        self._local_errors: dict[str, str] = {}

        grid = QGridLayout()
        for row, (action, title) in enumerate(ACTIONS.items()):
            edit = HotkeyEdit()
            edit.setToolTip(f"{title}: haz clic y pulsa la combinación. La X lo desactiva.")
            status = QLabel()
            status.setWordWrap(True)
            grid.addWidget(QLabel(title), row * 2, 0)
            grid.addWidget(edit, row * 2, 1)
            grid.addWidget(status, row * 2 + 1, 1)
            self.edits[action] = edit
            self.labels[action] = status
            edit.editingFinished.connect(self._apply)
            edit.keySequenceChanged.connect(self._on_changed)
            edit.focus_changed.connect(controller.suspend_hotkeys)
        grid.setColumnStretch(1, 1)

        hint = QLabel("Funcionan aunque el juego tenga el foco. Haz clic en un campo y pulsa la combinación.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(grid)
        layout.addWidget(hint)

        self._load(controller.config.hotkeys)
        controller.hotkeys_status.connect(self.show_status)
        self.show_status(controller.hotkeys.status)

    def _load(self, settings: HotkeySettings) -> None:
        for action, edit in self.edits.items():
            edit.blockSignals(True)
            edit.setText(getattr(settings, action))
            edit.blockSignals(False)

    def show_status(self, status: dict[str, HotkeyStatus]) -> None:
        for action, label in self.labels.items():
            if action in self._local_errors:
                label.setText(self._local_errors[action])
                self._style(label, "statusError")
                continue
            item = status.get(action)
            if item is None:
                label.clear()
                continue
            label.setText(("✓ " if item.ok and item.message != "Desactivado" else "") + item.message)
            if not item.ok:
                self._style(label, "statusError")
            elif item.message == "Desactivado":
                self._style(label, "statusOff")
            else:
                self._style(label, "statusOk")

    @staticmethod
    def _style(label: QLabel, name: str) -> None:
        if label.objectName() != name:
            label.setObjectName(name)
            label.style().unpolish(label)
            label.style().polish(label)

    def _on_changed(self, sequence: QKeySequence) -> None:
        # El botón de borrar no emite editingFinished: se aplica al vaciarse.
        if sequence.isEmpty():
            self._apply()

    def _apply(self) -> None:
        """Valida las combinaciones y aplica las correctas."""
        current = self._controller.config.hotkeys
        values: dict[str, str] = {}
        self._local_errors.clear()
        for action, edit in self.edits.items():
            text = edit.text()
            if text:
                try:
                    text = parse_hotkey(text).text
                except HotkeyError as error:
                    self._local_errors[action] = str(error)
                    text = getattr(current, action)  # Se conserva el anterior
            values[action] = text
        self._controller.set_hotkeys(HotkeySettings(**values))
        self.show_status(self._controller.hotkeys.status)

    def reset(self) -> None:
        """Vuelve a los atajos de fábrica."""
        self._local_errors.clear()
        self._load(HotkeySettings())
        self._controller.set_hotkeys(HotkeySettings())
        self.show_status(self._controller.hotkeys.status)
