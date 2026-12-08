"""Pruebas de perfiles, presets, migración y compartir."""

from __future__ import annotations

import base64
import json
from dataclasses import replace
import zlib
from dataclasses import fields
from pathlib import Path

import pytest

from core import sharing
from core.config import AppConfig, ConfigStore
from core.controller import AppController, ProfileError
from core.models import STYLES, CrosshairSettings, Placement
from core.presets import factory_profiles
from core.profiles import MAX_NAME, Profile, clean_name, unique_name
from ui.main_window import MainWindow


@pytest.fixture
def controller(qapp, tmp_path: Path) -> AppController:
    store = ConfigStore(tmp_path)
    return AppController(store, store.load().config)


# ----- Presets y migración -----


def test_presets_validos_y_con_nombres_unicos() -> None:
    presets = factory_profiles()
    assert 14 <= len(presets) <= 16
    assert len({p.name for p in presets}) == len(presets)
    for preset in presets:
        assert CrosshairSettings.from_dict(preset.crosshair.to_dict()) == preset.crosshair
    # Variados: casi todos los estilos dibujables y muchos colores distintos.
    styles = {p.crosshair.style for p in presets}
    assert len(styles) >= 12
    assert len({p.crosshair.color for p in presets}) >= 12


def test_configuracion_antigua_recibe_los_presets_nuevos(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    old = [Profile("Mi mirilla").to_dict(), Profile("Punto rojo").to_dict()]
    store.path.write_text(json.dumps({"version": 2, "profiles": old}), encoding="utf-8")
    config = store.load().config
    names = [p.name for p in config.profiles]
    assert names[:2] == ["Mi mirilla", "Punto rojo"]  # Los suyos se conservan primero
    assert names.count("Punto rojo") == 1  # No se duplica el que ya tenía
    assert set(names) >= {p.name for p in factory_profiles()}

    # Una vez guardada, borrar un preset no lo hace reaparecer.
    store.save(config)
    trimmed = replace(config, profiles=config.profiles[:3], active=0)
    store.save(trimmed)
    assert len(store.load().config.profiles) == 3


def test_primera_vez_carga_los_presets(tmp_path: Path) -> None:
    config = ConfigStore(tmp_path).load().config
    assert config.profiles == factory_profiles()
    assert config.active == 0


def test_migra_la_configuracion_de_la_version_1(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    store.path.write_text(
        json.dumps(
            {
                "version": 1,
                "crosshair": {"style": "circle", "color": "#ABCDEF"},
                "placement": {"offset_x": 9},
            }
        ),
        encoding="utf-8",
    )

    config = store.load().config

    assert config.active_profile == Profile(
        "Mi mirilla", CrosshairSettings(style="circle", color="#ABCDEF")
    )
    assert config.profiles[1:] == factory_profiles()
    assert config.placement == Placement(offset_x=9)


def test_perfiles_invalidos_y_activo_fuera_de_rango(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    store.path.write_text(
        json.dumps(
            {
                "version": 2,
                "active": 7,
                "profiles": [{"name": "  "}, {"name": "A"}, {"name": "a"}, 5, {"name": "B\x00"}],
                "general": {"presets_version": 2},
            }
        ),
        encoding="utf-8",
    )
    config = store.load().config
    assert [p.name for p in config.profiles] == ["A", "a (2)", "B"]
    assert config.active == 0

    store.path.write_text(json.dumps({"profiles": []}), encoding="utf-8")
    result = store.load()
    assert result.config.profiles == factory_profiles()
    assert result.warning


def test_appconfig_exige_un_perfil_activo_valido() -> None:
    with pytest.raises(ValueError):
        AppConfig(())
    with pytest.raises(ValueError):
        AppConfig((Profile("A"),), 1)


# ----- Nombres -----


def test_nombres() -> None:
    assert clean_name("  Mi \t  perfil\n ") == "Mi perfil"
    assert len(clean_name("x" * 200)) == MAX_NAME
    assert unique_name("Cruz", ["cruz", "Cruz (2)"]) == "Cruz (3)"
    long = "y" * MAX_NAME
    assert len(unique_name(long, [long])) == MAX_NAME


# ----- Operaciones del controlador -----


def test_crear_duplicar_renombrar_y_eliminar(controller: AppController) -> None:
    switched: list[CrosshairSettings] = []
    controller.profile_switched.connect(switched.append)
    count = len(controller.profiles)

    controller.create_profile("  Nuevo  ")
    assert controller.config.active_profile == Profile("Nuevo")
    assert len(controller.profiles) == count + 1

    controller.set_crosshair(CrosshairSettings(style="dot", color="#112233"))
    controller.duplicate_profile(controller.active_index)
    assert controller.config.active_profile.name == "Nuevo (copia)"
    assert controller.config.crosshair.color == "#112233"

    controller.rename_profile(controller.active_index, "Final")
    assert controller.config.active_profile.name == "Final"
    with pytest.raises(ProfileError):
        controller.rename_profile(controller.active_index, "nuevo")
    with pytest.raises(ProfileError):
        controller.create_profile("   ")

    controller.delete_profile(controller.active_index)
    assert controller.config.active_profile.name == "Nuevo"
    assert switched[-1] == controller.config.crosshair
    assert controller.overlay._settings == controller.config.crosshair


def test_eliminar_un_perfil_anterior_conserva_el_activo(controller: AppController) -> None:
    controller.select_profile(2)
    name = controller.config.active_profile.name
    controller.delete_profile(0)
    assert controller.config.active_profile.name == name


def test_no_se_puede_eliminar_el_ultimo(qapp, tmp_path: Path) -> None:
    controller = AppController(ConfigStore(tmp_path), AppConfig((Profile("Solo"),)))
    with pytest.raises(ProfileError):
        controller.delete_profile(0)


def test_siguiente_y_anterior_dan_la_vuelta(controller: AppController) -> None:
    last = len(controller.profiles) - 1
    controller.step_profile(-1)
    assert controller.active_index == last
    controller.step_profile(+1)
    assert controller.active_index == 0
    assert controller.overlay._settings == controller.config.crosshair


def test_los_cambios_se_guardan_por_perfil(controller: AppController) -> None:
    controller.select_profile(1)
    controller.set_crosshair(CrosshairSettings(color="#010203"))
    controller.select_profile(0)
    controller.flush()

    saved = controller.store.load().config
    assert saved.active == 0
    assert saved.profiles[1].crosshair.color == "#010203"
    assert saved.profiles[0] == factory_profiles()[0]


def test_la_ventana_sigue_al_perfil_activo(controller: AppController) -> None:
    window = MainWindow(controller)
    window.profiles.list.setCurrentRow(3)

    assert controller.active_index == 3
    assert window.panel.crosshair() == controller.config.crosshair
    controller.step_profile(+1)
    assert window.profiles.list.currentRow() == 4
    assert window.panel.crosshair() == controller.config.crosshair


# ----- Compartir -----


def test_todos_los_campos_tienen_clave_corta() -> None:
    names = {f.name for f in fields(CrosshairSettings)}
    assert names == set(sharing._SHORT_KEYS) | sharing._NOT_SHARED
    assert len(set(sharing._SHORT_KEYS.values())) == len(sharing._SHORT_KEYS)


@pytest.mark.parametrize("profile", [*factory_profiles(), Profile("Ñandú 🎯", CrosshairSettings(
    style="cross_circle", opacity=0.42, rotation=33, arm_left=False, outline_enabled=False
))])
def test_codigo_ida_y_vuelta(profile: Profile) -> None:
    code = sharing.encode_code(profile)
    assert code.startswith("AIMDOT-")
    assert len(code) < 160
    pasted = f"  {code[:20]}\n{code[20:]}  "  # Espacios y saltos al pegar
    assert sharing.decode_code(pasted) == profile


def test_codigo_sin_imagen() -> None:
    profile = Profile("Img", CrosshairSettings(style="image", image_name="abc.png"))
    decoded = sharing.decode_code(sharing.encode_code(profile))
    assert decoded.crosshair.image_name == ""
    assert decoded.crosshair.style == "image"


def _code(payload: bytes) -> str:
    return "AIMDOT-" + base64.urlsafe_b64encode(payload).decode().rstrip("=")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "hola",
        "AIMDOT-",
        "AIMDOT-%%%%",
        sharing.encode_code(Profile("A"))[:-5],
        _code(b"no es zlib"),
        _code(zlib.compress(b"[1]")),
        _code(zlib.compress(b"{" * 50_000)),
        _code(zlib.compress(b" " * 5_000_000)),
        "AIMDOT-" + "A" * 10_000,
    ],
)
def test_codigos_invalidos(text: str) -> None:
    with pytest.raises(sharing.ShareError):
        sharing.decode_code(text)


def test_codigo_con_valores_fuera_de_rango_se_sanea() -> None:
    code = _code(zlib.compress(json.dumps(
        {"v": 1, "n": "", "c": {"l": 99999, "s": "raro", "c": "rojo", "zz": 1}}
    ).encode()))
    profile = sharing.decode_code(code)
    assert profile == Profile("Perfil importado", CrosshairSettings(length=100))


def test_archivo_json_ida_y_vuelta(tmp_path: Path) -> None:
    profile = Profile("Para: amigo?", CrosshairSettings(style="t", image_name="x.png"))
    path = tmp_path / f"{sharing.safe_filename(profile.name)}.json"
    sharing.export_file(profile, path)

    assert path.name == "Para_ amigo_.json"
    assert sharing.import_file(path) == Profile("Para: amigo?", CrosshairSettings(style="t"))


def test_archivo_con_un_codigo_dentro(tmp_path: Path) -> None:
    path = tmp_path / "codigo.txt"
    path.write_text(sharing.encode_code(Profile("Desde txt")), encoding="utf-8")
    assert sharing.import_file(path).name == "Desde txt"


@pytest.mark.parametrize("content", [b"{roto", b'{"name": "x"}', b"\xff\xfe\x00\x01", b"[]"])
def test_archivos_invalidos(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "malo.json"
    path.write_bytes(content)
    with pytest.raises(sharing.ShareError):
        sharing.import_file(path)


def test_importar_activa_el_perfil_con_nombre_unico(controller: AppController) -> None:
    existing = controller.profiles[0]
    controller.add_profile(sharing.decode_code(sharing.encode_code(existing)))
    assert controller.config.active_profile.name == f"{existing.name} (2)"
    assert all(s in STYLES for s in (p.crosshair.style for p in controller.profiles))
