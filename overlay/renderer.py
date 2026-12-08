"""Dibujo de la mirilla sobre una imagen transparente.

El mismo renderizado servirá para el overlay y para la vista previa. La imagen
es cuadrada, de lado par, y su centro geométrico es el centro de la mirilla.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

from core.models import CIRCLE_STYLES, CROSS_STYLES, DOT_STYLES, CrosshairSettings

# Margen libre alrededor del dibujo para el suavizado de bordes.
_MARGIN = 4
# Tamaño máximo en pantalla de una imagen propia.
_MAX_IMAGE_SIDE = 512


def _image_target_size(settings: CrosshairSettings, image: QImage) -> QSize:
    """Tamaño de la imagen propia tras aplicar la escala y el máximo."""
    scale = settings.image_scale / 100
    width, height = image.width() * scale, image.height() * scale
    limit = min(1.0, _MAX_IMAGE_SIDE / max(width, height))
    return QSize(max(1, round(width * limit)), max(1, round(height * limit)))


def canvas_size(settings: CrosshairSettings, image: QImage | None = None) -> int:
    """Lado (par) de la imagen necesaria para contener la mirilla, ya rotada."""
    rotated = settings.rotation % 90 != 0
    o = settings.outline_thickness if settings.outline_enabled else 0
    t = settings.thickness
    reach = 0.0

    if settings.style == "image":
        if image is not None:
            size = _image_target_size(settings, image)
            w, h = size.width(), size.height()
            reach = math.hypot(w, h) / 2 if rotated else max(w, h) / 2
    else:
        if settings.style in CROSS_STYLES:
            along = t / 2 + settings.gap + settings.length + o
            reach = math.hypot(along, t / 2 + o) if rotated else along
        if settings.style in DOT_STYLES:
            reach = max(reach, settings.dot_size / 2 + o)
        if settings.style in CIRCLE_STYLES:
            reach = max(reach, settings.circle_radius + t / 2 + o)

    return (math.ceil(reach) + _MARGIN) * 2


def _arm_rects(settings: CrosshairSettings, size: int) -> list[QRectF]:
    """Rectángulos de los brazos, alineados a píxeles enteros para que salgan nítidos.

    La separación se mide desde el borde del cuadrado central, así los brazos
    quedan simétricos también con grosores impares.
    """
    t, gap, length = settings.thickness, settings.gap, settings.length
    if settings.style not in CROSS_STYLES or length <= 0:
        return []
    start = size // 2 - (t + 1) // 2  # Borde superior/izquierdo del centro
    end = start + t
    arms = (
        (settings.arm_top and settings.style != "t", QRectF(start, start - gap - length, t, length)),
        (settings.arm_bottom, QRectF(start, end + gap, t, length)),
        (settings.arm_left, QRectF(start - gap - length, start, length, t)),
        (settings.arm_right, QRectF(end + gap, start, length, t)),
    )
    rects = [rect for enabled, rect in arms if enabled]
    if rects and gap == 0:
        rects.append(QRectF(start, start, t, t))  # Rellena el hueco central
    return rects


def _center(settings: CrosshairSettings, size: int) -> float:
    """Coordenada del centro exacto de las líneas (x e y son iguales)."""
    t = settings.thickness
    return size // 2 - (t + 1) // 2 + t / 2


def _dot_rect(settings: CrosshairSettings, size: int) -> QRectF | None:
    """Punto central, concéntrico con la cruz."""
    d = settings.dot_size
    if settings.style not in DOT_STYLES:
        return None
    origin = int(_center(settings, size) - d / 2)
    return QRectF(origin, origin, d, d)


def _draw_shapes(painter: QPainter, settings: CrosshairSettings, size: int, grow: int, color: QColor) -> None:
    """Dibuja todas las formas engordadas `grow` píxeles (0 = relleno, >0 = contorno)."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)

    for rect in _arm_rects(settings, size):
        painter.drawRect(rect.adjusted(-grow, -grow, grow, grow))

    dot = _dot_rect(settings, size)
    if dot is not None:
        grown = dot.adjusted(-grow, -grow, grow, grow)
        # Los puntos muy pequeños van cuadrados para que no se difuminen.
        if settings.dot_size <= 3:
            painter.drawRect(grown)
        else:
            painter.drawEllipse(grown)

    if settings.style in CIRCLE_STYLES:
        center = _center(settings, size)
        pen = QPen(color)
        pen.setWidthF(settings.thickness + grow * 2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        radius = settings.circle_radius
        painter.drawEllipse(QPointF(center, center), radius, radius)


def _draw_image(painter: QPainter, settings: CrosshairSettings, size: int, image: QImage) -> None:
    target = _image_target_size(settings, image)
    if target != image.size():
        image = image.scaled(
            target,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    painter.drawImage(
        QPointF(size // 2 - target.width() // 2, size // 2 - target.height() // 2), image
    )


def render_crosshair(settings: CrosshairSettings, image: QImage | None = None) -> QImage:
    """Genera la imagen de la mirilla a opacidad completa.

    La opacidad se aplica al pintar el resultado, para que los solapes entre
    contorno, brazos y punto no se vean más oscuros. `image` es el PNG propio y
    solo se usa con el estilo "image".
    """
    size = canvas_size(settings, image)
    canvas = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    canvas.fill(Qt.GlobalColor.transparent)

    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    if settings.rotation % 360:
        pivot = size / 2 if settings.style == "image" else _center(settings, size)
        painter.translate(pivot, pivot)
        painter.rotate(settings.rotation)
        painter.translate(-pivot, -pivot)

    if settings.style == "image":
        if image is not None:
            _draw_image(painter, settings, size, image)
    else:
        # Primero todo el contorno y después el relleno, para que no se pisen.
        if settings.outline_enabled:
            _draw_shapes(painter, settings, size, settings.outline_thickness, QColor(settings.outline_color))
        _draw_shapes(painter, settings, size, 0, QColor(settings.color))

    painter.end()
    return canvas
