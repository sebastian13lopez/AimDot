"""Ventana de configuración (provisional; el diseño final llega en la etapa 5)."""

from __future__ import annotations

from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import QPushButton, QScrollArea, QVBoxLayout, QWidget

from core.controller import AppController
from core.models import CrosshairSettings, Placement
from ui.controls_panel import ControlsPanel


class MainWindow(QWidget):
    """Al cerrarla solo se oculta: la mirilla sigue activa desde la bandeja."""

    def __init__(self, controller: AppController) -> None:
        super().__init__()
        self.setWindowTitle("AimDot — Configuración")
        self.resize(460, 760)
        self._controller = controller

        self.panel = ControlsPanel(controller.images)
        self.panel.set_values(controller.config.crosshair, controller.config.placement)
        self.panel.crosshair_changed.connect(controller.set_crosshair)
        self.panel.placement_changed.connect(controller.set_placement)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.panel)

        reset = QPushButton("Restaurar valores por defecto")
        reset.clicked.connect(self._reset)

        layout = QVBoxLayout(self)
        layout.addWidget(scroll, 1)
        layout.addWidget(reset)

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

    def _reset(self) -> None:
        self.panel.set_values(CrosshairSettings(), Placement())
        self._controller.set_crosshair(CrosshairSettings())
        self._controller.set_placement(Placement())
