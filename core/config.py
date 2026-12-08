"""Configuración persistente en %APPDATA%/AimDot/config.json."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from core.models import CrosshairSettings, Placement

CONFIG_VERSION = 1
_MAX_BYTES = 1_000_000  # Un config.json legítimo ocupa muy pocos KB

log = logging.getLogger(__name__)


def default_config_dir() -> Path:
    base = os.environ.get("APPDATA")
    return Path(base) / "AimDot" if base else Path.home() / "AppData" / "Roaming" / "AimDot"


@dataclass(frozen=True)
class AppConfig:
    crosshair: CrosshairSettings = field(default_factory=CrosshairSettings)
    placement: Placement = field(default_factory=Placement)


@dataclass(frozen=True)
class LoadResult:
    config: AppConfig
    warning: str | None = None  # Mensaje para el usuario si hubo un problema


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

        return LoadResult(
            AppConfig(
                CrosshairSettings.from_dict(data.get("crosshair")),
                Placement.from_dict(data.get("placement")),
            )
        )

    def save(self, config: AppConfig) -> None:
        """Escribe en un temporal y lo renombra (operación atómica). Lanza OSError."""
        self.directory.mkdir(parents=True, exist_ok=True)
        data = {
            "version": CONFIG_VERSION,
            "crosshair": config.crosshair.to_dict(),
            "placement": config.placement.to_dict(),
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
