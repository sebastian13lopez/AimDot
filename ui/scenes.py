"""Fondos de la vista previa generados por código (sin imágenes de terceros).

Cada escena se dibuja una vez al tamaño exacto del widget, en píxeles físicos,
y la vista previa la guarda en caché. Se combinan degradados, relieves
fractales, niebla, luces y ruido para dar profundidad y textura. Las escenas
son deterministas: la misma escena siempre sale igual.
"""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPolygonF,
    QRadialGradient,
)


def _color(value: str, alpha: int = 255) -> QColor:
    color = QColor(value)
    color.setAlpha(alpha)
    return color


def _vertical(top: float, bottom: float, stops: list[tuple[float, QColor | str]]) -> QLinearGradient:
    gradient = QLinearGradient(0, top, 0, bottom)
    for position, color in stops:
        gradient.setColorAt(position, QColor(color))
    return gradient


def _glow(painter: QPainter, center: QPointF, radius: float, color: str, alpha: int) -> None:
    """Halo de luz que se desvanece hacia fuera."""
    gradient = QRadialGradient(center, radius)
    gradient.setColorAt(0, _color(color, alpha))
    gradient.setColorAt(0.35, _color(color, alpha // 3))
    gradient.setColorAt(1, _color(color, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawEllipse(center, radius, radius)


def _noise(rng: random.Random, width: int, height: int, cell: float) -> QImage:
    """Ruido suave en escala de grises: ruido aleatorio pequeño ampliado con suavizado."""
    cols, rows = max(2, round(width / cell)), max(2, round(height / cell))
    tile = QImage(rng.randbytes(cols * rows), cols, rows, cols, QImage.Format.Format_Grayscale8)
    # Se pasa a color antes de ampliar: así Qt interpola de forma suave y no en bloques.
    tile = tile.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    return tile.scaled(width, height, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


def _texture(painter: QPainter, rng: random.Random, area: QPainterPath | QRectF, cell: float, strength: float) -> None:
    """Superpone ruido en modo «luz suave» dentro de una zona: da textura sin cambiar el color."""
    w, h = painter.device().width(), painter.device().height()
    painter.save()
    if isinstance(area, QPainterPath):
        painter.setClipPath(area)
    else:
        painter.setClipRect(area)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SoftLight)
    painter.setOpacity(strength)
    painter.drawImage(0, 0, _noise(rng, w, h, cell))
    painter.restore()


def _ridge(rng: random.Random, width: float, base: float, amplitude: float, roughness: float = 0.55) -> list[QPointF]:
    """Perfil de montaña por desplazamiento del punto medio (relieve fractal)."""
    count = 2**8 + 1
    ys = [0.0] * count
    ys[0], ys[-1] = rng.uniform(-1, 1), rng.uniform(-1, 1)
    step, scale = count - 1, 1.0
    while step > 1:
        half = step // 2
        for i in range(half, count - 1, step):
            ys[i] = (ys[i - half] + ys[i + half]) / 2 + rng.uniform(-1, 1) * scale
        scale *= roughness
        step = half
    peak = max(abs(y) for y in ys) or 1.0
    return [QPointF(width * i / (count - 1), base - ys[i] / peak * amplitude) for i in range(count)]


def _fill_below(painter: QPainter, points: list[QPointF], bottom: float, brush: QLinearGradient | QColor) -> QPainterPath:
    """Rellena desde un perfil hasta abajo y devuelve la zona, para texturizarla."""
    path = QPainterPath(QPointF(points[0].x(), bottom))
    for point in points:
        path.lineTo(point)
    path.lineTo(points[-1].x(), bottom)
    path.closeSubpath()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.fillPath(path, brush)
    return path


def _haze(painter: QPainter, w: float, y: float, height: float, color: str, alpha: int) -> None:
    """Banda de niebla: perspectiva atmosférica entre capas."""
    gradient = _vertical(y - height, y + height, [(0, _color(color, 0)), (0.5, _color(color, alpha)), (1, _color(color, 0))])
    painter.fillRect(QRectF(0, y - height, w, height * 2), gradient)


def _clouds(painter: QPainter, rng: random.Random, w: float, top: float, bottom: float, count: int, tint: str, alpha: int, scale: float) -> None:
    """Nubes hechas de bocanadas difusas, con la base algo más oscura."""
    painter.setPen(Qt.PenStyle.NoPen)
    for _ in range(count):
        cx, cy = rng.uniform(-0.1, 1.1) * w, rng.uniform(top, bottom)
        size = rng.uniform(0.6, 1.4) * scale
        for _ in range(rng.randint(5, 9)):
            px = cx + rng.uniform(-1.6, 1.6) * size
            py = cy + rng.uniform(-0.45, 0.25) * size
            radius = rng.uniform(0.55, 1.0) * size
            gradient = QRadialGradient(QPointF(px, py), radius)
            gradient.setColorAt(0, _color(tint, alpha))
            gradient.setColorAt(0.6, _color(tint, alpha // 2))
            gradient.setColorAt(1, _color(tint, 0))
            painter.setBrush(gradient)
            painter.drawEllipse(QPointF(px, py), radius * 1.4, radius)


def _conifers(rng: random.Random, w: float, base: list[QPointF] | float, count: int, height: tuple[float, float]) -> QPainterPath:
    """Siluetas de abetos (tres pisos de triángulos) sobre un perfil o una línea."""
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.WindingFill)
    for _ in range(count):
        x = rng.uniform(-0.02, 1.02) * w
        if isinstance(base, list):
            index = min(len(base) - 1, max(0, round(x / w * (len(base) - 1))))
            y = base[index].y() + rng.uniform(0, height[0] * 0.4)
        else:
            y = base + rng.uniform(-height[0] * 0.15, height[0] * 0.3)
        tree_h = rng.uniform(*height)
        half = tree_h * rng.uniform(0.17, 0.24)
        path.addRect(QRectF(x - half * 0.12, y - tree_h * 0.15, half * 0.24, tree_h * 0.2))
        for tier in range(3):
            top = y - tree_h + tier * tree_h * 0.26
            spread = half * (0.55 + tier * 0.28)
            path.addPolygon(QPolygonF([QPointF(x, top), QPointF(x + spread, top + tree_h * 0.42), QPointF(x - spread, top + tree_h * 0.42)]))
    return path


def _vignette(painter: QPainter, w: float, h: float, strength: int) -> None:
    gradient = QRadialGradient(QPointF(w / 2, h / 2), math.hypot(w, h) / 2)
    gradient.setColorAt(0.55, _color("#000000", 0))
    gradient.setColorAt(1, _color("#000000", strength))
    painter.fillRect(QRectF(0, 0, w, h), gradient)


# ----- Escenas -----


def _day(p: QPainter, rng: random.Random, w: float, h: float) -> None:
    horizon = h * 0.6
    p.fillRect(QRectF(0, 0, w, h), _vertical(0, horizon, [(0, "#1E5FB4"), (0.55, "#5E9CDB"), (1, "#CFE3F1")]))
    _glow(p, QPointF(w * 0.82, h * 0.14), h * 0.5, "#FFF6D8", 150)
    _glow(p, QPointF(w * 0.82, h * 0.14), h * 0.05, "#FFFFFF", 255)
    _clouds(p, rng, w, h * 0.06, h * 0.38, 9, "#FFFFFF", 210, h * 0.06)
    far = _ridge(rng, w, horizon - h * 0.04, h * 0.11)
    _fill_below(p, far, h, _vertical(horizon - h * 0.15, horizon, [(0, "#8BAAC6"), (1, "#A9C2D6")]))
    _haze(p, w, horizon, h * 0.05, "#D8E6F0", 150)
    mid = _ridge(rng, w, horizon + h * 0.04, h * 0.06, 0.6)
    area = _fill_below(p, mid, h, _vertical(horizon - h * 0.02, h, [(0, "#4F7F5A"), (1, "#2F5A3A")]))
    _texture(p, rng, area, h * 0.008, 0.3)
    near = _ridge(rng, w, h * 0.8, h * 0.05, 0.5)
    area = _fill_below(p, near, h, _vertical(h * 0.74, h, [(0, "#6E9B3D"), (1, "#3D6424")]))
    p.fillPath(_conifers(rng, w, mid, 26, (h * 0.05, h * 0.09)), QColor("#24452B"))
    _texture(p, rng, area, h * 0.006, 0.55)
    _vignette(p, w, h, 70)


def _sunset(p: QPainter, rng: random.Random, w: float, h: float) -> None:
    horizon = h * 0.64
    p.fillRect(
        QRectF(0, 0, w, h),
        _vertical(0, horizon, [(0, "#1A1C48"), (0.35, "#5C2B6A"), (0.7, "#D9573B"), (1, "#FFB35C")]),
    )
    sun = QPointF(w * 0.36, horizon - h * 0.03)
    _glow(p, sun, h * 0.6, "#FF9A4A", 140)
    _glow(p, sun, h * 0.06, "#FFF1C2", 255)
    # Nubes alargadas iluminadas desde abajo.
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(14):
        cx, cy = rng.uniform(0, w), rng.uniform(h * 0.12, h * 0.5)
        length, thick = rng.uniform(0.12, 0.3) * w, rng.uniform(0.008, 0.02) * h
        gradient = QRadialGradient(QPointF(cx, cy), length / 2)
        gradient.setColorAt(0, _color("#FF8E6E", 170))
        gradient.setColorAt(1, _color("#FF8E6E", 0))
        p.setBrush(gradient)
        p.drawEllipse(QPointF(cx, cy), length / 2, thick)
    far = _ridge(rng, w, horizon - h * 0.02, h * 0.09)
    _fill_below(p, far, h, QColor("#7A3E62"))
    _haze(p, w, horizon, h * 0.04, "#FF9E6A", 110)
    mid = _ridge(rng, w, horizon + h * 0.06, h * 0.07, 0.6)
    _fill_below(p, mid, h, QColor("#3E2248"))
    near = _ridge(rng, w, h * 0.84, h * 0.06, 0.5)
    area = _fill_below(p, near, h, _vertical(h * 0.78, h, [(0, "#22142C"), (1, "#100A16")]))
    p.fillPath(_conifers(rng, w, near, 22, (h * 0.08, h * 0.16)), QColor("#0E0913"))
    _texture(p, rng, area, h * 0.01, 0.4)
    _vignette(p, w, h, 110)


def _night(p: QPainter, rng: random.Random, w: float, h: float) -> None:
    horizon = h * 0.64
    p.fillRect(QRectF(0, 0, w, h), _vertical(0, horizon, [(0, "#02040C"), (0.6, "#0C1634"), (1, "#22335E")]))
    # Vía láctea: nubes de luz muy tenues a lo largo de una diagonal.
    for i in range(18):
        f = i / 17
        center = QPointF(w * (0.25 + 0.55 * f) + rng.uniform(-0.04, 0.04) * w, horizon * f + rng.uniform(-0.05, 0.05) * h)
        _glow(p, center, h * rng.uniform(0.08, 0.16), "#8C9CD0", 28)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(int(w * h / 2500)):
        radius = rng.choice((0.5, 0.6, 0.8, 1.0, 1.4))
        p.setBrush(_color("#FFFFFF", rng.randint(60, 230)))
        p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, horizon)), radius, radius)
    moon = QPointF(w * 0.2, h * 0.2)
    _glow(p, moon, h * 0.3, "#9DB4E8", 90)
    p.setBrush(QColor("#ECE9DA"))
    p.drawEllipse(moon, h * 0.045, h * 0.045)
    p.setBrush(_color("#B9B5A3", 120))
    for dx, dy, r in ((-0.012, -0.01, 0.01), (0.015, 0.008, 0.007), (-0.004, 0.02, 0.006)):
        p.drawEllipse(QPointF(moon.x() + dx * h, moon.y() + dy * h), r * h, r * h)
    far = _ridge(rng, w, horizon - h * 0.03, h * 0.1)
    _fill_below(p, far, h, QColor("#16203F"))
    _haze(p, w, horizon, h * 0.03, "#2E4170", 90)
    mid = _ridge(rng, w, horizon + h * 0.05, h * 0.05, 0.6)
    _fill_below(p, mid, h, QColor("#0B1124"))
    # Luces lejanas de un pueblo.
    for _ in range(60):
        x = rng.uniform(w * 0.45, w * 0.9)
        index = round(x / w * (len(mid) - 1))
        p.setBrush(_color(rng.choice(("#FFD27A", "#FFB45C", "#FFF0C0")), rng.randint(140, 255)))
        p.drawEllipse(QPointF(x, mid[index].y() + rng.uniform(2, h * 0.04)), 1.2, 1.2)
    near = _ridge(rng, w, h * 0.85, h * 0.05, 0.5)
    area = _fill_below(p, near, h, _vertical(h * 0.8, h, [(0, "#070A14"), (1, "#030408")]))
    _texture(p, rng, area, h * 0.01, 0.3)
    _vignette(p, w, h, 120)


def _snow(p: QPainter, rng: random.Random, w: float, h: float) -> None:
    horizon = h * 0.58
    p.fillRect(QRectF(0, 0, w, h), _vertical(0, horizon, [(0, "#8FA7BF"), (1, "#E2EAF1")]))
    _clouds(p, rng, w, h * 0.0, h * 0.3, 10, "#F4F7FA", 150, h * 0.08)
    far = _ridge(rng, w, horizon - h * 0.06, h * 0.16, 0.6)
    area = _fill_below(p, far, h, _vertical(horizon - h * 0.22, horizon, [(0, "#FFFFFF"), (0.5, "#D3DEE9"), (1, "#AFC0D2")]))
    _texture(p, rng, area, h * 0.012, 0.5)
    _haze(p, w, horizon, h * 0.04, "#EEF3F8", 170)
    mid = _ridge(rng, w, horizon + h * 0.06, h * 0.05, 0.6)
    p.fillPath(_conifers(rng, w, mid, 40, (h * 0.06, h * 0.12)), QColor("#2B3B38"))
    area = _fill_below(p, mid, h, _vertical(horizon, h, [(0, "#F7FAFC"), (1, "#D7E1EA")]))
    _texture(p, rng, area, h * 0.008, 0.35)
    p.fillPath(_conifers(rng, w, h * 0.98, 6, (h * 0.25, h * 0.4)), QColor("#1C2826"))
    # Copos cayendo.
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(int(w * h / 1800)):
        radius = rng.uniform(0.6, 2.0)
        p.setBrush(_color("#FFFFFF", rng.randint(110, 220)))
        p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, h)), radius, radius)
    _vignette(p, w, h, 55)


