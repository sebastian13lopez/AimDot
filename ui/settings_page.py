"""Pestaña de ajustes: atajos, inicio, comportamiento, presets y carpeta de configuración."""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QCheckBox, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from core import __version__, autostart
from core.config import GeneralSettings
from core.controller import AppController
from ui.hotkeys_panel import HotkeysPanel
from ui.widgets import CollapsibleSection


def _muted(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("muted")
    label.setWordWrap(True)
    return label


class SettingsPage:
    """Rellena la pestaña «Ajustes» del panel de controles."""

    def __init__(self, controller: AppController, layout: QVBoxLayout, parent: QWidget) -> None:
        self._controller = controller
        self._parent = parent
        self.sections: dict[str, CollapsibleSection] = {}

        # Atajos globales
        section = self._add(layout, "hotkeys", "Atajos globales", "Vuelve a Ctrl+Alt+H, Ctrl+Alt+→ y Ctrl+Alt+←")
        self.hotkeys = HotkeysPanel(controller)
        section.form.addRow(self.hotkeys)
        section.reset_requested.connect(self.hotkeys.reset)

        # Comportamiento
        section = self._add(layout, "behavior", "Comportamiento", "Vuelve a las opciones de fábrica")
        general = controller.config.general
        self.hide_check = QCheckBox("Ocultar mirilla mientras configuro")
        self.hide_check.setChecked(general.hide_while_configuring)
        self.hide_check.setToolTip(
            "Mientras esta ventana está delante, la mirilla real se oculta para no verla "
            "duplicada con la vista previa. Vuelve en cuanto pasas al juego."
        )
        self.autostart_check = QCheckBox("Iniciar con Windows")
        self.autostart_check.setChecked(autostart.is_enabled())
        self.autostart_check.setToolTip("Abre AimDot en la bandeja al iniciar sesión en Windows.")
        self.minimized_check = QCheckBox("Iniciar minimizado en la bandeja")
        self.minimized_check.setChecked(general.start_minimized)
        self.minimized_check.setToolTip("Al abrir AimDot no se muestra esta ventana, solo la mirilla.")
        section.form.addRow(self.hide_check)
        section.form.addRow(self.autostart_check)
        section.form.addRow(self.minimized_check)
        section.form.addRow(_muted("Al iniciar con Windows, AimDot siempre arranca en la bandeja."))
        section.reset_requested.connect(self._reset_behavior)

        # Presets de fábrica
        section = self._add(layout, "presets", "Presets de fábrica", None)
        self.presets_button = QPushButton("Añadir los presets que falten")
        self.presets_button.setToolTip("Vuelve a crear los presets de fábrica que hayas borrado o renombrado.")
        self.presets_button.clicked.connect(self._restore_presets)
        section.form.addRow(self.presets_button)

        # Acerca de
        section = self._add(layout, "about", "Acerca de", None)
        section.form.addRow(
            _muted(
                f"AimDot {__version__}. Es solo una ventana transparente encima de la "
                "pantalla: no inyecta código, no lee ni escribe la memoria del juego "
                "y no engancha DirectX ni Vulkan."
            )
        )
        folder = QPushButton("Abrir carpeta de configuración")
        folder.setToolTip(str(controller.store.directory))
        folder.clicked.connect(self._open_folder)
        section.form.addRow(folder)
        layout.addStretch(1)

        self.hide_check.toggled.connect(lambda on: controller.set_general(hide_while_configuring=on))
        self.autostart_check.toggled.connect(self._on_autostart)
        self.minimized_check.toggled.connect(controller.set_start_minimized)

    def _add(self, layout: QVBoxLayout, key: str, title: str, reset_tip: str | None) -> CollapsibleSection:
        section = CollapsibleSection(title, reset_tip)
        self.sections[key] = section
        layout.addWidget(section)
        return section

    def _reset_behavior(self) -> None:
        defaults = GeneralSettings()
        self.hide_check.setChecked(defaults.hide_while_configuring)
        self.minimized_check.setChecked(defaults.start_minimized)
        self.autostart_check.setChecked(False)

    def _restore_presets(self) -> None:
        added = self._controller.restore_missing_presets()
        text = f"Se han añadido {added} presets." if added else "Ya tienes todos los presets de fábrica."
        QMessageBox.information(self._parent, "AimDot", text)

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
