"""Prueba la ventana real del overlay (necesita una sesión de Windows con pantalla)."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtWidgets import QApplication

from core.models import CrosshairSettings, Placement
from overlay import win32
from overlay.window import OverlayWindow, window_position


def _native_rect(window: OverlayWindow) -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(wintypes.HWND(int(window.winId())), ctypes.byref(rect))
    return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top


def test_la_ventana_queda_centrada_y_con_el_tamano_de_la_mirilla() -> None:
    app = QApplication.instance() or QApplication([])
    window = OverlayWindow(CrosshairSettings(), Placement())
    window.show()
    try:
        for settings in (CrosshairSettings(), CrosshairSettings(length=40), CrosshairSettings()):
            window.set_settings(settings)
            for _ in range(5):
                app.processEvents()
            size = window._image.width()
            x, y = window_position(win32.list_monitors()[0], size, Placement())
            assert _native_rect(window) == (x, y, size, size)
    finally:
        window.close()
