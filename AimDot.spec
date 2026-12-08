# -*- mode: python ; coding: utf-8 -*-
"""Receta de PyInstaller para generar dist/AimDot.exe (un solo archivo, sin consola).

Uso:  pyinstaller AimDot.spec --clean --noconfirm
"""

import re
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

ROOT = Path(SPECPATH)
LOGO = ROOT / "assets" / "AimDot logo"

# Versión leída de core/__init__.py (sin importar el paquete).
VERSION = re.search(r'__version__ = "([^"]+)"', (ROOT / "core" / "__init__.py").read_text("utf-8")).group(1)
NUMBERS = tuple(int(part) for part in VERSION.split(".")) + (0,) * (4 - len(VERSION.split(".")))

# Solo los recursos que usa la app (la imagen de referencia y los PNG de prueba no van).
datas = [
    (str(LOGO / "AimDot.ico"), "assets/AimDot logo"),
    (str(LOGO / "logo.svg"), "assets/AimDot logo"),
]
# Todos los iconos SVG de la interfaz (casillas, interruptores, flechas…).
datas += [(str(icon), "assets/icons") for icon in sorted((ROOT / "assets" / "icons").glob("*.svg"))]

# Módulos que AimDot no usa: se excluyen para reducir el tamaño.
excludes = [
    "tkinter",
    "unittest",
    "pytest",
    "pydoc",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDBus",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtMultimedia",
    "PySide6.QtUiTools",
    "PySide6.QtXml",
    "PySide6.QtConcurrent",
    "PySide6.QtPrintSupport",
]

a = Analysis(
    ["main.py"],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=["PySide6.QtSvg"],
    excludes=excludes,
    noarchive=False,
)

# Quitar binarios y traducciones de Qt que no hacen falta.
_UNUSED_BINARIES = ("opengl32sw.dll", "qt6quick", "qt6qml", "qt6pdf", "qt6opengl", "qt6virtualkeyboard")
a.binaries = [b for b in a.binaries if not Path(b[0]).name.lower().startswith(_UNUSED_BINARIES)]


def _keep_data(entry):
    name = entry[0].replace("\\", "/").lower()
    if "/translations/" in name and name.endswith(".qm"):
        return Path(name).name in ("qtbase_es.qm", "qt_es.qm")  # Solo español
    return True


a.datas = [d for d in a.datas if _keep_data(d)]

pyz = PYZ(a.pure)

version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=NUMBERS, prodvers=NUMBERS),
    kids=[
        StringFileInfo(
            [
                StringTable(
                    "0C0A04B0",  # Español, Unicode
                    [
                        StringStruct("CompanyName", "AimDot"),
                        StringStruct("FileDescription", "AimDot - mirilla superpuesta"),
                        StringStruct("FileVersion", VERSION),
                        StringStruct("InternalName", "AimDot"),
                        StringStruct("OriginalFilename", "AimDot.exe"),
                        StringStruct("ProductName", "AimDot"),
                        StringStruct("ProductVersion", VERSION),
                    ],
                )
            ]
        ),
        VarFileInfo([VarStruct("Translation", [0x0C0A, 1200])]),
    ],
)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AimDot",
    icon=str(LOGO / "AimDot.ico"),
    version=version_info,
    console=False,  # Aplicación de ventana: sin consola negra
    upx=False,  # UPX provoca falsos positivos en antivirus
    debug=False,
    strip=False,
    runtime_tmpdir=None,
)
