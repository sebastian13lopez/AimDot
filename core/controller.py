"""Estado de la aplicación: perfiles, overlay y guardado."""

from __future__ import annotations

import logging
from dataclasses import replace

from PySide6.QtCore import QObject, QTimer, Signal

from core.config import AppConfig, ConfigStore
from core.hotkeys import HotkeyManager, HotkeySettings, HotkeyStatus
from core.images import ImageStore
from core.models import CrosshairSettings, Placement
from core.profiles import MAX_PROFILES, Profile, clean_name, unique_name
from overlay.window import OverlayWindow

# Espera antes de escribir, para no guardar en cada paso de un deslizador.
_SAVE_DELAY_MS = 500

log = logging.getLogger(__name__)


class ProfileError(Exception):
    """Operación de perfil no permitida (el mensaje es para el usuario)."""


class AppController(QObject):
    """Punto único por el que pasan los cambios de configuración."""

    warning = Signal(str)  # Problemas que el usuario debe conocer
    profiles_changed = Signal()  # Cambió la lista, un nombre o el perfil activo
    profile_switched = Signal(object)  # Otra mirilla en pantalla: CrosshairSettings
    hotkeys_status = Signal(object)  # dict[acción, HotkeyStatus]
    active_crosshair_changed = Signal(object)  # Cualquier cambio de la mirilla visible
    overlay_visibility_changed = Signal(bool)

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

        self.hotkeys = HotkeyManager(self)
        self.hotkeys.triggered.connect(self._on_hotkey)
        self._hotkeys_started = False

    # ----- Consultas -----

    @property
    def profiles(self) -> tuple[Profile, ...]:
        return self.config.profiles

    @property
    def active_index(self) -> int:
        return self.config.active

    # ----- Mirilla y posición -----

    def set_crosshair(self, settings: CrosshairSettings) -> None:
        """Cambio hecho desde los controles: actualiza el perfil activo."""
        if settings == self.config.crosshair:
            return
        profiles = list(self.profiles)
        profiles[self.active_index] = replace(profiles[self.active_index], crosshair=settings)
        self._commit(profiles, self.active_index, notify_list=False, switched=False)

    def reset_active(self) -> None:
        """Devuelve el perfil activo a los valores por defecto."""
        profiles = list(self.profiles)
        profiles[self.active_index] = replace(
            profiles[self.active_index], crosshair=CrosshairSettings()
        )
        self._commit(profiles, self.active_index, notify_list=False)

    def set_placement(self, placement: Placement) -> None:
        if placement == self.config.placement:
            return
        self.config = replace(self.config, placement=placement)
        self.overlay.set_placement(placement)
        self._save_timer.start()

    # ----- Perfiles -----

    def select_profile(self, index: int) -> None:
        if 0 <= index < len(self.profiles) and index != self.active_index:
            self._commit(list(self.profiles), index)

    def step_profile(self, delta: int) -> None:
        """Perfil siguiente (+1) o anterior (-1), dando la vuelta al final."""
        self.select_profile((self.active_index + delta) % len(self.profiles))

    def create_profile(self, name: str) -> None:
        self.add_profile(Profile(self._valid_name(name), CrosshairSettings()))

    def duplicate_profile(self, index: int) -> None:
        source = self.profiles[index]
        self.add_profile(Profile(clean_name(f"{source.name} (copia)"), source.crosshair))

    def add_profile(self, profile: Profile) -> None:
        """Añade un perfil (nuevo, duplicado o importado) y lo activa."""
        if len(self.profiles) >= MAX_PROFILES:
            raise ProfileError(f"No se pueden tener más de {MAX_PROFILES} perfiles.")
        name = unique_name(profile.name, (p.name for p in self.profiles))
        profiles = [*self.profiles, Profile(name, profile.crosshair)]
        self._commit(profiles, len(profiles) - 1)

    def rename_profile(self, index: int, name: str) -> None:
        name = self._valid_name(name)
        others = (p.name for i, p in enumerate(self.profiles) if i != index)
        if name.casefold() in {n.casefold() for n in others}:
            raise ProfileError(f"Ya existe un perfil llamado «{name}».")
        profiles = list(self.profiles)
        profiles[index] = replace(profiles[index], name=name)
        self._commit(profiles, self.active_index, switched=False)

    def delete_profile(self, index: int) -> None:
        if len(self.profiles) <= 1:
            raise ProfileError("Debe quedar al menos un perfil.")
        profiles = list(self.profiles)
        del profiles[index]
        active = self.active_index
        if index < active or active >= len(profiles):
            active -= 1
        self._commit(profiles, active, switched=index == self.active_index)

    # ----- Visibilidad y atajos -----

    @property
    def overlay_visible(self) -> bool:
        return self.overlay.isVisible()

    def set_overlay_visible(self, visible: bool) -> None:
        if visible != self.overlay.isVisible():
            self.overlay.setVisible(visible)
            self.overlay_visibility_changed.emit(visible)

    def toggle_overlay(self) -> None:
        self.set_overlay_visible(not self.overlay.isVisible())

    def start_hotkeys(self) -> dict[str, HotkeyStatus]:
        """Registra los atajos guardados (se llama al arrancar la app)."""
        self._hotkeys_started = True
        return self._register_hotkeys()

    def set_hotkeys(self, settings: HotkeySettings) -> None:
        if settings == self.config.hotkeys:
            return
        self.config = replace(self.config, hotkeys=settings)
        self._save_timer.start()
        if self._hotkeys_started:
            self._register_hotkeys()

    def suspend_hotkeys(self, suspended: bool) -> None:
        """Mientras se graba un atajo nuevo, los actuales no deben dispararse."""
        if self._hotkeys_started:
            self.hotkeys.set_suspended(suspended)

    def stop_hotkeys(self) -> None:
        self.hotkeys.unregister_all()

    def _register_hotkeys(self) -> dict[str, HotkeyStatus]:
        status = self.hotkeys.register(self.config.hotkeys.to_dict())
        self.hotkeys_status.emit(status)
        return status

    def _on_hotkey(self, action: str) -> None:
        if action == "toggle":
            self.toggle_overlay()
        elif action == "next_profile":
            self.step_profile(+1)
        elif action == "previous_profile":
            self.step_profile(-1)

    def set_start_minimized(self, enabled: bool) -> None:
        if enabled != self.config.general.start_minimized:
            self.config = replace(self.config, general=replace(self.config.general, start_minimized=enabled))
            self._save_timer.start()

    # ----- Guardado -----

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

    # ----- Internos -----

    @staticmethod
    def _valid_name(name: str) -> str:
        cleaned = clean_name(name)
        if not cleaned:
            raise ProfileError("El nombre no puede estar vacío.")
        return cleaned

    def _commit(
        self,
        profiles: list[Profile],
        active: int,
        *,
        notify_list: bool = True,
        switched: bool = True,
    ) -> None:
        """Aplica un nuevo estado, actualiza el overlay y programa el guardado."""
        before = self.config.crosshair
        self.config = replace(self.config, profiles=tuple(profiles), active=active)
        after = self.config.crosshair
        if after != before:
            self.overlay.set_settings(after, self.images.load(after.image_name))
            self.active_crosshair_changed.emit(after)
        self._save_timer.start()
        if notify_list:
            self.profiles_changed.emit()
        if switched:
            self.profile_switched.emit(after)
