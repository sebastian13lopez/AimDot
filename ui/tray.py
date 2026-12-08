"""Icono de la bandeja: abrir, mostrar/ocultar mirilla, cambiar de perfil y salir."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from core.controller import AppController
from ui.logo import app_icon

_PS = QKeySequence.SequenceFormat.PortableText
_NATIVE = QKeySequence.SequenceFormat.NativeText


def _shortcut_label(text: str) -> str:
    """Texto legible de un atajo, en el idioma del sistema (p. ej. «Ctrl+Alt+Derecha»)."""
    return QKeySequence.fromString(text, _PS).toString(_NATIVE) if text else ""


class TrayIcon(QSystemTrayIcon):
    def __init__(
        self,
        controller: AppController,
        open_window: Callable[[], None],
        quit_app: Callable[[], None] = QApplication.quit,
    ) -> None:
        super().__init__(app_icon())
        self._controller = controller
        self._open_window = open_window

        self.menu = QMenu()
        open_action = self.menu.addAction("Abrir AimDot", open_window)
        font = open_action.font()
        font.setBold(True)
        open_action.setFont(font)
        self.menu.addSeparator()

        self.visible_action = QAction("Mostrar mirilla", self.menu, checkable=True)
        self.visible_action.toggled.connect(controller.set_overlay_visible)
        self.menu.addAction(self.visible_action)

        self.profiles_menu = self.menu.addMenu("Perfil")
        self.next_action = self.menu.addAction("Perfil siguiente", lambda: controller.step_profile(+1))
        self.previous_action = self.menu.addAction("Perfil anterior", lambda: controller.step_profile(-1))
        self.menu.addSeparator()
        self.quit_action = self.menu.addAction("Salir de AimDot", quit_app)
        self.setContextMenu(self.menu)

        self._group = QActionGroup(self.menu)
        self._group.setExclusive(True)

        self.activated.connect(self._on_activated)
        controller.profiles_changed.connect(self.refresh)
        controller.overlay_visibility_changed.connect(self._sync_visible)
        controller.hotkeys_status.connect(lambda _status: self._update_shortcuts())
        self.refresh()
        self._sync_visible(controller.overlay_visible)
        self._update_shortcuts()

    def refresh(self) -> None:
        """Reconstruye el submenú de perfiles y la descripción del icono."""
        self.profiles_menu.clear()
        for action in self._group.actions():
            self._group.removeAction(action)
        for index, profile in enumerate(self._controller.profiles):
            action = QAction(profile.name, self.profiles_menu, checkable=True)
            action.setChecked(index == self._controller.active_index)
            action.triggered.connect(lambda _checked=False, i=index: self._controller.select_profile(i))
            self._group.addAction(action)
            self.profiles_menu.addAction(action)
        self.setToolTip(f"AimDot — {self._controller.config.active_profile.name}")

    def _sync_visible(self, visible: bool) -> None:
        self.visible_action.blockSignals(True)
        self.visible_action.setChecked(visible)
        self.visible_action.blockSignals(False)

    def _update_shortcuts(self) -> None:
        """Muestra el atajo de cada acción a la derecha del menú."""
        hotkeys = self._controller.config.hotkeys
        for action, text, key in (
            (self.visible_action, "Mostrar mirilla", hotkeys.toggle),
            (self.next_action, "Perfil siguiente", hotkeys.next_profile),
            (self.previous_action, "Perfil anterior", hotkeys.previous_profile),
        ):
            label = _shortcut_label(key)
            action.setText(f"{text}\t{label}" if label else text)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._open_window()
