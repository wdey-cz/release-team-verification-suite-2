from __future__ import annotations

import calendar
import re
import string
from collections import defaultdict
from config.report_generator import ReportGenerator
from openpyxl import Workbook
from openpyxl.styles import Font
import os
import subprocess
import sys
import time
import traceback
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
from typing import Optional
from jinja2 import Environment, FileSystemLoader
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QSplashScreen
from PySide6 import QtCore, QtGui, QtWidgets
import webbrowser
from config.rtvsdb import RTVSDB, env_mfa_age_days, env_mfa_status, MFA_EXPIRED_DAYS  # type: ignore
from config.config_assists import ConfigAssists  # type: ignore
from core.rtvs_runner import build_lanes, print_plan, run_lanes_parallel, _pick_external_python
from core.config import Config
import config.mfa_configuaration as mfa_config
from pages.cozeva_hcc_v28_page import MEASURES

HCC_V28_MARKER = "HCCV28ValidationPackage"

# ---------------------------------------------------------------- look and feel
FONT_FILE = Config.RTVS_ASSETS_DIR / "fonts" / "Inter.ttf"
FALLBACK_FONT = "Segoe UI"
BASE_FONT_PX = 15

# Window sizes: narrower than COMPACT_WINDOW_WIDTH the sidebar shrinks to icons and pages get narrower margins
MIN_WINDOW_WIDTH = 900
COMPACT_WINDOW_WIDTH = 1100
SIDEBAR_WIDTH = 280
SIDEBAR_COMPACT_WIDTH = 68
PAGE_MARGINS = (36, 30, 36, 30)
PAGE_MARGINS_COMPACT = (18, 18, 18, 18)

APP_STYLE = string.Template("""
QMainWindow, #pageArea, #pageBody { background: $page; }
QScrollArea#pageScroll { background: $page; border: none; }
QStatusBar { background: $surface; border-top: 1px solid $border; color: $muted; font-size: 13px; }

/* Sidebar */
#sidebar { background: $side_bg; }
QLabel#appName { color: #ffffff; font-size: 20px; font-weight: 700; }
QLabel#appTag { color: $side_muted; font-size: 12px; }
QLabel#navSection { color: $side_section; font-size: 11.5px; font-weight: 600; padding: 18px 14px 6px 14px; }
QListWidget#nav { background: transparent; border: none; outline: 0; font-size: 15px; }
QListWidget#nav::item { color: $side_text; padding: 10px 12px; margin: 2px 0; border-radius: 8px; }
QListWidget#nav::item:hover { background: rgba(255, 255, 255, 0.07); color: #ffffff; }
QListWidget#nav::item:selected { background: $accent; color: #ffffff; }
QFrame#accountBox { background: rgba(255, 255, 255, 0.06); border-radius: 10px; }
QLabel#accountName { color: #ffffff; font-weight: 600; }
QLabel#accountHint { color: $side_muted; font-size: 12px; }
QPushButton#sideLink { color: $side_link; background: transparent; border: 1px solid rgba(255, 255, 255, 0.22);
                       border-radius: 6px; padding: 5px 12px; font-size: 13px; }
QPushButton#sideLink:hover { background: rgba(255, 255, 255, 0.10); color: #ffffff; }

/* Text */
QLabel#pageTitle { font-size: 24px; font-weight: 700; color: $text_strong; }
QLabel#sectionTitle { font-size: 16px; font-weight: 600; color: $text_strong; }
QLabel#rowTitle { font-weight: 600; color: $text_strong; }
QLabel#fieldTitle { font-weight: 600; color: $text_field; }
QLabel#muted { color: $muted; }
QLabel#small { color: $muted; font-size: 13px; }

/* Cards */
QFrame#card { background: $surface; border: 1px solid $border; border-radius: 10px; }
QFrame#divider { background: $divider; border: none; min-height: 1px; max-height: 1px; }
QFrame#infoBox { background: $surface_alt; border: 1px solid $border; border-radius: 8px; }

/* Buttons */
QPushButton { background: $btn_bg; color: $text; border: 1px solid $btn_border; border-radius: 6px; padding: 7px 14px; }
QPushButton:hover { background: $btn_hover; border-color: $btn_border_hover; }
QPushButton:pressed { background: $btn_pressed; }
QPushButton:disabled { color: $disabled_text; background: $disabled_bg; }
QPushButton#primary { background: $accent; color: #ffffff; border: 1px solid $accent; font-weight: 600; }
QPushButton#primary:hover { background: $accent_hover; border-color: $accent_hover; }
QPushButton#primary:pressed { background: $accent_pressed; }
QPushButton#primary:disabled { background: $accent_disabled; border-color: $accent_disabled; color: $accent_disabled_text; }
QToolButton#disclosure { border: none; font-size: 16px; font-weight: 600; color: $text_strong; padding: 4px 0; }

/* Tables and lists */
QTableView { background: $surface; border: 1px solid $border; border-radius: 8px; gridline-color: $divider;
             alternate-background-color: $surface_alt; selection-background-color: $select_bg; selection-color: $text_strong; }
QTableView::item { padding: 0 10px; border: none; }
QTableView::item:selected { background: $select_bg; color: $text_strong; }
QHeaderView::section { background: $header_bg; color: $muted; font-weight: 600; border: none;
                       border-bottom: 1px solid $border; padding: 8px 10px; }
QListWidget#checkList { background: $surface; border: 1px solid $border; border-radius: 8px; padding: 4px; outline: 0; }
QListWidget#checkList::item { padding: 3px 6px; border-radius: 4px; color: $text; }
QListWidget#checkList::item:hover { background: $hover_bg; }
QListWidget#checkList::item:selected { background: $select_bg; color: $text_strong; }
QTextEdit#log { background: $log_bg; border: 1px solid $border; border-radius: 8px; color: $text_field; }

/* Theme switch in the sidebar */
QFrame#themeSwitch { background: rgba(255, 255, 255, 0.06); border-radius: 8px; }
QPushButton#themeBtn { background: transparent; border: none; border-radius: 6px; color: $side_text;
                       padding: 6px 0; font-size: 13px; }
QPushButton#themeBtn:hover { background: rgba(255, 255, 255, 0.07); color: #ffffff; }
QPushButton#themeBtn:checked { background: rgba(255, 255, 255, 0.14); color: #ffffff; font-weight: 600; }
QToolTip { background: $surface; color: $text; border: 1px solid $border; padding: 4px 6px; }

/* Check boxes (also in lists): drawn here so the tick shows in both themes */
QCheckBox::indicator, QAbstractItemView::indicator {
    width: 16px; height: 16px; border: 1.5px solid $btn_border_hover; border-radius: 4px; background: $surface; }
QCheckBox::indicator:hover, QAbstractItemView::indicator:hover { border-color: $accent; }
QCheckBox::indicator:checked, QAbstractItemView::indicator:checked {
    background: $accent; border-color: $accent; image: url("$check_icon"); }
QCheckBox::indicator:indeterminate, QAbstractItemView::indicator:indeterminate {
    background: $accent; border-color: $accent; image: url("$dash_icon"); }
QCheckBox::indicator:disabled, QAbstractItemView::indicator:disabled { background: $disabled_bg; border-color: $btn_border; }
""")

# Colours of each theme. $names in APP_STYLE are filled from here.
THEMES = {
    "light": {
        "page": "#f5f6f8", "surface": "#ffffff", "surface_alt": "#fafbfc", "header_bg": "#f8f9fb",
        "border": "#e4e7ec", "divider": "#eef0f3", "text_strong": "#111827", "text": "#1f2937",
        "text_field": "#374151", "muted": "#5b6472", "btn_bg": "#ffffff", "btn_hover": "#f5f7fa",
        "btn_pressed": "#eceff3", "btn_border": "#d0d5dd", "btn_border_hover": "#b9c0cc", "disabled_text": "#9aa3af",
        "disabled_bg": "#f5f6f8", "accent": "#17794f", "accent_hover": "#136843", "accent_pressed": "#0f5737",
        "accent_disabled": "#a3cdb8", "accent_disabled_text": "#ffffff", "select_bg": "#e2f3ea", "hover_bg": "#f1f8f4",
        "log_bg": "#fbfbfc", "side_bg": "#0f2a21", "side_text": "#c5d6cd", "side_muted": "#9cb5a9",
        "side_section": "#7f9a8d", "side_link": "#dbe8e1",
        # Status labels: (background, text), text at 4.5:1 or better
        "pills": {"ok": ("#e3f5e8", "#146c2e"), "warn": ("#fff3d6", "#7a4b00"),
                  "bad": ("#fde8e8", "#a11d1d"), "info": ("#e3ecfd", "#1d46a8")},
        "dots": {"ok": "#22a447", "warn": "#e0a100", "bad": "#d93636", "info": "#2b5fd9"},
    },
    "dark": {
        "page": "#0e1412", "surface": "#151d1a", "surface_alt": "#18211d", "header_bg": "#1a231f",
        "border": "#263330", "divider": "#212b27", "text_strong": "#eef3f0", "text": "#dbe3df",
        "text_field": "#c3cec8", "muted": "#92a19a", "btn_bg": "#1b2420", "btn_hover": "#222d28",
        "btn_pressed": "#29352f", "btn_border": "#34433c", "btn_border_hover": "#4a5b53", "disabled_text": "#5d6b64",
        "disabled_bg": "#161e1a", "accent": "#1a8456", "accent_hover": "#1f9463", "accent_pressed": "#167049",
        "accent_disabled": "#23463a", "accent_disabled_text": "#7f978b", "select_bg": "#1c3b2e", "hover_bg": "#1b2723",
        "log_bg": "#111816", "side_bg": "#0c211a", "side_text": "#b4c3bb", "side_muted": "#8a9d93",
        "side_section": "#6a7d73", "side_link": "#d2ded8",
        "pills": {"ok": ("#16351f", "#7fd69a"), "warn": ("#3a2e10", "#f0c35a"),
                  "bad": ("#3d1a1a", "#f29b9b"), "info": ("#18294a", "#8fb0f2")},
        "dots": {"ok": "#3cc068", "warn": "#f0b429", "bad": "#ef5b5b", "info": "#5b8def"},
    },
}
THEME_NAMES = (("light", "Light"), ("dark", "Dark"))
CURRENT_THEME = "light"
# Filled from the current theme by apply_theme (kept as dicts so code can read them directly)
PILL_COLORS: dict[str, tuple[str, str]] = dict(THEMES["light"]["pills"])
DOT_COLORS: dict[str, str] = dict(THEMES["light"]["dots"])
THEME_ICONS = {
    "light": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4'
             'M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
    "dark": '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"/>',
}

# Sidebar icons (24x24 line drawings, stroked in the item's text colour)
NAV_ICONS = {
    "Home": '<path d="M3.5 11 12 4l8.5 7"/><path d="M5.5 9.5V20h4.5v-6h4v6h4.5V9.5"/>',
    "Run a test": '<circle cx="12" cy="12" r="9"/><path d="M10 8.5 15.5 12 10 15.5z"/>',
    "Results": '<path d="M4 20V11"/><path d="M10 20V5"/><path d="M16 20v-8"/><path d="M21.5 20h-19"/>',
    "Chrome profiles": '<path d="M12 3 19.5 6v6c0 4.3-3.2 7.9-7.5 9-4.3-1.1-7.5-4.7-7.5-9V6z"/><path d="m8.8 12 2.3 2.3 4.2-4.6"/>',
    "Customer accounts": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.6-3.6 3.3-6 6.5-6s5.9 2.4 6.5 6"/>'
                         '<path d="M16 4.7a3.5 3.5 0 0 1 0 6.6"/><path d="M18 14.4c1.9.8 3.2 2.8 3.5 5.6"/>',
}
# Colour of each run status (the status itself is shown exactly as stored)
RUN_STATUS_COLOR = {
    "RUNNING": "info",
    "DONE": "ok",
    "PASS": "ok",
    "Done with Failures": "bad",
    "FAIL": "bad",
    "ERR": "bad",
}
CATEGORY_OPTIONS = [("REG", "Regression"), ("DATA", "Data checks"), ("CUSTOM", "Custom")]
ENV_OPTIONS = [("PROD", "Production (www)"), ("CERT", "Cert"), ("STAGE", "Stage"), ("TEST", "Test"), ("POLARIS", "Polaris"), ("NOENV", "None")]
LOG_TYPE_DISPLAY = {"test_case": "Step", "heartbeat": "Progress", "update": "Update", "controller": "Controller"}
PROFILE_STATUS = {
    0: ("Available", "ok"),
    1: ("In use", "info"),
    -1: ("Expires soon", "warn"),
    -2: ("Expired", "bad"),
}
# Environments MFA is tracked for (each has its own site). NOENV logs in at www, so it counts as PROD.
MFA_ENVS = [(value, text) for value, text in ENV_OPTIONS if value in Config.ENV_BASE_URLS]
# Per-environment MFA status (config.rtvsdb.env_mfa_status) -> (text, pill kind)
ENV_MFA_STATUS = {
    "ok": ("Available", "ok"),
    "expiring": ("Expires soon", "warn"),
    "expired": ("Expired", "bad"),
    "none": ("Not set up", "bad"),
}


def env_short_label(env: str) -> str:
    """Short name of an environment for buttons and column headers, e.g. 'Prod', 'Cert'."""
    if env == "PROD":
        return "Prod"
    return dict(ENV_OPTIONS).get(env, env)


def load_app_font(app: QtWidgets.QApplication) -> str:
    """Use the bundled Inter font (assets/fonts), or Segoe UI if it can't be loaded. Returns the family."""
    family = FALLBACK_FONT
    font_id = QtGui.QFontDatabase.addApplicationFont(str(FONT_FILE))
    if font_id >= 0:
        families = QtGui.QFontDatabase.applicationFontFamilies(font_id)
        if families:
            family = families[0]
    font = QtGui.QFont(family)
    font.setPixelSize(BASE_FONT_PX)
    app.setFont(font)
    return family


def theme_color(token: str) -> str:
    return THEMES[CURRENT_THEME][token]


def _theme_palette(t: dict) -> QtGui.QPalette:
    """A full palette for the theme, so dialogs and native controls match the pages."""
    C, R, G = QtGui.QColor, QtGui.QPalette.ColorRole, QtGui.QPalette.ColorGroup
    pal = QtGui.QPalette()
    colours = {
        R.Window: t["page"], R.WindowText: t["text"], R.Base: t["surface"], R.AlternateBase: t["surface_alt"],
        R.Text: t["text"], R.Button: t["btn_bg"], R.ButtonText: t["text"], R.BrightText: "#ffffff",
        R.Highlight: t["accent"], R.HighlightedText: "#ffffff", R.PlaceholderText: t["muted"],
        R.ToolTipBase: t["surface"], R.ToolTipText: t["text"], R.Link: t["accent"],
        R.Light: t["surface"], R.Midlight: t["border"], R.Mid: t["btn_border"], R.Dark: t["btn_border_hover"],
        R.Shadow: "#000000",
    }
    if hasattr(R, "Accent"):
        colours[R.Accent] = t["accent"]
    for role, value in colours.items():
        pal.setColor(role, C(value))
    for role in (R.Text, R.WindowText, R.ButtonText):
        pal.setColor(G.Disabled, role, C(t["disabled_text"]))
    return pal


def _indicator_icons() -> dict[str, str]:
    """White tick and dash pictures for checked boxes, written once to the temp folder (QSS needs files)."""
    import tempfile

    folder = Path(tempfile.gettempdir()) / "rtvs_controller_ui"
    folder.mkdir(parents=True, exist_ok=True)
    shapes = {"check_icon": '<path d="M3.5 8.5l3 3 6-7"/>', "dash_icon": '<path d="M4 8h8"/>'}
    paths = {}
    for key, body in shapes.items():
        path = folder / f"{key}.svg"
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16" fill="none" '
               f'stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
        if not path.is_file() or path.read_text(encoding="utf-8") != svg:
            path.write_text(svg, encoding="utf-8")
        paths[key] = path.as_posix()
    return paths


def app_style(font_family: str, theme: str = "light") -> str:
    """The stylesheet for a theme, plus the font for lists and tables (the Windows 11 style gives those
    Segoe UI 12px of its own)."""
    t = {k: v for k, v in THEMES[theme].items() if isinstance(v, str)}
    t.update(_indicator_icons())
    return (APP_STYLE.substitute(t)
            + f'QAbstractItemView, QHeaderView {{ font-family: "{font_family}"; font-size: 14px; }}\n')


