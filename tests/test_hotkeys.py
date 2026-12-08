"""Pruebas de los atajos globales.

Usan combinaciones que nadie suele tener ocupadas (Ctrl+Alt+Shift+F2x) para no
chocar con la AimDot que pueda estar abierta ni con otras aplicaciones.
"""

from __future__ import annotations

import ctypes
import json
from pathlib import Path

import pytest

from core.config import ConfigStore
from core.controller import AppController
from core.hotkeys import (
    MOD_ALT,
    MOD_CONTROL,
    WM_HOTKEY,
    HotkeyError,
    HotkeyManager,
    HotkeySettings,
    parse_hotkey,
)
from ui.main_window import MainWindow

FREE_A = "Ctrl+Alt+Shift+F21"
FREE_B = "Ctrl+Alt+Shift+F22"
FREE_C = "Ctrl+Alt+Shift+F23"


def _press(qapp, manager: HotkeyManager, hotkey_id: int) -> None:
    """Simula que Windows entrega el WM_HOTKEY a la ventana de atajos."""
    ctypes.windll.user32.PostMessageW(manager.hwnd, WM_HOTKEY, hotkey_id, 0)
    for _ in range(5):
        qapp.processEvents()


# ----- Conversión -----


def test_atajos_por_defecto() -> None:
    settings = HotkeySettings()
    assert parse_hotkey(settings.toggle).vk == ord("H")
    assert parse_hotkey(settings.next_profile).vk == 0x27  # Flecha derecha
    assert parse_hotkey(settings.previous_profile).vk == 0x25  # Flecha izquierda
    assert parse_hotkey(settings.toggle).modifiers == MOD_CONTROL | MOD_ALT


@pytest.mark.parametrize("text", ["H", "Shift+H", "Ctrl+Alt+H, Ctrl+X", "Ctrl+Alt+Tab", "Ctrl+Alt+Esc", ""])
def test_combinaciones_rechazadas(text: str) -> None:
    with pytest.raises(HotkeyError):
        parse_hotkey(text)


def test_teclas_de_funcion_sin_modificador() -> None:
    assert parse_hotkey("F8").vk == 0x77
    assert parse_hotkey("ctrl+alt+left").text == "Ctrl+Alt+Left"


def test_config_de_atajos(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    store.path.write_text(
        json.dumps({"profiles": [{"name": "A"}], "hotkeys": {"toggle": "", "next_profile": "Q", "previous_profile": "F9"}}),
        encoding="utf-8",
    )
    assert store.load().config.hotkeys == HotkeySettings(toggle="", previous_profile="F9")


# ----- Registro en Windows -----


def test_registrar_y_recibir(qapp) -> None:
    manager = HotkeyManager()
    received: list[str] = []
    manager.triggered.connect(received.append)
    try:
        status = manager.register({"toggle": FREE_A, "next_profile": "", "previous_profile": FREE_B})
        assert status["toggle"].ok and status["toggle"].message == "Activo"
        assert status["next_profile"].message == "Desactivado"

        _press(qapp, manager, 3)
        _press(qapp, manager, 1)
        _press(qapp, manager, 2)  # Desactivado: se ignora
        assert received == ["previous_profile", "toggle"]
    finally:
        manager.unregister_all()


def test_atajo_ocupado_y_repetido(qapp) -> None:
    owner, other = HotkeyManager(), HotkeyManager()
    try:
        owner.register({"toggle": FREE_C})
        status = other.register({"toggle": FREE_C, "next_profile": FREE_A, "previous_profile": FREE_A})

        assert not status["toggle"].ok
        assert "Otra aplicación" in status["toggle"].message
        assert status["next_profile"].ok
        assert not status["previous_profile"].ok
        assert "Repetido" in status["previous_profile"].message
    finally:
        owner.unregister_all()
        other.unregister_all()


def test_suspender_libera_los_atajos(qapp) -> None:
    manager, probe = HotkeyManager(), HotkeyManager()
    try:
        manager.register({"toggle": FREE_B})
        manager.set_suspended(True)
        assert probe.register({"toggle": FREE_B})["toggle"].ok
        probe.unregister_all()

        assert manager.set_suspended(False)["toggle"].ok
    finally:
        manager.unregister_all()
        probe.unregister_all()


# ----- Acciones -----


def test_acciones_del_controlador(qapp, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    controller = AppController(store, store.load().config)
    controller.set_hotkeys(HotkeySettings(FREE_A, FREE_B, FREE_C))
    visibility: list[bool] = []
    controller.overlay_visibility_changed.connect(visibility.append)
    controller.refresh_visibility()
    try:
        assert controller.start_hotkeys()["toggle"].ok
        _press(qapp, controller.hotkeys, 1)
        assert not controller.overlay_visible
        _press(qapp, controller.hotkeys, 1)
        assert controller.overlay_visible
        assert visibility == [False, True]

        _press(qapp, controller.hotkeys, 2)
        assert controller.active_index == 1
        _press(qapp, controller.hotkeys, 3)
        _press(qapp, controller.hotkeys, 3)
        assert controller.active_index == len(controller.profiles) - 1
    finally:
        controller.stop_hotkeys()
        controller.overlay.close()


def test_panel_muestra_errores_y_guarda(qapp, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    controller = AppController(store, store.load().config)
    controller.set_hotkeys(HotkeySettings(FREE_A, FREE_B, ""))
    blocker = HotkeyManager()
    blocker.register({"x": FREE_C})
    try:
        controller.start_hotkeys()
        panel = MainWindow(controller).hotkeys

        panel.edits["previous_profile"].setText(FREE_C)
        panel._apply()
        assert "Otra aplicación" in panel.labels["previous_profile"].text()

        panel.edits["toggle"].setText("Shift+H")
        panel._apply()
        assert "Ctrl o Alt" in panel.labels["toggle"].text()
        assert controller.config.hotkeys.toggle == FREE_A  # Se conserva el válido

        panel.edits["next_profile"].clear()
        assert controller.config.hotkeys.next_profile == ""
        assert panel.labels["next_profile"].text() == "Desactivado"

        controller.flush()
        assert store.load().config.hotkeys == HotkeySettings(FREE_A, "", FREE_C)
    finally:
        blocker.unregister_all()
        controller.stop_hotkeys()
