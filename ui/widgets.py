"""Controles reutilizables: deslizador con número y selector de color."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QWidget,
)

from core.models import normalize_color


class SliderField(QWidget):
    """Deslizador y campo numérico sincronizados."""

    value_changed = Signal(int)

    def __init__(self, low: int, high: int, suffix: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(low, high)
        self._spin = QSpinBox()
        self._spin.setRange(low, high)
        self._spin.setSuffix(suffix)
        self._spin.setMinimumWidth(80)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._slider, 1)
        layout.addWidget(self._spin)

        self._slider.valueChanged.connect(self._spin.setValue)
        self._spin.valueChanged.connect(self._on_spin)

    def value(self) -> int:
        return self._spin.value()

    def setValue(self, value: int) -> None:  # noqa: N802 (estilo Qt)
        self._spin.setValue(value)

    def _on_spin(self, value: int) -> None:
        self._slider.setValue(value)
        self.value_changed.emit(value)


class ColorField(QWidget):
    """Muestra de color (abre el selector) y campo hexadecimal."""

    color_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = "#FFFFFF"
        self._swatch = QPushButton()
        self._swatch.setFixedWidth(48)
        self._swatch.setToolTip("Elegir color")
        self._hex = QLineEdit()
        self._hex.setMaxLength(7)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._swatch)
        layout.addWidget(self._hex, 1)

        self._swatch.clicked.connect(self._open_dialog)
        self._hex.textEdited.connect(self._on_text)
        self._hex.editingFinished.connect(self._restore_text)
        self._refresh()

    def color(self) -> str:
        return self._color

    def setColor(self, color: str) -> None:  # noqa: N802
        normalized = normalize_color(color)
        if normalized is None or normalized == self._color:
            return
        self._color = normalized
        self._refresh()
        self.color_changed.emit(normalized)

    def _refresh(self) -> None:
        self._swatch.setStyleSheet(
            f"background-color: {self._color}; border: 1px solid #555; border-radius: 4px;"
        )
        if normalize_color(self._hex.text()) != self._color:
            self._hex.setText(self._color)

    def _on_text(self, text: str) -> None:
        # Se aplica en cuanto hay seis dígitos, sin reescribir lo que se teclea.
        if normalize_color(text) is not None:
            self.setColor(text)

    def _restore_text(self) -> None:
        self._hex.setText(self._color)

    def _open_dialog(self) -> None:
        """Selector con vista en vivo; al cancelar se recupera el color anterior."""
        original = self._color
        dialog = QColorDialog(QColor(original), self.window())
        dialog.currentColorChanged.connect(lambda c: self.setColor(c.name()))
        if dialog.exec():
            self.setColor(dialog.selectedColor().name())
        else:
            self.setColor(original)
        dialog.deleteLater()