def apply_theme(app: QtWidgets.QApplication, theme: str, font_family: str) -> None:
    """Switch the whole app to the light or dark theme (works while the app is open)."""
    global CURRENT_THEME
    theme = theme if theme in THEMES else "light"
    CURRENT_THEME = theme
    t = THEMES[theme]
    PILL_COLORS.clear()
    PILL_COLORS.update(t["pills"])
    DOT_COLORS.clear()
    DOT_COLORS.update(t["dots"])
    hints = app.styleHints()
    if hasattr(hints, "setColorScheme"):  # Qt 6.8+: the Windows style draws its controls light or dark
        hints.setColorScheme(QtCore.Qt.ColorScheme.Dark if theme == "dark" else QtCore.Qt.ColorScheme.Light)
    app.setPalette(_theme_palette(t))
    app.setStyleSheet(app_style(font_family, theme))


def use_light_colors(app: QtWidgets.QApplication) -> None:
    """Kept for older callers: light theme colours, whatever mode Windows is in."""
    hints = app.styleHints()
    if hasattr(hints, "setColorScheme"):
        hints.setColorScheme(QtCore.Qt.ColorScheme.Light)
    app.setPalette(_theme_palette(THEMES["light"]))


def saved_theme() -> str:
    value = QtCore.QSettings("Cozeva", "RTVS Controller").value("theme", "light")
    return value if value in THEMES else "light"


def save_theme(theme: str) -> None:
    QtCore.QSettings("Cozeva", "RTVS Controller").setValue("theme", theme)


def color_title_bar(window: QtWidgets.QWidget, background: str | None = None, text: str = "#ffffff") -> None:
    """Paint the Windows title bar in the sidebar's colour. Windows 11 only; elsewhere nothing changes."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        def colorref(hex_color: str) -> ctypes.c_uint:
            c = QtGui.QColor(hex_color)
            return ctypes.c_uint(c.red() | (c.green() << 8) | (c.blue() << 16))

        background = background or theme_color("side_bg")
        hwnd = int(window.winId())
        dwm = ctypes.windll.dwmapi
        for attribute, value in ((35, colorref(background)), (36, colorref(text))):  # caption, caption text
            dwm.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


def ui_label(text: str = "", name: str | None = None, wrap: bool = False) -> QtWidgets.QLabel:
    lab = QtWidgets.QLabel(text)
    if name:
        lab.setObjectName(name)
    lab.setWordWrap(wrap)
    return lab


def ui_primary(text: str) -> QtWidgets.QPushButton:
    btn = QtWidgets.QPushButton(text)
    btn.setObjectName("primary")
    btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
    return btn


def ui_card(title: str | None = None) -> tuple[QtWidgets.QFrame, QtWidgets.QVBoxLayout]:
    """A white box with an optional section title; returns (box, its layout)."""
    card = QtWidgets.QFrame()
    card.setObjectName("card")
    lay = QtWidgets.QVBoxLayout(card)
    lay.setContentsMargins(22, 18, 22, 20)
    lay.setSpacing(14)
    if title:
        lay.addWidget(ui_label(title, "sectionTitle"))
    return card, lay


def ui_page_header(title: str, subtitle: str) -> QtWidgets.QWidget:
    w = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 4)
    lay.setSpacing(4)
    lay.addWidget(ui_label(title, "pageTitle"))
    lay.addWidget(ui_label(subtitle, "muted", wrap=True))
    return w


def ui_page(max_width: int | None = None, scroll: bool = True) -> tuple[QtWidgets.QWidget, QtWidgets.QVBoxLayout]:
    """A page for the stack: returns (page widget, layout to fill). Long pages scroll."""
    body = QtWidgets.QWidget()
    body.setObjectName("pageBody")
    outer = QtWidgets.QHBoxLayout(body)
    outer.setContentsMargins(*PAGE_MARGINS)  # ControllerWindow._set_compact narrows these on small windows
    content = QtWidgets.QWidget()
    if max_width:
        content.setMaximumWidth(max_width)
    lay = QtWidgets.QVBoxLayout(content)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(16)
    outer.addWidget(content, 1)
    if max_width:
        outer.addStretch(0)
    if not scroll:
        return body, lay
    area = QtWidgets.QScrollArea()
    area.setObjectName("pageScroll")
    area.setWidgetResizable(True)
    area.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    area.setWidget(body)
    return area, lay


def ui_set_pill(label: QtWidgets.QLabel, kind: str, text: str) -> None:
    bg, fg = PILL_COLORS[kind]
    label.setText(f"●  {text}")
    label.setStyleSheet(f"background: {bg}; color: {fg}; border-radius: 11px; padding: 3px 14px; "
                        f"font-size: 12.5px; font-weight: 600;")
    label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)


class ElidedLabel(QtWidgets.QLabel):
    """One line of text that ends in … when it doesn't fit; the full text is in the tooltip."""

    def __init__(self, text: str = "", name: str | None = None):
        super().__init__(text)
        if name:
            self.setObjectName(name)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(120)

    def setText(self, text: str) -> None:  # noqa: N802 (Qt name)
        super().setText(text)
        self.setToolTip(text)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt name)
        p = QtGui.QPainter(self)
        rect = self.contentsRect()
        shown = self.fontMetrics().elidedText(self.text(), QtCore.Qt.TextElideMode.ElideMiddle, rect.width())
        p.setPen(self.palette().color(QtGui.QPalette.ColorRole.WindowText))
        p.drawText(rect, int(self.alignment()), shown)


def _pixmap(size: int) -> QtGui.QPixmap:
    """A transparent pixmap drawn at the screen's scale, so it stays sharp."""
    screen = QtGui.QGuiApplication.primaryScreen()
    dpr = screen.devicePixelRatio() if screen else 1.0
    pm = QtGui.QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(QtCore.Qt.GlobalColor.transparent)
    return pm


def ui_svg_icon(body: str, color: str, selected_color: str, size: int = 20) -> QtGui.QIcon:
    """A line icon from SVG paths, in one colour normally and another when its item is selected."""
    from PySide6 import QtSvg

    icon = QtGui.QIcon()
    for mode, col in ((QtGui.QIcon.Mode.Normal, color), (QtGui.QIcon.Mode.Selected, selected_color)):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{col}" '
               f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
        renderer = QtSvg.QSvgRenderer(QtCore.QByteArray(svg.encode()))
        pm = _pixmap(size)
        p = QtGui.QPainter(pm)
        renderer.render(p, QtCore.QRectF(0, 0, size, size))
        p.end()
        icon.addPixmap(pm, mode)
    return icon


def ui_dot_icon(kind: str, size: int = 10) -> QtGui.QIcon:
    pm = _pixmap(size)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    p.setPen(QtCore.Qt.PenStyle.NoPen)
    p.setBrush(QtGui.QColor(DOT_COLORS[kind]))
    p.drawEllipse(QtCore.QRectF(1, 1, size - 2, size - 2))
    p.end()
    return QtGui.QIcon(pm)


def ui_avatar(name: str, size: int = 38) -> QtGui.QPixmap:
    """A round badge with the user's initials."""
    parts = [x for x in re.split(r"[^A-Za-z0-9]+", name or "") if x]
    initials = "".join(x[0] for x in parts[:2]).upper() or "?"
    pm = _pixmap(size)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    p.setPen(QtCore.Qt.PenStyle.NoPen)
    p.setBrush(QtGui.QColor(theme_color("accent")))
    p.drawEllipse(QtCore.QRectF(0, 0, size, size))
    font = QtGui.QFont(QtWidgets.QApplication.font())
    font.setPixelSize(int(size * 0.38))
    font.setBold(True)
    p.setFont(font)
    p.setPen(QtGui.QColor("#ffffff"))
    p.drawText(QtCore.QRectF(0, 0, size, size), QtCore.Qt.AlignmentFlag.AlignCenter, initials)
    p.end()
    return pm


def ui_divider() -> QtWidgets.QFrame:
    line = QtWidgets.QFrame()
    line.setObjectName("divider")
    return line


def ui_table(view: QtWidgets.QTableView) -> QtWidgets.QTableView:
    view.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
    view.horizontalHeader().setStretchLastSection(True)
    view.verticalHeader().setVisible(False)
    view.setAlternatingRowColors(True)
    view.setWordWrap(False)
    view.setTextElideMode(QtCore.Qt.TextElideMode.ElideMiddle)
    view.setShowGrid(False)
    view.verticalHeader().setDefaultSectionSize(32)
    view.horizontalHeader().setDefaultAlignment(QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter)
    view.horizontalHeader().setHighlightSections(False)
    return view


def ui_fit_columns(view: QtWidgets.QTableView, max_width: int = 420) -> None:
    """Size columns to their text, but no column wider than max_width (long text is cut with …)."""
    view.resizeColumnsToContents()
    model = view.model()
    last = model.columnCount() - 1 if model else -1
    for col in range(last):
        if view.columnWidth(col) > max_width:
            view.setColumnWidth(col, max_width)


def ui_plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


class FlowLayout(QtWidgets.QLayout):
    """Lays items out left to right and wraps onto the next line when the row is full
    (used for rows of radio buttons and check boxes, so narrow windows don't cut them off)."""

    def __init__(self, parent: QtWidgets.QWidget | None = None, h_spacing: int = 18, v_spacing: int = 8):
        super().__init__(parent)
        self._items: list[QtWidgets.QLayoutItem] = []
        self._h = h_spacing
        self._v = v_spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item: QtWidgets.QLayoutItem) -> None:  # noqa: N802 (Qt name)
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802 (Qt name)
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802 (Qt name)
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):  # noqa: N802 (Qt name)
        return QtCore.Qt.Orientation.Horizontal

    def hasHeightForWidth(self) -> bool:  # noqa: N802 (Qt name)
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 (Qt name)
        return self._do_layout(QtCore.QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QtCore.QRect) -> None:  # noqa: N802 (Qt name)
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def _visible(self) -> list[QtWidgets.QLayoutItem]:
        return [item for item in self._items if not item.isEmpty()]

    def sizeHint(self) -> QtCore.QSize:  # noqa: N802 (Qt name)
        """Everything on one line."""
        items = self._visible()
        m = self.contentsMargins()
        width = sum(i.sizeHint().width() for i in items) + self._h * max(0, len(items) - 1)
        height = max((i.sizeHint().height() for i in items), default=0)
        return QtCore.QSize(width + m.left() + m.right(), height + m.top() + m.bottom())

    def minimumSize(self) -> QtCore.QSize:  # noqa: N802 (Qt name)
        """As narrow as the widest item."""
        size = QtCore.QSize()
        for item in self._visible():
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QtCore.QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect: QtCore.QRect, *, test_only: bool) -> int:
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_height = area.x(), area.y(), 0
        for item in self._visible():
            hint = item.sizeHint()
            if line_height and x + hint.width() > area.right() + 1:  # no room left: start a new line
                x = area.x()
                y += line_height + self._v
                line_height = 0
            if not test_only:
                item.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), hint))
            x += hint.width() + self._h
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + m.bottom()


HCC_ENV_KEYS = (
    "RTVS_HCC_YEAR",
    "RTVS_HCC_MEASURES",
    "RTVS_HCC_PROVIDER_COUNT",
    "RTVS_HCC_PATIENT_COUNT",
    "RTVS_HCC_PATIENT_DASHBOARD",
    "RTVS_HCC_LOB",
)


def utc_to_local_display(utc_timestamp_str: str) -> str:
    """
    Convert a UTC timestamp string to local time for display.
    Args:
        utc_timestamp_str: UTC timestamp in format "YYYY-MM-DD HH:MM:SS"
    
    Returns:
        Local time string in format "YYYY-MM-DD HH:MM:SS"
    """
    if not utc_timestamp_str or utc_timestamp_str.strip() == "":
        return utc_timestamp_str
    
    try:
        # Parse the UTC timestamp
        utc_dt = datetime.strptime(utc_timestamp_str.strip(), "%Y-%m-%d %H:%M:%S")
        
        # Convert to local time
        # Use UTC timestamp calculation: convert to epoch time assuming UTC, then to local
        utc_timestamp = calendar.timegm(utc_dt.timetuple())
        local_dt = datetime.fromtimestamp(utc_timestamp)
        
        # Format back to string
        return local_dt.strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, AttributeError):
        # If parsing fails, return original string
        return utc_timestamp_str


@dataclass
class ChromeProfileRow:
    id: int
    profile_name: str
    currently_running: str | None
    is_active: int
    active_for_days: int
    last_mfa_time: str

@dataclass
class TestRunRow:
    run_id: str
    category: str
    env: str
    test_package: str
    browsers: str
    clients: str
    user_roles: str
    threads: int
    multiprocessing: int
    started_at: str
    ended_at: str | None
    status: str
    failed_cases: int
    last_update_at: str | None
    last_update_message: str | None


@dataclass
class TestLogRow:
    timestamp: str
    type: str
    status: str
    test_name: str | None
    message: str | None
    worker: str | None
    pid: int | None
    current_url: str | None


class TestRunWorker(QtCore.QThread):
    run_finished = QtCore.Signal(str, str)  # run_id, final_status
    run_failed = QtCore.Signal(str, str)  # run_id, error

    def __init__(
        self,
        *,
        db_path: str,
        run_id: str,
        marker: str,
        clients: list[str],
        roles: list[str],
        browsers: list[str],
        mp_clients: bool,
        mp_roles: bool,
        mp_browsers: bool,
        max_parallel_lanes: int,
        test_env: str,
        headless: bool,
        extra_env: dict[str, str] | None = None,
    ):
        super().__init__()
        self.db_path = db_path
        self.run_id = run_id
        self.marker = marker
        self.clients = clients
        self.roles = roles
        self.browsers = browsers
        self.mp_clients = mp_clients
        self.mp_roles = mp_roles
        self.mp_browsers = mp_browsers
        self.max_parallel_lanes = max_parallel_lanes
        self.test_env = test_env
        self.headless = headless
        self.extra_env = dict(extra_env or {})

    def run(self):
        final_status = "ERR"
        try:
            # Build per-run environment for subprocesses
            base_env = os.environ.copy()
            base_env["TEST_ENV"] = self.test_env
            base_env["HEADLESS"] = "true" if self.headless else "false"
            base_env["RTVS_DB_PATH"] = self.db_path

            # Clear any leftover HCC env from prior controller sessions, then apply this run's values
            for key in HCC_ENV_KEYS:
                base_env.pop(key, None)
            for key, value in self.extra_env.items():
                if value is not None:
                    base_env[str(key)] = str(value)

            lanes = build_lanes(
                clients=self.clients,
                roles=self.roles,
                browsers=self.browsers,
                mp_clients=self.mp_clients,
                mp_roles=self.mp_roles,
                mp_browsers=self.mp_browsers,
            )

            print_plan(lanes)

            external = _pick_external_python()

            if Path(external).name.lower() == "py.exe":
                check_cmd = [external, "-3", "-m", "pytest", "--version"]
            else:
                check_cmd = [external, "-m", "pytest", "--version"]

            creationflags = 0
            if os.name == "nt":
                creationflags = subprocess.CREATE_NO_WINDOW

            r = subprocess.run(check_cmd, capture_output=True, text=True, env=base_env, creationflags=creationflags)
            if r.returncode != 0:
                raise RuntimeError(
                    "External python cannot run pytest.\n"
                    f"Command: {' '.join(check_cmd)}\n"
                    f"STDERR: {r.stderr.strip()}\n"
                    f"STDOUT: {r.stdout.strip()}"
                )

            results = run_lanes_parallel(
                lanes=lanes,
                run_id=self.run_id,
                marker=self.marker,
                max_parallel_lanes=self.max_parallel_lanes,
                base_env=base_env,   # PASS PER-RUN ENV
            )

            exit_ok = all(code == 0 for _, _, code in results)
            final_status = "DONE" if exit_ok else "Done with Failures"

            db = RTVSDB(self.db_path)
            db.finish_run(self.run_id, final_status)
            db.close()

            self.run_finished.emit(self.run_id, final_status)

        except Exception as e:
            print(e)
            try:
                db = RTVSDB(self.db_path)
                db.finish_run(self.run_id, "ERR")
                db.close()
            except Exception:
                pass
            self.run_failed.emit(self.run_id, str(e))


