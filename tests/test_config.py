"""Pruebas de la configuración persistente y de las imágenes propias."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage

from core.config import AppConfig, ConfigStore
from core.images import ImageError, ImageStore
from core.models import CrosshairSettings, Placement
from core.profiles import Profile


def test_guardar_y_cargar(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path / "AimDot")
    config = AppConfig(
        (
            Profile("Uno"),
            Profile("Dos", CrosshairSettings(style="circle", color="#123ABC", opacity=0.5, rotation=45)),
        ),
        1,
        Placement(1, -20, 15),
    )
    store.save(config)

    assert store.load().config == config
    assert not list(store.directory.glob("*.tmp"))


def test_sin_archivo_usa_valores_de_fabrica(tmp_path: Path) -> None:
    result = ConfigStore(tmp_path).load()
    assert result.config == AppConfig()
    assert result.warning is None


@pytest.mark.parametrize("content", [b"{roto", b"[1, 2]", b"\xff\xfe\x00", b"[" * 100_000])
def test_archivo_corrupto_se_aparta_y_se_restaura(tmp_path: Path, content: bytes) -> None:
    store = ConfigStore(tmp_path)
    store.path.write_bytes(content)

    result = store.load()

    assert result.config == AppConfig()
    assert result.warning
    assert (tmp_path / "config.corrupta.json").read_bytes() == content


def test_valores_invalidos_se_corrigen_uno_a_uno(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    store.path.write_text(
        json.dumps(
            {
                "crosshair": {
                    "style": "inventado",
                    "color": "rojo",
                    "length": 99999,
                    "thickness": "3",
                    "gap": 7,
                    "opacity": float("nan"),
                    "arm_top": 0,
                    "image_name": "..\\..\\secreto.png",
                    "campo_desconocido": 1,
                },
                "placement": "nada",
            }
        ),
        encoding="utf-8",
    )

    config = store.load().config

    assert config.crosshair == CrosshairSettings(length=100, gap=7)
    assert config.placement == Placement()


def test_importar_imagen(qapp, tmp_path: Path) -> None:
    source = tmp_path / "mi mirilla.png"
    image = QImage(8, 8, QImage.Format.Format_ARGB32)
    image.fill(QColor("#FF00FF"))
    assert image.save(str(source))

    store = ImageStore(tmp_path / "images")
    name = store.import_image(source)
    source.unlink()  # La copia debe seguir sirviendo sin el original

    loaded = ImageStore(store.directory).load(name)
    assert loaded is not None and loaded.width() == 8
    assert CrosshairSettings.from_dict({"image_name": name}).image_name == name


def test_importar_algo_que_no_es_png(qapp, tmp_path: Path) -> None:
    fake = tmp_path / "falso.png"
    fake.write_text("no soy una imagen")

    with pytest.raises(ImageError):
        ImageStore(tmp_path / "images").import_image(fake)
