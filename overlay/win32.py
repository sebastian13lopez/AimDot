"""Llamadas a la API de Windows mediante ctypes.

SEGURIDAD (anti-cheat): este módulo solo modifica la ventana propia de AimDot y
consulta la lista de monitores. No abre, lee, escribe ni engancha ningún otro
proceso. Cualquier función nueva debe respetar esa regla.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

_user32 = ctypes.WinDLL("user32", use_last_error=True)

GWL_EXSTYLE = -20

WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020  # Los clics atraviesan la ventana
WS_EX_TOOLWINDOW = 0x00000080  # Sin botón en la barra de tareas ni en Alt+Tab
WS_EX_APPWINDOW = 0x00040000
WS_EX_LAYERED = 0x00080000  # Transparencia por píxel
WS_EX_NOACTIVATE = 0x08000000  # Nunca recibe el foco

OVERLAY_EX_STYLE = (
    WS_EX_LAYERED
    | WS_EX_TRANSPARENT
    | WS_EX_TOOLWINDOW
    | WS_EX_NOACTIVATE
    | WS_EX_TOPMOST
)

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010

MONITORINFOF_PRIMARY = 0x0001


@dataclass(frozen=True)
class Monitor:
    """Monitor en coordenadas físicas del escritorio virtual."""

    left: int
    top: int
    width: int
    height: int
    primary: bool


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


_MonitorEnumProc = ctypes.WINFUNCTYPE(
    wintypes.BOOL,
    wintypes.HMONITOR,
    wintypes.HDC,
    ctypes.POINTER(wintypes.RECT),
    wintypes.LPARAM,
)

# En Windows de 64 bits existen las variantes "Ptr"; en 32 bits, no.
_get_window_long = getattr(_user32, "GetWindowLongPtrW", _user32.GetWindowLongW)
_set_window_long = getattr(_user32, "SetWindowLongPtrW", _user32.SetWindowLongW)
_get_window_long.argtypes = [wintypes.HWND, ctypes.c_int]
_get_window_long.restype = ctypes.c_ssize_t
_set_window_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
_set_window_long.restype = ctypes.c_ssize_t

_user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
_user32.SetWindowPos.restype = wintypes.BOOL
_user32.EnumDisplayMonitors.argtypes = [
    wintypes.HDC,
    ctypes.POINTER(wintypes.RECT),
    _MonitorEnumProc,
    wintypes.LPARAM,
]
_user32.EnumDisplayMonitors.restype = wintypes.BOOL
_user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
_user32.GetMonitorInfoW.restype = wintypes.BOOL


def list_monitors() -> list[Monitor]:
    """Devuelve los monitores: primero el principal y luego de izquierda a derecha.

    Las coordenadas son físicas siempre que el proceso sea DPI-aware, cosa que
    Qt 6 activa al crear la QApplication.
    """
    monitors: list[Monitor] = []

    def _collect(handle: int, _hdc: int, _rect: object, _data: int) -> bool:
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(_MONITORINFO)
        if _user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            rect = info.rcMonitor
            monitors.append(
                Monitor(
                    left=rect.left,
                    top=rect.top,
                    width=rect.right - rect.left,
                    height=rect.bottom - rect.top,
                    primary=bool(info.dwFlags & MONITORINFOF_PRIMARY),
                )
            )
        return True

    _user32.EnumDisplayMonitors(None, None, _MonitorEnumProc(_collect), 0)
    monitors.sort(key=lambda m: (not m.primary, m.left, m.top))
    return monitors


def apply_overlay_style(hwnd: int) -> None:
    """Hace la ventana click-through, sin foco y fuera de la barra de tareas."""
    current = _get_window_long(hwnd, GWL_EXSTYLE)
    wanted = (current | OVERLAY_EX_STYLE) & ~WS_EX_APPWINDOW
    if wanted != current:
        _set_window_long(hwnd, GWL_EXSTYLE, wanted)


def place_topmost(hwnd: int, x: int, y: int, width: int, height: int) -> None:
    """Coloca la ventana en píxeles físicos, encima de todo y sin activarla."""
    _user32.SetWindowPos(hwnd, HWND_TOPMOST, x, y, width, height, SWP_NOACTIVATE)


def raise_topmost(hwnd: int) -> None:
    """Vuelve a poner la ventana encima sin moverla ni darle el foco."""
    _user32.SetWindowPos(
        hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
    )
