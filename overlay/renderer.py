"""Dibujo de la mirilla sobre una imagen transparente.

El mismo renderizado servirá para el overlay y para la vista previa. La imagen
es cuadrada, de lado par, y su centro geométrico es el centro de la mirilla.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from core.models import CrosshairSettings

# Margen libre alrededor del dibujo para el suavizado de bordes.
_MARGIN = 4


def canvas_size(settings: CrosshairSettings) -> int:
    """Lado (par) de la imagen necesaria para contener la mirilla."""
    outline = settings.outline_thickness if settings.outline_enabled else 0
    arm_reach = settings.thickness / 2 + settings.gap + settings.length
    dot_reach = settings.dot_size / 2 if settings.dot_enabled else 0
    reach = int(max(arm_reach, dot_reach) + 0.5) + outline + _MARGIN
    return reach * 2


def _arm_rects(settings: CrosshairSettings, size: int) -> list[QRect]:
    """Rectángulos de los brazos, alineados a píxeles enteros para que salgan nítidos.

    La separación se mide desde el borde del cuadrado central, así los cuatro
    brazos quedan simétricos también con grosores impares.
    """
    t, gap, length = settings.thickness, settings.gap, settings.length
    if t <= 0 or length <= 0:
        return []
    start = size // 2 - (t + 1) // 2  # Borde superior/izquierdo del centro
    end = start + t
    rects = [
        QRect(start, start - gap - length, t, length),  # Arriba
        QRect(start, end + gap, t, length),  # Abajo
        QRect(start - gap - length, start, length, t),  # Izquierda
        QRect(end + gap, start, length, t),  # Derecha
    ]
    if gap == 0:
        rects.append(QRect(start, start, t, t))  # Rellena el hueco central
    return rects


def _dot_rect(settings: CrosshairSettings, size: int) -> QRectF | None:
    """Punto central, concéntrico con la cruz."""
    d = settings.dot_size
    if not settings.dot_enabled or d <= 0:
        return None
    t = settings.thickness
    center = size // 2 - (t + 1) // 2 + t / 2
    origin = int(center - d / 2)
    return QRectF(origin, origin, d, d)


def _draw_dot(painter: QPainter, rect: QRectF, color: QColor, square: bool) -> None:
    """Los puntos muy pequeños se dibujan cuadrados para que no se difuminen."""
    if square:
        painter.fillRect(rect, color)
    else:
        painter.setBrush(color)
        painter.drawEllipse(rect)


def render_crosshair(settings: CrosshairSettings) -> QImage:
    """Genera la imagen de la mirilla a opacidad completa.

    La opacidad se aplica al pintar la imagen, para que los solapes entre
    contorno, brazos y punto no se vean más oscuros.
    """
    size = canvas_size(settings)
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)

    arms = _arm_rects(settings, size)
    dot = _dot_rect(settings, size)
    square_dot = settings.dot_size <= 3  # El contorno usa la misma forma

    # Primero todo el contorno y después el relleno, para que no se pisen.
    if settings.outline_enabled and settings.outline_thickness > 0:
        o = settings.outline_thickness
        outline_color = QColor(settings.outline_color)
        for rect in arms:
            painter.fillRect(rect.adjusted(-o, -o, o, o), outline_color)
        if dot is not None:
            _draw_dot(painter, dot.adjusted(-o, -o, o, o), outline_color, square_dot)

    color = QColor(settings.color)
    for rect in arms:
        painter.fillRect(rect, color)
    if dot is not None:
        _draw_dot(painter, dot, color, square_dot)

    painter.end()
    return image
