"""Compartir perfiles: código corto «AIMDOT-…» o archivo .json.

El código guarda solo lo que difiere de los valores de fábrica, comprimido con
zlib y en base64 apto para copiar y pegar. No depende de ningún servidor.
Las imágenes PNG propias no se comparten: solo existen en el equipo de origen.
"""

from __future__ import annotations

import base64
import json
import zlib
from dataclasses import asdict, fields, replace
from pathlib import Path

from core.models import CrosshairSettings
from core.profiles import Profile, clean_name

PREFIX = "AIMDOT-"
_CODE_VERSION = 1
_FILE_KIND = "aimdot-perfil"
_MAX_CODE_CHARS = 4000
_MAX_JSON_BYTES = 20_000
_MAX_FILE_BYTES = 200_000

# Claves cortas y estables para el código. No cambiarlas: romperían códigos ya compartidos.
_SHORT_KEYS: dict[str, str] = {
    "style": "s",
    "color": "c",
    "opacity": "o",
    "length": "l",
    "thickness": "t",
    "gap": "g",
    "dot_size": "d",
    "circle_radius": "r",
    "outline_enabled": "oe",
    "outline_color": "oc",
    "outline_thickness": "ot",
    "arm_top": "at",
    "arm_bottom": "ab",
    "arm_left": "al",
    "arm_right": "ar",
    "rotation": "ro",
    "image_scale": "is",
    "vertical_length": "vl",
    "segments": "sg",
}
_LONG_KEYS = {short: long for long, short in _SHORT_KEYS.items()}
_NOT_SHARED = {"image_name"}


class ShareError(Exception):
    """El código o el archivo no son válidos (el mensaje es para el usuario)."""


def uses_image(profile: Profile) -> bool:
    return profile.crosshair.style == "image" or bool(profile.crosshair.image_name)


def _shareable(profile: Profile) -> Profile:
    return replace(profile, crosshair=replace(profile.crosshair, image_name=""))


# ----- Código corto -----


def encode_code(profile: Profile) -> str:
    current = asdict(profile.crosshair)
    defaults = asdict(CrosshairSettings())
    diff = {
        _SHORT_KEYS[f.name]: current[f.name]
        for f in fields(CrosshairSettings)
        if f.name not in _NOT_SHARED and current[f.name] != defaults[f.name]
    }
    payload = json.dumps(
        {"v": _CODE_VERSION, "n": profile.name, "c": diff},
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    packed = base64.urlsafe_b64encode(zlib.compress(payload, 9)).decode("ascii").rstrip("=")
    return PREFIX + packed


def decode_code(text: str) -> Profile:
    invalid = ShareError("El código no es válido o está incompleto. Cópialo de nuevo entero.")
    cleaned = "".join(text.split())
    if not cleaned.upper().startswith(PREFIX):
        raise ShareError("El código debe empezar por AIMDOT-.")
    body = cleaned[len(PREFIX) :]
    if not body or len(body) > _MAX_CODE_CHARS:
        raise invalid
    try:
        raw = base64.b64decode(body + "=" * (-len(body) % 4), altchars=b"-_", validate=True)
        decompressor = zlib.decompressobj()
        data = decompressor.decompress(raw, _MAX_JSON_BYTES)
        if decompressor.unconsumed_tail or not decompressor.eof:
            raise ValueError("datos incompletos o demasiado grandes")
        obj = json.loads(data.decode("utf-8"))
    except (ValueError, zlib.error, RecursionError) as error:
        raise invalid from error

    if not isinstance(obj, dict) or not isinstance(obj.get("c"), dict):
        raise invalid
    if obj.get("v") != _CODE_VERSION:
        raise ShareError("Este código es de una versión de AimDot más nueva. Actualiza la app.")
    values = {_LONG_KEYS[k]: v for k, v in obj["c"].items() if k in _LONG_KEYS}
    name = clean_name(obj["n"]) if isinstance(obj.get("n"), str) else ""
    return Profile(name or "Perfil importado", CrosshairSettings.from_dict(values))


# ----- Archivo .json -----


def export_file(profile: Profile, path: Path) -> None:
    """Lanza ShareError si no se puede escribir."""
    data = {"tipo": _FILE_KIND, "version": 1, **_shareable(profile).to_dict()}
    try:
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError as error:
        raise ShareError(f"No se pudo guardar el archivo: {error}") from error


def import_file(path: Path) -> Profile:
    try:
        if path.stat().st_size > _MAX_FILE_BYTES:
            raise ShareError("El archivo es demasiado grande para ser un perfil de AimDot.")
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise ShareError(f"No se pudo leer el archivo: {error}") from error
    except UnicodeDecodeError as error:
        raise ShareError("El archivo no es un perfil de AimDot.") from error

    if text.strip().upper().startswith(PREFIX):  # Un .txt/.json con un código dentro
        return decode_code(text)
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise ShareError("El archivo no es un JSON válido.") from error
    if not isinstance(data, dict) or data.get("tipo") != _FILE_KIND:
        raise ShareError("El archivo no es un perfil de AimDot.")
    profile = Profile.from_dict(data)
    if profile is None:
        raise ShareError("El perfil del archivo no tiene un nombre válido.")
    return _shareable(profile)


def safe_filename(name: str) -> str:
    """Nombre de archivo de Windows a partir del nombre del perfil."""
    cleaned = "".join("_" if ch in '<>:"/\\|?*' else ch for ch in name).strip(" .")
    return cleaned or "perfil"
