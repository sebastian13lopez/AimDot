"""Ventana de configuración: cabecera, aviso y tres paneles (perfiles, vista previa, controles)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent, QGuiApplication, QKeySequence, QShowEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import __version__
from core.controller import AppController
from core.models import CrosshairSettings
from ui.controls_panel import ControlsPanel
from ui.logo import logo_pixmap
from ui.preview import SCENES, ZOOMS, PreviewWidget
from ui.profile_panel import ProfilePanel
from ui.settings_page import SettingsPage
from ui.theme import dark_title_bar
from ui.widgets import ToggleSwitch

FULLSCREEN_NOTICE = (
    "Pon el juego en «Pantalla completa en ventana». En «Pantalla completa» "
    "exclusiva la mirilla no se ve."
)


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
        self.setMinimumSize(1100, 680)
        self.resize(1240, 800)
        self._controller = controller
        self._quitting = False

        # Paneles
        self.profiles = ProfilePanel(controller)
        self.preview = PreviewWidget()
        self.panel = ControlsPanel(controller.images)
        self.settings = SettingsPage(controller, self.panel.add_page("Ajustes"), self)
        self.hotkeys = self.settings.hotkeys

        reset = QPushButton("Restaurar este perfil")
        reset.clicked.connect(self._reset)
        self.panel.crosshair_layout.addWidget(reset)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 18)
        layout.setSpacing(12)
        layout.addLayout(self._build_header())
        layout.addWidget(self._build_banner())

        body = QHBoxLayout()
        body.setSpacing(12)
        left, left_layout = _card()
        left.setFixedWidth(250)
        left_layout.addWidget(self.profiles)
        body.addWidget(left)
        body.addWidget(self._build_preview_card(), 1)
        right, right_layout = _card()
        right.setFixedWidth(400)
        right_layout.setContentsMargins(12, 8, 6, 12)
        right_layout.addWidget(self.panel)
        body.addWidget(right)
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
        self._update_preview(controller.config.crosshair)
        self._update_titles()
        self._update_toggle_hint()

        app = QGuiApplication.instance()
        assert isinstance(app, QGuiApplication)
        app.screenAdded.connect(lambda _s: self.panel.refresh_monitors())
        app.screenRemoved.connect(lambda _s: self.panel.refresh_monitors())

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
        self.visible_switch.toggled.connect(self._controller.set_overlay_visible)
        self.visible_label = QLabel("Mirilla visible")
        self.toggle_hint = QLabel()
        self.toggle_hint.setObjectName("muted")

        header = QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(logo)
        header.addWidget(name)
        header.addWidget(version, 0, Qt.AlignmentFlag.AlignBottom)
        header.addStretch(1)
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
        top = QHBoxLayout()
        self.preview_title = QLabel()
        self.preview_title.setObjectName("cardTitle")
        top.addWidget(self.preview_title)
        top.addStretch(1)

        self.scene_combo = QComboBox()
        for key, label in SCENES.items():
            self.scene_combo.addItem(label, key)
        self.scene_combo.currentIndexChanged.connect(
            lambda _i: self.preview.set_scene(self.scene_combo.currentData())
        )
        top.addWidget(self.scene_combo)

        self.zoom_group = QButtonGroup(self)
        for zoom in ZOOMS:
            button = QPushButton(f"{zoom}×")
            button.setObjectName("segment")
            button.setCheckable(True)
            button.setChecked(zoom == 1)
            button.setToolTip("Tamaño real" if zoom == 1 else f"Ampliar {zoom} veces")
            self.zoom_group.addButton(button, zoom)
            top.addWidget(button)
        self.zoom_group.idClicked.connect(self.preview.set_zoom)

        hint = QLabel("A 1× ves la mirilla al tamaño exacto que tendrá en el juego.")
        hint.setObjectName("muted")
        layout.addLayout(top)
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

