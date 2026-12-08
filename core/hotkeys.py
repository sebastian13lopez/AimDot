"""Atajos de teclado globales mediante RegisterHotKey.

SEGURIDAD (anti-cheat): RegisterHotKey es la API estándar de Windows para
atajos globales. No instala hooks de teclado (SetWindowsHookEx), no lee la
entrada de otras aplicaciones y no toca el proceso del juego: Windows solo
avisa a AimDot cuando se pulsa una de sus combinaciones.
"""

from __future__ import annotations

import ctypes
from dataclasses import asdict, dataclass, fields
from ctypes import wintypes
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QWidget

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
_user32.RegisterHotKey.restype = wintypes.BOOL
_user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.UnregisterHotKey.restype = wintypes.BOOL

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000  # Mantener pulsado no repite la acción
ERROR_HOTKEY_ALREADY_REGISTERED = 1409

# Acciones disponibles: identificador -> nombre visible.
ACTIONS: dict[str, str] = {
    "toggle": "Mostrar/ocultar mirilla",
    "next_profile": "Perfil siguiente",
    "previous_profile": "Perfil anterior",
}

_PS = QKeySequence.SequenceFormat.PortableText
_K = Qt.Key
_SPECIAL_KEYS: dict[int, int] = {
    _K.Key_Left.value: 0x25,
    _K.Key_Up.value: 0x26,
    _K.Key_Right.value: 0x27,
    _K.Key_Down.value: 0x28,
    _K.Key_Home.value: 0x24,
    _K.Key_End.value: 0x23,
    _K.Key_PageUp.value: 0x21,
    _K.Key_PageDown.value: 0x22,
    _K.Key_Insert.value: 0x2D,
    _K.Key_Delete.value: 0x2E,
    _K.Key_Space.value: 0x20,
    _K.Key_Pause.value: 0x13,
}


class HotkeyError(Exception):
    """Combinación no válida (el mensaje es para el usuario)."""


@dataclass(frozen=True)
class Hotkey:
    modifiers: int  # Combinación de MOD_*
    vk: int  # Código de tecla virtual de Windows
    text: str  # Forma normalizada, p. ej. "Ctrl+Alt+H"


def _virtual_key(key: int) -> tuple[int, bool] | None:
    """(código virtual, es tecla de función) o None si no está admitida."""
    if _K.Key_A.value <= key <= _K.Key_Z.value or _K.Key_0.value <= key <= _K.Key_9.value:
        return key, False  # Coinciden con los códigos ASCII
    if _K.Key_F1.value <= key <= _K.Key_F24.value:
        return 0x70 + key - _K.Key_F1.value, True
    if key in _SPECIAL_KEYS:
        return _SPECIAL_KEYS[key], False
    return None


def parse_hotkey(text: str) -> Hotkey:
    """Convierte "Ctrl+Alt+H" en un Hotkey. Lanza HotkeyError si no sirve."""
    sequence = QKeySequence.fromString(text, _PS)
    if sequence.count() != 1:
        raise HotkeyError("Usa una sola combinación de teclas.")
    combo = sequence[0]
    mapped = _virtual_key(combo.key().value)
    if mapped is None:
        raise HotkeyError("Esa tecla no se puede usar. Prueba con letras, números, F1–F24 o flechas.")
    vk, is_function_key = mapped

    mods = combo.keyboardModifiers()
    flags = 0
    for qt_mod, win_mod in (
        (Qt.KeyboardModifier.ControlModifier, MOD_CONTROL),
        (Qt.KeyboardModifier.AltModifier, MOD_ALT),
        (Qt.KeyboardModifier.ShiftModifier, MOD_SHIFT),
        (Qt.KeyboardModifier.MetaModifier, MOD_WIN),
    ):
        if mods & qt_mod:
            flags |= win_mod
    # Sin Ctrl/Alt/Win, la tecla dejaría de llegar al juego mientras AimDot esté abierto.
    if not flags & (MOD_CONTROL | MOD_ALT | MOD_WIN) and not is_function_key:
        raise HotkeyError("Añade Ctrl o Alt para que la tecla no choque con el juego.")
    return Hotkey(flags, vk, QKeySequence(combo).toString(_PS))


