"""Logo e icono de AimDot (archivos de assets/AimDot logo)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from core.paths import resource_path

LOGO_DIR = "assets/AimDot logo"


def app_icon() -> QIcon:
    """Icono de Windows con todos sus tamaños (bandeja, ventana y barra de tareas)."""
    return QIcon(str(resource_path(f"{LOGO_DIR}/AimDot.ico")))


def logo_pixmap(size: int, ratio: float = 1.0) -> QPixmap:
    """Símbolo vectorial con fondo transparente, nítido con cualquier escalado."""
    physical = round(size * ratio)
    pixmap = QPixmap(physical, physical)
    pixmap.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(str(resource_path(f"{LOGO_DIR}/logo.svg")))
    if renderer.isValid():
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter)
        painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap
