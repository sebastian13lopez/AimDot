"""Iniciar con Windows: entrada en HKCU\\...\\Run (solo para el usuario actual).

No requiere permisos de administrador. Se abre siempre con --minimized para que
AimDot arranque directamente en la bandeja.
"""

from __future__ import annotations

import sys
import winreg
from pathlib import Path

from core.paths import PROJECT_DIR

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "AimDot"


def launch_command() -> str:
    """Orden que debe ejecutar Windows al iniciar sesión."""
    if getattr(sys, "frozen", False):  # AimDot.exe
        return f'"{sys.executable}" --minimized'
    interpreter = Path(sys.executable)
    windowless = interpreter.with_name("pythonw.exe")  # Sin ventana de consola
    if windowless.exists():
        interpreter = windowless
    return f'"{interpreter}" "{PROJECT_DIR / "main.py"}" --minimized'


def _current(key: str) -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            value, _kind = winreg.QueryValueEx(handle, VALUE_NAME)
    except OSError:
        return None
    return value if isinstance(value, str) else None


def is_enabled(key: str | None = None) -> bool:
    return _current(key or RUN_KEY) is not None


def enable(key: str | None = None) -> None:
    """Lanza OSError si el registro no se puede escribir."""
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY) as handle:
        winreg.SetValueEx(handle, VALUE_NAME, 0, winreg.REG_SZ, launch_command())


def disable(key: str | None = None) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY, 0, winreg.KEY_SET_VALUE) as handle:
            winreg.DeleteValue(handle, VALUE_NAME)
    except FileNotFoundError:
        pass


def refresh(key: str | None = None) -> None:
    """Si está activado pero AimDot cambió de carpeta, actualiza la ruta."""
    current = _current(key or RUN_KEY)
    if current is not None and current != launch_command():
        try:
            enable(key)
        except OSError:
            pass