def _desert(p: QPainter, rng: random.Random, w: float, h: float) -> None:
    horizon = h * 0.56
    p.fillRect(QRectF(0, 0, w, h), _vertical(0, horizon, [(0, "#3D84C4"), (0.7, "#A9C9DE"), (1, "#EBD9B6")]))
    _glow(p, QPointF(w * 0.7, h * 0.1), h * 0.55, "#FFF3D0", 120)
    # Mesetas lejanas de cima plana.
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(4):
        x, width = rng.uniform(0, w), rng.uniform(0.08, 0.2) * w
        height = rng.uniform(0.05, 0.11) * h
        path = QPainterPath(QPointF(x - width * 0.7, horizon + 2))
        path.lineTo(x - width * 0.45, horizon - height)
        path.lineTo(x + width * 0.45, horizon - height)
        path.lineTo(x + width * 0.7, horizon + 2)
        path.closeSubpath()
        p.fillPath(path, _vertical(horizon - height, horizon, [(0, "#C48E6A"), (1, "#D8B08C")]))
    _haze(p, w, horizon, h * 0.03, "#F3E2C4", 170)

    def dune(base: float, amplitude: float, light: str, shade: str, phase: float) -> QPainterPath:
        points = [
            QPointF(x, base - amplitude * (math.sin(x / w * 5.2 + phase) * 0.6 + math.sin(x / w * 11.3 + phase * 2) * 0.25))
            for x in range(0, int(w) + 8, 8)
        ]
        area = _fill_below(p, points, h, _vertical(base - amplitude, h, [(0, light), (1, shade)]))
        # Cresta iluminada.
        crest = QPainterPath(points[0])
        for point in points[1:]:
            crest.lineTo(point)
        p.strokePath(crest, _color("#FFF0D2", 150))
        return area

    dune(horizon + h * 0.05, h * 0.04, "#E6BC84", "#C48E55", 0.4)
    dune(horizon + h * 0.15, h * 0.06, "#DBA565", "#B07544", 2.1)
    area = dune(h * 0.86, h * 0.07, "#F0C98F", "#C48549", 4.0)
    _texture(p, rng, QRectF(0, horizon, w, h - horizon), h * 0.004, 0.45)
    _texture(p, rng, area, h * 0.02, 0.3)
    _vignette(p, w, h, 70)