class ClickAnywhereCheckListWidget(QtWidgets.QListWidget):
    """
    Checkbox list where clicking anywhere on the row toggles selection.
    """

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            item = self.itemAt(event.position().toPoint())
            if item and (item.flags() & QtCore.Qt.ItemFlag.ItemIsUserCheckable):
                self.setCurrentItem(item)
                if item.checkState() == QtCore.Qt.CheckState.Checked:
                    item.setCheckState(QtCore.Qt.CheckState.Unchecked)
                else:
                    item.setCheckState(QtCore.Qt.CheckState.Checked)
                event.accept()
                return
        super().mouseReleaseEvent(event)


class RunTestForm(QtWidgets.QWidget):
    """
    The "Run a test" page: what to test, where, who to test as, and advanced lane options.
    get_config() returns the same run configuration the old Start New Test dialog did.
    """
    LABEL_WIDTH = 150

    def __init__(self, parent: QtWidgets.QWidget, db_getter):
        super().__init__(parent)
        self._db_getter = db_getter
        self._hcc_mode = False

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        # --- Header with Start test (kept at the top so it is visible without scrolling) ---
        head_row = QtWidgets.QHBoxLayout()
        head_row.setSpacing(12)
        head_row.addWidget(ui_page_header(
            "Run a test", "Choose what to test, where, and which users to test as. Then click Start test."), 1)
        self.start_btn = ui_primary("Start test")
        self.start_btn.setMinimumHeight(40)
        self.start_btn.setMinimumWidth(130)
        head_row.addWidget(self.start_btn, 0, QtCore.Qt.AlignmentFlag.AlignBottom)
        root.addLayout(head_row)
        self.summary_label = ui_label("", wrap=True)
        root.addWidget(self.summary_label)

        # --- 1. What to test ---
        card, lay = ui_card("1. What to test")
        self.category_group = QtWidgets.QButtonGroup(self)
        cat_options = FlowLayout()
        for value, text in CATEGORY_OPTIONS:
            rb = QtWidgets.QRadioButton(text)
            rb.setProperty("value", value)
            rb.setChecked(value == "REG")
            self.category_group.addButton(rb)
            cat_options.addWidget(rb)
        lay.addLayout(self._field_row("Test type", cat_options))

        self.marker_combo = QtWidgets.QComboBox()
        self.marker_combo.setEditable(False)
        # Grows with the window up to 500px, shrinks to 220px on narrow windows
        self.marker_combo.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.marker_combo.setMinimumContentsLength(20)
        self.marker_combo.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self.marker_combo.setMinimumWidth(220)
        self.marker_combo.setMaximumWidth(500)
        self.marker_combo.setMaxVisibleItems(25)  # show every package without scrolling
        self.package_desc_input = ui_label("", "muted", wrap=True)  # the selected package's description
        pkg_col = QtWidgets.QVBoxLayout()
        pkg_col.setSpacing(4)
        combo_row = QtWidgets.QHBoxLayout()  # the trailing stretch keeps the combo left-aligned past its max width
        combo_row.addWidget(self.marker_combo, 1)
        combo_row.addStretch(0)
        pkg_col.addLayout(combo_row)
        pkg_col.addWidget(self.package_desc_input)
        pkg_row = QtWidgets.QHBoxLayout()
        pkg_row.setSpacing(18)
        pkg_row.addWidget(self._row_label("Test package"), 0, QtCore.Qt.AlignmentFlag.AlignTop)
        pkg_row.addLayout(pkg_col, 1)
        lay.addLayout(pkg_row)
        root.addWidget(card)

        # --- 2. Where to test ---
        card, lay = ui_card("2. Where to test")
        self.env_group = QtWidgets.QButtonGroup(self)
        env_options = FlowLayout()
        for value, text in ENV_OPTIONS:
            rb = QtWidgets.QRadioButton(text)
            rb.setProperty("value", value)
            rb.setChecked(value == "PROD")
            self.env_group.addButton(rb)
            env_options.addWidget(rb)
        lay.addLayout(self._field_row("Environment", env_options))
        root.addWidget(card)

        # --- 3. Who to test as ---
        card, lay = ui_card("3. Who to test as")
        panes = QtWidgets.QHBoxLayout()  # side by side; stacked when the page is narrow (see resizeEvent)
        panes.setSpacing(14)
        self._panes_row = panes
        self.clients_list = self._make_check_list("Customers")
        self.roles_list = self._make_check_list("User roles")
        self.browsers_list = self._make_check_list("Browsers")
        # HCC V28 always runs as Cozeva Support: shown in place of the roles list
        self.hcc_role_box = QtWidgets.QWidget()
        hcc_role_outer = QtWidgets.QVBoxLayout(self.hcc_role_box)
        hcc_role_outer.setContentsMargins(0, 0, 0, 0)
        hcc_role_outer.setSpacing(8)
        hcc_role_outer.addWidget(ui_label("User role", "fieldTitle"))
        hcc_role_info = QtWidgets.QFrame()
        hcc_role_info.setObjectName("infoBox")
        hcc_role_lay = QtWidgets.QVBoxLayout(hcc_role_info)
        hcc_role_lay.setContentsMargins(14, 12, 14, 12)
        hcc_role_lay.addWidget(ui_label("Cozeva Support", "rowTitle"))
        hcc_role_lay.addWidget(ui_label("HCC V28 checks always run as Cozeva Support.", "small", wrap=True))
        hcc_role_lay.addStretch(1)
        hcc_role_outer.addWidget(hcc_role_info, 1)
        self.hcc_role_box.setVisible(False)
        panes.addWidget(self.clients_list["group"], 1)
        panes.addWidget(self.roles_list["group"], 1)
        panes.addWidget(self.hcc_role_box, 1)
        panes.addWidget(self.browsers_list["group"], 1)
        lay.addLayout(panes)
        root.addWidget(card)

        # --- 4. HCC V28 settings (only for the HCC V28 package) ---
        self.hcc_card, lay = ui_card("4. HCC V28 settings")
        hcc_row = QtWidgets.QHBoxLayout()  # stacked when the page is narrow (see resizeEvent)
        hcc_row.setSpacing(16)
        self._hcc_row = hcc_row
        self.measures_list = self._make_check_list("Measures to check", with_select_all=True)
        self.measures_list["select_row"].setVisible(True)
        hcc_row.addWidget(self.measures_list["group"], 1)
        hcc_form = QtWidgets.QFormLayout()
        hcc_form.setHorizontalSpacing(14)
        hcc_form.setVerticalSpacing(10)
        self.hcc_year = QtWidgets.QLineEdit("2026")
        self.hcc_provider_count = QtWidgets.QLineEdit("5")
        self.hcc_patient_count = QtWidgets.QLineEdit("2")
        for field in (self.hcc_year, self.hcc_provider_count, self.hcc_patient_count):
            field.setValidator(QtGui.QIntValidator(0, 999999, field))
            field.setMaximumWidth(140)
        hcc_form.addRow("Measurement year", self.hcc_year)
        hcc_form.addRow("Providers to check", self.hcc_provider_count)
        hcc_form.addRow("Patients per provider", self.hcc_patient_count)
        self.patient_dashboard_chk = QtWidgets.QCheckBox("Also check each patient's dashboard")
        self.patient_dashboard_chk.setToolTip("Maps to RTVS_HCC_PATIENT_DASHBOARD (Yes when checked, No when unchecked)")
        hcc_form.addRow(self.patient_dashboard_chk)
        hcc_row.addLayout(hcc_form, 1)
        lay.addLayout(hcc_row)
        self.hcc_card.setVisible(False)
        root.addWidget(self.hcc_card)

        # --- Advanced options (closed by default) ---
        card, lay = ui_card()
        head = QtWidgets.QHBoxLayout()
        head.setSpacing(10)
        self.advanced_btn = QtWidgets.QToolButton()
        self.advanced_btn.setObjectName("disclosure")
        self.advanced_btn.setText("Advanced options")
        self.advanced_btn.setCheckable(True)
        self.advanced_btn.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.advanced_btn.setArrowType(QtCore.Qt.ArrowType.RightArrow)
        self.advanced_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        head.addWidget(self.advanced_btn, 0, QtCore.Qt.AlignmentFlag.AlignTop)
        head.addWidget(ui_label("run name, hidden browser, typing values in, running in parallel", "small", wrap=True), 1)
        lay.addLayout(head)

        self.advanced_box = QtWidgets.QWidget()
        adv = QtWidgets.QGridLayout(self.advanced_box)
        adv.setContentsMargins(0, 4, 0, 0)
        adv.setHorizontalSpacing(18)
        adv.setVerticalSpacing(14)
        adv.setColumnMinimumWidth(0, 180)
        adv.setColumnStretch(1, 1)

        self.prefix_input = QtWidgets.QLineEdit("RTVS")
        self.prefix_input.setMaximumWidth(160)
        prefix_row = QtWidgets.QHBoxLayout()
        prefix_row.setSpacing(12)
        prefix_row.addWidget(self.prefix_input)
        prefix_row.addWidget(ui_label("Run IDs start with this, e.g. RTVS_…", "small"))
        prefix_row.addStretch(1)
        adv.addWidget(ui_label("Run name starts with"), 0, 0)
        adv.addLayout(prefix_row, 0, 1)

        self.headless_chk = QtWidgets.QCheckBox("Run without showing the browser (headless)")
        adv.addWidget(ui_label("Browser window"), 1, 0)
        adv.addWidget(self.headless_chk, 1, 1)

        # Typed values: used when nothing is ticked in that list
        self.manual_clients = QtWidgets.QLineEdit()
        self.manual_clients.setPlaceholderText("Customer IDs, e.g. 1000,1500")
        self.manual_roles = QtWidgets.QLineEdit()
        self.manual_roles.setPlaceholderText("Roles, e.g. cs,regional_support")
        self.manual_browsers = QtWidgets.QLineEdit()
        self.manual_browsers.setPlaceholderText("Browsers, e.g. chrome,firefox")
        self.manual_label = ui_label("Type values instead")
        self.manual_box = QtWidgets.QWidget()
        manual_lay = QtWidgets.QVBoxLayout(self.manual_box)
        manual_lay.setContentsMargins(0, 0, 0, 0)
        manual_lay.setSpacing(6)
        manual_lay.addWidget(ui_label(
            "Used only when nothing is ticked in that list above. Separate values with commas.", "small", wrap=True))
        manual_row = QtWidgets.QHBoxLayout()
        manual_row.setSpacing(8)
        for field in (self.manual_clients, self.manual_roles, self.manual_browsers):
            manual_row.addWidget(field, 1)
        manual_lay.addLayout(manual_row)
        adv.addWidget(self.manual_label, 2, 0, QtCore.Qt.AlignmentFlag.AlignTop)
        adv.addWidget(self.manual_box, 2, 1)

        self.mp_clients_chk = QtWidgets.QCheckBox("One lane per customer")
        self.mp_roles_chk = QtWidgets.QCheckBox("One lane per role")
        self.mp_browsers_chk = QtWidgets.QCheckBox("One lane per browser")
        self.max_parallel_spin = QtWidgets.QSpinBox()
        self.max_parallel_spin.setMinimum(1)
        self.max_parallel_spin.setMaximum(64)
        self.max_parallel_spin.setValue(5)
        par_box = QtWidgets.QVBoxLayout()
        par_box.setSpacing(8)
        par_box.addWidget(ui_label(
            "Split the run into separate browser windows (lanes) that run at the same time.", "small", wrap=True))
        chk_row = FlowLayout()
        for chk in (self.mp_clients_chk, self.mp_roles_chk, self.mp_browsers_chk):
            chk_row.addWidget(chk)
        par_box.addLayout(chk_row)
        max_row = QtWidgets.QHBoxLayout()
        max_row.addWidget(ui_label("At most"))
        max_row.addWidget(self.max_parallel_spin)
        max_row.addWidget(ui_label("lanes at once"))
        max_row.addStretch(1)
        par_box.addLayout(max_row)
        adv.addWidget(ui_label("Run in parallel"), 3, 0, QtCore.Qt.AlignmentFlag.AlignTop)
        adv.addLayout(par_box, 3, 1)

        self.advanced_box.setVisible(False)
        lay.addWidget(self.advanced_box)
        root.addWidget(card)
        self.advanced_btn.toggled.connect(self._on_advanced_toggled)
        root.addStretch(1)

        # Signals
        self.category_group.buttonToggled.connect(self._on_category_toggled)
        self.marker_combo.currentIndexChanged.connect(self.on_marker_changed)
        self.env_group.buttonToggled.connect(lambda *_: self._update_summary())
        for pane in (self.clients_list, self.roles_list, self.browsers_list):
            pane["list"].itemChanged.connect(lambda *_: self._update_summary())
        for field in (self.manual_clients, self.manual_roles, self.manual_browsers):
            field.textChanged.connect(lambda *_: self._update_summary())

        # Populate lists
        self._populate_clients()
        self._populate_roles()
        self._populate_browsers()
        self._populate_measures()

        # Initial package list (after HCC/manual widgets exist)
        self.on_category_changed(self.category())

    @property
    def _db(self) -> RTVSDB:
        return self._db_getter()

    def _row_label(self, text: str) -> QtWidgets.QLabel:
        lab = ui_label(text)
        lab.setFixedWidth(self.LABEL_WIDTH)
        return lab

    def _field_row(self, label: str, options: QtWidgets.QLayout) -> QtWidgets.QHBoxLayout:
        """A label on the left and options that wrap onto more lines when the page is narrow."""
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(18)
        row.addWidget(self._row_label(label), 0, QtCore.Qt.AlignmentFlag.AlignTop)
        row.addLayout(options, 1)
        return row

    STACK_BELOW_WIDTH = 640  # form width below which the side-by-side lists are stacked

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:  # noqa: N802 (Qt name)
        super().resizeEvent(event)
        direction = (QtWidgets.QBoxLayout.Direction.TopToBottom if event.size().width() < self.STACK_BELOW_WIDTH
                     else QtWidgets.QBoxLayout.Direction.LeftToRight)
        for row in (self._panes_row, self._hcc_row):
            if row.direction() != direction:
                row.setDirection(direction)

    def category(self) -> str:
        btn = self.category_group.checkedButton()
        return str(btn.property("value")) if btn else "REG"

    def env(self) -> str:
        btn = self.env_group.checkedButton()
        return str(btn.property("value")) if btn else "PROD"

    def _on_category_toggled(self, button: QtWidgets.QAbstractButton, checked: bool) -> None:
        if checked:
            self.on_category_changed(str(button.property("value")))

    def _on_advanced_toggled(self, opened: bool) -> None:
        self.advanced_box.setVisible(opened)
        self.advanced_btn.setArrowType(QtCore.Qt.ArrowType.DownArrow if opened else QtCore.Qt.ArrowType.RightArrow)

    def reload_lists(self) -> None:
        """Re-read customers, roles and packages from the database, keeping what is ticked and selected."""
        self._populate_clients()
        self._populate_roles()
        current = self.marker_combo.currentData()
        self.on_category_changed(self.category())
        if current:
            idx = self.marker_combo.findData(current)
            if idx >= 0:
                self.marker_combo.setCurrentIndex(idx)

    def _make_check_list(self, title: str, *, with_select_all: bool = False) -> dict:
        group = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(group)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(ui_label(title, "fieldTitle"))

        select_row_widget = None
        select_all_chk = None
        if with_select_all:
            select_row_widget = QtWidgets.QWidget()
            select_row = QtWidgets.QHBoxLayout(select_row_widget)
            select_row.setContentsMargins(0, 0, 0, 0)
            select_row.setSpacing(8)

            select_all_chk = QtWidgets.QCheckBox("Select all")
            deselect_all_chk = QtWidgets.QCheckBox("Clear all")
            select_all_chk.setToolTip("Check every item in this list")
            deselect_all_chk.setToolTip("Uncheck every item in this list")

            select_row.addWidget(select_all_chk)
            select_row.addWidget(deselect_all_chk)
            select_row.addStretch(1)
            layout.addWidget(select_row_widget)
            select_row_widget.setVisible(False)

        lw = ClickAnywhereCheckListWidget()
        lw.setObjectName("checkList")
        lw.setMinimumHeight(190)
        lw.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lw.setTextElideMode(QtCore.Qt.TextElideMode.ElideRight)
        layout.addWidget(lw)

        result = {
            "group": group,
            "list": lw,
            "select_row": select_row_widget,
            "select_all_chk": select_all_chk,
        }

        if with_select_all and select_all_chk is not None:
            def _sync_controls() -> None:
                """Keep 'Select all'/'Clear all' in step with the list.

                'Clear all' is only clickable when at least one item is
                checked; 'Select all' reflects whether every item is checked.
                """
                total = lw.count()
                checked = sum(
                    1
                    for i in range(total)
                    if lw.item(i).checkState() == QtCore.Qt.CheckState.Checked
                )
                deselect_all_chk.setEnabled(checked > 0)
                select_all_chk.blockSignals(True)
                select_all_chk.setChecked(total > 0 and checked == total)
                select_all_chk.blockSignals(False)

            def _on_select_all(state: int) -> None:
                checked = state == QtCore.Qt.CheckState.Checked.value
                self._set_list_check_state(
                    lw,
                    QtCore.Qt.CheckState.Checked if checked else QtCore.Qt.CheckState.Unchecked,
                )
                deselect_all_chk.blockSignals(True)
                deselect_all_chk.setChecked(False)
                deselect_all_chk.blockSignals(False)
                _sync_controls()

            def _on_deselect_all(state: int) -> None:
                if state == QtCore.Qt.CheckState.Checked.value:
                    self._set_list_check_state(lw, QtCore.Qt.CheckState.Unchecked)
                    select_all_chk.blockSignals(True)
                    select_all_chk.setChecked(False)
                    select_all_chk.blockSignals(False)
                    deselect_all_chk.blockSignals(True)
                    deselect_all_chk.setChecked(False)
                    deselect_all_chk.blockSignals(False)
                _sync_controls()

            select_all_chk.stateChanged.connect(_on_select_all)
            deselect_all_chk.stateChanged.connect(_on_deselect_all)
            # Recompute enabled/checked state whenever an item is toggled.
            lw.itemChanged.connect(lambda _item: _sync_controls())
            result["deselect_all_chk"] = deselect_all_chk
            result["sync_controls"] = _sync_controls
            _sync_controls()

        return result

    def _set_list_check_state(self, lw: QtWidgets.QListWidget, state: QtCore.Qt.CheckState) -> None:
        for i in range(lw.count()):
            lw.item(i).setCheckState(state)

    def _add_check_item(self, lw: QtWidgets.QListWidget, label: str, value: str, checked: bool = False):
        it = QtWidgets.QListWidgetItem(label)
        it.setData(QtCore.Qt.ItemDataRole.UserRole, value)
        it.setFlags(it.flags() | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
        it.setCheckState(QtCore.Qt.CheckState.Checked if checked else QtCore.Qt.CheckState.Unchecked)
        lw.addItem(it)

    def _fetch_markers_for_category(self, category: str) -> list[str]:
        category = (category or "").strip().upper()

        if category == "REG":
            return self._db.fetch_regression_test_packages()

        if category == "DATA":
            return self._db.fetch_data_integrity_test_packages()

        # CUSTOM or anything else
        # If you later store CUSTOM packages in test_packages, you can query generically here.
        return []

    def on_category_changed(self, category: str) -> None:
        """Repopulate the package dropdown and select the default package."""

        markers = self._fetch_markers_for_category(category)

        self.marker_combo.blockSignals(True)
        self.marker_combo.clear()

        self.marker_combo.addItem(
            "-- Select a package --", userData=None
        )

        for m in markers:
            self.marker_combo.addItem(m, userData=m)

        # Select CozevaComboPack1 by default for REG
        default_index = self.marker_combo.findData("CozevaComboPack1")

        self.marker_combo.setCurrentIndex(
            default_index if default_index >= 0 else 0
        )

        self.marker_combo.blockSignals(False)

        # Refresh package description and HCC mode
        self.on_marker_changed(self.marker_combo.currentIndex())

    def on_marker_changed(self, _index: int) -> None:
        """
        Always pull description from DB for the selected package.
        Show the HCC V28 settings when HCCV28ValidationPackage is selected.
        """
        marker = self.marker_combo.currentData()  # None for sentinel
        if not marker:
            self.package_desc_input.setText("")
            self._set_hcc_mode(False)
            self._update_summary()
            return

        desc = self._db.fetch_test_package_description(str(marker)) or ""
        self.package_desc_input.setText(desc)
        self._set_hcc_mode(str(marker).strip() == HCC_V28_MARKER)
        self._update_summary()

    def _set_hcc_mode(self, enabled: bool) -> None:
        """Show the HCC V28 settings (measures, year, counts, dashboard) in place of roles and typed values."""
        if enabled == self._hcc_mode:
            return
        self._hcc_mode = enabled

        self.roles_list["group"].setVisible(not enabled)
        self.hcc_role_box.setVisible(enabled)
        self.hcc_card.setVisible(enabled)
        self.manual_label.setVisible(not enabled)
        self.manual_box.setVisible(not enabled)

        if enabled:
            # Same defaults as before each time HCC V28 is picked
            self._populate_measures()
            self.hcc_year.setText("2026")
            self.hcc_provider_count.setText("5")
            self.hcc_patient_count.setText("2")
            self.patient_dashboard_chk.setChecked(False)
            # HCC lanes do not parallelize by role
            self.mp_roles_chk.setChecked(False)
            self.mp_roles_chk.setEnabled(False)
        else:
            self.patient_dashboard_chk.setChecked(False)
            self.mp_roles_chk.setEnabled(True)

    def _checked_set(self, lw: QtWidgets.QListWidget) -> set[str]:
        return set(self._checked_values(lw))

    def _populate_clients(self):
        lw = self.clients_list["list"]
        keep = self._checked_set(lw)
        lw.clear()
        try:
            rows = self._db.run_query("SELECT customer_id, customer_name FROM customers;")
            rows = sorted(rows, key=lambda r: (str(r[1] or "").strip().casefold(), str(r[0])))  # A-Z by name
            for cid, name in rows:
                self._add_check_item(lw, f"{name} ({cid})", str(cid), str(cid) in keep)
        except Exception:
            pass

    def _populate_roles(self):
        lw = self.roles_list["list"]
        keep = self._checked_set(lw)
        lw.clear()
        try:
            rows = self._db.run_query("SELECT DISTINCT role FROM customer_accounts ORDER BY role ASC;")
            for (role,) in rows:
                self._add_check_item(lw, str(role), str(role), str(role) in keep)
        except Exception:
            pass

    def _populate_measures(self):
        lw = self.measures_list["list"]
        lw.clear()
        # Default: select all measures (matches unset RTVS_HCC_MEASURES behavior)
        for measure_id, measure_name in MEASURES.items():
            self._add_check_item(lw, f"{measure_name} [{measure_id}]", str(measure_id), True)
        sync = self.measures_list.get("sync_controls")
        if sync is not None:
            sync()

    def _populate_browsers(self):
        lw = self.browsers_list["list"]
        lw.clear()
        for b in ["chrome", "firefox", "edge"]:
            self._add_check_item(lw, b.capitalize(), b)

    def _checked_values(self, lw: QtWidgets.QListWidget) -> list[str]:
        out: list[str] = []
        for i in range(lw.count()):
            it = lw.item(i)
            if it.checkState() == QtCore.Qt.CheckState.Checked:
                out.append(str(it.data(QtCore.Qt.ItemDataRole.UserRole)))
        return out

    def _csv(self, text: str) -> list[str]:
        return [x.strip() for x in text.split(",") if x.strip()]

    def _update_summary(self) -> None:
        """One line under the form saying what Start test will run."""
        if not hasattr(self, "summary_label"):
            return
        marker = self.marker_combo.currentData()
        if not marker:
            self.summary_label.setText("Pick a test package to start.")
            return
        env_text = dict(ENV_OPTIONS).get(self.env(), self.env())
        clients = (self._checked_values(self.clients_list["list"])
                   or ([] if self._hcc_mode else self._csv(self.manual_clients.text())))
        browsers = (self._checked_values(self.browsers_list["list"])
                    or ([] if self._hcc_mode else self._csv(self.manual_browsers.text())))
        if self._hcc_mode:
            roles_text = "as Cozeva Support"
            browsers = browsers or ["chrome"]
        else:
            roles = self._checked_values(self.roles_list["list"]) or self._csv(self.manual_roles.text())
            roles_text = ui_plural(len(roles), "role")
        self.summary_label.setText(
            f"Runs <b>{marker}</b> on {env_text} for {ui_plural(len(clients), 'customer')}, "
            f"{roles_text}, {ui_plural(len(browsers), 'browser')}.")

    def get_config(self) -> dict:
        marker = self.marker_combo.currentData()
        if not marker:
            raise ValueError("Select a test package.")
        marker = str(marker).strip()

        clients = self._checked_values(self.clients_list["list"])
        browsers = self._checked_values(self.browsers_list["list"])
        extra_env: dict[str, str] = {}

        if self._hcc_mode:
            if not clients:
                raise ValueError("Select at least 1 customer.")
            measures = self._checked_values(self.measures_list["list"])
            if not measures:
                raise ValueError("Select at least 1 HCC measure.")

            year = self.hcc_year.text().strip() or "2026"
            provider_count = self.hcc_provider_count.text().strip() or "5"
            patient_count = self.hcc_patient_count.text().strip() or "2"
            try:
                int(provider_count)
                int(patient_count)
            except ValueError as e:
                raise ValueError("Providers to check and Patients per provider must be whole numbers.") from e

            if not browsers:
                browsers = ["chrome"]

            # Default execution role for the HCC DATA package
            roles = ["Cozeva Support"]
            extra_env = {
                "RTVS_HCC_YEAR": year,
                "RTVS_HCC_MEASURES": ",".join(measures),
                "RTVS_HCC_PROVIDER_COUNT": str(provider_count),
                "RTVS_HCC_PATIENT_COUNT": str(patient_count),
                "RTVS_HCC_PATIENT_DASHBOARD": "Yes" if self.patient_dashboard_chk.isChecked() else "No",
            }
        else:
            clients = clients or self._csv(self.manual_clients.text())
            roles = self._checked_values(self.roles_list["list"]) or self._csv(self.manual_roles.text())
            browsers = browsers or self._csv(self.manual_browsers.text())

            if not clients:
                raise ValueError("Select at least 1 customer (or type customer IDs under Advanced options).")
            if not roles:
                raise ValueError("Select at least 1 role (or type roles under Advanced options).")
            if not browsers:
                raise ValueError("Select at least 1 browser (or type browsers under Advanced options).")

        return {
            "prefix": self.prefix_input.text().strip() or "RTVS",
            "category": self.category() or "REG",
            "env": self.env() or "PROD",
            "headless": self.headless_chk.isChecked(),
            "marker": marker,
            "test_package_desc": self.package_desc_input.text().strip() or None,
            "clients": clients,
            "roles": roles,
            "browsers": browsers,
            "mp_clients": self.mp_clients_chk.isChecked(),
            "mp_roles": False if self._hcc_mode else self.mp_roles_chk.isChecked(),
            "mp_browsers": self.mp_browsers_chk.isChecked(),
            "max_parallel_lanes": int(self.max_parallel_spin.value()),
            "extra_env": extra_env,
        }


def _password_visibility_icons() -> tuple[QtGui.QIcon, QtGui.QIcon]:
    """Open eye (show password) and eye with slash (hide password), for password field toggle."""
    col = QtGui.QColor(75, 75, 78)
    pen = QtGui.QPen(col)
    pen.setWidthF(1.5)
    pen_slash = QtGui.QPen(QtGui.QColor(110, 55, 55))
    pen_slash.setWidthF(2.0)

    def paint_open(target: QtGui.QPixmap) -> None:
        target.fill(QtCore.Qt.GlobalColor.transparent)
        p = QtGui.QPainter(target)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setPen(pen)
        p.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        p.drawEllipse(2, 7, 18, 10)
        p.setBrush(col)
        p.setPen(QtCore.Qt.PenStyle.NoPen)
        p.drawEllipse(8, 9, 6, 6)
        p.end()

    def paint_slash(target: QtGui.QPixmap) -> None:
        target.fill(QtCore.Qt.GlobalColor.transparent)
        p = QtGui.QPainter(target)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setPen(pen)
        p.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        p.drawEllipse(2, 7, 18, 10)
        p.setPen(pen_slash)
        p.drawLine(5, 6, 17, 20)
        p.end()

    open_pm = QtGui.QPixmap(22, 22)
    slash_pm = QtGui.QPixmap(22, 22)
    paint_open(open_pm)
    paint_slash(slash_pm)
    return QtGui.QIcon(open_pm), QtGui.QIcon(slash_pm)


class FirstTimeSetupTesterDialog(QtWidgets.QDialog):
    """
    Collects tester credentials before first-time DB setup.
    Username/password go to CS2_RTVS_User / CS2_RTVS_Password env vars;
    email / reason / signature are written to tester_info.
    """

    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        *,
        title: str = "First-time setup — Tester credentials",
        action_label: str = "Continue setup",
        username_readonly: bool = False,
        initial_username: str = "",
        initial_password: str = "",
        initial_email: str = "",
        initial_reason: str = "",
        initial_signature: str = "",
    ):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(520, 420)

        root = QtWidgets.QVBoxLayout(self)
        root.setSpacing(12)

        def labeled_row(label_text: str, widget: QtWidgets.QWidget) -> QtWidgets.QWidget:
            w = QtWidgets.QWidget()
            lay = QtWidgets.QHBoxLayout(w)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(8)
            lab = QtWidgets.QLabel(label_text)
            lab.setMinimumWidth(140)
            lay.addWidget(lab)
            lay.addWidget(widget, 1)
            return w

        hint = QtWidgets.QLabel(
            "Enter the Cozeva tester account used for automated logins "
            "(reason for login and signature are used on the reason-for-login screen)."
        )
        hint.setWordWrap(True)
        root.addWidget(hint)

        creds = QtWidgets.QGroupBox("Tester credentials")
        creds_layout = QtWidgets.QVBoxLayout(creds)
        creds_layout.setContentsMargins(12, 10, 12, 10)
        creds_layout.setSpacing(10)

        self.username_input = QtWidgets.QLineEdit()
        self.username_input.setPlaceholderText("Cozeva username")
        if initial_username:
            self.username_input.setText(initial_username)
        self.username_input.setReadOnly(username_readonly)

        self._icon_eye_show, self._icon_eye_hide = _password_visibility_icons()
        pwd_wrap = QtWidgets.QWidget()
        pwd_lay = QtWidgets.QHBoxLayout(pwd_wrap)
        pwd_lay.setContentsMargins(0, 0, 0, 0)
        pwd_lay.setSpacing(4)
        self.password_input = QtWidgets.QLineEdit()
        self.password_input.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Password")
        if initial_password:
            self.password_input.setText(initial_password)
        pwd_lay.addWidget(self.password_input, 1)
        self._pwd_toggle = QtWidgets.QToolButton()
        self._pwd_toggle.setCheckable(True)
        self._pwd_toggle.setChecked(False)
        self._pwd_toggle.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._pwd_toggle.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        self._pwd_toggle.setAutoRaise(True)
        self._pwd_toggle.setFixedSize(30, 28)
        self._pwd_toggle.setIcon(self._icon_eye_show)
        self._pwd_toggle.setToolTip("Show password")
        self._pwd_toggle.setStyleSheet(
            "QToolButton { border: none; background: transparent; border-radius: 4px; padding: 2px; }"
            "QToolButton:hover { background: rgba(0, 0, 0, 10%); }"
            "QToolButton:pressed { background: rgba(0, 0, 0, 16%); }"
        )
        self._pwd_toggle.toggled.connect(self._on_password_visibility_toggled)
        pwd_lay.addWidget(self._pwd_toggle, 0, QtCore.Qt.AlignmentFlag.AlignRight)

        self.email_input = QtWidgets.QLineEdit()
        self.email_input.setPlaceholderText("Email address")
        if initial_email:
            self.email_input.setText(initial_email)

        self.reason_input = QtWidgets.QLineEdit()
        self.reason_input.setPlaceholderText("e.g. Redmine ticket URL or RM number")
        if initial_reason:
            self.reason_input.setText(initial_reason)

        self.signature_input = QtWidgets.QLineEdit()
        self.signature_input.setPlaceholderText("Name shown as signature for masquerade / login flows")
        if initial_signature:
            self.signature_input.setText(initial_signature)

        creds_layout.addWidget(labeled_row("Username:", self.username_input))
        creds_layout.addWidget(labeled_row("Password:", pwd_wrap))
        creds_layout.addWidget(labeled_row("Email:", self.email_input))
        creds_layout.addWidget(labeled_row("Reason for login:", self.reason_input))
        creds_layout.addWidget(labeled_row("Signature:", self.signature_input))

        root.addWidget(creds)

        btns = QtWidgets.QHBoxLayout()

        self.ok_btn = QtWidgets.QPushButton(action_label)
        self.cancel_btn = QtWidgets.QPushButton("Cancel")
        self.ok_btn.clicked.connect(self._on_continue)
        self.cancel_btn.clicked.connect(self.reject)
        btns.addStretch(1)
        btns.addWidget(self.ok_btn)
        btns.addWidget(self.cancel_btn)
        root.addLayout(btns)

    def _on_password_visibility_toggled(self, checked: bool) -> None:
        if checked:
            self.password_input.setEchoMode(QtWidgets.QLineEdit.EchoMode.Normal)
            self._pwd_toggle.setIcon(self._icon_eye_hide)
            self._pwd_toggle.setToolTip("Hide password")
        else:
            self.password_input.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
            self._pwd_toggle.setIcon(self._icon_eye_show)
            self._pwd_toggle.setToolTip("Show password")

    def _on_continue(self) -> None:
        u = self.username_input.text().strip()
        p = self.password_input.text()
        em = self.email_input.text().strip()
        reason = self.reason_input.text().strip()
        sig = self.signature_input.text().strip()
        if not u:
            QtWidgets.QMessageBox.warning(self, "Validation", "Username is required.")
            return
        if not p:
            QtWidgets.QMessageBox.warning(self, "Validation", "Password is required.")
            return
        if not em:
            QtWidgets.QMessageBox.warning(self, "Validation", "Email is required.")
            return
        if not reason:
            QtWidgets.QMessageBox.warning(self, "Validation", "Reason for login is required.")
            return
        if not sig:
            QtWidgets.QMessageBox.warning(self, "Validation", "Signature is required.")
            return
        self.accept()

    def tester_values(self) -> tuple[str, str, str, str, str]:
        return (
            self.username_input.text().strip(),
            self.password_input.text(),
            self.email_input.text().strip(),
            self.reason_input.text().strip(),
            self.signature_input.text().strip(),
        )


class ControllerWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self._workers: dict[str, TestRunWorker] = {}
        self.setWindowTitle("RTVS Controller")
        self.resize(1440, 900)
        self.setMinimumWidth(MIN_WINDOW_WIDTH)
        self._compact: bool | None = None  # sidebar shrunk to icons (set by _set_compact on resize)

        self.assists: ConfigAssists | None = None

        # Sidebar (page list + signed-in account) and the page area
        central = QtWidgets.QWidget()
        main_lay = QtWidgets.QHBoxLayout(central)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)
        self.setCentralWidget(central)

        sidebar = QtWidgets.QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        self.sidebar = sidebar
        side = QtWidgets.QVBoxLayout(sidebar)
        side.setContentsMargins(14, 22, 14, 16)
        side.setSpacing(4)
        self._side_lay = side

        # Logo and name
        brand = QtWidgets.QHBoxLayout()
        brand.setContentsMargins(8, 0, 0, 0)
        brand.setSpacing(12)
        self._brand_lay = brand
        self.logo_label = QtWidgets.QLabel()
        self._logo_pixmaps: dict[bool, QtGui.QPixmap] = {}  # compact? -> logo
        logo_pm = QtGui.QPixmap(str(Config.RTVS_ASSETS_DIR / "CombinedCo_RTVS2_logo_cropped_textless.png"))
        if not logo_pm.isNull():
            dpr = self.devicePixelRatioF()
            wide = logo_pm.scaledToHeight(int(30 * dpr), QtCore.Qt.TransformationMode.SmoothTransformation)
            narrow = logo_pm.scaledToWidth(int((SIDEBAR_COMPACT_WIDTH - 24) * dpr),
                                           QtCore.Qt.TransformationMode.SmoothTransformation)
            for compact, pm in ((False, wide), (True, narrow)):
                pm.setDevicePixelRatio(dpr)
                self._logo_pixmaps[compact] = pm
            self.logo_label.setPixmap(wide)
        brand.addWidget(self.logo_label, 0, QtCore.Qt.AlignmentFlag.AlignVCenter)
        self._brand_names = QtWidgets.QWidget()
        names = QtWidgets.QVBoxLayout(self._brand_names)
        names.setContentsMargins(0, 0, 0, 0)
        names.setSpacing(0)
        names.addWidget(ui_label("RTVS", "appName"))
        names.addWidget(ui_label("Release Team\nVerification Suite", "appTag"))
        brand.addWidget(self._brand_names, 1)
        side.addLayout(brand)

        self._nav_section = ui_label("MENU", "navSection")
        side.addWidget(self._nav_section)
        self.nav = QtWidgets.QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.nav.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setIconSize(QtCore.QSize(20, 20))
        side.addWidget(self.nav, 1)

        # Light / Dark theme switch
        theme_box = QtWidgets.QFrame()
        theme_box.setObjectName("themeSwitch")
        theme_lay = QtWidgets.QHBoxLayout(theme_box)
        theme_lay.setContentsMargins(4, 4, 4, 4)
        theme_lay.setSpacing(4)
        self._theme_lay = theme_lay
        self.theme_buttons: dict[str, QtWidgets.QPushButton] = {}
        theme_group = QtWidgets.QButtonGroup(self)
        theme_group.setExclusive(True)
        for key, text in THEME_NAMES:
            b = QtWidgets.QPushButton(text)
            b.setObjectName("themeBtn")
            b.setCheckable(True)
            b.setChecked(key == CURRENT_THEME)
            b.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            b.setToolTip(f"Use the {text.lower()} theme")
            b.clicked.connect(lambda _=False, k=key: self._set_theme(k))
            theme_group.addButton(b)
            theme_lay.addWidget(b, 1)
            self.theme_buttons[key] = b
        self._paint_theme_icons()
        side.addWidget(theme_box)
        side.addSpacing(8)

        # Signed-in account
        account_box = QtWidgets.QFrame()
        account_box.setObjectName("accountBox")
        acc = QtWidgets.QHBoxLayout(account_box)
        acc.setContentsMargins(12, 12, 12, 12)
        acc.setSpacing(12)
        self._account_lay = acc
        self.account_avatar = QtWidgets.QLabel()
        self.account_avatar.setPixmap(ui_avatar(""))
        self.account_avatar.setToolTip("Not signed in")
        acc.addWidget(self.account_avatar, 0, QtCore.Qt.AlignmentFlag.AlignTop)
        self._account_text = QtWidgets.QWidget()
        acc_text = QtWidgets.QVBoxLayout(self._account_text)
        acc_text.setContentsMargins(0, 0, 0, 0)
        acc_text.setSpacing(2)
        self.account_name_label = ui_label("Not signed in", "accountName")
        acc_text.addWidget(self.account_name_label)
        acc_text.addWidget(ui_label("Tester account", "accountHint"))
        self.btn_account_chip = QtWidgets.QPushButton("Log in…")
        self.btn_account_chip.setObjectName("sideLink")
        self.btn_account_chip.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.btn_account_chip.setToolTip("Log in / update the tester account")
        self.btn_account_chip.clicked.connect(
            lambda: self._safe_call("Account", self._on_account_chip_clicked)
        )
        acc_text.addSpacing(6)
        acc_text.addWidget(self.btn_account_chip, 0, QtCore.Qt.AlignmentFlag.AlignLeft)
        acc.addWidget(self._account_text, 1)
        side.addWidget(account_box)
        main_lay.addWidget(sidebar)

        self.pages = QtWidgets.QStackedWidget()
        self.pages.setObjectName("pageArea")
        main_lay.addWidget(self.pages, 1)

        self.log = QtWidgets.QTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(160)
        log_font = QtGui.QFont("Consolas")
        log_font.setPixelSize(13)
        self.log.setFont(log_font)
        self._init_log_watermark()

        self._build_setup_tab()

        self._safe_call("Init ConfigAssists", self._init_assists)

        self._build_run_page()
        self._build_tests_tab()
        self._build_chrome_tab()
        self._build_customers_tab()

        for page, label in ((self.home_page, "Home"), (self.run_page, "Run a test"), (self.results_page, "Results"),
                            (self.chrome_tab, "Chrome profiles"), (self.customers_page, "Customer accounts")):
            self.pages.addWidget(page)
            item = QtWidgets.QListWidgetItem(ui_svg_icon(NAV_ICONS[label], theme_color("side_muted"), "#ffffff"), label)
            item.setData(QtCore.Qt.ItemDataRole.UserRole, label)  # the text is hidden when the sidebar is compact
            item.setSizeHint(QtCore.QSize(0, 42))
            self.nav.addItem(item)
        self.nav.currentRowChanged.connect(self._on_tab_changed)
        self.nav.setCurrentRow(0)

        self.statusBar().showMessage("Ready")
        self._set_compact(self.width() < COMPACT_WINDOW_WIDTH)
        self.showMaximized()

    # Responsive layout

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:  # noqa: N802 (Qt name)
        super().resizeEvent(event)
        if self._compact is not None:  # the window is fully built
            self._set_compact(event.size().width() < COMPACT_WINDOW_WIDTH)

    def _set_compact(self, compact: bool) -> None:
        """On narrow windows shrink the sidebar to icons (names show as tooltips) and narrow the page margins."""
        if compact == self._compact:
            return
        self._compact = compact
        self.sidebar.setFixedWidth(SIDEBAR_COMPACT_WIDTH if compact else SIDEBAR_WIDTH)
        self._side_lay.setContentsMargins(*((10, 18, 10, 12) if compact else (14, 22, 14, 16)))

        self._brand_names.setVisible(not compact)
        self._brand_lay.setContentsMargins(*((2, 0, 0, 6) if compact else (8, 0, 0, 0)))
        if compact in self._logo_pixmaps:
            self.logo_label.setPixmap(self._logo_pixmaps[compact])
        self._nav_section.setVisible(not compact)
        for i in range(self.nav.count()):
            item = self.nav.item(i)
            label = item.data(QtCore.Qt.ItemDataRole.UserRole)
            item.setText("" if compact else label)
            item.setToolTip(label if compact else "")

        self._theme_lay.setDirection(QtWidgets.QBoxLayout.Direction.TopToBottom if compact
                                     else QtWidgets.QBoxLayout.Direction.LeftToRight)
        for key, text in THEME_NAMES:
            self.theme_buttons[key].setText("" if compact else text)

        self._account_text.setVisible(not compact)
        self._account_lay.setContentsMargins(*((5, 5, 5, 5) if compact else (12, 12, 12, 12)))

        margins = PAGE_MARGINS_COMPACT if compact else PAGE_MARGINS
        for body in self.findChildren(QtWidgets.QWidget, "pageBody"):
            if body.layout() is not None:
                body.layout().setContentsMargins(*margins)

    # Theme

    def _paint_theme_icons(self) -> None:
        for key, b in self.theme_buttons.items():
            b.setIcon(ui_svg_icon(THEME_ICONS[key], "#ffffff" if b.isChecked() else theme_color("side_muted"),
                                  "#ffffff", size=16))
            b.setIconSize(QtCore.QSize(16, 16))

    def _set_theme(self, theme: str) -> None:
        """Switch between the light and dark theme and remember the choice."""
        app = QtWidgets.QApplication.instance()
        if theme == CURRENT_THEME or app is None:
            return
        apply_theme(app, theme, app.font().family())
        save_theme(theme)
        color_title_bar(self)
        self.theme_buttons[theme].setChecked(True)
        self._paint_theme_icons()
        for i in range(self.nav.count()):
            item = self.nav.item(i)
            label = item.data(QtCore.Qt.ItemDataRole.UserRole)
            item.setIcon(ui_svg_icon(NAV_ICONS[label], theme_color("side_muted"), "#ffffff"))
        username = (os.environ.get("CS2_RTVS_User") or "").strip()
        self.account_avatar.setPixmap(ui_avatar(username))
        wm = getattr(self, "_log_watermark_label", None)
        if wm is not None and isinstance(wm.graphicsEffect(), QtWidgets.QGraphicsOpacityEffect):
            wm.graphicsEffect().setOpacity(0.06 if theme == "light" else 0.03)
        # Status colours in the tables and on Home come from the theme: redraw them
        self._safe_call("Refresh runs", self._refresh_runs_table)
        self._safe_call("Refresh profiles", self._refresh_profiles_table)
        self._refresh_home_status()

    # Watermark logo in the activity log

    def _init_log_watermark(self) -> None:
        # 1) Load the logo pixmap once

        logo_path = Path(Config.RTVS_ASSETS_DIR / 'CombinedCo_RTVS2_logo_cropped_textless.png')
        pm = QtGui.QPixmap(str(logo_path))
        if pm.isNull():
            self._append_log(f"[WARN] Watermark logo not found: {logo_path}")
            return

        self._log_watermark_original = pm

        # 2) Create an overlay label inside the QTextEdit viewport
        self._log_watermark_label = QtWidgets.QLabel(self.log.viewport())
        self._log_watermark_label.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._log_watermark_label.setStyleSheet("background: transparent;")
        self._log_watermark_label.show()

        # 3) Set opacity
        eff = QtWidgets.QGraphicsOpacityEffect(self._log_watermark_label)
        eff.setOpacity(0.06 if CURRENT_THEME == "light" else 0.03)  # fainter on dark
        self._log_watermark_label.setGraphicsEffect(eff)

        # 4) Keep it updated when the viewport resizes
        self.log.viewport().installEventFilter(self)
        self._update_log_watermark()

    def _update_log_watermark(self) -> None:
        if not hasattr(self, "_log_watermark_label"):
            return
        if not hasattr(self, "_log_watermark_original"):
            return

        vp = self.log.viewport()
        vw, vh = vp.width(), vp.height()
        if vw <= 0 or vh <= 0:
            return

        # Scale relative to the log box size
        target_w = int(vw * 1)  # tweak: 0.40 to 0.70
        target_h = int(vh * 1)

        scaled = self._log_watermark_original.scaled(
            target_w,
            target_h,
            QtCore.Qt.AspectRatioMode.KeepAspectRatio,
            QtCore.Qt.TransformationMode.SmoothTransformation,
        )

        self._log_watermark_label.setPixmap(scaled)
        self._log_watermark_label.resize(scaled.size())

        # Position: top-right with padding
        pad = 10
        x = max(pad, vw - scaled.width() - pad)
        y = max(pad, vh - scaled.height() - pad)
        self._log_watermark_label.move(x, y)

        # Ensure it stays visually on top
        self._log_watermark_label.raise_()

    def eventFilter(self, obj, event):
        if obj == self.log.viewport():
            if event.type() == QtCore.QEvent.Type.Resize:
                self._update_log_watermark()
            elif event.type() == QtCore.QEvent.Type.Show:
                self._update_log_watermark()
        return super().eventFilter(obj, event)


    # -------------------------
    # Core helpers
    # -------------------------

    def _append_log(self, text: str) -> None:
        self._assert_gui_thread()
        self.log.append(text)

    def _safe_call(self, label: str, fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            self._append_log(f"[ERROR] {label}: {e}")
            self._append_log(traceback.format_exc())
            QtWidgets.QMessageBox.critical(self, "Error", f"{label}\n\n{e}")
            return None

    def _init_assists(self):
        created = False
        if self.assists is None:
            self.assists = ConfigAssists()
            created = True
            # Keep the package list in step with assets/test_packages.json,
            # so new packages show up without re-running first-time setup.
            try:
                self.assists.db.create_test_package_table()
                self.assists.db.load_test_packages_from_dict()
            except Exception as e:
                self._append_log(f"[WARN] Could not sync test packages: {e}")
        self._refresh_db_path_label()
        self._refresh_account_panel()
        # self._refresh_profiles_table()
        if created:
            self._append_log("[OK] ConfigAssists initialized.")

    def _db(self) -> RTVSDB:
        if not self.assists:
            raise RuntimeError("ConfigAssists not initialized.")
        return self.assists.db

    def _reopen_db_connection(self):
        """
        Re-open DB connection to reflect external edits done while controller is running.
        Useful when rows are changed/deleted from an external SQLite editor.
        """
        if not self.assists:
            self._init_assists()
            return
        old_db = self.assists.db
        db_path = getattr(old_db, "db_path", None)
        if db_path is None:
            return
        try:
            old_db.close()
        except Exception:
            pass
        self.assists.db = RTVSDB(db_path)

    # -------------------------
    # Setup tab
    # -------------------------

    def _go(self, page: QtWidgets.QWidget) -> None:
        """Open a page, as if it was clicked in the sidebar."""
        self.nav.setCurrentRow(self.pages.indexOf(page))

    def _build_setup_tab(self):
        """Home page: is everything ready to test, plus setup actions and the activity log."""
        self.home_page, layout = ui_page(max_width=1100)
        layout.addWidget(ui_page_header("Home", "Check that everything below is ready, then go to Run a test."))

        card, lay = ui_card("Ready to test?")
        lay.setSpacing(0)
        self._home_rows: dict[str, tuple[QtWidgets.QLabel, QtWidgets.QLabel, QtWidgets.QPushButton]] = {}

        def add_row(key: str, title: str, button_text: str, action) -> QtWidgets.QLabel:
            if self._home_rows:
                lay.addWidget(ui_divider())
            row = QtWidgets.QHBoxLayout()
            row.setContentsMargins(0, 14, 0, 14)
            row.setSpacing(18)
            text = QtWidgets.QVBoxLayout()
            text.setSpacing(3)
            text.addWidget(ui_label(title, "rowTitle"))
            detail = ElidedLabel("", "muted")
            text.addWidget(detail)
            pill = ui_label("…")
            pill.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
            pill.setMinimumWidth(170)
            ui_set_pill(pill, "info", "Checking")
            btn = QtWidgets.QPushButton(button_text)
            btn.setMinimumWidth(240)
            btn.clicked.connect(action)
            row.addLayout(text, 1)
            row.addWidget(pill, 0, QtCore.Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(btn, 0, QtCore.Qt.AlignmentFlag.AlignVCenter)
            lay.addLayout(row)
            self._home_rows[key] = (pill, detail, btn)
            return detail

        add_row("account", "Tester account", "Edit account…",
                lambda: self._safe_call("Account", self._on_account_chip_clicked))
        self.db_path_label = add_row("database", "Database", "Run first-time setup again",
                                     lambda: self._safe_call("First Time Setup", self._run_setup))
        self.db_path_label.setText("(unknown)")
        self.db_path_label.setWordWrap(False)
        self.db_path_label.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        add_row("customers", "Customer list", "Load another customer file…",
                lambda: self._safe_call("Reload customers JSON", self._reload_customers_json))
        add_row("profiles", "Chrome profiles", "Open Chrome profiles", lambda: self._go(self.chrome_tab))
        layout.addWidget(card)

        card, lay = ui_card()
        row = QtWidgets.QHBoxLayout()
        text = QtWidgets.QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(ui_label("Sample files and logos (assets folder)", "rowTitle"))
        self.assets_dir_label = ui_label("(unknown)", "muted", wrap=True)
        self.assets_dir_label.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        text.addWidget(self.assets_dir_label)
        row.addLayout(text, 1)
        self.btn_open_assets = QtWidgets.QPushButton("Open folder")
        self.btn_open_assets.clicked.connect(lambda: self._safe_call("Open assets folder", self._open_assets_folder))
        row.addWidget(self.btn_open_assets, 0, QtCore.Qt.AlignmentFlag.AlignTop)
        lay.addLayout(row)
        layout.addWidget(card)

        card, lay = ui_card("Activity log")
        lay.addWidget(self.log)
        layout.addWidget(card, 1)

    def _refresh_home_status(self):
        """Update the 'Ready to test?' rows on Home from the account, database and Chrome profiles."""
        if not hasattr(self, "_home_rows"):
            return
        username = (os.environ.get("CS2_RTVS_User") or "").strip()
        pill, detail, btn = self._home_rows["account"]
        if username:
            ui_set_pill(pill, "ok", "Ready")
            detail.setText(f"Tests sign in to Cozeva as {username}.")
            btn.setText("Edit account…")
        else:
            ui_set_pill(pill, "warn", "Needs attention")
            detail.setText("No tester account yet. Log in so the tests can sign in to Cozeva.")
            btn.setText("Log in…")

        if not self.assists:
            ui_set_pill(self._home_rows["database"][0], "bad", "Not ready")
            return
        ui_set_pill(self._home_rows["database"][0], "ok", "Ready")

        pill, detail, _ = self._home_rows["customers"]
        try:
            count = int(self._db().get_total_customers_count() or 0)
        except Exception as e:
            count = 0
            self._append_log(f"[WARN] Could not count customers: {e}")
        if count:
            ui_set_pill(pill, "ok", "Ready")
            detail.setText(f"{ui_plural(count, 'customer')} in the list.")
        else:
            ui_set_pill(pill, "warn", "Needs attention")
            detail.setText("No customers yet. Run first-time setup or load a customer file.")

        pill, detail, _ = self._home_rows["profiles"]
        try:
            profiles = self._query_profiles()
        except Exception as e:
            profiles = []
            self._append_log(f"[WARN] Could not read Chrome profiles: {e}")
        # Status for the environment chosen on Run Tests
        env = self._run_tests_env()
        label = env_short_label(env)
        try:
            env_mfa = self._query_profile_env_mfa()
        except Exception as e:
            env_mfa = {}
            self._append_log(f"[WARN] Could not read per-environment MFA: {e}")
        statuses = [env_mfa_status(env_mfa.get(p.profile_name, {}).get(env)) for p in profiles]
        ready = statuses.count("ok")
        at_risk = statuses.count("expiring")
        if not profiles:
            ui_set_pill(pill, "warn", "Needs attention")
            detail.setText("No Chrome profiles yet. Log in to create them.")
        elif not ready and not at_risk:
            ui_set_pill(pill, "bad", "Needs attention")
            detail.setText(f"No profile has MFA set up for {label}. Set it up on the Chrome profiles page.")
        elif at_risk and not ready:
            ui_set_pill(pill, "warn", "Check soon")
            detail.setText(f"MFA expires soon on {ui_plural(at_risk, 'profile')} for {label}. "
                           "Set it up again before your next run.")
        else:
            ui_set_pill(pill, "ok", "Ready")
            extra = f" MFA expires soon on {at_risk}." if at_risk else ""
            detail.setText(f"{ui_plural(ready, 'profile')} ready for {label}.{extra}")

    def _refresh_db_path_label(self):
        if not self.assists:
            return
        db = self._db()
        db_path = getattr(db, "db_path", None)
        assets_dir = getattr(db, "ASSETS_DIR", None)
        self.db_path_label.setText(str(db_path) if db_path else "(missing db_path on RTVSDB)")
        self.assets_dir_label.setText(str(assets_dir) if assets_dir else "(missing ASSETS_DIR on RTVSDB)")

    def _run_setup(self):
        """Run/re-run setup without touching tester login credentials."""
        self._init_assists()
        self.assists.create_first_time_setup()
        self._append_log("[OK] First-time setup executed.")

        # Refresh visible UI backed by setup-created/refreshed tables.
        self._refresh_account_panel()
        self._refresh_profiles_table()

        if hasattr(self, "customer_name_combo"):
            current_customer = self.customer_name_combo.currentText()
            self.customer_name_combo.blockSignals(True)
            self.customer_name_combo.clear()
            self.customer_name_combo.addItems(sorted(self._db().get_customer_names_list()))
            if current_customer:
                idx = self.customer_name_combo.findText(current_customer)
                if idx >= 0:
                    self.customer_name_combo.setCurrentIndex(idx)
            self.customer_name_combo.blockSignals(False)

    def _refresh_account_panel(self, *, reload_from_disk: bool = False):
        if not self.assists:
            return
        if reload_from_disk:
            self._reopen_db_connection()
        ConfigAssists.load_cs2_credentials_into_environ()
        db = self._db()
        username = (os.environ.get("CS2_RTVS_User") or "").strip()
        if username:
            db.initialize_chrome_profiles_for_tester(username, profile_count=10)
            self.account_name_label.setText(username)
            self.account_avatar.setPixmap(ui_avatar(username))
            self.btn_account_chip.setText("Edit account…")
            self.btn_account_chip.setToolTip("Update tester account")
        else:
            self.account_name_label.setText("Not signed in")
            self.account_avatar.setPixmap(ui_avatar(""))
            self.btn_account_chip.setText("Log in…")
            self.btn_account_chip.setToolTip("No tester account found. Click to log in")
        self.account_avatar.setToolTip(self.account_name_label.text())  # the name is hidden when the sidebar is compact
        self._refresh_home_status()

    def _on_account_chip_clicked(self):
        self._init_assists()
        ConfigAssists.load_cs2_credentials_into_environ()
        username = (os.environ.get("CS2_RTVS_User") or "").strip()
        if not username:
            self._login_account()
            return
        self._update_account()

    def _login_account(self):
        """Create tester login/account data without running first-time setup."""
        db = self._db()
        dlg = FirstTimeSetupTesterDialog(
            self,
            title="Tester Login",
            action_label="Save login",
        )
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            self._append_log("[INFO] Login cancelled.")
            return

        username, password, email, reason, signature = dlg.tester_values()

        if db.tester_signature_exists(signature):
            QtWidgets.QMessageBox.warning(
                self,
                "Duplicate signature",
                f"Signature '{signature}' already exists in tester_info. Use a different signature.",
            )
            return

        self.assists.save_tester_account(
            username=username,
            password=password,
            email=email,
            reason_for_login=reason,
            signature=signature,
        )
        self._append_log(f"[OK] Tester login saved for: {username}")
        self._refresh_account_panel(reload_from_disk=True)
        self._refresh_profiles_table()

    def _update_account(self):
        db = self._db()
        ConfigAssists.load_cs2_credentials_into_environ()
        row = db.fetch_tester_account() or {}
        username = (os.environ.get("CS2_RTVS_User") or "").strip()
        password = os.environ.get("CS2_RTVS_Password") or ""
        dlg = FirstTimeSetupTesterDialog(
            self,
            title=f"Update account — {username or 'tester'}",
            action_label="Update account",
            username_readonly=bool(username),
            initial_username=username,
            initial_password=password,
            initial_email=str(row.get("email", "")),
            initial_reason=str(row.get("reason_for_login", "")),
            initial_signature=str(row.get("signature", "")),
        )
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        new_user, new_password, email, reason, signature = dlg.tester_values()
        exclude_id = int(row["id"]) if row.get("id") is not None else None
        if db.tester_signature_exists(signature, exclude_id=exclude_id):
            QtWidgets.QMessageBox.warning(
                self,
                "Duplicate signature",
                f"Signature '{signature}' already exists in tester_info. Use a different signature.",
            )
            return
        ok = db.update_tester_info(
            email=email,
            reason_for_login=reason,
            signature=signature,
        )
        ConfigAssists.ensure_cs2_credentials_env(new_user, new_password)
        if ok:
            self._append_log(f"[OK] Updated tester account meta for: {new_user or username}")
        else:
            self._append_log(f"[WARN] Could not update tester account meta: {new_user or username}")
        self._refresh_account_panel(reload_from_disk=True)

    def _reload_customers_json(self):
        self._init_assists()
        start_dir = str(getattr(self._db(), "ASSETS_DIR", Path.cwd()))
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Select customers JSON",
            start_dir,
            "JSON Files (*.json);;All Files (*)",
        )
        if not path:
            return

        # use filename only because your RTVSDB.load_customer_json_into_db expects json_path
        json_name = Path(path).name
        self._db().load_customer_json_into_db(json_path=path)
        self._append_log(f"[OK] Reloaded customers from {path}")
        self._refresh_home_status()

    def _open_assets_folder(self):
        self._init_assists()
        assets_dir = Path(getattr(self._db(), "ASSETS_DIR", Path.cwd()))
        url = QtCore.QUrl.fromLocalFile(str(assets_dir))
        QtGui.QDesktopServices.openUrl(url)

    # -------------------------
    # Chrome Profiles tab
    # -------------------------

    def _build_chrome_tab(self):
        self.chrome_tab, layout = ui_page(scroll=False)
        layout.addWidget(ui_page_header(
            "Chrome profiles",
            "Tests open Chrome with these saved profiles, so Cozeva doesn't ask for MFA at every login. "
            "MFA is remembered per environment: pick one to see which profiles are ready for it. "
            "Select a profile, then set its MFA up again before it expires."))

        top_row = QtWidgets.QHBoxLayout()
        top_row.setSpacing(8)

        top_row.addWidget(QtWidgets.QLabel("Environment"))
        self.profiles_env_combo = QtWidgets.QComboBox()
        self.profiles_env_combo.addItem("All environments", None)
        for value, text in MFA_ENVS:
            self.profiles_env_combo.addItem(text, value)
        # Start on the environment chosen on Run Tests
        run_form = getattr(self, "run_form", None)
        start_env = Config.mfa_env(run_form.env() if run_form is not None else "PROD")
        self.profiles_env_combo.setCurrentIndex(max(0, self.profiles_env_combo.findData(start_env)))
        self.profiles_env_combo.setToolTip("Show each profile's MFA status for this environment")
        self.profiles_env_combo.currentIndexChanged.connect(self._on_profiles_env_changed)
        top_row.addWidget(self.profiles_env_combo)

        self.btn_refresh_profiles = QtWidgets.QPushButton("Refresh")
        self.btn_refresh_profiles.clicked.connect(lambda: self._safe_call("Refresh profiles", self._refresh_profiles_table))
        top_row.addWidget(self.btn_refresh_profiles)

        # Labels name the environment chosen on Run Tests, e.g. "Set up MFA on Cert…"
        self.btn_configure_mfa = ui_primary("Set up MFA…")
        self.btn_configure_mfa.clicked.connect(lambda: self._safe_call("Configure MFA for selected profile", self._configure_mfa_for_selected_profile))
        top_row.addWidget(self.btn_configure_mfa)

        self.btn_mfa_now = QtWidgets.QPushButton("Mark MFA done")
        self.btn_mfa_now.clicked.connect(lambda: self._safe_call("Update MFA time now", self._stamp_mfa_now))
        top_row.addWidget(self.btn_mfa_now)

        if run_form is not None:
            run_form.env_group.buttonToggled.connect(lambda _b, checked: checked and self._on_run_env_changed())
        self._update_mfa_button_labels()

        top_row.addStretch(1)
        layout.addLayout(top_row)

        self.profiles_model = QtGui.QStandardItemModel(0, 6)
        self.profiles_model.setHorizontalHeaderLabels(["ID", "Profile", "Used by run", "Status", "Days left", "Last MFA"])

        self.profiles_view = ui_table(QtWidgets.QTableView())
        self.profiles_view.setModel(self.profiles_model)
        self.profiles_view.setSortingEnabled(False)
        self.profiles_view.setColumnHidden(0, True)
        self.profiles_view.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)

        layout.addWidget(self.profiles_view, 1)

    def _query_profiles(self) -> list[ChromeProfileRow]:
        db = self._db()
        ConfigAssists.load_cs2_credentials_into_environ()
        owner = (os.environ.get("CS2_RTVS_User") or "").strip() or None
        if owner:
            db.cursor.execute(
                """
                SELECT id, profile_name, currently_running, is_active, active_for_days, last_mfa_time
                FROM chrome_profiles
                WHERE owner_username = ?
                ORDER BY id ASC;
                """,
                (owner,),
            )
        else:
            db.cursor.execute(
                """
                SELECT id, profile_name, currently_running, is_active, active_for_days, last_mfa_time
                FROM chrome_profiles
                ORDER BY id ASC;
                """
            )
        rows = db.cursor.fetchall()
        out: list[ChromeProfileRow] = []
        for r in rows:
            out.append(
                ChromeProfileRow(
                    id=int(r[0]),
                    profile_name=str(r[1]),
                    currently_running=(None if r[2] is None else str(r[2])),
                    is_active=int(r[3]),
                    active_for_days=int(r[4]),
                    last_mfa_time=("" if r[5] is None else str(r[5])),
                )
            )
        return out

    def _query_profile_env_mfa(self) -> dict[str, dict[str, str]]:
        """{profile_name: {env: last_mfa_time}} for the logged-in tester's profiles."""
        owner = (os.environ.get("CS2_RTVS_User") or "").strip() or None
        return self._db().get_profile_env_mfa(owner_username=owner)

    def _run_tests_env(self) -> str:
        """Environment chosen on Run Tests (NOENV counts as PROD)."""
        run_form = getattr(self, "run_form", None)
        return Config.mfa_env(run_form.env() if run_form is not None else "PROD")

    def _mfa_action_env(self) -> str:
        """Environment the MFA buttons act on: the one picked in the Chrome profiles dropdown,
        or the Run Tests one when "All environments" is shown."""
        combo = getattr(self, "profiles_env_combo", None)
        picked = combo.currentData() if combo is not None else None
        return Config.mfa_env(picked) if picked else self._run_tests_env()

    def _on_profiles_env_changed(self, _index=None):
        """Chrome profiles dropdown changed: relabel the MFA buttons and reload the table."""
        self._update_mfa_button_labels()
        self._safe_call("Refresh profiles", self._refresh_profiles_table)

    def _on_run_env_changed(self):
        """Run Tests environment changed: relabel the MFA buttons and the Home profiles row."""
        self._update_mfa_button_labels()
        self._refresh_home_status()

    def _update_mfa_button_labels(self):
        env = self._mfa_action_env()
        label = env_short_label(env)
        host = Config.get_base_url(env).split("://", 1)[-1]
        if hasattr(self, "btn_configure_mfa"):
            self.btn_configure_mfa.setText(f"Set up MFA on {label}…")
            self.btn_configure_mfa.setToolTip(
                f"Sign the selected profile in at {host} and complete MFA. "
                "Uses the environment picked in the dropdown.")
        if hasattr(self, "btn_mfa_now"):
            self.btn_mfa_now.setText(f"Mark MFA done on {label}")
            self.btn_mfa_now.setToolTip(
                f"Record that MFA was just completed on {host} for the selected profile. "
                "Uses the environment picked in the dropdown.")

    @staticmethod
    def _env_mfa_cell(last_mfa_time: str | None) -> tuple[str, str, int | None]:
        """(status text, pill kind, days left) of one profile on one environment."""
        status_text, kind = ENV_MFA_STATUS[env_mfa_status(last_mfa_time)]
        age = env_mfa_age_days(last_mfa_time)
        days_left = None if age is None else max(0, int(MFA_EXPIRED_DAYS - age))
        return status_text, kind, days_left

    def _refresh_profiles_table(self):
        self._init_assists()
        self.assists.check_mfa_expiry_status()
        profiles = self._query_profiles()
        env_mfa = self._query_profile_env_mfa()
        view_env = self.profiles_env_combo.currentData() if hasattr(self, "profiles_env_combo") else "PROD"

        # Columns depend on the dropdown; ID (hidden) and Profile stay at 0 and 1 (_selected_profile_name)
        if view_env:
            headers = ["ID", "Profile", "Used by run", "Status", "Days left", "Last MFA"]
        else:
            headers = ["ID", "Profile"] + [env_short_label(v) for v, _ in MFA_ENVS]
        self.profiles_model.clear()
        self.profiles_model.setColumnCount(len(headers))
        self.profiles_model.setHorizontalHeaderLabels(headers)

        def styled(text: str, kind: str) -> QtGui.QStandardItem:
            item = QtGui.QStandardItem(text)
            item.setForeground(QtGui.QBrush(QtGui.QColor(PILL_COLORS[kind][1])))
            item.setIcon(ui_dot_icon(kind))
            return item

        for p in profiles:
            times = env_mfa.get(p.profile_name, {})
            items = [
                QtGui.QStandardItem(str(p.id)),
                QtGui.QStandardItem(p.profile_name),
            ]
            if view_env:
                last = times.get(view_env)
                status_text, kind, days_left = self._env_mfa_cell(last)
                if p.is_active == 1:
                    status_text, kind = PROFILE_STATUS[1]
                items += [
                    # "Used by run" only in the single-env view
                    QtGui.QStandardItem("" if p.currently_running is None else p.currently_running),
                    styled(status_text, kind),
                    QtGui.QStandardItem("" if days_left is None else str(days_left)),
                    QtGui.QStandardItem(utc_to_local_display(last or "")),
                ]
            else:
                for env, _text in MFA_ENVS:
                    last = times.get(env)
                    status_text, kind, days_left = self._env_mfa_cell(last)
                    if days_left is not None and kind != "bad":
                        status_text = f"{status_text} · {days_left}d left"
                    cell = styled(status_text, kind)
                    if last:
                        cell.setToolTip(f"Last MFA: {utc_to_local_display(last)}")
                    items.append(cell)

            # Bold the profile in use
            if p.is_active == 1:
                for item in items:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)

            self.profiles_model.appendRow(items)

        self.profiles_view.setColumnHidden(0, True)
        ui_fit_columns(self.profiles_view, 380)
        shown = env_short_label(view_env) if view_env else "all environments"
        self._append_log(f"[OK] Loaded {len(profiles)} chrome profiles ({shown}).")
        self._refresh_home_status()

    def _on_tab_changed(self, index):
        """A sidebar page was picked: show it and refresh what it shows."""
        self.pages.setCurrentIndex(index)
        page = self.pages.widget(index)
        if page is self.chrome_tab:
            self._safe_call("Refresh profiles", self._refresh_profiles_table)
        elif page is self.run_page:
            self._safe_call("Reload lists", self.run_form.reload_lists)
        elif page is self.home_page:
            self._refresh_home_status()

    def _selected_profile_name(self) -> str | None:
        idxs = self.profiles_view.selectionModel().selectedRows()
        if not idxs:
            return None
        row = idxs[0].row()
        return self.profiles_model.item(row, 1).text()

    def _configure_mfa_for_selected_profile(self):
        name = self._selected_profile_name()
        if not name:
            QtWidgets.QMessageBox.information(self, "Select a row", "Select a profile row first.")
            return
        # MFA is per site: use the environment picked in the dropdown (Run Tests one for "All environments")
        env = self._mfa_action_env()
        label = env_short_label(env)
        host = Config.get_base_url(env).split("://", 1)[-1]
        box = QtWidgets.QMessageBox(self)
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setWindowTitle(f"Set up MFA on {label}")
        box.setText(f"Set up MFA on {label} for {name}?")
        box.setInformativeText(
            f"This will delete all cookies for {label} ({host}) in this Chrome profile, "
            f"so it is signed out there. Other environments are not affected.\n\n"
            "Do you want to proceed?")
        box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No)
        box.setDefaultButton(QtWidgets.QMessageBox.StandardButton.No)
        if box.exec() != QtWidgets.QMessageBox.StandardButton.Yes:
            self._append_log(f"[INFO] MFA setup on {label} cancelled for: {name}")
            return
        mfa_config.CONFIGURE_MFA(name, env)
        self._append_log(f"[OK] Configured MFA for: {name} ({env})")
        self._refresh_profiles_table()

    def _set_selected_profile_active(self):
        name = self._selected_profile_name()
        if not name:
            QtWidgets.QMessageBox.information(self, "Select a row", "Select a profile row first.")
            return
        self.assists.set_profile_active(name)
        self._append_log(f"[OK] Set active: {name}")
        self._refresh_profiles_table()

    def _set_selected_profile_inactive(self):
        name = self._selected_profile_name()
        if not name:
            QtWidgets.QMessageBox.information(self, "Select a row", "Select a profile row first.")
            return
        self.assists.set_profile_inactive(name)
        self._append_log(f"[OK] Set inactive: {name}")
        self._refresh_profiles_table()

    def _stamp_mfa_now(self):
        name = self._selected_profile_name()
        if not name:
            QtWidgets.QMessageBox.information(self, "Select a row", "Select a profile row first.")
            return

        env = self._mfa_action_env()
        self._db().set_profile_env_mfa_time(name, env=env)
        self._append_log(f"[OK] MFA stamped (NOW) on {env} for: {name}")
        self._refresh_profiles_table()

    def _stamp_mfa_custom(self):
        name = self._selected_profile_name()
        if not name:
            QtWidgets.QMessageBox.information(self, "Select a row", "Select a profile row first.")
            return

        ts = self.mfa_custom_input.text().strip()
        if not ts:
            QtWidgets.QMessageBox.information(self, "Missing timestamp", "Enter a custom timestamp first.")
            return

        # Parameterized update for safety
        db = self._db()
        with db.connection:
            db.cursor.execute(
                "UPDATE chrome_profiles SET last_mfa_time = ? WHERE profile_name = ?;",
                (ts, name),
            )
        self._append_log(f"[OK] MFA stamped (custom) for: {name} -> {ts}")
        self._refresh_profiles_table()

    def _fetch_first_inactive(self):
        self._init_assists()
        name = self.assists.fetch_first_inactive_profile()
        if not name:
            QtWidgets.QMessageBox.information(self, "No inactive profiles", "All profiles appear active.")
            self._append_log("[INFO] No inactive profile found.")
            return
        self._append_log(f"[OK] Fetched and activated first inactive: {name}")
        self._refresh_profiles_table()

    # -------------------------
    # Customers tab
    # -------------------------

    def _build_customers_tab(self):
        db = self._db()
        self.customers_page, layout = ui_page(max_width=1000, scroll=False)
        layout.addWidget(ui_page_header(
            "Customer accounts",
            "The Cozeva username each test logs in with, for each customer and role. "
            "Double-click a username to change it, then save."))

        top = QtWidgets.QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(ui_label("Customer"))
        self.customer_name_combo = QtWidgets.QComboBox()
        self.customer_name_combo.setEditable(False)
        # Grows with the window up to 400px, shrinks to 220px on narrow windows
        self.customer_name_combo.setSizeAdjustPolicy(
            QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.customer_name_combo.setMinimumContentsLength(20)
        self.customer_name_combo.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self.customer_name_combo.setMinimumWidth(220)
        self.customer_name_combo.setMaximumWidth(400)
        self.customer_name_combo.addItems(sorted(db.get_customer_names_list()))
        top.addWidget(self.customer_name_combo, 2)

        self.btn_load_customer = QtWidgets.QPushButton("Show accounts")
        self.btn_load_customer.clicked.connect(lambda: self._safe_call("Load customer", self._load_customer))
        top.addWidget(self.btn_load_customer)

        self.total_client_count = ui_label(f"{ui_plural(int(db.get_total_customers_count() or 0), 'customer')} in the list", "muted")
        top.addWidget(self.total_client_count)

        top.addStretch(1)
        layout.addLayout(top)

        self.roles_table = QtWidgets.QTableWidget(0, 2)
        self.roles_table.setHorizontalHeaderLabels(["Role", "Username"])
        ui_table(self.roles_table)
        self.roles_table.horizontalHeader().resizeSection(0, 360)
        self.roles_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.DoubleClicked | QtWidgets.QAbstractItemView.EditTrigger.SelectedClicked)
        layout.addWidget(self.roles_table, 1)

        btns = QtWidgets.QHBoxLayout()
        btns.setSpacing(8)
        self.btn_update_selected_role = QtWidgets.QPushButton("Save selected row")
        self.btn_update_selected_role.clicked.connect(lambda: self._safe_call("Update selected role", self._update_selected_role))
        btns.addWidget(self.btn_update_selected_role)

        self.btn_update_all_roles = ui_primary("Save all rows")
        self.btn_update_all_roles.clicked.connect(lambda: self._safe_call("Update all roles", self._update_all_roles))
        btns.addWidget(self.btn_update_all_roles)

        btns.addStretch(1)
        layout.addLayout(btns)

    def _load_customer(self):
        self._init_assists()
        db = self._db()
        name = self.customer_name_combo.currentText()
        customer_id = db.get_customer_id_from_name(name)



        role_dict = self.assists.get_role_dict_for_customer_id(customer_id)
        self.roles_table.setRowCount(0)

        for role, username in role_dict.items():
            r = self.roles_table.rowCount()
            self.roles_table.insertRow(r)

            role_item = QtWidgets.QTableWidgetItem(str(role))
            role_item.setFlags(role_item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
            self.roles_table.setItem(r, 0, role_item)

            user_item = QtWidgets.QTableWidgetItem("" if username is None else str(username))
            self.roles_table.setItem(r, 1, user_item)

        self._append_log(f"[OK] Loaded {len(role_dict)} roles for customer_id={customer_id}")

    def _selected_role_row(self) -> int | None:
        sel = self.roles_table.selectionModel().selectedRows()
        if not sel:
            return None
        return sel[0].row()

    def _update_selected_role(self):
        self._init_assists()
        db = self._db()
        name = self.customer_name_combo.currentText()
        customer_id = db.get_customer_id_from_name(name)
        row = self._selected_role_row()
        if row is None:
            QtWidgets.QMessageBox.information(self, "Select a row", "Select a role row first.")
            return

        role = self.roles_table.item(row, 0).text()
        username = self.roles_table.item(row, 1).text().strip()

        self.assists.update_username_for_role(customer_id, role, username)
        self._append_log(f"[OK] Updated username for customer_id={customer_id}, role={role} -> {username}")

    def _update_all_roles(self):
        self._init_assists()
        db = self._db()
        name = self.customer_name_combo.currentText()
        customer_id = db.get_customer_id_from_name(name)

        n = self.roles_table.rowCount()
        if n == 0:
            QtWidgets.QMessageBox.information(self, "No data", "Load a customer first.")
            return

        for row in range(n):
            role = self.roles_table.item(row, 0).text()
            username = self.roles_table.item(row, 1).text().strip()
            self.assists.update_username_for_role(customer_id, role, username)

        self._append_log(f"[OK] Updated all {n} roles for customer_id={customer_id}")

    # -------------------------
    # Tests tab
    # -------------------------

    def _assert_gui_thread(self):
        app = QtWidgets.QApplication.instance()
        if app and QtCore.QThread.currentThread() != app.thread():
            raise RuntimeError("UI touched from non-GUI thread")

    def _build_run_page(self):
        """Run a test page (was the Start New Test dialog)."""
        self.run_page, layout = ui_page(max_width=1100)
        self.run_form = RunTestForm(self, self._db)
        self.run_form.start_btn.clicked.connect(lambda: self._safe_call("Start test", self._start_run_from_form))
        layout.addWidget(self.run_form)

    def _start_run_from_form(self):
        try:
            cfg = self.run_form.get_config()
        except ValueError as e:
            QtWidgets.QMessageBox.warning(self, "Can't start the test yet", str(e))
            return
        self._launch_run_from_config(cfg)
        self._go(self.results_page)

    def _build_tests_tab(self):
        """Results page: test runs and the steps of the selected run."""
        self.results_page, layout = ui_page(scroll=False)

        top_row = QtWidgets.QHBoxLayout()
        top_row.setSpacing(8)
        top_row.addWidget(ui_page_header(
            "Results", "Every test run, newest first. Click a run to see its steps and open its report."), 1)

        self.btn_tests_refresh = QtWidgets.QPushButton("Refresh")
        self.btn_tests_refresh.clicked.connect(lambda: self._safe_call("Refresh tests", self._refresh_tests_views))
        top_row.addWidget(self.btn_tests_refresh, 0, QtCore.Qt.AlignmentFlag.AlignBottom)

        self.btn_start_new_test = ui_primary("Run a test")
        self.btn_start_new_test.clicked.connect(lambda: self._go(self.run_page))
        top_row.addWidget(self.btn_start_new_test, 0, QtCore.Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(top_row)

        # Runs table (test_runs)
        self.runs_model = QtGui.QStandardItemModel(0, 8)
        self.runs_model.setHorizontalHeaderLabels([
            "Run", "Result", "Failed steps", "Type", "Environment", "Package", "Last update", "Latest message"
        ])

        self.runs_view = ui_table(QtWidgets.QTableView())
        self.runs_view.setModel(self.runs_model)
        self.runs_view.setSortingEnabled(False)
        self.runs_view.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)

        # Steps (test_logs) of the selected run
        steps_card, steps_lay = ui_card()
        head = QtWidgets.QHBoxLayout()
        head.setSpacing(8)
        self.steps_title = ui_label("Steps of the selected run", "sectionTitle")
        head.addWidget(self.steps_title, 1)

        self.btn_export_reports_html = QtWidgets.QPushButton("Open HTML report")
        self.btn_export_reports_html.clicked.connect(lambda: self._safe_call("Export reports HTML", self._export_reports_html_for_selected_run))
        head.addWidget(self.btn_export_reports_html)

        self.btn_export_reports_csv = QtWidgets.QPushButton("Export to Excel")
        self.btn_export_reports_csv.clicked.connect(lambda: self._safe_call("Export reports Excel", self._export_reports_xlsx_for_selected_run))
        head.addWidget(self.btn_export_reports_csv)
        steps_lay.addLayout(head)

        self.logs_model = QtGui.QStandardItemModel(0, 6)
        self.logs_model.setHorizontalHeaderLabels([
            "Time", "Kind", "Result", "Test", "Message", "Lane"
        ])

        self.logs_view = ui_table(QtWidgets.QTableView())
        self.logs_view.setModel(self.logs_model)
        self.logs_view.setSortingEnabled(False)
        self.logs_view.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        steps_lay.addWidget(self.logs_view, 1)

        split = QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical)
        split.setChildrenCollapsible(False)
        split.addWidget(self.runs_view)
        split.addWidget(steps_card)
        split.setSizes([380, 420])
        layout.addWidget(split, 1)

        # When selection changes, refresh logs
        self.runs_view.selectionModel().selectionChanged.connect(
            lambda *_: self._safe_call("Refresh run logs", self._refresh_logs_for_selected_run)
        )

        # initial load (safe)
        self._safe_call("Initial tests refresh", self._refresh_tests_views)

    def _query_runs(self, limit: int = 200) -> list[TestRunRow]:
        db = self._db()
        cursor = db.connection.cursor()
        cursor.execute(
            f"""
            SELECT
                run_id, category, env, test_package, browsers,
                COALESCE(clients,''), COALESCE(user_roles,''), threads, multiprocessing,
                started_at, ended_at, status, failed_cases,
                last_update_at, last_update_message
            FROM test_runs
            ORDER BY started_at DESC
            LIMIT {int(limit)};
            """
        )
        rows = cursor.fetchall()
        out: list[TestRunRow] = []
        for r in rows:
            out.append(TestRunRow(
                run_id=str(r[0]),
                category=str(r[1]),
                env=str(r[2]),
                test_package=str(r[3]),
                browsers=str(r[4]),
                clients=str(r[5]),
                user_roles=str(r[6]),
                threads=int(r[7]),
                multiprocessing=int(r[8]),
                started_at=str(r[9]),
                ended_at=(None if r[10] is None else str(r[10])),
                status=str(r[11]),
                failed_cases=int(r[12]),
                last_update_at=(None if r[13] is None else str(r[13])),
                last_update_message=(None if r[14] is None else str(r[14])),
            ))
        return out

    def _query_logs(self, run_id: str, limit: int = 200) -> list[TestLogRow]:
        db = self._db()
        cursor = db.connection.cursor()

        cursor.execute(
            f"""
            SELECT timestamp, type, status, test_name, message, worker, pid, current_url
            FROM test_logs
            WHERE run_id = ?
            ORDER BY id DESC
            LIMIT {int(limit)};
            """,
            (run_id,),
        )
        rows = cursor.fetchall()
        out: list[TestLogRow] = []
        for r in rows:
            out.append(TestLogRow(
                timestamp=("" if r[0] is None else str(r[0])),
                type=str(r[1]),
                status=str(r[2]),
                test_name=(None if r[3] is None else str(r[3])),
                message=(None if r[4] is None else str(r[4])),
                worker=(None if r[5] is None else str(r[5])),
                pid=(None if r[6] is None else int(r[6])),
                current_url=(None if r[7] is None else str(r[7])),
            ))
        return out

    def _refresh_tests_views(self):
        self._assert_gui_thread()
        self._init_assists()
        self._refresh_runs_table()
        self._refresh_logs_for_selected_run()

    def _refresh_runs_table(self):
        self._assert_gui_thread()
        runs = self._query_runs()

        # keep currently selected run_id if possible
        selected = self._selected_run_id()

        self.runs_model.removeRows(0, self.runs_model.rowCount())
        for r in runs:
            status_text, kind = r.status, RUN_STATUS_COLOR.get(r.status, "info")
            items = [
                QtGui.QStandardItem(r.run_id),
                QtGui.QStandardItem(status_text),
                QtGui.QStandardItem(str(r.failed_cases)),
                QtGui.QStandardItem(dict(CATEGORY_OPTIONS).get(r.category, r.category)),
                QtGui.QStandardItem(dict(ENV_OPTIONS).get(r.env, r.env)),
                QtGui.QStandardItem(r.test_package),
                QtGui.QStandardItem("" if r.last_update_at is None else utc_to_local_display(r.last_update_at)),
                QtGui.QStandardItem("" if r.last_update_message is None else r.last_update_message),
            ]

            items[1].setForeground(QtGui.QBrush(QtGui.QColor(PILL_COLORS[kind][1])))
            items[1].setIcon(ui_dot_icon(kind))
            items[0].setToolTip(r.run_id)
            items[7].setToolTip(items[7].text())

            self.runs_model.appendRow(items)

        # reselect
        if selected:
            for row in range(self.runs_model.rowCount()):
                if self.runs_model.item(row, 0).text() == selected:
                    self.runs_view.selectRow(row)
                    break

        ui_fit_columns(self.runs_view, 380)
        self._append_log(f"[OK] Loaded {len(runs)} runs from test_runs.")

    def _selected_run_id(self) -> str | None:
        idxs = self.runs_view.selectionModel().selectedRows()
        if not idxs:
            return None
        row = idxs[0].row()
        return self.runs_model.item(row, 0).text()

    def _refresh_logs_for_selected_run(self):
        self._assert_gui_thread()
        run_id = self._selected_run_id()
        self.logs_model.removeRows(0, self.logs_model.rowCount())
        self.steps_title.setText(f"Steps of {run_id}" if run_id else "Steps of the selected run")
        if not run_id:
            return

        logs = self._query_logs(run_id)

        for l in reversed(logs):  # show oldest at top
            items = [
                QtGui.QStandardItem(utc_to_local_display(l.timestamp)),
                QtGui.QStandardItem(LOG_TYPE_DISPLAY.get(l.type, l.type)),
                QtGui.QStandardItem(l.status),
                QtGui.QStandardItem("" if l.test_name is None else l.test_name),
                QtGui.QStandardItem("" if l.message is None else l.message),
                QtGui.QStandardItem("" if l.worker is None else l.worker),
            ]
            self.logs_model.appendRow(items)
        ui_fit_columns(self.logs_view, 520)

    def _export_reports_xlsx_for_selected_run(self):

        run_id = self._selected_run_id()

        if not run_id:
            QtWidgets.QMessageBox.information(
                self,
                "No run selected",
                "Please select a test run first."
            )
            return

        try:
            # Create reports directory
            reports_dir = Path(
                os.getenv("LOCALAPPDATA", r"C:\Users\Public\AppData\Local")
            ) / "RTVS2" / "reports" / run_id

            reports_dir.mkdir(parents=True, exist_ok=True)

            # Initialize generator
            template_dir = Path(__file__).parent / "template"  # required for consistency

            generator = ReportGenerator(
                db=self._db(),
                log_fn=self._append_log,
                template_dir=template_dir
            )

            # Generate XLSX
            generator.generate_xlsx(
                run_id=run_id,
                output_dir=reports_dir
            )
            # Open the destination folder
            QtGui.QDesktopServices.openUrl(
                QtCore.QUrl.fromLocalFile(str(reports_dir.resolve()))
            )

            QtWidgets.QMessageBox.information(
                self,
                "Export Complete",
                f"Reports exported to {reports_dir}"
            )

            self._append_log(
                f"[OK] XLSX reports exported for run_id={run_id} to {reports_dir}"
            )

        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Error", str(e))
            self._append_log(f"[ERROR] XLSX export failed: {e}")

    def _export_reports_html_for_selected_run(self):
        run_id = self._selected_run_id()

        if not run_id:
            QtWidgets.QMessageBox.information(self, "No run selected", "Please select a test run first.")
            return

        try:
            reports_dir = Path(os.getenv("LOCALAPPDATA", r"C:\Users\Public\AppData\Local")) \
                          / "RTVS2" / "reports" / run_id
            reports_dir.mkdir(parents=True, exist_ok=True)

            template_dir = Path(__file__).parent / "template"
            icon_path = Config.RTVS_ASSETS_DIR / "CombinedCo_RTVS2_logo_cropped_textless.png"

            generator = ReportGenerator(
                db=self._db(),
                log_fn=self._append_log,
                template_dir=template_dir
            )

            output_path = generator.generate_html(
                run_id=run_id,
                output_dir=reports_dir,
                icon_path=icon_path,
                theme=CURRENT_THEME,
                operator=os.environ.get("CS2_RTVS_User"),
            )

            webbrowser.open(str(output_path))

            QtWidgets.QMessageBox.information(
                self,
                "Report Generated",
                f"Reports generated at {reports_dir}"
            )

        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Error", str(e))
        reports_dir = Path(os.getenv("LOCALAPPDATA", r"C:\Users\Public\AppData\Local")) / "RTVS2" / "reports" / run_id
        reports_dir.mkdir(parents=True, exist_ok=True)

        header = ["Timestamp", "Type", "Test Case ID", "Test Name", "Message", "Status", "Time Taken", "Comments", "Current URL"]
        header_font = Font(bold=True)

        def _sanitize_sheet_name(name: str) -> str:
            # Excel rules: max 31 chars, no : \ / ? * [ ]
            name = (name or "").strip()
            if not name:
                name = "NO_TEST_NAME"
            name = re.sub(r"[:\\/?*\[\]]", "_", name)
            name = re.sub(r"\s+", " ", name).strip()
            return name[:31] if len(name) > 31 else name

        def _unique_sheet_title(wb: Workbook, base: str) -> str:
            base = _sanitize_sheet_name(base)
            if base not in wb.sheetnames:
                return base
            # add suffixes, keeping within 31 chars
            i = 2
            while True:
                suffix = f"_{i}"
                trimmed = base[: (31 - len(suffix))] if len(base) + len(suffix) > 31 else base
                candidate = f"{trimmed}{suffix}"
                if candidate not in wb.sheetnames:
                    return candidate
                i += 1

        # for client in clients:
        #     for role in roles:
        #         for browser in browsers:
        #             xlsx_file = reports_dir / f"report_{client}_{role}_{browser}.xlsx"
        #
        #             cursor.execute(
        #                 """
        #                 SELECT timestamp, type, test_case_id, test_name, message, status, time_taken_ms, comment, current_url
        #                 FROM test_logs tl
        #                 WHERE tl.run_id = ?
        #                   AND tl.client_id = ?
        #                   AND tl.user_role = ?
        #                   AND tl.browser = ?
        #                   AND tl.type IN ('test_case', 'heartbeat', 'update')
        #                 ORDER BY id ASC;
        #                 """,
        #                 (run_id, client, role, browser),
        #             )
        #             logs = cursor.fetchall()
        #
        #             wb = Workbook()
        #             # Remove the default empty sheet
        #             default_sheet = wb.active
        #             wb.remove(default_sheet)
        #
        #             sheets = {}  # map raw tab key -> worksheet
        #
        #             if not logs:
        #                 # still write an empty workbook with a single sheet so user knows it ran
        #                 ws = wb.create_sheet("NO_DATA")
        #                 for c, h in enumerate(header, start=1):
        #                     cell = ws.cell(row=1, column=c, value=h)
        #                     cell.font = header_font
        #             else:
        #                 for ts, typ, tci, test_name, msg, status, timetaken, comment, url in logs:
        #                     # Put heartbeats (and anything with missing test_name) into a dedicated tab
        #                     if typ == "heartbeat" or typ == "update":
        #                         tab_key = "HEARTBEAT"
        #                     else:
        #                         tab_key = str(test_name) if test_name is not None else "NO_TEST_NAME"
        #
        #                     if tab_key not in sheets:
        #                         title = _unique_sheet_title(wb, tab_key)
        #                         ws = wb.create_sheet(title)
        #                         sheets[tab_key] = ws
        #
        #                         # header row
        #                         for c, h in enumerate(header, start=1):
        #                             cell = ws.cell(row=1, column=c, value=h)
        #                             cell.font = header_font
        #
        #                     ws = sheets[tab_key]
        #                     ws.append([ts, typ, tci, test_name, msg, status, timetaken, comment, url])
        #
        #             wb.save(xlsx_file)
        #
        # QtWidgets.QMessageBox.information(self, "Export Complete", f"Reports exported to {reports_dir}.")
        # self._append_log(f"[OK] XLSX reports exported for run_id={run_id} to {reports_dir}")

    def _launch_run_from_config(self, cfg: dict):
        """
        1) Insert test_runs row
        2) Insert a controller log line
        3) Start worker thread to execute lanes
        """
        self._init_assists()

        # Create a fresh ConfigAssists just for run creation (keeps controller state clean)
        ca = ConfigAssists()

        rc = ca.get_run_configuration()
        rc.prefix = cfg["prefix"]
        rc.category = cfg["category"]
        rc.env = cfg["env"]
        rc.test_package = cfg["marker"]
        rc.test_package_desc = cfg.get("test_package_desc")
        rc.started_at = datetime.now().strftime("%Y%m%d_%H%M%S")

        clients: list[str] = cfg["clients"]
        roles: list[str] = cfg["roles"]
        browsers: list[str] = cfg["browsers"]

        # store selection summary in run row
        rc.clients = ",".join(clients)
        rc.user_roles = ",".join(roles)
        rc.browsers = ",".join(browsers)

        mp_clients = bool(cfg["mp_clients"])
        mp_roles = bool(cfg["mp_roles"])
        mp_browsers = bool(cfg["mp_browsers"])
        rc.multiprocessing = mp_clients or mp_roles or mp_browsers
        rc.threads = int(cfg["max_parallel_lanes"])

        ca.set_unique_id()
        ca.create_run_id()

        # Insert run
        ca.db.insert_test_run(rc)

        # Controller-side log line
        ca.db.insert_test_log(
            run_id=rc.run_id,
            type_="controller",
            status="Info",
            message=(
                f"Run launched from Controller UI | marker={rc.test_package} | lanes<= {rc.threads}"
                + (f" | hcc_env={cfg.get('extra_env')}" if cfg.get("extra_env") else "")
            ),
            test_package=rc.test_package,
        )

        # Close that helper DB (tests will open their own connections)
        db_path = str(ca.db.db_path)
        ca.db.close()

        # Refresh UI to show the new run immediately
        self._refresh_tests_views()

        # Start worker in background (so UI does not freeze)
        self._append_log(f"[OK] Starting lanes for run_id={rc.run_id}")

        worker = TestRunWorker(
            db_path=db_path,
            run_id=rc.run_id,
            marker=cfg["marker"],
            clients=clients,
            roles=roles,
            browsers=browsers,
            mp_clients=mp_clients,
            mp_roles=mp_roles,
            mp_browsers=mp_browsers,
            max_parallel_lanes=int(cfg["max_parallel_lanes"]),
            test_env=cfg["env"],
            headless=bool(cfg["headless"]),
            extra_env=cfg.get("extra_env") or {},
        )

        self._workers[rc.run_id] = worker

        worker.run_finished.connect(self._on_run_finished)
        worker.run_failed.connect(self._on_run_failed)

        # Cleanup so dict doesn't grow forever
        worker.run_finished.connect(lambda rid, *_: self._cleanup_worker(rid))
        worker.run_failed.connect(lambda rid, *_: self._cleanup_worker(rid))

        worker.start()

    def _on_run_finished(self, run_id: str, status: str):
        self._append_log(f"[OK] Run finished: {run_id} -> {status}")
        self._refresh_tests_views()

    def _on_run_failed(self, run_id: str, error: str):
        self._append_log(f"[ERROR] Run failed: {run_id} -> {error}")
        self._refresh_tests_views()

    def _cleanup_worker(self, run_id: str):
        w = self._workers.pop(run_id, None)
        if w is not None:
            w.quit()
            w.wait(2000)
            w.deleteLater()


def main():
    app = QtWidgets.QApplication(sys.argv)
    family = load_app_font(app)
    apply_theme(app, saved_theme(), family)

    app_icon = QtGui.QIcon(str(Config.RTVS_ASSETS_DIR / 'rtvs.ico'))
    app.setWindowIcon(app_icon)

    splash_logo_path = Config.RTVS_ASSETS_DIR / "CombinedCo_RTVS2_logo.png"

    splash = QSplashScreen(QPixmap(splash_logo_path))
    splash.setWindowFlags(splash.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
    splash.show()
    app.processEvents()
    time.sleep(2)  # simulate loading time

    win = ControllerWindow()
    win.setWindowIcon(app_icon)
    color_title_bar(win)
    win.show()

    splash.finish(win)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()