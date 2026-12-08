"""Punto de entrada de AimDot."""

from __future__ import annotations

import logging
import signal
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from core import autostart
from core.config import ConfigStore
from core.controller import AppController
from core.hotkeys import ACTIONS
from core.single_instance import SingleInstance, instance_key
from ui.logo import app_icon
from ui.main_window import MainWindow
from ui.theme import apply_theme
from ui.translation import install_spanish
from ui.tray import TrayIcon

log = logging.getLogger("aimdot")


def _setup_logging(directory: Path) -> None:
    """Registro en %APPDATA%/AimDot/aimdot.log (máx. ~512 KB) y en consola si existe."""
    handlers: list[logging.Handler] = []
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handlers.append(
            RotatingFileHandler(directory / "aimdot.log", maxBytes=256_000, backupCount=1, encoding="utf-8")
        )
    except OSError:
        pass
    if sys.stderr is not None:  # Con pythonw o el .exe no hay consola
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )

    def log_uncaught(kind: type[BaseException], error: BaseException, trace: TracebackType | None) -> None:
        log.error("Error no controlado", exc_info=(kind, error, trace))

    sys.excepthook = log_uncaught


def main() -> int:
    launched_minimized = "--minimized" in sys.argv[1:]  # Lo usa el inicio con Windows

    app = QApplication(sys.argv[:1])  # Activa el modo DPI por monitor
    app.setApplicationName("AimDot")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(app_icon())
    install_spanish(app)
    apply_theme(app)

    store = ConfigStore()
    _setup_logging(store.directory)

    # Si ya hay una copia abierta, se le pide que se muestre y esta termina.
    instance = SingleInstance(instance_key(store.directory))
    if instance.notify_running():
        log.info("AimDot ya estaba abierto; se muestra la ventana existente")
        return 0
    instance.listen()

    loaded = store.load()
    controller = AppController(store, loaded.config)
    window = MainWindow(controller)

    def quit_app() -> None:
        window.allow_close()
        app.quit()

    tray = TrayIcon(controller, window.open, quit_app)
    # Al apagar o cerrar sesión, Windows pide cerrar: no hay que impedirlo.
    app.commitDataRequest.connect(lambda _manager: window.allow_close())
    tray.show()
    instance.activated.connect(window.open)
    autostart.refresh()

    def warn(message: str) -> None:
        tray.showMessage("AimDot", message, QSystemTrayIcon.MessageIcon.Warning, 8000)

    tray_hint_shown = False

    def on_hidden() -> None:
        """La primera vez que la ventana se oculta, recuerda dónde sigue AimDot."""
        nonlocal tray_hint_shown
        if not tray_hint_shown:
            tray_hint_shown = True
            tray.showMessage(
                "AimDot sigue activo",
                "La mirilla sigue en pantalla. Abre AimDot desde el icono de la bandeja.",
                QSystemTrayIcon.MessageIcon.Information,
                4000,
            )

    controller.warning.connect(warn)
    window.hidden_to_tray.connect(on_hidden)
    app.aboutToQuit.connect(controller.flush)
    app.aboutToQuit.connect(controller.stop_hotkeys)

    controller.refresh_visibility()
    if launched_minimized:
        tray_hint_shown = True  # Al iniciar sesión, sin avisos
    elif loaded.config.general.start_minimized:
        on_hidden()
    else:
        window.open()

    if loaded.warning:
        warn(loaded.warning)
    failed = [ACTIONS[a] for a, s in controller.start_hotkeys().items() if not s.ok]
    if failed:
        warn("Atajos no disponibles: " + ", ".join(failed) + ". Revísalos en Ajustes.")

    # Permite cerrar con Ctrl+C desde la consola sin usar temporizadores.
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    code = app.exec()
    tray.hide()
    return code


if __name__ == "__main__":
    sys.exit(main())
