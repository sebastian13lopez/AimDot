"""Estado de la aplicación: aplica los cambios al overlay y los guarda."""

from __future__ import annotations

import logging
from dataclasses import replace

from PySide6.QtCore import QObject, QTimer, Signal

from core.config import AppConfig, ConfigStore
from core.images import ImageStore
from core.models import CrosshairSettings, Placement
from overlay.window import OverlayWindow

# Espera antes de escribir, para no guardar en cada paso de un deslizador.
_SAVE_DELAY_MS = 500

log = logging.getLogger(__name__)


class AppController(QObject):
    """Punto único por el que pasan los cambios de configuración."""

    warning = Signal(str)  # Problemas que el usuario debe conocer

    def __init__(self, store: ConfigStore, config: AppConfig, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self.images = ImageStore(store.images_dir)
        self.config = config
        self.overlay = OverlayWindow(
            config.crosshair, config.placement, self.images.load(config.crosshair.image_name)
        )

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(_SAVE_DELAY_MS)
        self._save_timer.timeout.connect(self.save_now)

    def set_crosshair(self, settings: CrosshairSettings) -> None:
        if settings == self.config.crosshair:
            return
        self.config = replace(self.config, crosshair=settings)
        self.overlay.set_settings(settings, self.images.load(settings.image_name))
        self._save_timer.start()

    def set_placement(self, placement: Placement) -> None:
        if placement == self.config.placement:
            return
        self.config = replace(self.config, placement=placement)
        self.overlay.set_placement(placement)
        self._save_timer.start()

    def save_now(self) -> None:
        self._save_timer.stop()
        try:
            self.store.save(self.config)
        except OSError as error:
            log.warning("No se pudo guardar la configuración: %s", error)
            self.warning.emit(f"No se pudo guardar la configuración: {error}")

    def flush(self) -> None:
        """Guarda lo pendiente antes de cerrar."""
        if self._save_timer.isActive():
            self.save_now()
