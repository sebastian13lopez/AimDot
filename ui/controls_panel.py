"""Panel con todos los controles de personalización de la mirilla.

Los controles están agrupados en secciones plegables, cada una con su botón
«Restablecer». Las filas que no afectan al estilo elegido se ocultan.
"""

from __future__ import annotations

from dataclasses import fields, replace
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.images import ImageError, ImageStore
from core.models import LIMITS, OPACITY_LIMITS, STYLE_FIELDS, STYLES, CrosshairSettings, Placement
from overlay import win32
from ui.widgets import CollapsibleSection, ColorField, SliderField, StylePicker

# Controles numéricos que se corresponden 1 a 1 con un campo del modelo.
_SLIDER_FIELDS = (
    "length",
    "vertical_length",
    "thickness",
    "gap",
    "dot_size",
    "circle_radius",
    "segments",
    "outline_thickness",
    "rotation",
    "image_scale",
)
_SUFFIX = {"rotation": "°", "image_scale": " %", "segments": ""}
_ARMS = {
    "arm_top": "Arriba",
    "arm_bottom": "Abajo",
    "arm_left": "Izquierda",
    "arm_right": "Derecha",
}

# Campos que devuelve a fábrica el «Restablecer» de cada sección.
_SECTION_FIELDS = {
    "style": ("style", "color", "opacity", "rotation"),
    "size": ("length", "vertical_length", "thickness", "gap", "dot_size", "circle_radius", "segments"),
    "arms": tuple(_ARMS),
    "outline": ("outline_enabled", "outline_color", "outline_thickness"),
    "image": ("image_scale",),
}

# Textos de ayuda de cada control.
_TIPS = {
    "color": "Color de la mirilla. Haz clic en la muestra o escribe un código #RRGGBB.",
    "opacity": "Transparencia de toda la mirilla: 100 % es totalmente opaca.",
    "rotation": "Gira la mirilla alrededor de su centro.",
    "length": "Longitud de cada brazo, en píxeles de pantalla.",
    "vertical_length": "Longitud de los brazos de arriba y abajo.",
    "thickness": "Grosor de las líneas.",
    "gap": "Hueco entre el centro y el comienzo de cada brazo.",
    "dot_size": "Diámetro del punto central.",
    "circle_radius": "Tamaño de la figura: distancia del centro al borde.",
    "segments": "Número de tramos en que se divide el círculo.",
    "outline_enabled": "Borde de otro color alrededor de la mirilla: mejora el contraste.",
    "outline_color": "Color del contorno.",
    "outline_thickness": "Grosor del contorno.",
    "image_scale": "Tamaño de la imagen propia respecto al original.",
    "monitor": "Pantalla en la que se dibuja la mirilla.",
    "offset_x": "Mueve la mirilla a la derecha (+) o a la izquierda (−) del centro.",
    "offset_y": "Mueve la mirilla hacia abajo (+) o hacia arriba (−) del centro.",
}


def _scroll_page(tabs: QTabWidget, title: str) -> QVBoxLayout:
    content = QWidget()
    layout = QVBoxLayout(content)
    layout.setContentsMargins(2, 0, 10, 10)
    layout.setSpacing(2)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(content)
    tabs.addTab(scroll, title)
    return layout


