"""Traducción al español de los textos propios de Qt (Sí/No, selector de color…)."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QTranslator


def install_spanish(app: QCoreApplication) -> None:
    """Carga qtbase_es.qm si está disponible; si no, Qt queda en inglés."""
    folders = [QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)]
    bundle = getattr(sys, "_MEIPASS", None)  # Carpeta del .exe de PyInstaller
    if bundle:
        folders.insert(0, str(Path(bundle) / "PySide6" / "translations"))
    translator = QTranslator(app)
    if any(translator.load("qtbase_es", folder) for folder in folders):
        app.installTranslator(translator)
