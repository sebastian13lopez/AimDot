"""Tema oscuro de AimDot: paleta, hoja de estilos y barra de título oscura."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from core.paths import resource_path

# Colores base (neutros) y de acento.
BG = "#0E0F13"  # Colores de marca de assets/AimDot logo
SURFACE = "#171A21"
SURFACE_2 = "#1F232C"
BORDER = "#2A2F3A"
TEXT = "#E6E8EC"
MUTED = "#8A92A3"
ACCENT = "#00E5FF"
ACCENT_HOVER = "#5CEFFF"
ON_ACCENT = "#00232A"
DANGER = "#FF5C6C"
WARNING_BG = "#2A2412"
WARNING_BORDER = "#5A4A1A"
WARNING_TEXT = "#F2D27A"


def _icon(name: str) -> str:
    return resource_path(f"assets/icons/{name}").as_posix()


def stylesheet() -> str:
    return f"""
* {{ outline: 0; }}
QWidget {{ color: {TEXT}; }}
QMainWindow, QWidget#root {{ background: {BG}; }}
QLabel#appName {{ font-size: 17pt; font-weight: 700; }}
QLabel#version, QLabel#muted {{ color: {MUTED}; }}
QLabel#cardTitle {{ color: {MUTED}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#statusOk {{ color: {ACCENT}; }}
QLabel#statusOff {{ color: {MUTED}; }}
QLabel#statusError {{ color: {DANGER}; }}

QFrame#card {{ background: {SURFACE}; border: 1px solid #232833; border-radius: 14px; }}
QFrame#banner {{ background: {WARNING_BG}; border: 1px solid {WARNING_BORDER}; border-radius: 10px; }}
QFrame#banner QLabel {{ color: {WARNING_TEXT}; background: transparent; }}

