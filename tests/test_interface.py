"""Pruebas de la interfaz final: vista previa, bandeja, ajustes e instancia única."""

from __future__ import annotations

import uuid
import winreg
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage

from core import autostart
from core.config import ConfigStore, GeneralSettings
from core.controller import AppController
from core.images import ImageError
from core.models import CrosshairSettings
from core.paths import resource_path
from core.single_instance import SingleInstance, instance_key
from ui.logo import app_icon, logo_pixmap
from ui.main_window import FULLSCREEN_NOTICE, MainWindow
from core.models import SCENES
from ui.preview import PreviewWidget
from ui.scenes import render_scene
from ui.tray import TrayIcon


@pytest.fixture
def controller(qapp, tmp_path: Path) -> AppController:
    store = ConfigStore(tmp_path)
    return AppController(store, store.load().config)


def test_recursos_del_logo_y_del_tema_existen() -> None:
    for relative in (
        "assets/AimDot logo/AimDot.ico",
        "assets/AimDot logo/logo.svg",
        "assets/icons/check.svg",
        "assets/icons/chevron-down.svg",
        "assets/icons/chevron-right.svg",
        "assets/icons/switch-on.svg",
        "assets/icons/switch-off.svg",
    ):
        assert resource_path(relative).is_file(), relative


def test_logo_e_icono_se_cargan(qapp) -> None:
    assert not app_icon().isNull()
    assert len(app_icon().availableSizes()) >= 3
    pixmap = logo_pixmap(34, 2.0)
    image = pixmap.toImage()
    assert image.width() == 68
    assert image.pixelColor(34, 34).name() == "#00e5ff"  # Punto central del logo


@pytest.mark.parametrize("scene", [s for s in SCENES if s != "custom"])
def test_cada_escena_se_dibuja(qapp, scene: str) -> None:
    image = render_scene(scene, 320, 200)
    assert image.size().toTuple() == (320, 200)
    assert image.pixelColor(160, 10).alpha() == 255
    # Siempre igual: no cambia entre dos dibujos.
    assert render_scene(scene, 320, 200) == image
    if scene != "gray":  # Hay variación de color (no es un fondo plano)
        colors = {image.pixelColor(x, y).name() for x in range(0, 320, 16) for y in range(0, 200, 16)}
        assert len(colors) > 20


def test_captura_propia_como_fondo(qapp, controller: AppController, tmp_path: Path) -> None:
    source = QImage(2560, 1440, QImage.Format.Format_RGB32)
    source.fill(QColor("#336699"))
    path = tmp_path / "captura.png"
    source.save(str(path))
    window = MainWindow(controller)
    window.load_capture(path)
    general = controller.config.general
    assert general.preview_scene == "custom" and general.preview_image.endswith(".jpg")
    assert window.capture_button.isVisibleTo(window)
    controller.flush()
    assert controller.store.load().config.general.preview_image == general.preview_image

    window.preview.set_crosshair(CrosshairSettings(style="dot", dot_size=2, outline_enabled=False))
    pixel = window.preview.grab().toImage().pixelColor(20, 20)
    assert abs(pixel.blue() - 0x99) < 6  # Se ve la captura (con pérdida JPG mínima)

    bad = tmp_path / "no_es_imagen.png"
    bad.write_bytes(b"hola")
    with pytest.raises(ImageError):
        controller.backgrounds.import_background(bad)


