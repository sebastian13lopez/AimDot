"""Vista previa en vivo: la mirilla sobre escenas de muestra dibujadas con código."""

from __future__ import annotations

import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QRadialGradient,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.models import CrosshairSettings
from overlay.renderer import render_crosshair

# Escenas para comprobar el contraste: identificador -> nombre visible.
SCENES: dict[str, str] = {
    "sky": "Cielo",
    "forest": "Bosque",
    "snow": "Nieve",
    "night": "Noche",
    "gray": "Gris neutro",
}
ZOOMS = (1, 2, 4)


def _gradient(rect: QRectF, top: str, bottom: str) -> QLinearGradient:
    gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    gradient.setColorAt(0, QColor(top))
    gradient.setColorAt(1, QColor(bottom))
    return gradient


def draw_scene(painter: QPainter, rect: QRectF, scene: str) -> None:
    """Fondo de muestra: horizonte, relieve y algunos objetos, sin imágenes externas."""
    rng = random.Random(scene)  # Misma escena siempre igual
    w, h = rect.width(), rect.height()
    horizon = rect.top() + h * 0.58
    sky = QRectF(rect.left(), rect.top(), w, horizon - rect.top())
    ground = QRectF(rect.left(), horizon, w, rect.bottom() - horizon)
    painter.setPen(Qt.PenStyle.NoPen)

    if scene == "gray":
        painter.fillRect(rect, QColor("#7F7F7F"))
        return

    palettes = {
        "sky": ("#4F8FD6", "#BFDDF5", "#6E9C4A", "#3F6B2E", "#5B7F96"),
        "forest": ("#7FA7A0", "#D6E3C9", "#355A2A", "#1E3A1A", "#24492A"),
        "snow": ("#A9C3DA", "#EEF3F8", "#F4F7FA", "#D5DEE8", "#B8C6D4"),
        "night": ("#060A1A", "#1C2546", "#1A1F2B", "#0D1016", "#121725"),
    }
    sky_top, sky_bottom, ground_top, ground_bottom, far = palettes[scene]
    painter.fillRect(sky, _gradient(sky, sky_top, sky_bottom))
    painter.fillRect(ground, _gradient(ground, ground_top, ground_bottom))

    if scene == "night":
        painter.setBrush(QColor(255, 255, 255, 200))
        for _ in range(90):
            r = rng.uniform(0.4, 1.3)
            painter.drawEllipse(QPointF(rect.left() + rng.random() * w, rect.top() + rng.random() * (horizon - rect.top())), r, r)
        glow = QRadialGradient(QPointF(rect.left() + w * 0.78, rect.top() + h * 0.18), h * 0.08)
        glow.setColorAt(0, QColor("#F5F1DC"))
        glow.setColorAt(1, QColor(245, 241, 220, 0))
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(rect.left() + w * 0.78, rect.top() + h * 0.18), h * 0.08, h * 0.08)

    # Montañas o colinas lejanas.
    painter.setBrush(QColor(far))
    for i in range(5):
        cx = rect.left() + w * (i / 4) + rng.uniform(-w * 0.05, w * 0.05)
        painter.drawEllipse(QPointF(cx, horizon), w * rng.uniform(0.16, 0.26), h * rng.uniform(0.05, 0.10))

    # Edificios o árboles a media distancia, para comprobar el contraste.
    for i in range(7):
        x = rect.left() + w * (0.04 + i * 0.14) + rng.uniform(-10, 10)
        if scene == "forest":
            painter.setBrush(QColor("#3B2A1C"))
            painter.drawRect(QRectF(x, horizon - h * 0.06, w * 0.012, h * 0.16))
            painter.setBrush(QColor("#2E5B26" if i % 2 else "#24481E"))
            painter.drawEllipse(QPointF(x + w * 0.006, horizon - h * 0.12), w * 0.045, h * 0.12)
        else:
            height = h * rng.uniform(0.10, 0.26)
            color = {"sky": "#8C8F94", "snow": "#7B8794", "night": "#0B0E15"}[scene]
            painter.setBrush(QColor(color))
            painter.drawRect(QRectF(x, horizon - height, w * 0.07, height + h * 0.02))
            if scene == "night":
                painter.setBrush(QColor("#E8C66A"))
                for _ in range(4):
                    painter.drawRect(QRectF(x + rng.uniform(4, w * 0.06), horizon - height + rng.uniform(6, height - 8), 3, 4))


class PreviewWidget(QWidget):
    """Escena + mirilla. Se redibuja solo cuando cambian los ajustes."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(320, 260)
        self._settings = CrosshairSettings()
        self._image: QImage | None = None
        self._crosshair = render_crosshair(self._settings)
        self.scene = "sky"
        self.zoom = 1

    def set_crosshair(self, settings: CrosshairSettings, image: QImage | None = None) -> None:
        self._settings = settings
        self._crosshair = render_crosshair(settings, image)
        self.update()

    def set_scene(self, scene: str) -> None:
        self.scene = scene if scene in SCENES else "sky"
        self.update()

    def set_zoom(self, zoom: int) -> None:
        self.zoom = zoom if zoom in ZOOMS else 1
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        painter.save()
        path = QPainterPath()
        path.addRoundedRect(rect, 10.0, 10.0)
        painter.setClipPath(path)
        if self.zoom > 1:
            # Al ampliar, la escena se amplía con la misma proporción que la mirilla.
            painter.translate(rect.center())
            painter.scale(self.zoom, self.zoom)
            painter.translate(-rect.center())
        draw_scene(painter, rect, self.scene)
        painter.restore()

        # La mirilla se pinta en píxeles físicos, igual que en el overlay.
        ratio = self.devicePixelRatioF()
        crosshair = self._crosshair
        if self.zoom > 1:
            crosshair = crosshair.scaled(
                crosshair.width() * self.zoom,
                crosshair.height() * self.zoom,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.FastTransformation,  # Píxeles nítidos al ampliar
            )
        painter.save()
        painter.scale(1 / ratio, 1 / ratio)
        physical_w, physical_h = round(rect.width() * ratio), round(rect.height() * ratio)
        painter.setOpacity(max(0.0, min(1.0, self._settings.opacity)))
        painter.drawImage(
            QPointF(physical_w // 2 - crosshair.width() // 2, physical_h // 2 - crosshair.height() // 2),
            crosshair,
        )
        painter.restore()
        painter.end()
