"""画布页面与控件的主题配色。"""

from __future__ import annotations


_THEME_CSS = """
  :root {
    --bg: #ffffff; --grid: #e6e9ee;
    --card-bg: #ffffff; --card-border: #e5e7eb;
    --card-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
    --card-shadow-drag: 0 10px 28px rgba(0, 0, 0, 0.16);
    --ink: #1f2328; --muted: #57606a; --hint: #8c959f; --placeholder: #c8ccd1;
    --btn-bg: #f6f8fa; --btn-border: #d0d7de;
    --btn-hover-bg: #eaeef2; --btn-hover-ink: #24292f;
    --accent: #0969da; --accent-soft: rgba(9, 105, 218, 0.22);
    --danger: #cf222e; --danger-bg: #fff5f5;
    --note-bg: rgba(246, 248, 250, 0.94); --toolbar-bg: rgba(255, 255, 255, 0.94);
    --collapsed-bg: #fbfcfd; --handle-bg: #ffffff;
    --badge-bg: #24292f; --badge-ink: #ffffff; --badge-ink-on-accent: #ffffff;
    --hover-fill: #000000;
    --scroll-thumb: #c3c8cf; --scroll-thumb-hover: #a2a8b0;
    --l0: #e53935; --l1: #2e7d32; --l2: #1565c0; --l3: #6a1b9a;
  }
  body.dark, html.dark {
    --bg: #1e1e1e; --grid: #2f2f2f;
    --card-bg: #2d2d2d; --card-border: #3d3d3d;
    --card-shadow: 0 1px 3px rgba(0, 0, 0, 0.5);
    --card-shadow-drag: 0 10px 28px rgba(0, 0, 0, 0.65);
    --ink: #e6e6e6; --muted: #a8a8a8; --hint: #8a8a8a; --placeholder: #6b6b6b;
    --btn-bg: #333333; --btn-border: #555555;
    --btn-hover-bg: #3d3d3d; --btn-hover-ink: #ffffff;
    --accent: #6d9dc3; --accent-soft: rgba(109, 157, 195, 0.35);
    --danger: #ff7b72; --danger-bg: #3a2020;
    --note-bg: rgba(45, 45, 45, 0.94); --toolbar-bg: rgba(45, 45, 45, 0.94);
    --collapsed-bg: #262626; --handle-bg: #2d2d2d;
    --badge-bg: #6d9dc3; --badge-ink: #1e1e1e; --badge-ink-on-accent: #1e1e1e;
    --hover-fill: #ffffff;
    --scroll-thumb: #4a4a4a; --scroll-thumb-hover: #5f5f5f;
    --l0: #ef5350; --l1: #66bb6a; --l2: #42a5f5; --l3: #ab47bc;
  }
  ::-webkit-scrollbar {width: 10px; height: 10px;}
  ::-webkit-scrollbar-track {background: transparent;}
  ::-webkit-scrollbar-corner {background: transparent;}
"""

_GROUP_COLORS = (
    "#4c78a8", "#f58518", "#54a24b", "#b279a2",
    "#e45756", "#72b7b2", "#eeca3b", "#9d755d",
)

