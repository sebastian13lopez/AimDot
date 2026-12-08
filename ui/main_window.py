"""Ventana de configuración: cabecera, aviso y tres paneles (perfiles, vista previa, controles)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QGuiApplication, QHideEvent, QKeySequence, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core import __version__
from core.controller import AppController
from core.images import BACKGROUND_FILTER, ImageError
from core.models import SCENES, CrosshairSettings
from ui.controls_panel import ControlsPanel
from ui.logo import logo_pixmap
from ui.preview import ZOOMS, PreviewWidget
from ui.profile_panel import ProfilePanel
from ui.settings_page import SettingsPage
from ui.theme import dark_title_bar
from ui.widgets import ToggleSwitch

FULLSCREEN_NOTICE = (
    "Pon el juego en «Pantalla completa en ventana». En «Pantalla completa» "
    "exclusiva la mirilla no se ve."
)

# Tamaños de la ventana (en píxeles lógicos: Qt los escala con el DPI).
MIN_SIZE = (940, 580)
DEFAULT_SIZE = (1240, 800)


def _card(title: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    """Tarjeta con esquinas redondeadas y título opcional."""
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(10)
    if title:
        label = QLabel(title)
        label.setObjectName("cardTitle")
        layout.addWidget(label)
    return frame, layout


class MainWindow(QWidget):
    """Al cerrarla solo se oculta: la mirilla sigue activa desde la bandeja."""

    hidden_to_tray = Signal()

    def __init__(self, controller: AppController) -> None:
        super().__init__()
        self.setObjectName("root")
        self.setWindowTitle("AimDot")
        self.setMinimumSize(*MIN_SIZE)
        self._fit_to_screen()
        self._controller = controller
        self._quitting = False
        self._configuring_timer = QTimer(self)
        self._configuring_timer.setSingleShot(True)
        self._configuring_timer.setInterval(50)
        self._configuring_timer.timeout.connect(self._update_configuring)

        # Paneles
        self.profiles = ProfilePanel(controller)
        self.preview = PreviewWidget()
        self.panel = ControlsPanel(controller.images)
        self.settings = SettingsPage(controller, self.panel.add_page("Ajustes"), self)
        self.hotkeys = self.settings.hotkeys

        reset = QPushButton("Restaurar todo el perfil")
        reset.setToolTip("Devuelve todos los ajustes de la mirilla activa a los de fábrica.")
        reset.clicked.connect(self._reset)
        self.panel.crosshair_layout.addSpacing(8)
        self.panel.crosshair_layout.addWidget(reset)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 18)
        layout.setSpacing(12)
        layout.addLayout(self._build_header())
        layout.addWidget(self._build_banner())

        body = QHBoxLayout()
        body.setSpacing(12)
        left, left_layout = _card()
        left.setMinimumWidth(236)
        left.setMaximumWidth(280)
        left.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        left_layout.addWidget(self.profiles)
        body.addWidget(left, 2)
        body.addWidget(self._build_preview_card(), 5)
        right, right_layout = _card()
        right.setMinimumWidth(340)
        right.setMaximumWidth(460)
        right_layout.setContentsMargins(12, 8, 6, 12)
        right_layout.addWidget(self.panel)
        body.addWidget(right, 3)
        layout.addLayout(body, 1)

        # Conexiones
        self.panel.set_values(controller.config.crosshair, controller.config.placement)
        self.panel.crosshair_changed.connect(controller.set_crosshair)
        self.panel.placement_changed.connect(controller.set_placement)
        controller.profile_switched.connect(self._show_crosshair)
        controller.active_crosshair_changed.connect(self._update_preview)
        controller.profiles_changed.connect(self._update_titles)
        controller.overlay_visibility_changed.connect(self._sync_visible)
        controller.hotkeys_status.connect(lambda _status: self._update_toggle_hint())
        self.settings.hide_check.toggled.connect(lambda _on: self._update_configuring())
        self._update_preview(controller.config.crosshair)
        self._update_titles()
        self._update_toggle_hint()
        self._load_scene()

        app = QApplication.instance()
        assert isinstance(app, QApplication)
        app.screenAdded.connect(lambda _s: self.panel.refresh_monitors())
        app.screenRemoved.connect(lambda _s: self.panel.refresh_monitors())
        app.applicationStateChanged.connect(lambda _state: self._configuring_timer.start())

    def _fit_to_screen(self) -> None:
        """Tamaño inicial que cabe en la pantalla, también con escalado del 125 % o 150 %."""
        screen = QGuiApplication.primaryScreen()
        width, height = DEFAULT_SIZE
        if screen is not None:
            available = screen.availableGeometry()
            width = max(MIN_SIZE[0], min(width, int(available.width() * 0.92)))
            height = max(MIN_SIZE[1], min(height, int(available.height() * 0.9)))
        self.resize(width, height)

    # ----- Construcción -----

    def _build_header(self) -> QHBoxLayout:
        logo = QLabel()
        logo.setPixmap(logo_pixmap(34, self.devicePixelRatioF()))
        name = QLabel("AimDot")
        name.setObjectName("appName")
        version = QLabel(f"v{__version__}")
        version.setObjectName("version")

        self.visible_switch = ToggleSwitch()
        self.visible_switch.setChecked(self._controller.overlay_visible)
        self.visible_switch.setToolTip("Muestra u oculta la mirilla en pantalla.")
        self.visible_switch.toggled.connect(self._controller.set_overlay_visible)
        self.visible_label = QLabel("Mirilla visible")
        self.toggle_hint = QLabel()
        self.toggle_hint.setObjectName("muted")
        self.toggle_hint.setToolTip("Atajo global para mostrar u ocultar la mirilla.")
        self.suppressed_label = QLabel("Oculta mientras configuras")
        self.suppressed_label.setObjectName("statusOk")
        self.suppressed_label.setToolTip(
            "La mirilla vuelve en cuanto pasas al juego. Se puede cambiar en Ajustes › Comportamiento."
        )
        self.suppressed_label.hide()

        header = QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(logo)
        header.addWidget(name)
        header.addWidget(version, 0, Qt.AlignmentFlag.AlignBottom)
        header.addStretch(1)
        header.addWidget(self.suppressed_label)
        header.addSpacing(6)
        header.addWidget(self.toggle_hint)
        header.addSpacing(6)
        header.addWidget(self.visible_label)
        header.addWidget(self.visible_switch)
        return header

    def _build_banner(self) -> QFrame:
        banner = QFrame()
        banner.setObjectName("banner")
        layout = QHBoxLayout(banner)
        layout.setContentsMargins(14, 8, 14, 8)
        icon = QLabel("⚠")
        text = QLabel(FULLSCREEN_NOTICE)
        text.setWordWrap(True)
        layout.addWidget(icon)
        layout.addWidget(text, 1)
        self.banner_text = text
        return banner

    def _build_preview_card(self) -> QFrame:
        card, layout = _card()
        self.preview_title = QLabel()
        self.preview_title.setObjectName("cardTitle")

        self.scene_combo = QComboBox()
        for key, label in SCENES.items():
            self.scene_combo.addItem(label, key)
        self.scene_combo.setToolTip("Fondo para comprobar el contraste de la mirilla.")
        self.scene_combo.currentIndexChanged.connect(lambda _i: self._on_scene(self.scene_combo.currentData()))

        self.capture_button = QPushButton("Elegir captura…")
        self.capture_button.setToolTip(
            "Usa una captura de tu juego como fondo (PNG, JPG, BMP o WebP). "
            "Se muestra a tamaño real, como se verá la mirilla en pantalla."
        )
        self.capture_button.clicked.connect(self._choose_capture)

        controls = QHBoxLayout()
        controls.setSpacing(6)
        controls.addWidget(self.scene_combo)
        controls.addWidget(self.capture_button)
        controls.addStretch(1)
        self.zoom_group = QButtonGroup(self)
        for zoom in ZOOMS:
            button = QPushButton(f"{zoom}×")
            button.setObjectName("segment")
            button.setCheckable(True)
            button.setChecked(zoom == 1)
            button.setToolTip("Tamaño real" if zoom == 1 else f"Ampliar {zoom} veces")
            self.zoom_group.addButton(button, zoom)
            controls.addWidget(button)
        self.zoom_group.idClicked.connect(self.preview.set_zoom)

        hint = QLabel("A 1× ves la mirilla al tamaño exacto que tendrá en el juego.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(self.preview_title)
        layout.addLayout(controls)
        layout.addWidget(self.preview, 1)
        layout.addWidget(hint)
        return card

    # ----- Ventana -----

    def open(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        dark_title_bar(self)
        self._update_configuring()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802
        super().hideEvent(event)
        self._update_configuring()

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() in (QEvent.Type.WindowStateChange, QEvent.Type.ActivationChange):
            # Al minimizar desde Windows, el aviso llega antes de que el estado
            # quede actualizado: se comprueba un instante después.
            self._configuring_timer.start()

    def allow_close(self) -> None:
        """Se llama al salir de AimDot o al cerrar la sesión de Windows.

        Si la ventana siguiera ignorando el cierre, Qt cancelaría la salida.
        """
        self._quitting = True

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._quitting:
            event.accept()
            return
        event.ignore()
        self.hide()
        self.hidden_to_tray.emit()

    # ----- Reacciones -----

    def _update_configuring(self) -> None:
        """La ventana está delante (visible, sin minimizar y con AimDot activo)."""
        active = QGuiApplication.applicationState() == Qt.ApplicationState.ApplicationActive
        configuring = self.isVisible() and not self.isMinimized() and active
        self._controller.set_configuring(configuring)
        self.suppressed_label.setVisible(self._controller.overlay_suppressed)

    def _load_scene(self) -> None:
        general = self._controller.config.general
        self.scene_combo.blockSignals(True)
        self.scene_combo.setCurrentIndex(max(0, self.scene_combo.findData(general.preview_scene)))
        self.scene_combo.blockSignals(False)
        self._apply_scene(general.preview_scene)

    def _apply_scene(self, scene: str) -> None:
        capture = None
        if scene == "custom":
            capture = self._controller.backgrounds.load(self._controller.config.general.preview_image)
        self.capture_button.setVisible(scene == "custom")
        self.preview.set_scene(scene, capture)

    def _on_scene(self, scene: str) -> None:
        self._controller.set_general(preview_scene=scene)
        self._apply_scene(scene)
        if scene == "custom" and not self._controller.config.general.preview_image:
            self._choose_capture()

    def _choose_capture(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Elegir captura del juego", "", BACKGROUND_FILTER)
        if path:
            self.load_capture(Path(path))

    def load_capture(self, path: Path) -> None:
        try:
            name = self._controller.backgrounds.import_background(path)
        except ImageError as error:
            QMessageBox.warning(self, "AimDot", str(error))
            return
        self._controller.set_general(preview_image=name, preview_scene="custom")
        self.scene_combo.setCurrentIndex(self.scene_combo.findData("custom"))
        self._apply_scene("custom")

    def _show_crosshair(self, crosshair: CrosshairSettings) -> None:
        self.panel.set_values(crosshair, self._controller.config.placement)

    def _update_preview(self, crosshair: CrosshairSettings) -> None:
        self.preview.set_crosshair(crosshair, self._controller.images.load(crosshair.image_name))

    def _update_titles(self) -> None:
        name = self._controller.config.active_profile.name
        self.preview_title.setText(f"VISTA PREVIA · {name.upper()}")

    def _sync_visible(self, visible: bool) -> None:
        self.visible_switch.blockSignals(True)
        self.visible_switch.setChecked(visible)
        self.visible_switch.blockSignals(False)
        self.suppressed_label.setVisible(self._controller.overlay_suppressed)

    def _update_toggle_hint(self) -> None:
        text = self._controller.config.hotkeys.toggle
        sequence = QKeySequence.fromString(text, QKeySequence.SequenceFormat.PortableText)
        native = sequence.toString(QKeySequence.SequenceFormat.NativeText)
        status = self._controller.hotkeys.status.get("toggle")
        self.toggle_hint.setText(native if text and (status is None or status.ok) else "")

    def _reset(self) -> None:
        name = self._controller.config.active_profile.name
        answer = QMessageBox.question(
            self, "Restaurar perfil", f"¿Devolver «{name}» a los valores por defecto?"
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._controller.reset_active()