def _forest(p: QPainter, rng: random.Random, w: float, h: float) -> None:
    horizon = h * 0.5
    p.fillRect(QRectF(0, 0, w, h), _vertical(0, h, [(0, "#A9C2BC"), (0.5, "#DCE6D8"), (1, "#9CB3A2")]))
    _glow(p, QPointF(w * 0.22, -h * 0.05), h * 0.8, "#FFF6DA", 120)
    layers = (
        ("#8FA9A0", horizon - h * 0.02, 55, (h * 0.12, h * 0.2)),
        ("#6C8C7E", horizon + h * 0.05, 45, (h * 0.18, h * 0.28)),
        ("#46695A", horizon + h * 0.14, 34, (h * 0.26, h * 0.38)),
        ("#26453A", horizon + h * 0.26, 22, (h * 0.38, h * 0.55)),
    )
    for index, (color, base, count, size) in enumerate(layers):
        trees = _conifers(rng, w, base, count, size)
        p.fillPath(trees, QColor(color))
        ground = _ridge(rng, w, base + h * 0.02, h * 0.015, 0.5)
        _fill_below(p, ground, h, QColor(color))
        _haze(p, w, base, h * 0.06, "#E4ECDF", 120 - index * 20)
    # Rayos de luz entre los árboles.
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(5):
        x = w * (0.05 + i * 0.12) + rng.uniform(-20, 20)
        ray = QPolygonF([QPointF(x, -10), QPointF(x + w * 0.05, -10), QPointF(x + w * 0.35, h), QPointF(x + w * 0.22, h)])
        gradient = _vertical(0, h, [(0, _color("#FFF8DC", 70)), (1, _color("#FFF8DC", 0))])
        p.setBrush(gradient)
        p.drawPolygon(ray)
    floor = QPainterPath()
    floor.addRect(QRectF(0, h * 0.86, w, h * 0.14))
    p.fillPath(floor, _vertical(h * 0.86, h, [(0, "#1E3527"), (1, "#0F1E15")]))
    p.fillPath(_conifers(rng, w, h * 1.05, 5, (h * 0.6, h * 0.9)), QColor("#10231A"))
    _texture(p, rng, QRectF(0, 0, w, h), h * 0.006, 0.3)
    _vignette(p, w, h, 90)


