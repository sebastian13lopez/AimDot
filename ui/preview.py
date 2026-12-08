"""Vista previa en vivo: la mirilla sobre una escena o sobre una captura propia."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPaintEvent, QResizeEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.models import SCENES, CrosshairSettings
from overlay.renderer import render_crosshair
from ui.scenes import render_scene

ZOOMS = (1, 2, 4)
# Espera tras cambiar el tamaño antes de volver a dibujar la escena.
_RESIZE_DELAY_MS = 120


class PreviewWidget(QWidget):
    """Escena + mirilla. La escena se dibuja una vez por tamaño y se guarda."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(260, 200)
        self._settings = CrosshairSettings()
        self._crosshair = render_crosshair(self._settings)
        self.scene = "day"
        self.zoom = 1
        self._capture: QImage | None = None  # Captura del usuario para "custom"
        self._cache: QImage | None = None
        self._cache_key: tuple[str, int, int] | None = None

        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(_RESIZE_DELAY_MS)
        self._resize_timer.timeout.connect(self.update)

    # ----- Datos -----

    def set_crosshair(self, settings: CrosshairSettings, image: QImage | None = None) -> None:
        self._settings = settings
        self._crosshair = render_crosshair(settings, image)
        self.update()

    def set_scene(self, scene: str, capture: QImage | None = None) -> None:
        self.scene = scene if scene in SCENES else "day"
        self._capture = capture
        self._cache_key = None
        self.update()

    def set_zoom(self, zoom: int) -> None:
        self.zoom = zoom if zoom in ZOOMS else 1
        self.update()

    def _physical_size(self) -> QSize:
        ratio = self.devicePixelRatioF()
        return QSize(round(self.width() * ratio), round(self.height() * ratio))

    def _scene_image(self) -> QImage | None:
        """Escena en caché; mientras se redimensiona se reutiliza la anterior estirada."""
        size = self._physical_size()
        key = (self.scene, size.width(), size.height())
        if self._cache_key != key:
            stale = self._cache is not None and self._cache_key is not None and self._cache_key[0] == self.scene
            if stale and self._resize_timer.isActive():
                return self._cache
            self._cache = render_scene(self.scene, size.width(), size.height())
            self._cache_key = key
        return self._cache

    # ----- Dibujo -----

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._resize_timer.start()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(rect, 10.0, 10.0)
        painter.setClipPath(clip)

        # Todo se pinta en píxeles físicos, igual que el overlay.
        ratio = self.devicePixelRatioF()
        size = self._physical_size()
        center = QPointF(size.width() / 2, size.height() / 2)
        painter.scale(1 / ratio, 1 / ratio)

        painter.save()
        if self.zoom > 1:
            painter.translate(center)
            painter.scale(self.zoom, self.zoom)
            painter.translate(-center)
        if self.scene == "custom":
            self._draw_capture(painter, size)
        else:
            scene = self._scene_image()
            if scene is not None:
                painter.drawImage(QRectF(0, 0, size.width(), size.height()), scene)
        painter.restore()

        crosshair = self._crosshair
        if self.zoom > 1:
            crosshair = crosshair.scaled(
                crosshair.width() * self.zoom,
                crosshair.height() * self.zoom,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.FastTransformation,  # Píxeles nítidos al ampliar
            )
        painter.setOpacity(max(0.0, min(1.0, self._settings.opacity)))
        painter.drawImage(
            QPointF(size.width() // 2 - crosshair.width() // 2, size.height() // 2 - crosshair.height() // 2),
            crosshair,
        )
        painter.end()

    def _draw_capture(self, painter: QPainter, size: QSize) -> None:
        """La captura va a escala 1:1 (un píxel de la captura = un píxel de pantalla),
        centrada, para ver la mirilla al tamaño exacto que tendrá en el juego."""
        painter.fillRect(QRectF(0, 0, size.width(), size.height()), QColor("#14161B"))
        if self._capture is None:
            painter.setPen(QColor("#8A93A6"))
            font = QFont(self.font())
            font.setPixelSize(round(14 * self.devicePixelRatioF()))
            painter.setFont(font)
            painter.drawText(
                QRectF(0, 0, size.width(), size.height()),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                "Carga una captura de tu juego con «Elegir captura…»",
            )
            return
        image = self._capture
        painter.drawImage(
            QPointF(size.width() // 2 - image.width() // 2, size.height() // 2 - image.height() // 2), image
        )
