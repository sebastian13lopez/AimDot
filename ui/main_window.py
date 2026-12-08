"""Ventana de configuración (provisional; el diseño final llega en la etapa 5)."""

from __future__ import annotations

from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.controller import AppController
from core.models import CrosshairSettings
from ui.controls_panel import ControlsPanel
from ui.hotkeys_panel import HotkeysPanel
from ui.profile_panel import ProfilePanel


class MainWindow(QWidget):
    """Al cerrarla solo se oculta: la mirilla sigue activa desde la bandeja."""

    def __init__(self, controller: AppController) -> None:
        super().__init__()
        self.setWindowTitle("AimDot — Configuración")
        self.resize(720, 760)
        self._controller = controller

        self.profiles = ProfilePanel(controller)
        self.profiles.setFixedWidth(230)

        self.panel = ControlsPanel(controller.images)
        self.panel.set_values(controller.config.crosshair, controller.config.placement)
        self.panel.crosshair_changed.connect(controller.set_crosshair)
        self.panel.placement_changed.connect(controller.set_placement)
        controller.profile_switched.connect(self._show_crosshair)

        self.hotkeys = HotkeysPanel(controller)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self.panel)
        content_layout.addWidget(self.hotkeys)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)

        reset = QPushButton("Restaurar este perfil a los valores por defecto")
        reset.clicked.connect(self._reset)

        right = QVBoxLayout()
        right.addWidget(scroll, 1)
        right.addWidget(reset)

        layout = QHBoxLayout(self)
        layout.addWidget(self.profiles)
        layout.addLayout(right, 1)

        app = QGuiApplication.instance()
        assert isinstance(app, QGuiApplication)
        app.screenAdded.connect(lambda _s: self.panel.refresh_monitors())
        app.screenRemoved.connect(lambda _s: self.panel.refresh_monitors())

    def open(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        event.ignore()
        self.hide()

    def _show_crosshair(self, crosshair: CrosshairSettings) -> None:
        self.panel.set_values(crosshair, self._controller.config.placement)

    def _reset(self) -> None:
        name = self._controller.config.active_profile.name
        answer = QMessageBox.question(
            self, "Restaurar perfil", f"¿Devolver «{name}» a los valores por defecto?"
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._controller.reset_active()
