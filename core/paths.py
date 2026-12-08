"""Rutas de los recursos, tanto desde el código fuente como desde el .exe."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> Path:
    """Ruta de un archivo de assets/ (PyInstaller lo extrae en sys._MEIPASS)."""
    base = Path(getattr(sys, "_MEIPASS", PROJECT_DIR))
    return base / relative
