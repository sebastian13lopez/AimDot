"""Configuración persistente en %APPDATA%/AimDot/config.json."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from core.hotkeys import HotkeySettings
from core.models import CrosshairSettings, Placement
from core.presets import factory_profiles
from core.profiles import Profile, parse_profiles, unique_name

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

    def to_dict(self) -> dict[str, bool]:
        return {"start_minimized": self.start_minimized}

    @classmethod
    def from_dict(cls, data: object) -> GeneralSettings:
        if isinstance(data, dict) and isinstance(data.get("start_minimized"), bool):
            return cls(data["start_minimized"])
        return cls()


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


class ConfigStore:
    """Lee y escribe la configuración sin dejar nunca un archivo a medias."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or default_config_dir()
        self.path = self.directory / "config.json"
        self.images_dir = self.directory / "images"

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
        elif "crosshair" in data:
            profiles = _migrate_v1(data)
        else:
            profiles = factory_profiles()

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
