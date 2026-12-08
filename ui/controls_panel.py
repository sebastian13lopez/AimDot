"""Panel con todos los controles de personalización de la mirilla."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.images import ImageError, ImageStore
from core.models import (
    CIRCLE_STYLES,
    CROSS_STYLES,
    DOT_STYLES,
    LIMITS,
    OPACITY_LIMITS,
    STYLES,
    CrosshairSettings,
    Placement,
)
from overlay import win32
from ui.widgets import ColorField, SliderField

# Controles numéricos que se corresponden 1 a 1 con un campo del modelo.
_SLIDER_FIELDS = (
    "length",
    "thickness",
    "gap",
    "dot_size",
    "circle_radius",
    "outline_thickness",
    "rotation",
    "image_scale",
)
_ARMS = {
    "arm_top": "Arriba",
    "arm_bottom": "Abajo",
    "arm_left": "Izquierda",
    "arm_right": "Derecha",
}


class ControlsPanel(QTabWidget):
    """Edita los ajustes y avisa con señales de cada cambio."""

    crosshair_changed = Signal(object)  # CrosshairSettings
    placement_changed = Signal(object)  # Placement

    def __init__(self, images: ImageStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._images = images
        self._image_name = ""
        self._loading = False  # Evita emitir señales mientras se cargan valores

        self.style_combo = QComboBox()
        for key, label in STYLES.items():
            self.style_combo.addItem(label, key)

        self.sliders: dict[str, SliderField] = {}
        for name in _SLIDER_FIELDS:
            suffix = {"rotation": "°", "image_scale": " %"}.get(name, " px")
            self.sliders[name] = SliderField(*LIMITS[name], suffix=suffix)
        self.opacity_slider = SliderField(
            round(OPACITY_LIMITS[0] * 100), round(OPACITY_LIMITS[1] * 100), suffix=" %"
        )

        self.color_field = ColorField()
        self.outline_color_field = ColorField()
        self.outline_check = QCheckBox("Activar contorno")
        self.arm_checks = {name: QCheckBox(label) for name, label in _ARMS.items()}

        self.image_button = QPushButton("Elegir PNG…")
        self.image_label = QLabel()
        self.image_label.setWordWrap(True)

        self.monitor_combo = QComboBox()
        self.offset_x = SliderField(*LIMITS["offset_x"], suffix=" px")
        self.offset_y = SliderField(*LIMITS["offset_y"], suffix=" px")
        self.center_button = QPushButton("Centrar (desplazamiento 0, 0)")

        self._build_layout()
        self._connect()
        self.refresh_monitors()

    # ----- Construcción -----

    def add_page(self, title: str) -> QVBoxLayout:
        """Añade una pestaña desplazable y devuelve su layout."""
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(2, 0, 10, 10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        self.addTab(scroll, title)
        return layout

    def _build_layout(self) -> None:
        layout = self.crosshair_layout = self.add_page("Mirilla")

        def group(title: str, target: QVBoxLayout) -> QFormLayout:
            box = QGroupBox(title.upper())
            form = QFormLayout(box)
            form.setContentsMargins(0, 4, 0, 0)
            form.setHorizontalSpacing(14)
            form.setVerticalSpacing(10)
            form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            target.addWidget(box)
            return form

        form = group("Estilo", layout)
        form.addRow("Tipo", self.style_combo)
        form.addRow("Color", self.color_field)
        form.addRow("Opacidad", self.opacity_slider)
        form.addRow("Rotación", self.sliders["rotation"])

        form = group("Dimensiones", layout)
        form.addRow("Largo", self.sliders["length"])
        form.addRow("Grosor", self.sliders["thickness"])
        form.addRow("Separación", self.sliders["gap"])
        form.addRow("Punto", self.sliders["dot_size"])
        form.addRow("Radio círculo", self.sliders["circle_radius"])

        form = group("Brazos de la cruz", layout)
        arms = QGridLayout()
        arms.setVerticalSpacing(10)
        for index, check in enumerate(self.arm_checks.values()):
            arms.addWidget(check, index // 2, index % 2)
        form.addRow(arms)

        form = group("Contorno", layout)
        form.addRow(self.outline_check)
        form.addRow("Color", self.outline_color_field)
        form.addRow("Grosor", self.sliders["outline_thickness"])

        form = group("Imagen propia", layout)
        form.addRow(self.image_button)
        form.addRow(self.image_label)
        form.addRow("Escala", self.sliders["image_scale"])
        layout.addStretch(1)

        position = self.add_page("Posición")
        form = group("Monitor y desplazamiento", position)
        form.addRow("Monitor", self.monitor_combo)
        form.addRow("Desplaz. X", self.offset_x)
        form.addRow("Desplaz. Y", self.offset_y)
        form.addRow(self.center_button)
        note = QLabel(
            "La mirilla se centra sola en el monitor elegido. El desplazamiento "
            "sirve para juegos cuyo punto de mira no está en el centro exacto, y "
            "se aplica a todos los perfiles."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        position.addWidget(note)
        position.addStretch(1)

    def _connect(self) -> None:
        self.style_combo.currentIndexChanged.connect(self._on_crosshair_edit)
        for slider in (*self.sliders.values(), self.opacity_slider):
            slider.value_changed.connect(self._on_crosshair_edit)
        for field in (self.color_field, self.outline_color_field):
            field.color_changed.connect(self._on_crosshair_edit)
        for check in (self.outline_check, *self.arm_checks.values()):
            check.toggled.connect(self._on_crosshair_edit)
        self.image_button.clicked.connect(self._choose_image)

        self.monitor_combo.currentIndexChanged.connect(self._on_placement_edit)
        self.offset_x.value_changed.connect(self._on_placement_edit)
        self.offset_y.value_changed.connect(self._on_placement_edit)
        self.center_button.clicked.connect(self._center)

    # ----- Valores -----

    def set_values(self, crosshair: CrosshairSettings, placement: Placement) -> None:
        """Muestra unos ajustes sin emitir señales de cambio."""
        self._loading = True
        try:
            self.style_combo.setCurrentIndex(self.style_combo.findData(crosshair.style))
            for name, slider in self.sliders.items():
                slider.setValue(getattr(crosshair, name))
            self.opacity_slider.setValue(round(crosshair.opacity * 100))
            self.color_field.setColor(crosshair.color)
            self.outline_color_field.setColor(crosshair.outline_color)
            self.outline_check.setChecked(crosshair.outline_enabled)
            for name, check in self.arm_checks.items():
                check.setChecked(getattr(crosshair, name))
            self._image_name = crosshair.image_name
            self.refresh_monitors(placement.monitor)
            self.offset_x.setValue(placement.offset_x)
            self.offset_y.setValue(placement.offset_y)
        finally:
            self._loading = False
        self._update_enabled()

    def crosshair(self) -> CrosshairSettings:
        values: dict[str, object] = {name: s.value() for name, s in self.sliders.items()}
        values.update({name: check.isChecked() for name, check in self.arm_checks.items()})
        return CrosshairSettings(
            style=self.style_combo.currentData(),
            color=self.color_field.color(),
            opacity=self.opacity_slider.value() / 100,
            outline_enabled=self.outline_check.isChecked(),
            outline_color=self.outline_color_field.color(),
            image_name=self._image_name,
            **values,
        )

    def placement(self) -> Placement:
        return Placement(
            self.monitor_combo.currentData() or 0, self.offset_x.value(), self.offset_y.value()
        )

    def refresh_monitors(self, selected: int | None = None) -> None:
        """Rellena la lista de monitores conservando el elegido, esté o no conectado."""
        if selected is None:
            selected = self.monitor_combo.currentData() or 0
        monitors = win32.list_monitors()
        self.monitor_combo.blockSignals(True)
        self.monitor_combo.clear()
        for index, monitor in enumerate(monitors):
            primary = " (principal)" if monitor.primary else ""
            self.monitor_combo.addItem(
                f"{index + 1}: {monitor.width}×{monitor.height}{primary}", index
            )
        if selected >= len(monitors):
            self.monitor_combo.addItem(f"{selected + 1}: no conectado", selected)
        self.monitor_combo.setCurrentIndex(self.monitor_combo.findData(selected))
        self.monitor_combo.blockSignals(False)

    # ----- Reacciones -----

    def _center(self) -> None:
        self._loading = True
        self.offset_x.setValue(0)
        self.offset_y.setValue(0)
        self._loading = False
        self._on_placement_edit()

    def _on_crosshair_edit(self, *_args: object) -> None:
        if self._loading:
            return
        self._update_enabled()
        self.crosshair_changed.emit(self.crosshair())

    def _on_placement_edit(self, *_args: object) -> None:
        if not self._loading:
            self.placement_changed.emit(self.placement())

    def _update_enabled(self) -> None:
        """Desactiva los controles que no afectan al estilo elegido."""
        style = self.style_combo.currentData()
        is_image = style == "image"
        has_cross = style in CROSS_STYLES

        self.color_field.setEnabled(not is_image)
        self.sliders["length"].setEnabled(has_cross)
        self.sliders["gap"].setEnabled(has_cross)
        self.sliders["thickness"].setEnabled(has_cross or style in CIRCLE_STYLES)
        self.sliders["dot_size"].setEnabled(style in DOT_STYLES)
        self.sliders["circle_radius"].setEnabled(style in CIRCLE_STYLES)
        for name, check in self.arm_checks.items():
            check.setEnabled(has_cross and not (style == "t" and name == "arm_top"))

        self.outline_check.setEnabled(not is_image)
        outline = not is_image and self.outline_check.isChecked()
        self.outline_color_field.setEnabled(outline)
        self.sliders["outline_thickness"].setEnabled(outline)

        self.image_button.setEnabled(is_image)
        self.sliders["image_scale"].setEnabled(is_image)
        self._update_image_label()

    def _update_image_label(self) -> None:
        image = self._images.load(self._image_name)
        if image is not None:
            text = f"Imagen cargada: {image.width()}×{image.height()} px"
        elif self._image_name:
            text = "No se encuentra la imagen guardada. Elige otra."
        else:
            text = "Sin imagen. Elige un PNG con fondo transparente."
        self.image_label.setText(text)

    def _choose_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Elegir mirilla PNG", "", "Imágenes PNG (*.png)")
        if path:
            self.load_image(Path(path))

    def load_image(self, path: Path) -> None:
        try:
            self._image_name = self._images.import_image(path)
        except ImageError as error:
            QMessageBox.warning(self, "AimDot", str(error))
            return
        self._on_crosshair_edit()