def _interior(p: QPainter, rng: random.Random, w: float, h: float) -> None:
    vanish = QPointF(w * 0.5, h * 0.46)
    floor_y = h * 0.66
    # Pared de hormigón con textura.
    p.fillRect(QRectF(0, 0, w, floor_y), _vertical(0, floor_y, [(0, "#191B20"), (1, "#2C2F35")]))
    _texture(p, rng, QRectF(0, 0, w, floor_y), h * 0.03, 0.3)
    _texture(p, rng, QRectF(0, 0, w, floor_y), h * 0.002, 0.22)
    # Juntas de los paneles.
    for i in range(1, 6):
        x = w * i / 6
        p.fillRect(QRectF(x, 0, 2, floor_y), _color("#0D0E11", 160))
    p.fillRect(QRectF(0, h * 0.12, w, h * 0.025), QColor("#3A3E46"))  # Tubería
    p.fillRect(QRectF(0, h * 0.12, w, h * 0.006), QColor("#5A5F69"))
    # Suelo en perspectiva.
    floor = QPainterPath()
    floor.addRect(QRectF(0, floor_y, w, h - floor_y))
    p.fillPath(floor, _vertical(floor_y, h, [(0, "#2A2620"), (1, "#14120F")]))
    p.setPen(_color("#0B0A08", 180))
    for i in range(-8, 9):
        p.drawLine(QPointF(vanish.x() + i * w * 0.02, floor_y), QPointF(vanish.x() + i * w * 0.18, h))
    y, gap = floor_y, h * 0.02
    while y < h:
        p.drawLine(QPointF(0, y), QPointF(w, y))
        y += gap
        gap *= 1.35
    _texture(p, rng, floor, h * 0.004, 0.5)
    p.setPen(Qt.PenStyle.NoPen)
    # Puerta con luz fría y su reflejo en el suelo.
    door = QRectF(w * 0.68, h * 0.24, w * 0.12, floor_y - h * 0.24)
    p.fillRect(door, _vertical(door.top(), door.bottom(), [(0, "#BFE3FF"), (1, "#6FAEE0")]))
    spill = QPolygonF([door.bottomLeft(), door.bottomRight(), QPointF(door.right() + w * 0.1, h), QPointF(door.left() - w * 0.05, h)])
    p.setBrush(_vertical(floor_y, h, [(0, _color("#8EC8F5", 120)), (1, _color("#8EC8F5", 0))]))
    p.drawPolygon(spill)
    _glow(p, door.center(), h * 0.35, "#8EC8F5", 70)
    # Cajas a la izquierda.
    for x, y0, size in ((0.08, 0.0, 0.2), (0.22, 0.0, 0.14), (0.12, -0.2, 0.13)):
        box = QRectF(w * x, floor_y + h * 0.06 + h * y0 - h * size, h * size, h * size)
        p.fillRect(box, _vertical(box.top(), box.bottom(), [(0, "#6B5235"), (1, "#3E2E1D")]))
        p.fillRect(box.adjusted(h * 0.012, h * 0.012, -h * 0.012, -h * 0.012), _color("#000000", 50))
        p.fillRect(QRectF(box.left(), box.center().y() - 2, box.width(), 4), _color("#2A1E12", 200))
    # Lámpara de techo con cono de luz cálida.
    lamp = QPointF(w * 0.45, h * 0.05)
    cone = QPolygonF([QPointF(lamp.x() - w * 0.03, lamp.y()), QPointF(lamp.x() + w * 0.03, lamp.y()), QPointF(lamp.x() + w * 0.28, h), QPointF(lamp.x() - w * 0.28, h)])
    p.setBrush(_vertical(lamp.y(), h, [(0, _color("#FFD58A", 90)), (1, _color("#FFD58A", 0))]))
    p.drawPolygon(cone)
    _glow(p, lamp, h * 0.25, "#FFD58A", 160)
    p.setBrush(QColor("#FFF2CF"))
    p.drawRect(QRectF(lamp.x() - w * 0.03, lamp.y() - 3, w * 0.06, 6))
    _vignette(p, w, h, 150)


_SCENES = {
    "day": _day,
    "sunset": _sunset,
    "night": _night,
    "snow": _snow,
    "desert": _desert,
    "forest": _forest,
    "interior": _interior,
}


def render_scene(scene: str, width: int, height: int) -> QImage:
    """Imagen de la escena al tamaño pedido (en píxeles físicos)."""
    image = QImage(max(1, width), max(1, height), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(QColor("#808080"))  # Gris neutro y fondo de seguridad
    draw = _SCENES.get(scene)
    if draw is not None:
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        draw(painter, random.Random(scene), float(image.width()), float(image.height()))
        painter.end()
    return image
