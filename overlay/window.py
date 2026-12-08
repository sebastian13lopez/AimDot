"""Ventana del overlay: transparente, click-through y siempre encima."""

from __future__ import annotations

from fractions import Fraction

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import (
    QGuiApplication,
    QImage,
    QPainter,
    QPaintEvent,
    QScreen,
    QShowEvent,
)
from PySide6.QtWidgets import QWidget

from core.models import CrosshairSettings, Placement
from overlay import win32
from overlay.renderer import render_crosshair

# Cada cuánto se recupera la posición superior (algunos juegos la quitan).
_TOPMOST_INTERVAL_MS = 2000


def _alignment_step(ratio: float) -> int:
    """Menor número de píxeles físicos que equivale a un número entero de lógicos.

    100 % → 1, 125 % → 5, 150 % → 3, 175 % → 7, 200 % → 2.
    """
    fraction = Fraction(ratio).limit_denominator(100)
    return max(1, fraction.numerator)


def window_position(monitor: win32.Monitor, size: int, placement: Placement) -> tuple[int, int]:
    """Esquina superior izquierda (px físicos) para centrar la mirilla en el monitor."""
    x = monitor.left + monitor.width // 2 - size // 2 + placement.offset_x
    y = monitor.top + monitor.height // 2 - size // 2 + placement.offset_y
    return x, y


class OverlayWindow(QWidget):
    """Ventana pequeña, del tamaño justo de la mirilla.

    Solo se redibuja cuando cambian los ajustes o la pantalla, así que en reposo
    apenas consume CPU.
    """

    def __init__(
        self,
        settings: CrosshairSettings,
        placement: Placement,
        custom_image: QImage | None = None,
    ) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setWindowTitle("AimDot Overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self._settings = settings
        self._placement = placement
        self._image = render_crosshair(settings, custom_image)
        self._offset = QPoint(0, 0)

        self._topmost_timer = QTimer(self)
        self._topmost_timer.setInterval(_TOPMOST_INTERVAL_MS)
        self._topmost_timer.setTimerType(Qt.TimerType.VeryCoarseTimer)
        self._topmost_timer.timeout.connect(self._keep_on_top)

        # Reposicionar si se conectan, quitan o cambian monitores.
        app = QGuiApplication.instance()
        assert isinstance(app, QGuiApplication)
        app.screenAdded.connect(self._on_screen_added)
        app.screenRemoved.connect(lambda _screen: self._schedule_reposition())
        for screen in app.screens():
            self._watch_screen(screen)

        self.winId()  # Crea la ventana nativa
        self.windowHandle().screenChanged.connect(lambda _screen: self._schedule_reposition())

    # ----- API pública -----

    def set_settings(self, settings: CrosshairSettings, custom_image: QImage | None = None) -> None:
        """Cambia el aspecto de la mirilla en tiempo real."""
        self._settings = settings
        self._image = render_crosshair(settings, custom_image)
        self.reposition()
        self.update()

    def set_placement(self, placement: Placement) -> None:
        """Cambia de monitor o de desplazamiento."""
        self._placement = placement
        self.reposition()

    def reposition(self) -> None:
        """Centra la ventana en el monitor elegido (o en el principal si ya no existe)."""
        monitors = win32.list_monitors()
        if not monitors:
            return
        index = self._placement.monitor
        monitor = monitors[index] if 0 <= index < len(monitors) else monitors[0]
        size = self._image.width()
        x, y = window_position(monitor, size, self._placement)
        # Qt guarda la geometría en unidades lógicas (píxeles / escala DPI). Con
        # escalas como 150 % una posición o un tamaño cualquiera no es entero en
        # esas unidades y Qt lo redondea, descentrando la mirilla. Por eso la
        # ventana se alinea a valores exactos y la mirilla se dibuja desplazada
        # dentro de ella, en su píxel físico exacto.
        step = _alignment_step(self.devicePixelRatioF())
        left, top = (x // step) * step, (y // step) * step
        width = -(-(x + size - left) // step) * step
        height = -(-(y + size - top) // step) * step
        self._offset = QPoint(x - left, y - top)
        ratio = self.devicePixelRatioF()
        self.resize(round(width / ratio), round(height / ratio))
        win32.place_topmost(int(self.winId()), left, top, width, height)
        self.update()

    @property
    def crosshair_origin(self) -> QPoint:
        """Esquina de la mirilla dentro de la ventana, en píxeles físicos."""
        return QPoint(self._offset)

    # ----- Eventos -----

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 (nombre de Qt)
        super().showEvent(event)
        win32.apply_overlay_style(int(self.winId()))
        self.reposition()
        # Segunda pasada cuando la ventana nativa ya es visible.
        QTimer.singleShot(0, self, self.reposition)
        self._topmost_timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802, ANN001
        self._topmost_timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        # Anula el escalado DPI: un píxel de la imagen = un píxel de la pantalla.
        ratio = self.devicePixelRatioF()
        painter.scale(1 / ratio, 1 / ratio)
        painter.setOpacity(max(0.0, min(1.0, self._settings.opacity)))
        painter.drawImage(self._offset, self._image)
        painter.end()

    # ----- Internos -----

    def _keep_on_top(self) -> None:
        hwnd = int(self.winId())
        win32.apply_overlay_style(hwnd)
        win32.raise_topmost(hwnd)

    def _watch_screen(self, screen: QScreen) -> None:
        screen.geometryChanged.connect(lambda _rect: self._schedule_reposition())
        screen.logicalDotsPerInchChanged.connect(lambda _dpi: self._schedule_reposition())

    def _on_screen_added(self, screen: QScreen) -> None:
        self._watch_screen(screen)
        self._schedule_reposition()

    def _schedule_reposition(self) -> None:
        # Se espera a que Windows y Qt terminen de aplicar el cambio.
        QTimer.singleShot(200, self, self.reposition)
