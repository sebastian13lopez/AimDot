"""Controles reutilizables: deslizador con número, selector de color, secciones
plegables, selector visual de estilos e interruptor."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPaintEvent, QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSpinBox,
    QButtonGroup,
    QColorDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.models import CrosshairSettings, normalize_color
from core.paths import resource_path
from overlay.renderer import render_crosshair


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
        self._spin.setFixedWidth(72)
        self._spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._spin.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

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
        self._swatch.setFixedSize(40, 30)
        self._swatch.setCursor(Qt.CursorShape.PointingHandCursor)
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
            f"background-color: {self._color}; border: 2px solid #2E3440; border-radius: 7px;"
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


class CollapsibleSection(QFrame):
    """Sección con título que se pliega y botón «Restablecer» opcional.

    Los controles se añaden a `form` (un QFormLayout).
    """

    reset_requested = Signal()

    def __init__(self, title: str, reset_tip: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("section")
        self.header = QToolButton()
        self.header.setObjectName("sectionHeader")
        self.header.setText(title.upper())
        self.header.setCheckable(True)
        self.header.setChecked(True)
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setIconSize(QSize(10, 10))
        self.header.setToolTip("Mostrar u ocultar esta sección")

        self.reset_button = QPushButton("Restablecer")
        self.reset_button.setObjectName("link")
        self.reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_button.setToolTip(reset_tip or "Volver a los valores de fábrica de esta sección")
        self.reset_button.setVisible(reset_tip is not None)
        self.reset_button.clicked.connect(self.reset_requested)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(self.header)
        top.addStretch(1)
        top.addWidget(self.reset_button)

        self.body = QWidget()
        self.form = QFormLayout(self.body)
        self.form.setContentsMargins(0, 2, 0, 4)
        self.form.setHorizontalSpacing(12)
        self.form.setVerticalSpacing(9)
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 4)
        layout.setSpacing(6)
        layout.addLayout(top)
        layout.addWidget(self.body)

        self.header.toggled.connect(self.set_expanded)
        self.set_expanded(True)

    def set_expanded(self, expanded: bool) -> None:
        self.header.setChecked(expanded)
        self.body.setVisible(expanded)
        self.header.setIcon(QIcon(resource_path(f"assets/icons/chevron-{'down' if expanded else 'right'}.svg").as_posix()))

    def is_expanded(self) -> bool:
        return self.header.isChecked()


# Ajustes de muestra para las miniaturas (caben en unos 32 px).
_THUMB_SAMPLES: dict[str, dict[str, object]] = {
    "cross": {"length": 8, "gap": 3},
    "cross_dot": {"length": 7, "gap": 3, "dot_size": 2},
    "dot": {"dot_size": 7},
    "circle": {"circle_radius": 11},
    "circle_dot": {"circle_radius": 11, "dot_size": 3},
    "cross_circle": {"length": 4, "gap": 3, "circle_radius": 12},
    "t": {"length": 8, "gap": 3},
    "x": {"length": 7, "gap": 3},
    "cross_split": {"length": 11, "vertical_length": 4, "gap": 3},
    "chevron": {"length": 13, "gap": 0},
    "triangle": {"circle_radius": 12},
    "square": {"circle_radius": 9},
    "circle_segmented": {"circle_radius": 12, "gap": 7, "segments": 4},
}


class StylePicker(QWidget):
    """Cuadrícula de miniaturas para elegir el estilo de mirilla."""

    style_changed = Signal(str)
    _TILE = 46
    _SPACING = 6

    def __init__(self, styles: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.buttons: dict[str, QToolButton] = {}
        for key, label in styles.items():
            button = QToolButton(self)
            button.setObjectName("styleTile")
            button.setCheckable(True)
            button.setFixedSize(self._TILE, self._TILE)
            button.setIconSize(QSize(self._TILE - 10, self._TILE - 10))
            button.setToolTip(label)
            button.setAccessibleName(label)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self._group.addButton(button)
            self.buttons[key] = button
            button.clicked.connect(lambda _checked=False, k=key: self.style_changed.emit(k))
        self.update_thumbnails("#00FF88")

    def style(self) -> str:  # type: ignore[override]
        for key, button in self.buttons.items():
            if button.isChecked():
                return key
        return next(iter(self.buttons))

    def set_style(self, key: str) -> None:
        if key in self.buttons:
            self.buttons[key].setChecked(True)

    def update_thumbnails(self, color: str) -> None:
        """Dibuja las miniaturas con el color actual de la mirilla."""
        self._last_color = color
        ratio = self.devicePixelRatioF()
        side = round((self._TILE - 10) * ratio)
        for key, button in self.buttons.items():
            pixmap = QPixmap(side, side)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            if key == "image":
                font = QFont(self.font())
                font.setPixelSize(round(11 * ratio))
                font.setBold(True)
                painter.setFont(font)
                painter.setPen(QColor("#C9CED8"))
                painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "PNG")
            else:
                sample = _THUMB_SAMPLES.get(key, {})
                settings = CrosshairSettings(style=key, color=color, thickness=2, **sample)  # type: ignore[arg-type]
                image = render_crosshair(settings)
                # Se amplía con el escalado de pantalla para que se vea igual de grande.
                target = min(side, round(image.width() * ratio))
                image = image.scaled(
                    target, target, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
                offset = round(-3 * ratio) if key == "chevron" else 0
                painter.drawImage((side - image.width()) // 2, (side - image.height()) // 2 + offset, image)
            painter.end()
            pixmap.setDevicePixelRatio(ratio)
            button.setIcon(QIcon(pixmap))

    # ----- Colocación en cuadrícula según el ancho disponible -----

    def _columns(self, width: int) -> int:
        return max(1, (width + self._SPACING) // (self._TILE + self._SPACING))

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        rows = -(-len(self.buttons) // self._columns(width))
        return rows * (self._TILE + self._SPACING) - self._SPACING

    def sizeHint(self) -> QSize:  # noqa: N802
        width = 7 * (self._TILE + self._SPACING) - self._SPACING
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        width = 4 * (self._TILE + self._SPACING) - self._SPACING
        return QSize(width, self.heightForWidth(width))

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        columns = self._columns(self.width())
        for index, button in enumerate(self.buttons.values()):
            row, column = divmod(index, columns)
            button.move(column * (self._TILE + self._SPACING), row * (self._TILE + self._SPACING))

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            self.update_thumbnails(self._last_color)


class ToggleSwitch(QAbstractButton):
    """Interruptor de encendido/apagado."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(self.sizeHint())

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(42, 24)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        track = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setBrush(QColor("#00E5FF" if self.isChecked() else "#3A404C"))
        painter.drawRoundedRect(track, track.height() / 2, track.height() / 2)
        knob = track.height() - 6
        x = track.right() - knob - 3 if self.isChecked() else track.left() + 3
        painter.setBrush(QColor("#00232A" if self.isChecked() else "#C9CED8"))
        painter.drawEllipse(QRectF(x, track.top() + 3, knob, knob))
        painter.end()