def test_vista_previa_muestra_la_mirilla_al_centro(qapp) -> None:
    preview = PreviewWidget()
    preview.resize(400, 300)
    preview.set_scene("gray")
    preview.set_crosshair(CrosshairSettings(style="dot", color="#FF0000", dot_size=6, outline_enabled=False))
    image = preview.grab().toImage()
    center = image.pixelColor(image.width() // 2 - 1, image.height() // 2 - 1)
    assert center.name() == "#ff0000"
    assert image.pixelColor(10, 10).name() == "#808080"


def test_la_ventana_completa(controller: AppController) -> None:
    window = MainWindow(controller)
    assert window.banner_text.text() == FULLSCREEN_NOTICE
    assert "Pantalla completa en ventana" in FULLSCREEN_NOTICE
    assert [window.panel.tabText(i) for i in range(window.panel.count())] == ["Mirilla", "Posición", "Ajustes"]
    assert window.profiles.list.item(0).icon().isNull() is False

    window.profiles.list.setCurrentRow(2)
    assert window.preview._settings == controller.config.crosshair
    assert controller.config.active_profile.name.upper() in window.preview_title.text()

    window.panel.sliders["length"].setValue(30)
    assert window.preview._settings.length == 30

    window.visible_switch.setChecked(False)
    assert not controller.overlay_visible
    controller.set_overlay_visible(True)
    assert window.visible_switch.isChecked()
    controller.overlay.close()


def test_cerrar_oculta_y_salir_cierra(controller: AppController) -> None:
    window = MainWindow(controller)
    hidden: list[bool] = []
    window.hidden_to_tray.connect(lambda: hidden.append(True))
    window.show()

    assert window.close() is False  # La «X» solo la oculta en la bandeja
    assert not window.isVisible() and hidden == [True]

    window.show()
    window.allow_close()
    assert window.close() is True  # Al salir, el cierre no se bloquea


def test_salir_desde_la_bandeja_termina_la_app(qapp, controller: AppController) -> None:
    from PySide6.QtCore import QTimer

    window = MainWindow(controller)
    window.show()

    def quit_app() -> None:
        window.allow_close()
        qapp.quit()

    tray = TrayIcon(controller, window.open, quit_app)
    QTimer.singleShot(0, tray.quit_action.trigger)
    QTimer.singleShot(3000, lambda: (window.allow_close(), qapp.exit(99)))  # Red de seguridad
    assert qapp.exec() == 0
    assert not window.isVisible()


def test_centrar_pone_el_desplazamiento_a_cero(controller: AppController) -> None:
    window = MainWindow(controller)
    window.panel.offset_x.setValue(40)
    window.panel.offset_y.setValue(-12)
    window.panel.center_button.click()
    assert (controller.config.placement.offset_x, controller.config.placement.offset_y) == (0, 0)


def test_bandeja_sigue_perfiles_y_visibilidad(controller: AppController) -> None:
    tray = TrayIcon(controller, lambda: None)
    actions = tray.profiles_menu.actions()
    assert [a.text() for a in actions] == [p.name for p in controller.profiles]
    assert actions[0].isChecked()

    actions[3].trigger()
    assert controller.active_index == 3
    assert tray.profiles_menu.actions()[3].isChecked()
    assert controller.config.active_profile.name in tray.toolTip()

    controller.create_profile("Nuevo desde test")
    assert tray.profiles_menu.actions()[-1].text() == "Nuevo desde test"

    tray.visible_action.setChecked(False)
    assert not controller.overlay_visible
    controller.toggle_overlay()
    assert tray.visible_action.isChecked()
    assert "\t" in tray.visible_action.text()  # Muestra el atajo
    controller.overlay.close()


def test_iniciar_minimizado_se_guarda(controller: AppController) -> None:
    window = MainWindow(controller)
    window.settings.minimized_check.setChecked(True)
    controller.flush()
    assert controller.store.load().config.general.start_minimized is True


def test_ocultar_mirilla_mientras_configuro(controller: AppController) -> None:
    assert controller.config.general.hide_while_configuring  # Activado de fábrica
    controller.refresh_visibility()
    assert controller.overlay.isVisible()
    controller.set_configuring(True)
    assert not controller.overlay.isVisible()
    assert controller.overlay_visible  # El usuario la sigue queriendo visible
    assert controller.overlay_suppressed
    controller.set_configuring(False)
    assert controller.overlay.isVisible()

    controller.set_general(hide_while_configuring=False)
    controller.set_configuring(True)
    assert controller.overlay.isVisible()
    assert not controller.overlay_suppressed
    controller.overlay.close()


def test_preferencias_generales_se_validan() -> None:
    assert GeneralSettings.from_dict({"preview_scene": "marte", "preview_image": "../x.jpg"}) == GeneralSettings(
        presets_version=1
    )
    loaded = GeneralSettings.from_dict(
        {"preview_scene": "desert", "preview_image": "abc.jpg", "hide_while_configuring": False}
    )
    assert (loaded.preview_scene, loaded.preview_image, loaded.hide_while_configuring) == ("desert", "abc.jpg", False)


@pytest.fixture
def test_run_key(monkeypatch: pytest.MonkeyPatch):
    """Clave de registro propia para no tocar el inicio real de Windows."""
    key = rf"Software\AimDotTests\{uuid.uuid4().hex}"
    monkeypatch.setattr(autostart, "RUN_KEY", key)
    yield key
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\AimDotTests")


def test_inicio_con_windows(test_run_key: str) -> None:
    assert not autostart.is_enabled()
    autostart.enable()
    assert autostart.is_enabled()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, test_run_key) as handle:
        command, _ = winreg.QueryValueEx(handle, "AimDot")
    assert command.endswith("--minimized")
    assert "main.py" in command

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, test_run_key, 0, winreg.KEY_SET_VALUE) as handle:
        winreg.SetValueEx(handle, "AimDot", 0, winreg.REG_SZ, r'"C:\viejo\AimDot.exe" --minimized')
    autostart.refresh()
    assert autostart._current(test_run_key) == autostart.launch_command()

    autostart.disable()
    autostart.disable()  # Dos veces no falla
    assert not autostart.is_enabled()


def test_casilla_de_inicio_con_windows(controller: AppController, test_run_key: str) -> None:
    window = MainWindow(controller)
    assert not window.settings.autostart_check.isChecked()
    window.settings.autostart_check.setChecked(True)
    assert autostart.is_enabled()
    window.settings.autostart_check.setChecked(False)
    assert not autostart.is_enabled()


def test_instancia_unica(qapp, tmp_path: Path) -> None:
    key = instance_key(tmp_path)
    assert key != instance_key(tmp_path / "otra")
    first = SingleInstance(key)
    assert not first.notify_running()
    first.listen()
    activated: list[bool] = []
    first.activated.connect(lambda: activated.append(True))

    assert SingleInstance(key).notify_running()
    for _ in range(20):
        qapp.processEvents()
        if activated:
            break
    assert activated
