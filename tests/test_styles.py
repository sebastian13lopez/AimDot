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


# ----- Estilos añadidos en la revisión de la v1.0 -----


def test_x_diagonal_no_tiene_brazos_rectos() -> None:
    image = render_crosshair(CrosshairSettings(style="x", length=10, gap=2, outline_enabled=False))
    c = image.width() // 2
    assert image.pixelColor(c + 9, c - 1).alpha() == 0  # Sin brazo horizontal
    assert image.pixelColor(c + 6, c + 6).alpha() > 200  # Brazo en diagonal


def test_cruz_asimetrica_respeta_cada_largo() -> None:
    settings = CrosshairSettings(style="cross_split", length=20, vertical_length=5, gap=0, thickness=2, outline_enabled=False)
    pixels = _opaque(render_crosshair(settings))
    xs = {x for x, _ in pixels}
    ys = {y for _, y in pixels}
    assert max(xs) - min(xs) + 1 == 20 * 2 + 2
    assert max(ys) - min(ys) + 1 == 5 * 2 + 2


def test_circulo_segmentado_deja_huecos() -> None:
    settings = CrosshairSettings(style="circle_segmented", circle_radius=20, gap=10, segments=4, outline_enabled=False)
    image = render_crosshair(settings)
    c = image.width() // 2
    assert image.pixelColor(c, c - 20).alpha() == 0  # Hueco arriba
    assert image.pixelColor(c - 20, c).alpha() == 0  # Hueco a la izquierda
    assert image.pixelColor(round(c + 14.1), round(c - 14.1)).alpha() > 200  # Tramo a 45°


def test_cuadrado_nitido_y_hueco() -> None:
    settings = CrosshairSettings(style="square", circle_radius=8, thickness=2, outline_enabled=False)
    image = render_crosshair(settings)
    c = image.width() // 2
    assert image.pixelColor(c, c).alpha() == 0
    # Bordes alineados a píxel: o totalmente opacos o totalmente transparentes.
    assert {image.pixelColor(x, c).alpha() for x in range(image.width())} <= {0, 255}


def test_chevron_apunta_hacia_arriba() -> None:
    pixels = _opaque(render_crosshair(CrosshairSettings(style="chevron", length=12, outline_enabled=False)))
    top = min(y for _, y in pixels)
    tip_xs = [x for x, y in pixels if y == top]
    xs = [x for x, _ in pixels]
    assert abs(sum(tip_xs) / len(tip_xs) - (min(xs) + max(xs)) / 2) < 1.5  # Punta centrada


@pytest.mark.parametrize("style", ["triangle", "square", "chevron", "circle_segmented", "x"])
def test_figuras_con_contorno_y_giro_caben_en_el_lienzo(style: str) -> None:
    settings = CrosshairSettings(style=style, length=60, circle_radius=60, thickness=8, outline_thickness=6, rotation=33)
    image = render_crosshair(settings)
    edge = [*(image.pixelColor(i, 0) for i in range(image.width())), *(image.pixelColor(0, i) for i in range(image.height()))]
    assert all(color.alpha() == 0 for color in edge)