@dataclass(frozen=True)
class HotkeySettings:
    """Combinación de cada acción ("" = desactivada)."""

    toggle: str = "Ctrl+Alt+H"
    next_profile: str = "Ctrl+Alt+Right"
    previous_profile: str = "Ctrl+Alt+Left"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> HotkeySettings:
        """Cada combinación inválida se sustituye por la de fábrica."""
        if not isinstance(data, dict):
            return cls()
        values: dict[str, str] = {}
        for item in fields(cls):
            value = data.get(item.name)
            if not isinstance(value, str):
                continue
            if value == "":
                values[item.name] = ""
                continue
            try:
                values[item.name] = parse_hotkey(value).text
            except HotkeyError:
                pass
        return cls(**values)


@dataclass(frozen=True)
class HotkeyStatus:
    ok: bool
    message: str


DISABLED = HotkeyStatus(True, "Desactivado")
ACTIVE = HotkeyStatus(True, "Activo")


class _HotkeyWindow(QWidget):
    """Ventana nativa oculta que recibe los WM_HOTKEY.

    Se usa una ventana (y no la cola del hilo) para que los atajos sigan
    llegando aunque haya un diálogo modal de Windows abierto.
    """

    def __init__(self, on_hotkey) -> None:  # noqa: ANN001
        super().__init__()
        self._on_hotkey = on_hotkey
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.winId()

    def nativeEvent(self, event_type, message):  # noqa: N802, ANN001, ANN201
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == WM_HOTKEY:
            self._on_hotkey(int(msg.wParam))
            return True, 0
        return False, 0


class HotkeyManager(QObject):
    """Registra los atajos y emite `triggered(acción)` al pulsarlos."""

    triggered = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._window = _HotkeyWindow(self._on_hotkey)
        self._ids: dict[int, str] = {}
        self._wanted: dict[str, str] = {}
        self._suspended = False
        self.status: dict[str, HotkeyStatus] = {}

    @property
    def hwnd(self) -> int:
        return int(self._window.winId())

    def register(self, wanted: dict[str, str]) -> dict[str, HotkeyStatus]:
        """Sustituye todos los atajos y devuelve el estado de cada uno."""
        self._wanted = dict(wanted)
        return self._apply()

    def set_suspended(self, suspended: bool) -> dict[str, HotkeyStatus]:
        """Libera los atajos temporalmente (p. ej. mientras se graba uno nuevo)."""
        if suspended != self._suspended:
            self._suspended = suspended
            self._apply()
        return self.status

    def unregister_all(self) -> None:
        for hotkey_id in self._ids:
            _user32.UnregisterHotKey(self.hwnd, hotkey_id)
        self._ids.clear()

    def _apply(self) -> dict[str, HotkeyStatus]:
        self.unregister_all()
        if self._suspended:
            return self.status

        status: dict[str, HotkeyStatus] = {}
        used: dict[tuple[int, int], str] = {}
        for hotkey_id, (action, text) in enumerate(self._wanted.items(), start=1):
            if not text:
                status[action] = DISABLED
                continue
            try:
                hotkey = parse_hotkey(text)
            except HotkeyError as error:
                status[action] = HotkeyStatus(False, str(error))
                continue
            key = (hotkey.modifiers, hotkey.vk)
            if key in used:
                status[action] = HotkeyStatus(False, f"Repetido: ya lo usa «{ACTIONS.get(used[key], used[key])}».")
                continue
            if _user32.RegisterHotKey(self.hwnd, hotkey_id, hotkey.modifiers | MOD_NOREPEAT, hotkey.vk):
                self._ids[hotkey_id] = action
                used[key] = action
                status[action] = ACTIVE
            else:
                code = ctypes.get_last_error()
                if code == ERROR_HOTKEY_ALREADY_REGISTERED:
                    message = "Otra aplicación ya usa este atajo. Elige otro."
                else:
                    message = f"Windows no permitió este atajo (código {code})."
                status[action] = HotkeyStatus(False, message)
        self.status = status
        return status

    def _on_hotkey(self, hotkey_id: int) -> None:
        action = self._ids.get(hotkey_id)
        if action is not None:
            self.triggered.emit(action)
