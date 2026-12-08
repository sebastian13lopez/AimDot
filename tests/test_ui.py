"""Los controles reflejan los ajustes y los cambios llegan al overlay y al disco."""

from __future__ import annotations

from pathlib import Path

from core.config import ConfigStore
from core.controller import AppController
from core.models import STYLES, CrosshairSettings, Placement
from ui.main_window import MainWindow


def test_cargar_valores_no_emite_cambios_y_los_conserva(qapp, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    window = MainWindow(AppController(store, store.load().config))
    emitted: list[object] = []
    window.panel.crosshair_changed.connect(emitted.append)
    window.panel.placement_changed.connect(emitted.append)

    wanted = CrosshairSettings(
        style="t", color="#ABCDEF", opacity=0.35, length=22, rotation=270, arm_left=False
    )
    window.panel.set_values(wanted, Placement(0, 12, -7))

    assert not emitted
    assert window.panel.crosshair() == wanted
    assert window.panel.placement() == Placement(0, 12, -7)


def test_un_cambio_se_aplica_y_se_guarda(qapp, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    controller = AppController(store, store.load().config)
    window = MainWindow(controller)
    size_before = controller.overlay._image.width()

    window.panel.sliders["length"].setValue(40)
    window.panel.color_field.setColor("#ff0000")
    window.panel.offset_x.setValue(33)
    controller.flush()

    assert controller.overlay._image.width() > size_before
    saved = store.load().config
    assert (saved.crosshair.length, saved.crosshair.color) == (40, "#FF0000")
    assert saved.placement.offset_x == 33


def test_controles_segun_el_estilo(qapp, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    window = MainWindow(AppController(store, store.load().config))
    panel = window.panel

    panel.style_picker.buttons["dot"].click()
    assert panel.crosshair().style == "dot"
    assert panel.field_shown("dot_size")
    assert not panel.field_shown("length")
    assert panel.sections["arms"].isHidden()

    panel.style_picker.buttons["t"].click()
    assert not panel.arm_checks["arm_top"].isEnabled()
    assert panel.arm_checks["arm_left"].isEnabled()

    panel.style_picker.buttons["cross_split"].click()
    assert panel.field_shown("vertical_length")
    panel.style_picker.buttons["circle_segmented"].click()
    assert panel.field_shown("segments") and panel.field_shown("circle_radius")
    assert not panel.field_shown("length")
    panel.style_picker.buttons["image"].click()
    assert not panel.sections["image"].isHidden()
    assert panel.sections["outline"].isHidden()


def test_selector_visual_tiene_todos_los_estilos(qapp, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    window = MainWindow(AppController(store, store.load().config))
    picker = window.panel.style_picker
    assert list(picker.buttons) == list(STYLES)
    for key, button in picker.buttons.items():
        assert not button.icon().isNull(), key
        assert button.toolTip() == STYLES[key]
    # Con poco ancho se reparten en más filas.
    assert picker.heightForWidth(160) > picker.heightForWidth(400)


def test_restablecer_solo_afecta_a_su_seccion(qapp, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    controller = AppController(store, store.load().config)
    window = MainWindow(controller)
    panel = window.panel
    panel.sliders["length"].setValue(40)
    panel.color_field.setColor("#123456")
    panel.outline_check.setChecked(False)

    panel.sections["size"].reset_requested.emit()
    assert controller.config.crosshair.length == CrosshairSettings().length
    assert controller.config.crosshair.color == "#123456"  # Otra sección: intacta
    assert controller.config.crosshair.outline_enabled is False

    panel.sections["outline"].reset_requested.emit()
    assert controller.config.crosshair.outline_enabled is True


def test_secciones_plegables(qapp, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    window = MainWindow(AppController(store, store.load().config))
    section = window.panel.sections["outline"]
    section.header.click()
    assert not section.is_expanded() and section.body.isHidden()
    section.header.click()
    assert section.is_expanded() and not section.body.isHidden()


def test_todos_los_controles_tienen_ayuda(qapp, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    window = MainWindow(AppController(store, store.load().config))
    panel = window.panel
    controls = [
        *panel.sliders.values(), panel.opacity_slider, panel.color_field, panel.outline_color_field,
        panel.outline_check, *panel.arm_checks.values(), panel.image_button, panel.monitor_combo,
        panel.offset_x, panel.offset_y, panel.center_button, window.scene_combo, window.capture_button,
        window.visible_switch, window.settings.hide_check, window.settings.autostart_check,
        window.settings.minimized_check, *window.hotkeys.edits.values(),
        *(section.reset_button for section in panel.sections.values()),
    ]
    assert all(control.toolTip() for control in controls)
