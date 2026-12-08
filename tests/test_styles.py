"""Pruebas de los estilos, brazos, rotación, círculo e imagen propia."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QColor, QImage

from core.models import STYLES, CrosshairSettings
from overlay.renderer import render_crosshair

BASE = dict(color="#FF0000", outline_enabled=False, length=10, thickness=2, gap=4)


def _png(width: int = 20, height: int = 10) -> QImage:
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor("#0000FF"))
    return image


def _opaque(image: QImage) -> set[tuple[int, int]]:
    return {
        (x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 127
    }


def _quadrant_arms(image: QImage) -> dict[str, bool]:
    """Indica en qué direcciones desde el centro hay píxeles de la cruz."""
    center = image.width() // 2
    points = _opaque(image)
    return {
        "top": any(y < center - 4 for _, y in points),
        "bottom": any(y > center + 3 for _, y in points),
        "left": any(x < center - 4 for x, _ in points),
        "right": any(x > center + 3 for x, _ in points),
    }


@pytest.mark.parametrize("style", [s for s in STYLES if s != "image"])
def test_cada_estilo_dibuja_algo_sin_tocar_el_borde(style: str) -> None:
    for rotation in (0, 33, 45, 90):
        image = render_crosshair(
            CrosshairSettings(style=style, rotation=rotation, length=100, thickness=20, gap=60)
        )
        last = image.width() - 1
        points = _opaque(image)
        assert points
        assert all(0 < x < last and 0 < y < last for x, y in points)


@pytest.mark.parametrize("arm", ["top", "bottom", "left", "right"])
def test_cada_brazo_se_desactiva_por_separado(arm: str) -> None:
    image = render_crosshair(CrosshairSettings(style="cross", **{f"arm_{arm}": False}, **BASE))
    assert _quadrant_arms(image) == {n: n != arm for n in ("top", "bottom", "left", "right")}


def test_estilo_t_no_tiene_brazo_superior() -> None:
    image = render_crosshair(CrosshairSettings(style="t", **BASE))
    assert _quadrant_arms(image)["top"] is False


def test_rotar_180_grados_lleva_el_brazo_superior_abajo() -> None:
    image = render_crosshair(CrosshairSettings(style="t", rotation=180, **BASE))
    assert _quadrant_arms(image)["top"] is True
    assert _quadrant_arms(image)["bottom"] is False


def test_circulo_hueco_con_el_radio_pedido() -> None:
    image = render_crosshair(CrosshairSettings(style="circle", circle_radius=20, **BASE))
    center = image.width() // 2

    assert image.pixelColor(center - 1, center - 1).alpha() == 0
    assert image.pixelColor(center - 1 + 20, center - 1) == QColor("#FF0000")


def test_imagen_propia_escalada_y_centrada() -> None:
    image = render_crosshair(CrosshairSettings(style="image", image_scale=200), _png())
    points = _opaque(image)
    xs, ys = [x for x, _ in points], [y for _, y in points]

    assert (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1) == (40, 20)
    assert min(xs) + 20 == image.width() // 2
    assert min(ys) + 10 == image.height() // 2


def test_estilo_imagen_sin_archivo_no_dibuja_nada() -> None:
    assert not _opaque(render_crosshair(CrosshairSettings(style="image")))