_QSS = """
QWidget {background: @bg@; color: @ink@; font-size: 14px;}
QLabel#hint {color: @muted@;}
QLabel#count {color: @muted@; font-size: 12px;}
QLineEdit {
    border: 1px solid @input-border@; border-radius: 6px;
    padding: 7px 10px; font-size: 15px;
    background: @input-bg@; color: @ink@;
    selection-background-color: @selection@; selection-color: @ink@;
}
QLineEdit:focus {border-color: @accent@;}
QLabel#selection {color: @muted@; font-size: 13px;}
QLabel#status {color: @danger@; font-size: 13px;}
QPushButton#history {
    border: 1px solid @btn-border@; border-radius: 6px;
    padding: 2px 12px; background: @btn-bg@; color: @btn-ink@;
    font-size: 12px;
}
QPushButton#history:hover {background: @btn-hover@;}
QPushButton#history:pressed {background: @btn-pressed@;}
QPushButton#history:disabled {color: @disabled@; background: @bg@;}
QPushButton#toolAction {
    border: 1px solid @btn-border@; border-radius: 6px;
    padding: 3px 10px; background: @bg@; color: @ink@;
    font-size: 12px; text-align: left;
}
QPushButton#toolAction:hover {background: @btn-hover@;}
QPushButton#toolAction:disabled {color: @disabled@;}
QPushButton#equation, QPushButton#geometry {
    border: 1px solid @btn-border@; border-radius: 6px;
    padding: 2px 12px; background: @bg@; color: @accent@;
    font-size: 12px;
}
QPushButton#equation:hover, QPushButton#geometry:hover {background: @btn-bg@;}
QPushButton#equation:pressed, QPushButton#geometry:pressed {background: @btn-pressed@;}
QWidget#properties {
    background: @panel-bg@;
    border-left: 1px solid @panel-border@;
}
QWidget#properties QLabel {background: transparent;}
QLabel#propertiesTitle {color: @ink@; font-size: 13px;}
QLabel#propertiesBody {color: @ink@; font-size: 12px;}
QSplitter::handle {background: @splitter@;}
QSplitter::handle:horizontal {width: 4px;}
QPushButton#add {
    border: none; border-radius: 6px; background: @accent@;
    color: @add-ink@; font-size: 14px; padding: 0 20px;
}
QPushButton#add:hover {background: @accent-hover@;}
QPushButton#add:pressed {background: @accent-pressed@;}
"""

_PALETTES = {
    "light": {
        "bg": "#ffffff", "panel-bg": "#fbfcfd", "panel-border": "#e5e7eb",
        "ink": "#1f2328", "muted": "#57606a",
        "input-bg": "#ffffff", "input-border": "#d0d7de", "selection": "#b6e3ff",
        "detail-bg": "#f6f8fa", "detail-ink": "#24292f",
        "danger": "#cf222e", "disabled": "#8c959f",
        "accent": "#0969da", "accent-hover": "#0860c4", "accent-pressed": "#0757b0",
        "add-ink": "#ffffff", "splitter": "#e5e7eb",
        "btn-bg": "#f6f8fa", "btn-hover": "#eaeef2", "btn-pressed": "#dfe3e6",
        "btn-border": "#d0d7de", "btn-ink": "#24292f",
        "checked-bg": "#ddf4ff", "checked-ink": "#0969da", "op-disabled": "#8c959f",
        "hint-ink": "#57606a",
    },
    "dark": {
        "bg": "#1e1e1e", "panel-bg": "#262626", "panel-border": "#333333",
        "ink": "#e6e6e6", "muted": "#a8a8a8",
        "input-bg": "#3c3c3c", "input-border": "#555555", "selection": "#2a4a66",
        "detail-bg": "#262626", "detail-ink": "#e6e6e6",
        "danger": "#ff7b72", "disabled": "#6b6b6b",
        "accent": "#6d9dc3", "accent-hover": "#82a9c8", "accent-pressed": "#5c8bb0",
        "add-ink": "#1e1e1e", "splitter": "#333333",
        "btn-bg": "#333333", "btn-hover": "#3d3d3d", "btn-pressed": "#454545",
        "btn-border": "#555555", "btn-ink": "#e6e6e6",
        "checked-bg": "#24384a", "checked-ink": "#9fc4e0", "op-disabled": "#6b6b6b",
        "hint-ink": "#a8a8a8",
    },
}


def _normalize_theme(theme=None) -> str:
    if theme in ("light", "dark"):
        return theme
    try:
        from infra.settings import current_theme
        theme = current_theme()
    except Exception:
        theme = "light"
    return "dark" if theme == "dark" else "light"


def _qss(template: str, theme=None) -> str:
    palette = _PALETTES[_normalize_theme(theme)]
    out = template
    for key, value in palette.items():
        out = out.replace("@" + key + "@", value)
    return out


_DARK_NODE_COLORS = {
    "#e53935": "#ef5350",
    "#2e7d32": "#66bb6a",
    "#1565c0": "#42a5f5",
    "#6a1b9a": "#ab47bc",
}


def _display_color(color: str, theme=None) -> str:
    if _normalize_theme(theme) != "dark":
        return color
    return _DARK_NODE_COLORS.get(str(color).lower(), color)
