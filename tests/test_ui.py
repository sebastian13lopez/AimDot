"""Los controles reflejan los ajustes y los cambios llegan al overlay y al disco."""

from __future__ import annotations

from pathlib import Path

from core.config import ConfigStore
from core.controller import AppController
from core.models import CrosshairSettings, Placement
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

    panel.style_combo.setCurrentIndex(panel.style_combo.findData("dot"))
    assert panel.sliders["dot_size"].isEnabled()
    assert not panel.sliders["length"].isEnabled()

    panel.style_combo.setCurrentIndex(panel.style_combo.findData("t"))
    assert not panel.arm_checks["arm_top"].isEnabled()
    assert panel.arm_checks["arm_left"].isEnabled()