QPushButton {{
    background: #232833; border: 1px solid #2E3440; border-radius: 8px;
    padding: 6px 12px; font-weight: 600;
}}
QPushButton:hover {{ background: #2B3140; border-color: #3A4252; }}
QPushButton:pressed {{ background: #1C2029; }}
QPushButton:disabled {{ color: #59606E; background: #1B1F27; border-color: #232832; }}
QPushButton#primary {{ background: {ACCENT}; color: {ON_ACCENT}; border: none; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#danger:hover {{ background: #3A1E24; border-color: {DANGER}; color: #FF8A96; }}
QPushButton#segment {{ padding: 4px 10px; border-radius: 6px; background: transparent; border: 1px solid transparent; color: {MUTED}; }}
QPushButton#segment:hover {{ color: {TEXT}; }}
QPushButton#segment:checked {{ background: #2B3140; border-color: #3A4252; color: {TEXT}; }}
QPushButton::menu-indicator {{ image: url({_icon("chevron-down.svg")}); subcontrol-position: right center; subcontrol-origin: padding; right: 6px; }}

QLineEdit, QSpinBox, QComboBox {{
    background: {SURFACE_2}; border: 1px solid #2E3440; border-radius: 7px;
    padding: 5px 8px; selection-background-color: {ACCENT}; selection-color: {ON_ACCENT};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: #59606E; background: #1A1D24; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url({_icon("chevron-down.svg")}); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE_2}; border: 1px solid #2E3440; padding: 4px;
    selection-background-color: #2B3140; selection-color: {TEXT};
}}

QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {TEXT}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QSlider::handle:horizontal:hover {{ background: #FFFFFF; }}
QSlider::sub-page:horizontal:disabled {{ background: #3A404C; }}
QSlider::handle:horizontal:disabled {{ background: #4A5060; }}

/* Las casillas se muestran como interruptores en el color de acento. */
QCheckBox {{ spacing: 10px; }}
QCheckBox:disabled {{ color: #59606E; }}
QCheckBox::indicator {{ width: 34px; height: 20px; border: none; background: transparent; image: url({_icon("switch-off.svg")}); }}
QCheckBox::indicator:hover {{ image: url({_icon("switch-off-hover.svg")}); }}
QCheckBox::indicator:checked {{ image: url({_icon("switch-on.svg")}); }}
QCheckBox::indicator:disabled {{ image: url({_icon("switch-off-disabled.svg")}); }}
QCheckBox::indicator:checked:disabled {{ image: url({_icon("switch-on-disabled.svg")}); }}

/* Secciones plegables del panel derecho. */
QFrame#section {{ border: none; border-top: 1px solid #232833; }}
QToolButton#sectionHeader {{
    border: none; background: transparent; color: {MUTED}; font-weight: 700; font-size: 8pt;
    padding: 4px 0; text-align: left;
}}
QToolButton#sectionHeader:hover {{ color: {TEXT}; }}
QPushButton#link {{ background: transparent; border: none; color: {MUTED}; padding: 2px 4px; font-weight: 600; font-size: 8.5pt; }}
QPushButton#link:hover {{ color: {ACCENT}; }}
QPushButton#link:disabled {{ color: #3E4450; background: transparent; }}

/* Miniaturas de estilo. */
QToolButton#styleTile {{ background: {SURFACE_2}; border: 1px solid #2A2F3A; border-radius: 8px; }}
QToolButton#styleTile:hover {{ border-color: #4A5366; }}
QToolButton#styleTile:checked {{ background: #0E3440; border: 2px solid {ACCENT}; }}

QGroupBox {{
    border: none; border-top: 1px solid #232833; margin-top: 18px; padding-top: 12px;
    font-weight: 700; font-size: 8pt;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 0; top: 2px; color: {MUTED}; }}

QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: transparent; color: {MUTED}; padding: 8px 14px; margin-right: 4px;
    border-bottom: 2px solid transparent; font-weight: 600;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom-color: {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}

QListWidget {{ background: transparent; border: none; }}
QListWidget::item {{ padding: 7px 8px; border-radius: 8px; margin: 1px 0; }}
QListWidget::item:hover {{ background: {SURFACE_2}; }}
QListWidget::item:selected {{ background: #0E3440; color: {TEXT}; }}

QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2E3440; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #3A4252; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}

QMenu {{ background: #1A1E26; border: 1px solid #2E3440; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 28px 6px 12px; border-radius: 5px; }}
QMenu::item:selected {{ background: #2B3140; }}
QMenu::item:disabled {{ color: #59606E; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 6px; }}
QMenu::indicator:checked {{ image: url({_icon("check.svg")}); background: {ACCENT}; border-radius: 4px; width: 14px; height: 14px; left: 6px; }}
QToolTip {{ background: {SURFACE_2}; color: {TEXT}; border: 1px solid #2E3440; padding: 4px; }}
QMessageBox, QInputDialog, QColorDialog, QFileDialog {{ background: {SURFACE}; }}
"""


def apply_theme(app: QApplication) -> None:
    """Estilo Fusion con paleta oscura más la hoja de estilos de AimDot."""
    app.setStyle("Fusion")
    font = QFont("Segoe UI Variable Text")
    if not font.exactMatch():
        font = QFont("Segoe UI")
    font.setPointSizeF(9.5)
    app.setFont(font)

    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: BG,
        QPalette.ColorRole.WindowText: TEXT,
        QPalette.ColorRole.Base: SURFACE_2,
        QPalette.ColorRole.AlternateBase: SURFACE,
        QPalette.ColorRole.Text: TEXT,
        QPalette.ColorRole.Button: "#232833",
        QPalette.ColorRole.ButtonText: TEXT,
        QPalette.ColorRole.Highlight: ACCENT,
        QPalette.ColorRole.HighlightedText: ON_ACCENT,
        QPalette.ColorRole.ToolTipBase: SURFACE_2,
        QPalette.ColorRole.ToolTipText: TEXT,
        QPalette.ColorRole.PlaceholderText: "#5F6675",
        QPalette.ColorRole.Link: ACCENT,
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor("#59606E"))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet())


def dark_title_bar(widget: QWidget) -> None:
    """Barra de título oscura en Windows 10/11 (se ignora si no está disponible)."""
    try:
        dwm = ctypes.WinDLL("dwmapi")
        hwnd = wintypes.HWND(int(widget.winId()))
        enabled = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(enabled), ctypes.sizeof(enabled))
        caption = ctypes.c_uint(0x00130F0E)  # BG en formato 0x00BBGGRR
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
    except (OSError, AttributeError):
        pass
