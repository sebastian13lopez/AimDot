"""Pruebas del renderizado y del centrado del overlay."""

from __future__ import annotations

from dataclasses import replace

import pytest
from PySide6.QtGui import QColor, QImage

from core.models import CrosshairSettings, Placement
from overlay.renderer import canvas_size, render_crosshair
from overlay.win32 import Monitor
from overlay.window import window_position


def _alpha_bounds(image: QImage) -> tuple[int, int, int, int]:
    points = [
        (x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 0
    ]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


@pytest.mark.parametrize("thickness", [1, 2, 3, 6])
def test_cruz_simetrica_y_nitida(thickness: int) -> None:
    settings = replace(CrosshairSettings(), thickness=thickness, dot_enabled=False)
    image = render_crosshair(settings)
    left, top, right, bottom = _alpha_bounds(image)

    assert right - left == bottom - top
    assert left == top
    # Sin píxeles semitransparentes: los bordes caen en píxeles enteros.
    alphas = {
        image.pixelColor(x, y).alpha()
        for y in range(image.height())
        for x in range(image.width())
    }
    assert alphas == {0, 255}


def test_colores_de_relleno_y_contorno() -> None:
    settings = CrosshairSettings(color="#FF0000", outline_color="#0000FF")
    image = render_crosshair(settings)
    center = image.width() // 2 - 1

    assert image.pixelColor(center, center) == QColor("#FF0000")  # Punto
    left, top, _, _ = _alpha_bounds(image)
    assert image.pixelColor(center, top) == QColor("#0000FF")  # Contorno
    assert left == top


def test_punto_pequeno_con_contorno_sin_bordes_difusos() -> None:
    image = render_crosshair(CrosshairSettings(dot_size=2, outline_thickness=1))
    alphas = {
        image.pixelColor(x, y).alpha()
        for y in range(image.height())
        for x in range(image.width())
    }
    assert alphas == {0, 255}


def test_separacion_deja_hueco_central() -> None:
    settings = CrosshairSettings(gap=6, dot_enabled=False)
    image = render_crosshair(settings)
    center = image.width() // 2

    assert image.pixelColor(center, center).alpha() == 0


def test_el_lienzo_siempre_es_par() -> None:
    for thickness in range(1, 8):
        assert canvas_size(CrosshairSettings(thickness=thickness)) % 2 == 0


def test_centrado_con_offset_en_monitor_secundario() -> None:
    monitor = Monitor(left=-2560, top=0, width=2560, height=1440, primary=False)
    x, y = window_position(monitor, 40, Placement(1, offset_x=5, offset_y=-3))

    assert (x, y) == (-2560 + 1280 - 20 + 5, 720 - 20 - 3)
