"""Dibujo de la mirilla sobre una imagen transparente.

El mismo renderizado sirve para el overlay y para la vista previa. La imagen
es cuadrada, de lado par, y su centro geométrico es el centro de la mirilla.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPainterPathStroker, QPen

from core.models import CIRCLE_STYLES, CROSS_STYLES, DOT_STYLES, PATH_STYLES, CrosshairSettings

# Margen libre alrededor del dibujo para el suavizado de bordes.
_MARGIN = 4
# Tamaño máximo en pantalla de una imagen propia.
_MAX_IMAGE_SIDE = 512
# Límite de las esquinas en punta: deja afilados los ángulos de 60° del triángulo.
_MITER_LIMIT = 4.0


def _image_target_size(settings: CrosshairSettings, image: QImage) -> QSize:
    """Tamaño de la imagen propia tras aplicar la escala y el máximo."""
    scale = settings.image_scale / 100
    width, height = image.width() * scale, image.height() * scale
    limit = min(1.0, _MAX_IMAGE_SIDE / max(width, height))
    return QSize(max(1, round(width * limit)), max(1, round(height * limit)))


def total_rotation(settings: CrosshairSettings) -> int:
    """Giro real en grados: la X diagonal es una cruz girada 45° más."""
    return (settings.rotation + (45 if settings.style == "x" else 0)) % 360


def canvas_size(settings: CrosshairSettings, image: QImage | None = None) -> int:
    """Lado (par) de la imagen necesaria para contener la mirilla, ya rotada."""
    rotated = total_rotation(settings) % 90 != 0
    o = settings.outline_thickness if settings.outline_enabled else 0
    t = settings.thickness
    reach = 0.0

    if settings.style == "image":
        if image is not None:
            size = _image_target_size(settings, image)
            w, h = size.width(), size.height()
            reach = math.hypot(w, h) / 2 if rotated else max(w, h) / 2
    elif settings.style in PATH_STYLES:
        # Se mide la propia figura sobre un lienzo provisional centrado en 0.
        bounds = _shape_path(settings, 0.0).boundingRect()
        dx = max(abs(bounds.left()), abs(bounds.right()))
        dy = max(abs(bounds.top()), abs(bounds.bottom()))
        reach = (math.hypot(dx, dy) if rotated else max(dx, dy)) + o * 2
    else:
        if settings.style in CROSS_STYLES:
            longest = settings.length
            if settings.style == "cross_split":
                longest = max(longest, settings.vertical_length)
            along = t / 2 + settings.gap + longest + o
            reach = math.hypot(along, t / 2 + o) if rotated else along
        if settings.style in DOT_STYLES:
            reach = max(reach, settings.dot_size / 2 + o)
        if settings.style in CIRCLE_STYLES:
            reach = max(reach, settings.circle_radius + t / 2 + o)

    return (math.ceil(reach) + _MARGIN) * 2


def _center(settings: CrosshairSettings, size: int) -> float:
    """Coordenada del centro exacto de las líneas (x e y son iguales).

    Con grosores impares cae en mitad de un píxel, así las líneas quedan nítidas.
    """
    t = settings.thickness
    return size // 2 - (t + 1) // 2 + t / 2


def _arm_rects(settings: CrosshairSettings, size: int) -> list[QRectF]:
    """Rectángulos de los brazos, alineados a píxeles enteros para que salgan nítidos.

    La separación se mide desde el borde del cuadrado central, así los brazos
    quedan simétricos también con grosores impares.
    """
    if settings.style not in CROSS_STYLES:
        return []
    t, gap = settings.thickness, settings.gap
    horizontal = settings.length
    vertical = settings.vertical_length if settings.style == "cross_split" else horizontal
    start = size // 2 - (t + 1) // 2  # Borde superior/izquierdo del centro
    end = start + t
    arms = (
        (settings.arm_top and settings.style != "t", vertical, QRectF(start, start - gap - vertical, t, vertical)),
        (settings.arm_bottom, vertical, QRectF(start, end + gap, t, vertical)),
        (settings.arm_left, horizontal, QRectF(start - gap - horizontal, start, horizontal, t)),
        (settings.arm_right, horizontal, QRectF(end + gap, start, horizontal, t)),
    )
    rects = [rect for enabled, length, rect in arms if enabled and length > 0]
    if rects and gap == 0:
        rects.append(QRectF(start, start, t, t))  # Rellena el hueco central
    return rects


def _dot_rect(settings: CrosshairSettings, size: int) -> QRectF | None:
    """Punto central, concéntrico con la cruz."""
    d = settings.dot_size
    if settings.style not in DOT_STYLES:
        return None
    origin = int(_center(settings, size) - d / 2)
    return QRectF(origin, origin, d, d)


def _stroke(path: QPainterPath, width: float) -> QPainterPath:
    """Convierte una línea en la superficie que ocupa, con extremos planos."""
    stroker = QPainterPathStroker()
    stroker.setWidth(width)
    stroker.setCapStyle(Qt.PenCapStyle.FlatCap)
    stroker.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    stroker.setMiterLimit(_MITER_LIMIT)
    return stroker.createStroke(path).simplified()


def _shape_path(settings: CrosshairSettings, c: float) -> QPainterPath:
    """Superficie rellenable de las figuras de PATH_STYLES con centro en (c, c)."""
    line = QPainterPath()
    style = settings.style
    if style == "chevron" and settings.length > 0:
        # Punta en el centro (bajada `gap` píxeles) y dos brazos a 45° hacia abajo.
        tip = c + settings.gap
        step = settings.length / math.sqrt(2)
        line.moveTo(c - step, tip + step)
        line.lineTo(c, tip)
        line.lineTo(c + step, tip + step)
    elif style == "triangle":
        r = settings.circle_radius
        points = [
            QPointF(c + r * math.cos(math.radians(a)), c + r * math.sin(math.radians(a)))
            for a in (-90, 30, 150)
        ]
        line.moveTo(points[0])
        line.lineTo(points[1])
        line.lineTo(points[2])
        line.closeSubpath()
    elif style == "square":
        r = settings.circle_radius
        line.addRect(QRectF(c - r, c - r, r * 2, r * 2))
    elif style == "circle_segmented":
        r = settings.circle_radius
        rect = QRectF(c - r, c - r, r * 2, r * 2)
        step = 360 / settings.segments
        # La separación se da en píxeles de arco; siempre queda algo de cada tramo.
        gap = min(math.degrees(settings.gap / r), step - 4)
        for index in range(settings.segments):
            # Los huecos quedan arriba, abajo y a los lados (con 4 tramos).
            start = 90 + gap / 2 + index * step
            line.arcMoveTo(rect, start)
            line.arcTo(rect, start, step - gap)
    if line.isEmpty():
        return QPainterPath()
    return _stroke(line, settings.thickness)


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

    center = _center(settings, size)
    if settings.style in CIRCLE_STYLES:
        pen = QPen(color)
        pen.setWidthF(settings.thickness + grow * 2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        radius = settings.circle_radius
        painter.drawEllipse(QPointF(center, center), radius, radius)

    if settings.style in PATH_STYLES:
        shape = _shape_path(settings, center)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillPath(shape, color)
        if grow:
            # Trazo centrado en el borde: la mitad exterior es el contorno y la
            # interior la tapa después el relleno.
            pen = QPen(color, grow * 2)
            pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            pen.setMiterLimit(_MITER_LIMIT)
            painter.strokePath(shape, pen)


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

    rotation = total_rotation(settings)
    if rotation:
        pivot = size / 2 if settings.style == "image" else _center(settings, size)
        painter.translate(pivot, pivot)
        painter.rotate(rotation)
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
