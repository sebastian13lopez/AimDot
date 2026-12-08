"""Pestaña de ajustes: atajos, inicio con Windows y carpeta de configuración."""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import __version__, autostart
from core.controller import AppController
from ui.hotkeys_panel import HotkeysPanel


class SettingsPage:
    """Rellena la pestaña «Ajustes» del panel de controles."""

    def __init__(self, controller: AppController, layout: QVBoxLayout, parent: QWidget) -> None:
        self._controller = controller
        self._parent = parent

        self.hotkeys = HotkeysPanel(controller)
        self.hotkeys.setTitle("ATAJOS GLOBALES")
        layout.addWidget(self.hotkeys)

        startup = QGroupBox("INICIO")
        startup_layout = QVBoxLayout(startup)
        startup_layout.setContentsMargins(0, 4, 0, 0)
        self.autostart_check = QCheckBox("Iniciar con Windows")
        self.autostart_check.setChecked(autostart.is_enabled())
        self.minimized_check = QCheckBox("Iniciar minimizado en la bandeja")
        self.minimized_check.setChecked(controller.config.general.start_minimized)
        hint = QLabel("Al iniciar con Windows, AimDot siempre arranca en la bandeja.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        startup_layout.addWidget(self.autostart_check)
        startup_layout.addWidget(self.minimized_check)
        startup_layout.addWidget(hint)
        layout.addWidget(startup)

        about = QGroupBox("ACERCA DE")
        about_layout = QVBoxLayout(about)
        about_layout.setContentsMargins(0, 4, 0, 0)
        text = QLabel(
            f"AimDot {__version__}. Es solo una ventana transparente encima de la "
            "pantalla: no inyecta código, no lee ni escribe la memoria del juego "
            "y no engancha DirectX ni Vulkan."
        )
        text.setObjectName("muted")
        text.setWordWrap(True)
        folder = QPushButton("Abrir carpeta de configuración")
        folder.clicked.connect(self._open_folder)
        about_layout.addWidget(text)
        about_layout.addWidget(folder)
        layout.addWidget(about)
        layout.addStretch(1)

        self.autostart_check.toggled.connect(self._on_autostart)
        self.minimized_check.toggled.connect(controller.set_start_minimized)

    def _on_autostart(self, enabled: bool) -> None:
        try:
            if enabled:
                autostart.enable()
            else:
                autostart.disable()
        except OSError as error:
            QMessageBox.warning(self._parent, "AimDot", f"No se pudo cambiar el inicio con Windows: {error}")
            self.autostart_check.blockSignals(True)
            self.autostart_check.setChecked(autostart.is_enabled())
            self.autostart_check.blockSignals(False)

    def _open_folder(self) -> None:
        directory = self._controller.store.directory
        directory.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))
