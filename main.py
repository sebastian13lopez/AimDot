"""Punto de entrada de AimDot (etapa 1: overlay básico)."""

from __future__ import annotations

import argparse
import signal
import sys

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from core.models import CrosshairSettings, Placement
from overlay import win32
from overlay.window import OverlayWindow


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="AimDot", description="Overlay de mirilla")
    parser.add_argument("--monitor", type=int, default=0, help="índice del monitor (0 = principal)")
    parser.add_argument("--offset-x", type=int, default=0, help="desplazamiento horizontal en px")
    parser.add_argument("--offset-y", type=int, default=0, help="desplazamiento vertical en px")
    parser.add_argument("--monitores", action="store_true", help="lista los monitores y sale")
    return parser.parse_args(argv)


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
    args = _parse_args(sys.argv[1:])

    app = QApplication(sys.argv[:1])  # Activa el modo DPI por monitor
    app.setApplicationName("AimDot")
    app.setQuitOnLastWindowClosed(False)

    if args.monitores:
        for index, m in enumerate(win32.list_monitors()):
            primary = " (principal)" if m.primary else ""
            print(f"{index}: {m.width}x{m.height} en ({m.left}, {m.top}){primary}")
        return 0

    overlay = OverlayWindow(
        CrosshairSettings(),
        Placement(args.monitor, args.offset_x, args.offset_y),
    )
    overlay.show()

    # Menú mínimo en la bandeja para poder cerrar la app.
    tray = QSystemTrayIcon(_temporary_icon(), app)
    tray.setToolTip("AimDot")
    menu = QMenu()
    menu.addAction("Salir de AimDot", app.quit)
    tray.setContextMenu(menu)
    tray.show()

    # Permite cerrar con Ctrl+C desde la consola sin usar temporizadores.
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    code = app.exec()
    tray.hide()
    return code


if __name__ == "__main__":
    sys.exit(main())
