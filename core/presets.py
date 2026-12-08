"""Perfiles de fábrica: se crean la primera vez que se abre AimDot.

Si se añaden presets nuevos, sube PRESETS_VERSION: las configuraciones
existentes recibirán los que les falten (por nombre) al abrir la app.
"""

from __future__ import annotations

from core.models import CrosshairSettings as C
from core.profiles import Profile

PRESETS_VERSION = 2


def factory_profiles() -> tuple[Profile, ...]:
    return (
        # Equilibrada: visible sobre casi cualquier fondo.
        Profile("Clásica verde", C()),
        # Mínima, para no tapar al objetivo a distancia.
        Profile("Punto rojo", C(style="dot", color="#FF2D2D", dot_size=4)),
        # Compacta y de alto contraste, típica de shooters competitivos.
        Profile("Cruz cian", C(style="cross", color="#00F0FF", length=6, thickness=2, gap=2)),
        # El círculo marca la zona útil de dispersión de una escopeta.
        Profile(
            "Escopeta",
            C(style="cross_circle", color="#FFD400", length=5, thickness=2, gap=4, circle_radius=26),
        ),
        # Sin brazo superior: deja libre la cabeza del rival.
        Profile("T magenta", C(style="t", color="#FF4DFF", length=10, thickness=2, gap=3)),
        # Cruz fina de 1 px para apuntar con precisión a larga distancia.
        Profile(
            "Precisión blanca",
            C(style="cross", color="#FFFFFF", length=5, thickness=1, gap=2),
        ),
        # Punto diminuto casi invisible para quien solo quiere una referencia.
        Profile("Micro punto", C(style="dot", color="#F5F5F5", dot_size=2)),
        Profile("X naranja", C(style="x", color="#FF8A00", length=7, thickness=2, gap=3)),
        # La punta del chevron marca el centro, los brazos no tapan al objetivo.
        Profile("Chevron amarillo", C(style="chevron", color="#FFE600", length=10, thickness=2, gap=0)),
        Profile("Triángulo lima", C(style="triangle", color="#B6FF00", circle_radius=9, thickness=2)),
        Profile("Cuadrado azul", C(style="square", color="#3D8BFF", circle_radius=7, thickness=2)),
        Profile(
            "Anillo con punto",
            C(style="circle_dot", color="#FF4FA3", circle_radius=11, thickness=2, dot_size=3),
        ),
        Profile(
            "Anillo segmentado",
            C(style="circle_segmented", color="#39FF14", circle_radius=16, thickness=2, gap=8, segments=4),
        ),
        # Brazos horizontales largos para seguir objetivos que se mueven de lado.
        Profile(
            "Francotirador",
            C(style="cross_split", color="#FF3B3B", length=18, vertical_length=7, thickness=1, gap=4),
        ),
        Profile("Círculo violeta", C(style="circle", color="#B26BFF", circle_radius=18, thickness=2)),
    )
