"""Punto de entrada de AimDot."""

from __future__ import annotations

import signal
import sys

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from core.config import ConfigStore
from core.controller import AppController
from core.hotkeys import ACTIONS
from ui.main_window import MainWindow
from ui.translation import install_spanish


def _temporary_icon() -> QIcon:
    """Icono provisional dibujado en memoria (el definitivo llega en la etapa 6)."""
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    color = QColor("#00FF88")
    for rect in (QRect(14, 2, 4, 10), QRect(14, 20, 4, 10), QRect(2, 14, 10, 4), QRect(20, 14, 10, 4)):
        painter.fillRect(rect, color)
    painter.end()
    return QIcon(pixmap)


def main() -> int:
    app = QApplication(sys.argv)  # Activa el modo DPI por monitor
    app.setApplicationName("AimDot")
    app.setQuitOnLastWindowClosed(False)
    install_spanish(app)
    icon = _temporary_icon()
    app.setWindowIcon(icon)

    store = ConfigStore()
    loaded = store.load()
    controller = AppController(store, loaded.config)
    window = MainWindow(controller)

    tray = QSystemTrayIcon(icon, app)
    tray.setToolTip("AimDot")
    menu = QMenu()
    menu.addAction("Mostrar configuración", window.open)
    menu.addSeparator()
    menu.addAction("Salir de AimDot", app.quit)
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: window.open() if reason == QSystemTrayIcon.ActivationReason.Trigger else None
    )
    tray.show()

    def warn(message: str) -> None:
        tray.showMessage("AimDot", message, QSystemTrayIcon.MessageIcon.Warning, 8000)

    controller.warning.connect(warn)
    app.aboutToQuit.connect(controller.flush)
    app.aboutToQuit.connect(controller.stop_hotkeys)

    controller.overlay.show()
    window.open()
    if loaded.warning:
        warn(loaded.warning)
    failed = [ACTIONS[a] for a, s in controller.start_hotkeys().items() if not s.ok]
    if failed:
        warn("Atajos no disponibles: " + ", ".join(failed) + ". Revísalos en la configuración.")

    # Permite cerrar con Ctrl+C desde la consola sin usar temporizadores.
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    code = app.exec()
    tray.hide()
    return code


if __name__ == "__main__":
    sys.exit(main())
