"""Modelos de datos de AimDot y validación de los valores guardados.

Todas las medidas están en píxeles físicos de la pantalla, para que la mirilla
se vea igual sea cual sea el escalado DPI de Windows.
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, fields
from typing import Any, TypeVar

# Estilos disponibles: identificador guardado -> nombre visible.
STYLES: dict[str, str] = {
    "cross": "Cruz clásica",
    "cross_dot": "Cruz + punto",
    "dot": "Punto",
    "circle": "Círculo",
    "circle_dot": "Círculo con punto",
    "cross_circle": "Cruz con círculo",
    "t": "En T",
    "x": "X diagonal",
    "cross_split": "Cruz asimétrica",
    "chevron": "Chevron",
    "triangle": "Triángulo",
    "square": "Cuadrado",
    "circle_segmented": "Círculo segmentado",
    "image": "Imagen PNG",
}

# Estilos formados por brazos rectos (los de la X se giran 45°).
CROSS_STYLES = frozenset({"cross", "cross_dot", "t", "cross_circle", "x", "cross_split"})
DOT_STYLES = frozenset({"dot", "cross_dot", "circle_dot"})
# Círculo completo dibujado con el grosor de línea.
CIRCLE_STYLES = frozenset({"circle", "cross_circle", "circle_dot"})
# Figuras trazadas como un camino (chevron, triángulo, cuadrado, arcos).
PATH_STYLES = frozenset({"chevron", "triangle", "square", "circle_segmented"})

# Campos que afectan a cada estilo, además de color, opacidad, rotación y contorno.
# La interfaz desactiva el resto.
_ARM_FIELDS = frozenset({"length", "thickness", "gap", "arms"})
STYLE_FIELDS: dict[str, frozenset[str]] = {
    "cross": _ARM_FIELDS,
    "cross_dot": _ARM_FIELDS | {"dot_size"},
    "dot": frozenset({"dot_size"}),
    "circle": frozenset({"circle_radius", "thickness"}),
    "circle_dot": frozenset({"circle_radius", "thickness", "dot_size"}),
    "cross_circle": _ARM_FIELDS | {"circle_radius"},
    "t": _ARM_FIELDS,
    "x": _ARM_FIELDS,
    "cross_split": _ARM_FIELDS | {"vertical_length"},
    "chevron": frozenset({"length", "thickness", "gap"}),
    "triangle": frozenset({"circle_radius", "thickness"}),
    "square": frozenset({"circle_radius", "thickness"}),
    "circle_segmented": frozenset({"circle_radius", "thickness", "gap", "segments"}),
    "image": frozenset({"image_scale"}),
}

# Rango permitido de cada número (lo usan la validación y los controles).
LIMITS: dict[str, tuple[int, int]] = {
    "length": (0, 100),
    "vertical_length": (0, 100),
    "segments": (2, 8),
    "thickness": (1, 20),
    "gap": (0, 60),
    "dot_size": (1, 30),
    "circle_radius": (2, 150),
    "outline_thickness": (1, 6),
    "rotation": (0, 360),
    "image_scale": (10, 400),
    "monitor": (0, 15),
    "offset_x": (-2000, 2000),
    "offset_y": (-2000, 2000),
}
OPACITY_LIMITS = (0.05, 1.0)

# Fondos de la vista previa: identificador guardado -> nombre visible.
SCENES: dict[str, str] = {
    "day": "Cielo de día",
    "sunset": "Atardecer",
    "night": "Noche",
    "snow": "Nieve",
    "desert": "Desierto",
    "forest": "Bosque",
    "interior": "Interior oscuro",
    "gray": "Gris neutro",
    "custom": "Mi captura",
}

_HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
# Solo nombres de archivo sueltos: un perfil importado no puede apuntar a otra ruta.
_IMAGE_NAME = re.compile(r"[A-Za-z0-9_-]{1,80}\.png")

_T = TypeVar("_T", "CrosshairSettings", "Placement")


def normalize_color(text: str) -> str | None:
    """Devuelve el color como #RRGGBB en mayúsculas, o None si no es válido."""
    value = text.strip()
    if not value.startswith("#"):
        value = f"#{value}"
    return value.upper() if _HEX_COLOR.fullmatch(value) else None


@dataclass(frozen=True)
class CrosshairSettings:
    """Aspecto de la mirilla."""

    style: str = "cross_dot"
    color: str = "#00FF88"
    opacity: float = 1.0
    length: int = 8
    thickness: int = 2
    gap: int = 3
    dot_size: int = 2
    circle_radius: int = 14
    outline_enabled: bool = True
    outline_color: str = "#000000"
    outline_thickness: int = 1
    arm_top: bool = True
    arm_bottom: bool = True
    arm_left: bool = True
    arm_right: bool = True
    rotation: int = 0
    image_name: str = ""  # Archivo dentro de %APPDATA%/AimDot/images
    image_scale: int = 100  # Porcentaje
    vertical_length: int = 8  # Brazos de arriba y abajo de la cruz asimétrica
    segments: int = 4  # Tramos del círculo segmentado

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> CrosshairSettings:
        """Carga desde JSON; cada valor inválido se sustituye por el de fábrica."""
        return _from_dict(cls, data)


@dataclass(frozen=True)
class Placement:
    """Posición del overlay: monitor elegido y desplazamiento desde su centro."""

    monitor: int = 0
    offset_x: int = 0
    offset_y: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> Placement:
        return _from_dict(cls, data)


def _from_dict(cls: type[_T], data: object) -> _T:
    if not isinstance(data, dict):
        return cls()
    values: dict[str, Any] = {}
    for item in fields(cls):
        if item.name not in data:
            continue
        value = _validate(item.name, data[item.name], item.default)
        if value is not None:
            values[item.name] = value
    return cls(**values)


def _validate(name: str, value: object, default: object) -> Any:
    """Valor saneado para el campo, o None si hay que usar el de fábrica."""
    if isinstance(default, bool):
        return value if isinstance(value, bool) else None

    if isinstance(default, (int, float)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        if isinstance(value, float) and not math.isfinite(value):
            return None
        low, high = OPACITY_LIMITS if name == "opacity" else LIMITS[name]
        clamped = max(low, min(high, value))
        return float(clamped) if isinstance(default, float) else round(clamped)

    if not isinstance(value, str):
        return None
    if name == "style":
        return value if value in STYLES else None
    if name in ("color", "outline_color"):
        return normalize_color(value)
    if name == "image_name":
        return value if value == "" or _IMAGE_NAME.fullmatch(value) else None
    return value