class ControlsPanel(QTabWidget):
    """Edita los ajustes y avisa con señales de cada cambio."""

    crosshair_changed = Signal(object)  # CrosshairSettings
    placement_changed = Signal(object)  # Placement

    def __init__(self, images: ImageStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._images = images
        self._image_name = ""
        self._loading = False  # Evita emitir señales mientras se cargan valores

        self.style_picker = StylePicker(STYLES)
        self.sliders: dict[str, SliderField] = {
            name: SliderField(*LIMITS[name], suffix=_SUFFIX.get(name, " px")) for name in _SLIDER_FIELDS
        }
        self.opacity_slider = SliderField(
            round(OPACITY_LIMITS[0] * 100), round(OPACITY_LIMITS[1] * 100), suffix=" %"
        )
        self.color_field = ColorField()
        self.outline_color_field = ColorField()
        self.outline_check = QCheckBox("Activar contorno")
        self.arm_checks = {name: QCheckBox(label) for name, label in _ARMS.items()}

        self.image_button = QPushButton("Elegir PNG…")
        self.image_button.setToolTip("Usa un PNG con fondo transparente (máx. 1024×1024 px y 5 MB).")
        self.image_label = QLabel()
        self.image_label.setObjectName("muted")
        self.image_label.setWordWrap(True)

        self.monitor_combo = QComboBox()
        self.offset_x = SliderField(*LIMITS["offset_x"], suffix=" px")
        self.offset_y = SliderField(*LIMITS["offset_y"], suffix=" px")
        self.center_button = QPushButton("Centrar (desplazamiento 0, 0)")
        self.center_button.setToolTip("Devuelve la mirilla al centro exacto del monitor.")

        self.sections: dict[str, CollapsibleSection] = {}
        self._build_layout()
        self._set_tooltips()
        self._connect()
        self.refresh_monitors()

    # ----- Construcción -----

    def add_page(self, title: str) -> QVBoxLayout:
        """Añade una pestaña desplazable y devuelve su layout."""
        return _scroll_page(self, title)

    def _section(self, key: str, title: str, layout: QVBoxLayout, reset_tip: str | None) -> CollapsibleSection:
        section = CollapsibleSection(title, reset_tip)
        self.sections[key] = section
        layout.addWidget(section)
        return section

    def _build_layout(self) -> None:
        layout = self.crosshair_layout = self.add_page("Mirilla")

        form = self._section("style", "Estilo", layout, "Vuelve al estilo, color, opacidad y giro de fábrica").form
        form.addRow(self.style_picker)
        form.addRow("Color", self.color_field)
        form.addRow("Opacidad", self.opacity_slider)
        form.addRow("Rotación", self.sliders["rotation"])

        form = self._section("size", "Dimensiones", layout, "Vuelve a las medidas de fábrica").form
        form.addRow("Largo", self.sliders["length"])
        form.addRow("Largo vertical", self.sliders["vertical_length"])
        form.addRow("Grosor", self.sliders["thickness"])
        form.addRow("Separación", self.sliders["gap"])
        form.addRow("Punto", self.sliders["dot_size"])
        form.addRow("Tamaño", self.sliders["circle_radius"])
        form.addRow("Tramos", self.sliders["segments"])

        form = self._section("arms", "Brazos", layout, "Vuelve a mostrar los cuatro brazos").form
        arms = QGridLayout()
        arms.setVerticalSpacing(10)
        for index, check in enumerate(self.arm_checks.values()):
            arms.addWidget(check, index // 2, index % 2)
        form.addRow(arms)

        form = self._section("outline", "Contorno", layout, "Vuelve al contorno negro de 1 px").form
        form.addRow(self.outline_check)
        form.addRow("Color", self.outline_color_field)
        form.addRow("Grosor", self.sliders["outline_thickness"])

        form = self._section("image", "Imagen propia", layout, "Vuelve a la escala 100 %").form
        form.addRow(self.image_button)
        form.addRow(self.image_label)
        form.addRow("Escala", self.sliders["image_scale"])
        layout.addStretch(1)

        position = self.add_page("Posición")
        section = self._section("position", "Monitor y desplazamiento", position, "Monitor principal y sin desplazamiento")
        form = section.form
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
        form.addRow(note)
        position.addStretch(1)

    def _set_tooltips(self) -> None:
        """Ayuda breve en cada control y en su etiqueta."""
        widgets = {
            **self.sliders,
            "opacity": self.opacity_slider,
            "color": self.color_field,
            "outline_color": self.outline_color_field,
            "outline_enabled": self.outline_check,
            "monitor": self.monitor_combo,
            "offset_x": self.offset_x,
            "offset_y": self.offset_y,
        }
        for name, widget in widgets.items():
            tip = _TIPS.get(name)
            if not tip:
                continue
            widget.setToolTip(tip)
            for section in self.sections.values():
                label = section.form.labelForField(widget)
                if label is not None:
                    label.setToolTip(tip)
        for name, check in self.arm_checks.items():
            check.setToolTip(f"Mostrar u ocultar el brazo de {_ARMS[name].lower()}.")

    def _connect(self) -> None:
        self.style_picker.style_changed.connect(self._on_crosshair_edit)
        for slider in (*self.sliders.values(), self.opacity_slider):
            slider.value_changed.connect(self._on_crosshair_edit)
        for field in (self.color_field, self.outline_color_field):
            field.color_changed.connect(self._on_crosshair_edit)
        for check in (self.outline_check, *self.arm_checks.values()):
            check.toggled.connect(self._on_crosshair_edit)
        self.color_field.color_changed.connect(self.style_picker.update_thumbnails)
        self.image_button.clicked.connect(self._choose_image)

        for key, fields_ in _SECTION_FIELDS.items():
            self.sections[key].reset_requested.connect(lambda f=fields_: self._reset_fields(f))
        self.sections["position"].reset_requested.connect(self._reset_position)

        self.monitor_combo.currentIndexChanged.connect(self._on_placement_edit)
        self.offset_x.value_changed.connect(self._on_placement_edit)
        self.offset_y.value_changed.connect(self._on_placement_edit)
        self.center_button.clicked.connect(self._center)

    # ----- Valores -----

    def set_values(self, crosshair: CrosshairSettings, placement: Placement) -> None:
        """Muestra unos ajustes sin emitir señales de cambio."""
        self._loading = True
        try:
            self.style_picker.set_style(crosshair.style)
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
        self.style_picker.update_thumbnails(crosshair.color)
        self._update_enabled()

    def crosshair(self) -> CrosshairSettings:
        values: dict[str, object] = {name: s.value() for name, s in self.sliders.items()}
        values.update({name: check.isChecked() for name, check in self.arm_checks.items()})
        return CrosshairSettings(
            style=self.style_picker.style(),
            color=self.color_field.color(),
            opacity=self.opacity_slider.value() / 100,
            outline_enabled=self.outline_check.isChecked(),
            outline_color=self.outline_color_field.color(),
            image_name=self._image_name,
            **values,  # type: ignore[arg-type]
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

    def field_shown(self, name: str) -> bool:
        """¿Está visible la fila de ese control con el estilo actual?"""
        widget = self.sliders.get(name)
        if widget is None:
            return False
        for section in self.sections.values():
            row, _role = section.form.getWidgetPosition(widget)
            if row >= 0:
                return section.form.isRowVisible(row) and not section.isHidden()
        return False

    # ----- Reacciones -----

    def _reset_fields(self, names: tuple[str, ...]) -> None:
        """«Restablecer» de una sección: solo esos campos vuelven a fábrica."""
        defaults = CrosshairSettings()
        current = self.crosshair()
        changes = {name: getattr(defaults, name) for name in names}
        self.set_values(replace(current, **changes), self.placement())
        self._on_crosshair_edit()

    def _reset_position(self) -> None:
        self._loading = True
        self.monitor_combo.setCurrentIndex(max(0, self.monitor_combo.findData(0)))
        self._loading = False
        self._center()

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
        """Muestra solo los controles que afectan al estilo elegido."""
        style = self.style_picker.style()
        used = STYLE_FIELDS.get(style, frozenset())
        is_image = style == "image"

        size_form = self.sections["size"].form
        visible_rows = 0
        for name in _SECTION_FIELDS["size"]:
            row, _role = size_form.getWidgetPosition(self.sliders[name])
            size_form.setRowVisible(row, name in used)
            visible_rows += name in used
        self.sections["size"].setVisible(visible_rows > 0)
        # Nombres más claros según la figura.
        label = size_form.labelForField(self.sliders["length"])
        if isinstance(label, QLabel):
            label.setText("Largo horizontal" if style == "cross_split" else "Largo")
        label = size_form.labelForField(self.sliders["circle_radius"])
        if isinstance(label, QLabel):
            label.setText("Radio" if style in ("circle", "circle_dot", "cross_circle", "circle_segmented") else "Tamaño")

        self.sections["arms"].setVisible("arms" in used)
        for name, check in self.arm_checks.items():
            check.setEnabled(not (style == "t" and name == "arm_top"))

        self.color_field.setEnabled(not is_image)
        self.sections["outline"].setVisible(not is_image)
        outline = self.outline_check.isChecked()
        self.outline_color_field.setEnabled(outline)
        self.sliders["outline_thickness"].setEnabled(outline)

        self.sections["image"].setVisible(is_image)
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


# Comprobación al importar: todos los campos del modelo tienen control o sección.
assert {f.name for f in fields(CrosshairSettings)} <= {
    *_SLIDER_FIELDS, *_ARMS, "style", "color", "opacity", "outline_enabled", "outline_color", "image_name"
}
