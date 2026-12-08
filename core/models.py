"""Modelos de datos de AimDot.

Todas las medidas están en píxeles físicos de la pantalla, para que la mirilla
se vea igual sea cual sea el escalado DPI de Windows.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CrosshairSettings:
    """Aspecto de la mirilla (en la etapa 2 se amplía con todos los estilos)."""

    color: str = "#00FF88"
    opacity: float = 1.0
    length: int = 8
    thickness: int = 2
    gap: int = 3
    dot_enabled: bool = True
    dot_size: int = 2
    outline_enabled: bool = True
    outline_color: str = "#000000"
    outline_thickness: int = 1


@dataclass(frozen=True)
class Placement:
    """Posición del overlay: monitor elegido y desplazamiento desde su centro."""

    monitor: int = 0
    offset_x: int = 0
    offset_y: int = 0
