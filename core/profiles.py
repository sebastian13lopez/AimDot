"""Perfiles: una mirilla con nombre. Validación y reglas de nombres."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from core.models import CrosshairSettings

MAX_NAME = 40
MAX_PROFILES = 100


def clean_name(text: str) -> str:
    """Quita caracteres de control, espacios sobrantes y recorta la longitud."""
    printable = "".join(ch for ch in text if ch.isprintable())
    return " ".join(printable.split())[:MAX_NAME].strip()


def unique_name(name: str, taken: Iterable[str]) -> str:
    """Devuelve `name` o `name (2)`, `name (3)`… si ya existe (sin distinguir mayúsculas)."""
    used = {n.casefold() for n in taken}
    if name.casefold() not in used:
        return name
    number = 2
    while True:
        suffix = f" ({number})"
        candidate = f"{name[: MAX_NAME - len(suffix)].rstrip()}{suffix}"
        if candidate.casefold() not in used:
            return candidate
        number += 1


@dataclass(frozen=True)
class Profile:
    name: str
    crosshair: CrosshairSettings = field(default_factory=CrosshairSettings)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "crosshair": self.crosshair.to_dict()}

    @classmethod
    def from_dict(cls, data: object) -> Profile | None:
        """Perfil validado, o None si no tiene un nombre utilizable."""
        if not isinstance(data, dict) or not isinstance(data.get("name"), str):
            return None
        name = clean_name(data["name"])
        if not name:
            return None
        return cls(name, CrosshairSettings.from_dict(data.get("crosshair")))


def parse_profiles(data: object) -> tuple[Profile, ...]:
    """Lista de perfiles válidos con nombres únicos (vacía si no hay ninguno)."""
    if not isinstance(data, list):
        return ()
    profiles: list[Profile] = []
    for item in data[:MAX_PROFILES]:
        profile = Profile.from_dict(item)
        if profile is not None:
            name = unique_name(profile.name, (p.name for p in profiles))
            profiles.append(Profile(name, profile.crosshair))
    return tuple(profiles)
