"""Perfiles de fábrica: se crean la primera vez que se abre AimDot."""

from __future__ import annotations

from core.models import CrosshairSettings
from core.profiles import Profile


def factory_profiles() -> tuple[Profile, ...]:
    return (
        # Equilibrada: visible sobre casi cualquier fondo.
        Profile("Clásica verde", CrosshairSettings()),
        # Mínima, para no tapar al objetivo a distancia.
        Profile(
            "Punto rojo",
            CrosshairSettings(style="dot", color="#FF2D2D", dot_size=4),
        ),
        # Compacta y de alto contraste, típica de shooters competitivos.
        Profile(
            "Cruz cian",
            CrosshairSettings(style="cross", color="#00F0FF", length=6, thickness=2, gap=2),
        ),
        # El círculo marca la zona útil de dispersión de una escopeta.
        Profile(
            "Escopeta",
            CrosshairSettings(
                style="cross_circle",
                color="#FFD400",
                length=5,
                thickness=2,
                gap=4,
                circle_radius=26,
            ),
        ),
        # Sin brazo superior: deja libre la cabeza del rival.
        Profile(
            "T magenta",
            CrosshairSettings(style="t", color="#FF4DFF", length=10, thickness=2, gap=3),
        ),
    )
