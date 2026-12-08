"""Configuración persistente en %APPDATA%/AimDot/config.json."""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from core.hotkeys import HotkeySettings
from core.models import SCENES, CrosshairSettings, Placement
from core.presets import PRESETS_VERSION, factory_profiles
from core.profiles import MAX_PROFILES, Profile, parse_profiles, unique_name

# Nombre de una captura de fondo guardada (sin rutas).
BACKGROUND_NAME = re.compile(r"[A-Za-z0-9_-]{1,80}\.(png|jpg)")

# Versión 1: una sola mirilla. Versión 2: lista de perfiles.
CONFIG_VERSION = 2
_MAX_BYTES = 1_000_000  # Un config.json legítimo ocupa pocos KB

log = logging.getLogger(__name__)


def default_config_dir() -> Path:
    base = os.environ.get("APPDATA")
    return Path(base) / "AimDot" if base else Path.home() / "AppData" / "Roaming" / "AimDot"


@dataclass(frozen=True)
class GeneralSettings:
    """Preferencias de la aplicación (no dependen del perfil)."""

    start_minimized: bool = False
    # Oculta el overlay mientras la ventana de AimDot está delante, para que no
    # se vea duplicado junto a la vista previa.
    hide_while_configuring: bool = True
    preview_scene: str = "day"
    preview_image: str = ""  # Captura propia dentro de %APPDATA%/AimDot/backgrounds
    # Presets de fábrica que ya conoce esta configuración (ver core/presets.py).
    presets_version: int = PRESETS_VERSION

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> GeneralSettings:
        if not isinstance(data, dict):
            return cls(presets_version=1)  # Configuración anterior a este bloque
        values: dict[str, object] = {}
        for name in ("start_minimized", "hide_while_configuring"):
            if isinstance(data.get(name), bool):
                values[name] = data[name]
        if data.get("preview_scene") in SCENES:
            values["preview_scene"] = data["preview_scene"]
        image = data.get("preview_image")
        if isinstance(image, str) and (image == "" or BACKGROUND_NAME.fullmatch(image)):
            values["preview_image"] = image
        version = data.get("presets_version")
        # Las configuraciones anteriores a este campo tenían los 5 presets originales.
        values["presets_version"] = (
            version if isinstance(version, int) and not isinstance(version, bool) else 1
        )
        return cls(**values)  # type: ignore[arg-type]


@dataclass(frozen=True)
class AppConfig:
    profiles: tuple[Profile, ...] = field(default_factory=factory_profiles)
    active: int = 0
    placement: Placement = field(default_factory=Placement)
    hotkeys: HotkeySettings = field(default_factory=HotkeySettings)
    general: GeneralSettings = field(default_factory=GeneralSettings)

    def __post_init__(self) -> None:
        if not self.profiles:
            raise ValueError("Debe haber al menos un perfil")
        if not 0 <= self.active < len(self.profiles):
            raise ValueError("Perfil activo fuera de rango")

    @property
    def active_profile(self) -> Profile:
        return self.profiles[self.active]

    @property
    def crosshair(self) -> CrosshairSettings:
        return self.active_profile.crosshair


@dataclass(frozen=True)
class LoadResult:
    config: AppConfig
    warning: str | None = None  # Mensaje para el usuario si hubo un problema


def _migrate_v1(data: dict) -> tuple[Profile, ...]:
    """La mirilla de la versión 1 pasa a ser un perfil, seguido de los de fábrica."""
    own = Profile("Mi mirilla", CrosshairSettings.from_dict(data.get("crosshair")))
    presets = factory_profiles()
    names = [own.name]
    result = [own]
    for preset in presets:
        name = unique_name(preset.name, names)
        names.append(name)
        result.append(Profile(name, preset.crosshair))
    return tuple(result)


def add_missing_presets(profiles: tuple[Profile, ...]) -> tuple[Profile, ...]:
    """Añade al final los presets de fábrica cuyo nombre aún no existe."""
    names = {p.name.casefold() for p in profiles}
    missing = [p for p in factory_profiles() if p.name.casefold() not in names]
    room = max(0, MAX_PROFILES - len(profiles))
    return (*profiles, *missing[:room])


class ConfigStore:
    """Lee y escribe la configuración sin dejar nunca un archivo a medias."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or default_config_dir()
        self.path = self.directory / "config.json"
        self.images_dir = self.directory / "images"
        self.backgrounds_dir = self.directory / "backgrounds"

    def load(self) -> LoadResult:
        """Carga la configuración; ante cualquier fallo devuelve la de fábrica."""
        try:
            if not self.path.exists():
                return LoadResult(AppConfig())
            if self.path.stat().st_size > _MAX_BYTES:
                raise ValueError("archivo demasiado grande")
            data = json.loads(self.path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict):
                raise ValueError("el contenido no es un objeto JSON")
        except OSError as error:
            log.warning("No se pudo leer %s: %s", self.path, error)
            return LoadResult(
                AppConfig(),
                "No se pudo leer la configuración. Se usan los valores por defecto.",
            )
        except (ValueError, RecursionError) as error:
            log.warning("Configuración corrupta en %s: %s", self.path, error)
            return LoadResult(AppConfig(), self._set_aside())

        placement = Placement.from_dict(data.get("placement"))
        hotkeys = HotkeySettings.from_dict(data.get("hotkeys"))
        general = GeneralSettings.from_dict(data.get("general"))
        warning = None
        if "profiles" in data:
            profiles = parse_profiles(data["profiles"])
            if not profiles:
                profiles = factory_profiles()
                warning = "No había perfiles válidos. Se restauraron los de fábrica."
            elif general.presets_version < PRESETS_VERSION:
                # Una versión nueva de AimDot trae presets nuevos: se añaden una vez.
                profiles = add_missing_presets(profiles)
        elif "crosshair" in data:
            profiles = _migrate_v1(data)
        else:
            profiles = factory_profiles()
        general = replace(general, presets_version=PRESETS_VERSION)

        active = data.get("active", 0)
        if isinstance(active, bool) or not isinstance(active, int) or not 0 <= active < len(profiles):
            active = 0
        return LoadResult(AppConfig(profiles, active, placement, hotkeys, general), warning)

    def save(self, config: AppConfig) -> None:
        """Escribe en un temporal y lo renombra (operación atómica). Lanza OSError."""
        self.directory.mkdir(parents=True, exist_ok=True)
        data = {
            "version": CONFIG_VERSION,
            "active": config.active,
            "profiles": [p.to_dict() for p in config.profiles],
            "placement": config.placement.to_dict(),
            "hotkeys": config.hotkeys.to_dict(),
            "general": config.general.to_dict(),
        }
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self.path)

    def _set_aside(self) -> str:
        """Aparta el archivo dañado para que el usuario pueda recuperarlo."""
        backup = self.directory / "config.corrupta.json"
        try:
            os.replace(self.path, backup)
        except OSError:
            return "La configuración estaba dañada. Se han restaurado los valores por defecto."
        return (
            "La configuración estaba dañada. Se han restaurado los valores por defecto "
            f"y se guardó una copia en {backup}."
        )
