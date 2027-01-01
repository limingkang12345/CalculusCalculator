"""表达式画布：SymPy → 自定义表达式树 → 分层着色 LaTeX → MathJax。"""

from __future__ import annotations

import html as html_lib
import json
import sys
from dataclasses import dataclass
from functools import partial

import sympy
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, QT_TRANSLATE_NOOP, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QAction, QFont, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QSlider,
    QSplitter,
    QStyle,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from core.webview import create_webview

from expr_calculator.conic import Conic, Line
from expr_calculator.conic_actions import ACTIONS as CONIC_ACTIONS, CONIC_KEYS, INTENT_ORDER
from expr_calculator.expr_tree import Add, Div, Eq, Expr, Integer, LatexPrinter, Mul, Point, Pow, Rational, Symbol, from_sympy, parse_sympy
from expr_calculator.workflow_graph import WorkflowView, build_flow_data

BASE_DIR = Path(__file__).resolve().parent
MATHJAX_FILE = BASE_DIR.parent / "assets" / "mathjax" / "es5" / "tex-svg.js"

CTX = "expr_calculator"

_INTERSECTION_SYMBOLS = {"x1", "y1", "x2", "y2"}
_ROLE_LABELS = {"point": "点", "line": "直线", "curve": "曲线",
                "equation": "方程", "expression": "表达式"}
_CONIC_LABELS = {"ellipse": "椭圆", "hyperbola": "双曲线", "parabola": "抛物线",
                 "circle": "圆", "quadratic": "二次曲线"}


_ROLE_TEXT_LIMIT = 240


def _card_role(tree) -> str:
    if isinstance(tree, Point) or isinstance(tree, tuple) or isinstance(tree, sympy.Tuple):
        return "point"
    text = str(tree)
    if len(text) > _ROLE_TEXT_LIMIT:
        return "equation" if isinstance(tree, Eq) else "expression"
    try:
        Line.from_text(text)
        return "line"
    except Exception:
        pass
    try:
        Conic.from_text(text)
        return "curve"
    except Exception:
        pass
    if isinstance(tree, Eq):
        return "equation"
    return "expression"


def _conic_label(tree) -> str:
    try:
        return _CONIC_LABELS.get(Conic.from_text(str(tree)).kind, "")
    except Exception:
        return ""


def _tree_symbols(tree) -> set:
    try:
        expression = tree.to_sympy() if hasattr(tree, "to_sympy") else tree
        return {item.name for item in sympy.sympify(expression).free_symbols}
    except Exception:
        return set()


def _expression_symbols(item) -> set:
    return _tree_symbols(item.tree) - _INTERSECTION_SYMBOLS


def _shared_symbols(items) -> list:
    names = None
    for item in items:
        current = _tree_symbols(item.tree) - _INTERSECTION_SYMBOLS
        names = current if names is None else names & current
    return sorted(names or [])


def _has_free_parameters(tree) -> bool:
    try:
        expression = tree.to_sympy() if hasattr(tree, "to_sympy") else tree
        symbols = sympy.sympify(expression).free_symbols
    except Exception:
        return False
    return bool(symbols - {sympy.Symbol("x"), sympy.Symbol("y")})


def _gate_role(role: str) -> str:
    return "expression" if role == "equation" else role


_INTENT_RANK = {intent: index for index, intent in enumerate(INTENT_ORDER)}


def _sort_actions(actions: list) -> list:
    order = {_t(intent): index for index, intent in enumerate(INTENT_ORDER)}
    return sorted(actions, key=lambda entry: order.get(entry.get("group", ""), len(order)))


def _is_coordinate_card(tree) -> bool:
    if not isinstance(tree, Eq):
        return False
    try:
        expression = tree.to_sympy()
    except Exception:
        return False
    return expression.lhs in (sympy.Symbol("x"), sympy.Symbol("y"))


def _has_intersection_symbols(tree) -> bool:
    try:
        expression = tree.to_sympy() if hasattr(tree, "to_sympy") else tree
        symbols = sympy.sympify(expression).free_symbols
    except Exception:
        return False
    return bool({item.name for item in symbols} & _INTERSECTION_SYMBOLS)


def _t(text: str) -> str:
    return QCoreApplication.translate(CTX, text)


def _html_text(text: str) -> str:
    return "<br>".join(html_lib.escape(line) for line in text.split("\n"))


def _css_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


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
        from core.settings import current_theme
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



def _page_texts() -> dict:
    return {
        "empty_hint": _t("点击右下角「＋」添加对象；卡片自动排布，拖动卡片可组合或收纳。"),
        "size_label": _t("字号"),
        "node_handle_title": _t("拖拽选中节点"),
        "transform_title": _t("变形选中节点"),
        "transform_text": _t("变"),
        "title_placeholder": _t("双击设置标题"),
        "swap": _t("⇄ 交换"),
        "expand": _t("⤢ 展开"),
        "node": _t("节点"),
        "node_layer": _t("{type} · 第 {depth} 层"),
        "drag_handle": _t("拖拽移动（第 0 层）"),
        "edit_title": _t("双击编辑标题"),
        "copy": _t("复制"),
        "copy_title": _t("复制这张卡片"),
        "delete": _t("删除"),
        "delete_title": _t("删除这张卡片"),
        "collapse": _t("折叠"),
        "collapse_title": _t("折叠或展开这张卡片"),
        "expand_card": _t("展开"),
        "collapse_card": _t("折叠"),
        "storage_title": _t("存储区"),
        "storage_hint": _t("点击表达式加入右侧计算区"),
        "storage_filter": _t("过滤存储区"),
        "storage_delete_title": _t("从存储区删除"),
        "store_button": _t("存储"),
        "add_title": _t("添加对象"),
        "pick_title": _t("多选（Shift+单击）"),
        "drag_ok": _t("可操作"),
        "drag_no": _t("不可操作"),
        "selection_head": _t("对已选 {count} 张卡"),
        "pick_add": _t("多选加入"),
        "pick_remove": _t("取消多选"),
        "check_ok": _t("已通过数值校验"),
        "check_bad": _t("校验未通过，请检查前提"),
        "guard_title": _t("成立前提：{text}"),
        "big_formula": _t("公式较大，已关闭节点级交互（可只看结果或折叠该卡）"),
        "more_actions": _t("更多（还有 {count} 项）"),
        "fold_group": _t("折叠同组中间步骤"),
        "expand_group": _t("展开同组"),
        "group_label": _t("步骤组 {group} · {count} 张"),
        "pin": _t("固定位置"),
        "unpin": _t("取消固定"),
        "pinned_tag": _t("固定"),
        "join_group": _t("加入步骤组"),
        "join_group_item": _t("加入步骤组 {group}"),
        "remove_group": _t("移出分组"),
        "group_focus_tip": _t("点击聚焦本组推导链，再次点击取消"),
    }


def _page_language() -> str:
    try:
        from core.settings import current_language
        lang = current_language()
    except Exception:
        lang = "zh_CN"
    return "en" if str(lang).lower().startswith("en") else "zh-CN"


_MATHJAX_LOADER = """<script>
window.ensureMathJax = function () {
  if (window.MathJax && MathJax.startup && MathJax.startup.promise) {
    return MathJax.startup.promise;
  }
  if (window.__mathJaxPromise) {
    return window.__mathJaxPromise;
  }
  window.__mathJaxPromise = new Promise(function (resolve, reject) {
    var script = document.createElement('script');
    script.src = '../assets/mathjax/es5/tex-svg.js';
    script.onload = function () {
      if (window.MathJax && MathJax.startup && MathJax.startup.promise) {
        MathJax.startup.promise.then(resolve, reject);
      } else {
        reject(new Error('MathJax init failed'));
      }
    };
    script.onerror = function () {
      window.__mathJaxPromise = null;
      reject(new Error('MathJax load failed'));
    };
    document.head.appendChild(script);
  });
  return window.__mathJaxPromise;
};
</script>"""


def page_html(template: str, theme=None) -> str:
    texts = _page_texts()
    theme = _normalize_theme(theme)
    page = template.replace("@@THEME_CSS@@", _THEME_CSS)
    page = page.replace("@@MATHJAX_LOADER@@", _MATHJAX_LOADER)
    page = page.replace("@@BODY_CLASS@@", "dark" if theme == "dark" else "")
    page = page.replace("@@COLOR_SCHEME@@", theme)
    page = page.replace("@@LANG@@", _page_language())
    page = page.replace("@@ADD_TITLE@@", html_lib.escape(texts["add_title"]))
    page = page.replace("@@STORAGE_TITLE@@", html_lib.escape(texts["storage_title"]))
    page = page.replace("@@STORAGE_HINT@@", html_lib.escape(texts["storage_hint"]))
    page = page.replace("@@STORAGE_FILTER@@", html_lib.escape(texts["storage_filter"]))
    page = page.replace("@@STORE_BUTTON@@", html_lib.escape(texts["store_button"]))
    page = page.replace("@@TITLE_PLACEHOLDER@@", _css_text(texts["title_placeholder"]))
    page = page.replace("@@EMPTY_HINT@@", _html_text(texts["empty_hint"]))
    page = page.replace("@@SIZE_LABEL@@", html_lib.escape(texts["size_label"]))
    page = page.replace("@@NODE_HANDLE_TITLE@@", html_lib.escape(texts["node_handle_title"]))
    page = page.replace("@@TRANSFORM_TITLE@@", html_lib.escape(texts["transform_title"]))
    page = page.replace("@@TRANSFORM_TEXT@@", html_lib.escape(texts["transform_text"]))
    return page.replace("@@I18N@@", json.dumps(texts, ensure_ascii=False))


PAGE = """<!DOCTYPE html>
<html lang="@@LANG@@" class="@@BODY_CLASS@@" style="color-scheme: @@COLOR_SCHEME@@">
<head>
<meta charset="utf-8">
<script>window.MathJax = {
  tex: {displayMath: [['$$', '$$']]},
  svg: {fontCache: 'local'},
  options: {enableMenu: false},
  startup: {typeset: false}
};</script>
@@MATHJAX_LOADER@@
<script src="qrc:///qtwebchannel/qwebchannel.js"></script>
<style>
  @@THEME_CSS@@
  html, body {margin: 0; padding: 0; height: 100%; background: var(--bg); overflow: hidden;}
  #storage-panel {
    position: absolute; left: 0; top: 0; bottom: 0; width: 260px;
    overflow: auto; box-sizing: border-box; padding: 10px 12px;
    background: var(--bg); border-right: 1px solid var(--grid);
    font: 12px "Microsoft YaHei", sans-serif; color: var(--ink);
  }
  #storage-head {
    position: sticky; top: -10px; z-index: 3; margin: -10px -12px 8px;
    padding: 10px 12px 8px; background: var(--bg);
    border-bottom: 1px solid var(--grid);
  }
  #storage-title {font-weight: 600; font-size: 13px;}
  #storage-hint {color: var(--hint); font-size: 11px; margin-top: 2px;}
  #storage-filter {
    margin-top: 6px; width: 100%; box-sizing: border-box;
    padding: 4px 8px; border: 1px solid var(--grid); border-radius: 6px;
    background: var(--bg); color: var(--ink);
    font: 12px "Microsoft YaHei", sans-serif;
  }
  #storage-list {display: flex; flex-direction: column; gap: 6px;}
  .storage-item {
    position: relative;
    padding: 6px 26px 6px 8px; border-radius: 8px; border: 1px solid var(--card-border);
    background: var(--card-bg); cursor: pointer;
    font-size: 16px; color: var(--ink);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .storage-item:hover {border-color: var(--accent); background: var(--btn-hover-bg);}
  .storage-item-body {overflow: hidden; text-overflow: ellipsis;}
  .storage-item-delete {
    position: absolute; right: 4px; top: 50%; transform: translateY(-50%);
    width: 18px; height: 18px; padding: 0; border: 0; border-radius: 4px;
    display: flex; align-items: center; justify-content: center;
    background: transparent; color: var(--hint);
    font: 14px/1 "Microsoft YaHei", sans-serif; cursor: pointer;
  }
  .storage-item-delete:hover {background: var(--danger-bg); color: var(--danger);}
  #canvas-wrap {
    position: absolute; left: 260px; right: 0; top: 0; bottom: 0;
    overflow: auto; padding: 16px; box-sizing: border-box;
  }
  #canvas-wrap::-webkit-scrollbar {width: 10px; height: 10px;}
  #canvas-wrap::-webkit-scrollbar-thumb {
    background: #c3c8cf; border-radius: 5px;
  }
  #canvas-wrap::-webkit-scrollbar-thumb:hover {background: #a2a8b0;}
  #canvas {
    position: relative; width: 2200px; height: 1400px;
    font-size: 42px;
    background-image: radial-gradient(var(--grid) 1px, transparent 1px);
    background-size: 24px 24px;
  }
  #empty-hint {
    position: absolute; left: 40px; top: 40px; color: var(--hint);
    font: 14px/1.9 "Microsoft YaHei", sans-serif; pointer-events: none;
  }
  .math-item {
    position: absolute; box-sizing: border-box; z-index: 1;
    display: flex; flex-direction: column; align-items: stretch;
    row-gap: 0.12em;
    padding: 0.24em 0.3em 0.22em; background: var(--card-bg);
    border: 1px solid var(--card-border); border-radius: 12px;
    box-shadow: var(--card-shadow);
    line-height: 1.2;
    min-width: 0;
  }
  .card-top, .card-foot {
    display: flex; align-items: center; gap: 0.14em; min-width: 0;
  }
  .group-box {
    position: absolute; box-sizing: border-box; z-index: 0;
    border-radius: 16px;
    background: rgba(128, 128, 128, 0.045);
    background: color-mix(in srgb, var(--group-color, var(--accent)) 6%, transparent);
    border: 1px solid rgba(128, 128, 128, 0.16);
    border-color: color-mix(in srgb, var(--group-color, var(--accent)) 28%, transparent);
    pointer-events: none;
  }
  .group-box-label {
    position: absolute; left: 12px; top: 8px; height: 18px;
    display: flex; align-items: center; gap: 6px;
    font-family: "Microsoft YaHei", sans-serif;
    font-size: clamp(11px, 0.26em, 16px); line-height: 18px;
    color: var(--muted); white-space: nowrap;
    pointer-events: auto; cursor: pointer; user-select: none;
  }
  .group-box-label:hover {color: var(--ink);}
  .math-item.group-dim, .group-box.group-dim {opacity: 0.24;}
  .math-item.group-hover {border-color: var(--group-color, var(--accent));}
  .group-box.group-hover {border-color: var(--group-color, var(--accent));}
  .math-item.pinned::before {
    content: attr(data-pin-label);
    position: absolute; left: 18px; top: -9px; z-index: 11;
    height: 16px; line-height: 16px; padding: 0 6px;
    border-radius: 999px; background: var(--accent);
    color: var(--badge-ink-on-accent);
    font: 10px/16px "Microsoft YaHei", sans-serif;
    white-space: nowrap; pointer-events: none;
  }
  .free-mode .math-item.pinned::before {display: none;}
  #link-layer {
    position: absolute; left: 0; top: 0; width: 100%; height: 100%;
    z-index: 2; pointer-events: none; overflow: visible;
  }
  #link-layer > path {
    fill: none; stroke-width: 1.4; stroke-opacity: 0.5;
    stroke-dasharray: 4 3; stroke-linecap: round;
  }
  .snap-guide {
    position: fixed; display: none; z-index: 55;
    background: var(--accent); opacity: 0.65; pointer-events: none;
  }
  #snap-guide-v {width: 1px;}
  #snap-guide-h {height: 1px;}
  .group-box-dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: var(--group-color, var(--accent)); display: inline-block;
  }
  .math-item::after {
    content: ''; position: absolute; left: 14px; right: 14px; top: 0; height: 3px;
    border-radius: 0 0 3px 3px; background: var(--group-color, transparent);
  }
  .math-item.group-active {
    border-color: var(--group-color, var(--accent));
    box-shadow: 0 0 0 2px var(--accent-soft), var(--card-shadow);
  }
  .card-origin {
    flex: 1 1 0; min-width: 3em;
    font-family: "Microsoft YaHei", sans-serif;
    font-size: clamp(8px, 0.23em, 20px); line-height: 1.25; color: var(--hint);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    pointer-events: none;
  }
  .math-item.collapsed .card-origin {display: none;}
  .card-guard {
    flex: 0 0 auto; min-width: 0; max-width: 24em;
    font-family: "Microsoft YaHei", sans-serif;
    font-size: clamp(8px, 0.23em, 20px); line-height: 1.25; color: var(--hint);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    pointer-events: none;
  }
  .math-item.collapsed .card-guard {display: none;}
  .card-note.failed {color: var(--danger); border-color: var(--danger);}
  .math-item.dragging {
    box-shadow: var(--card-shadow-drag);
    border-color: var(--muted);
  }
  .math-item.collision {
    border-color: var(--danger); background: var(--danger-bg);
  }
  .drag-handle {
    position: absolute; left: -10px; top: -10px;
    width: 20px; height: 20px; border-radius: 50%;
    border: 1.5px solid var(--l0); background: var(--handle-bg); color: var(--l0);
    display: flex; align-items: center; justify-content: center;
    font-size: 12px; line-height: 1; cursor: grab; user-select: none;
    z-index: 10; opacity: 0.7;
  }
  .drag-handle:hover {opacity: 1; background: var(--danger-bg);}
  .math-item.dragging .drag-handle {cursor: grabbing;}
  .card-note {
    flex: 0 0 auto; max-width: 9em;
    padding: 0.08em 0.5em; border-radius: 999px;
    background: var(--note-bg); border: 1px solid var(--card-border);
    color: var(--muted); font-family: "Microsoft YaHei", sans-serif;
    font-size: clamp(8px, 0.24em, 22px); line-height: 1.3;
    pointer-events: none; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .card-actions {
    flex: 0 0 auto;
    display: flex; align-items: center; gap: 0.08em;
  }
  .card-button {
    border: 1px solid var(--card-border); border-radius: 5px;
    background: transparent; color: var(--muted);
    font-family: "Microsoft YaHei", sans-serif;
    font-size: clamp(9px, 0.27em, 26px); line-height: 1.25;
    padding: 0.16em 0.5em; cursor: pointer; user-select: none;
    white-space: nowrap;
  }
  .card-button:hover {
    background: var(--btn-hover-bg); border-color: var(--btn-border);
    color: var(--btn-hover-ink);
  }
  .card-button.delete:hover {background: var(--danger-bg); border-color: var(--danger); color: var(--danger);}
  .math-item.selected {
    border-color: var(--accent);
    box-shadow: 0 0 0 2px var(--accent-soft), var(--card-shadow);
  }
  .card-title {
    flex: 1 1 auto; min-width: 0; max-width: 12em;
    font-family: "Microsoft YaHei", sans-serif;
    font-size: clamp(9px, 0.27em, 24px); line-height: 1.35; color: var(--muted);
    margin: 0; white-space: nowrap;
    overflow: hidden; text-overflow: ellipsis; cursor: text;
  }
  .card-title:empty::before {content: "@@TITLE_PLACEHOLDER@@"; color: var(--placeholder);}
  .title-input {
    font: inherit; color: var(--ink);
    border: 1px solid var(--accent); border-radius: 4px;
    background: var(--card-bg);
    padding: 0 4px; width: 10em; max-width: 100%; box-sizing: border-box; outline: none;
  }
  .math-item.collapsed {
    display: flex; flex-direction: row; align-items: center; min-width: 0;
    row-gap: 0; padding: 0.18em 0.34em; border-radius: 10px; box-shadow: none;
    background: var(--collapsed-bg); font-size: 0.66em;
  }
  .math-item.collapsed .card-top,
  .math-item.collapsed .card-foot {display: contents;}
  .math-item.collapsed .card-title {
    display: block; order: 1; flex: 0 0 auto; margin: 0 10px 0 0;
    font-size: clamp(9px, 0.34em, 22px);
    max-width: 160px;
  }
  .math-item.collapsed .card-title:empty::before {content: none;}
  .math-item.collapsed .item-content {
    position: relative; display: block; order: 2; flex: 0 0 auto; color: var(--ink);
  }
  .math-item.collapsed .drag-handle {
    left: -9px; top: -9px; width: 18px; height: 18px;
    border-width: 1px; font-size: 11px;
  }
  .math-item.collapsed .card-note {
    position: static; display: block; order: 3; flex: 0 0 auto; margin-left: 8px;
    font-size: clamp(8px, 0.32em, 20px);
    border-color: var(--card-border);
  }
  .math-item.collapsed .card-actions {
    position: static; display: inline-flex; order: 4; margin-left: 6px;
  }
  .math-item.collapsed .card-actions .card-button {display: none;}
  .math-item.collapsed .card-actions .card-button.collapse {
    display: inline-block; padding: 0.08em 0.35em; border: none;
    background: transparent; color: var(--hint);
    font-size: clamp(9px, 0.34em, 22px);
  }
  .math-item.collapsed .card-actions .card-button.collapse:hover {
    background: var(--btn-hover-bg); color: var(--btn-hover-ink);
  }
  .math-item.collapsed svg,
  .math-item.collapsed g[id*="__l0-"],
  .math-item.collapsed g[id*="__l1-"],
  .math-item.collapsed g[id*="__l2-"],
  .math-item.collapsed g[id*="__l3-"] {color: var(--ink);}
  .item-content {
    position: relative; color: var(--ink); display: block;
    flex: 0 0 auto; min-width: 0; line-height: 0;
  }
  .math-item .item-content mjx-container {
    display: block !important; margin: 0 !important; text-align: left !important;
  }
  .math-item .item-content mjx-container > svg {display: block;}
  .item-content.error {
    color: var(--danger); font: 14px/1.6 "Microsoft YaHei", sans-serif;
    white-space: pre-wrap; max-width: 520px;
  }
  .action-layer {
    position: absolute; inset: 0; z-index: 6; pointer-events: none;
  }
  .action-hit {position: absolute; pointer-events: auto; cursor: pointer;}
  svg {color: var(--ink);}
  g[id*="__l0-"] {color: var(--l0);}
  g[id*="__l1-"] {color: var(--l1);}
  g[id*="__l2-"] {color: var(--l2);}
  g[id*="__l3-"] {color: var(--l3);}
  g[id*="__l"] {cursor: pointer;}
  #selection-box {
    position: fixed; display: none; pointer-events: none; z-index: 20;
    border: 1.5px dashed var(--accent); border-radius: 6px;
    box-sizing: border-box;
  }
  #selection-tag {
    position: fixed; display: none; pointer-events: none; z-index: 21;
    padding: 2px 7px; border-radius: 4px; background: var(--card-bg);
    border: 1px solid currentColor;
    font: 12px/1.4 "Microsoft YaHei", sans-serif;
    white-space: nowrap;
  }
  #node-handle {
    position: fixed; display: none; width: 20px; height: 20px;
    border-radius: 50%; background: var(--handle-bg); border: 1.5px solid var(--accent);
    color: var(--accent); align-items: center; justify-content: center;
    font-size: 12px; line-height: 1; cursor: grab; z-index: 25;
    user-select: none; box-shadow: var(--card-shadow);
  }
  #node-handle:hover {background: var(--btn-hover-bg);}
  #transform-button {
    position: fixed; display: none; width: 20px; height: 20px;
    border-radius: 50%; background: var(--handle-bg); border: 1.5px solid var(--accent);
    color: var(--accent); align-items: center; justify-content: center;
    font-size: 11px; line-height: 1; cursor: pointer; z-index: 25;
    user-select: none; box-shadow: var(--card-shadow);
  }
  #transform-button:hover {background: var(--btn-hover-bg);}
  #action-badge {
    position: fixed; display: none; z-index: 30;
    padding: 3px 9px; border-radius: 999px;
    background: var(--badge-bg); color: var(--badge-ink);
    font: 12px/1.4 "Microsoft YaHei", sans-serif;
    cursor: pointer; user-select: none; white-space: nowrap;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.18);
  }
  #action-badge:hover {background: var(--accent); color: var(--badge-ink-on-accent);}
  #storage-resizer {
    position: absolute; top: 0; bottom: 0; width: 6px; margin-left: -3px;
    z-index: 30; cursor: col-resize; background: transparent;
  }
  #storage-resizer:hover {background: var(--accent-soft);}
  #add-fab {
    position: fixed; right: 14px; bottom: 14px; z-index: 35;
    width: 38px; height: 38px; border-radius: 50%;
    border: 1px solid var(--btn-border); background: var(--accent);
    color: var(--badge-ink-on-accent); font-size: 24px; line-height: 1;
    cursor: pointer; box-shadow: var(--card-shadow);
  }
  #add-fab:hover {background: var(--accent); filter: brightness(1.08);}
  #card-menu {
    position: fixed; display: none; z-index: 60; min-width: 132px; padding: 4px;
    background: var(--card-bg); border: 1px solid var(--card-border);
    border-radius: 8px; box-shadow: var(--card-shadow-drag);
  }
  #card-menu button {
    display: block; width: 100%; text-align: left; padding: 5px 10px; border: 0;
    background: transparent; color: var(--ink);
    font: 12px "Microsoft YaHei", sans-serif; border-radius: 5px; cursor: pointer;
  }
  #card-menu button:hover {background: var(--btn-hover-bg);}
  #card-menu .sep {height: 1px; margin: 4px 2px; background: var(--grid);}
  #card-menu .menu-head {
    padding: 3px 10px 2px; color: var(--hint);
    font: 11px "Microsoft YaHei", sans-serif; white-space: nowrap;
  }
  #card-menu button.disabled {opacity: .45; cursor: default;}
  #card-menu button.disabled:hover {background: transparent;}
  .card-pick {
    position: absolute; left: -9px; top: 13px;
    width: 18px; height: 18px; border-radius: 50%;
    border: 1.5px solid var(--muted); background: var(--handle-bg);
    color: var(--accent); font: 11px/15px "Microsoft YaHei", sans-serif;
    text-align: center; cursor: pointer; z-index: 10;
    box-shadow: var(--card-shadow);
    opacity: .85; transition: opacity 0.12s, border-color 0.12s, background 0.12s;
  }
  .math-item:hover .card-pick {opacity: 1; border-color: var(--accent);}
  .card-pick:hover {opacity: 1; border-color: var(--accent); background: var(--accent-soft);}
  .math-item.picked {border-color: var(--accent); border-style: dashed;}
  .math-item.picked .card-pick {
    opacity: 1; background: var(--accent-soft); border-color: var(--accent);
  }
  #drag-hints {
    position: fixed; inset: 0; z-index: 8; pointer-events: none; display: none;
  }
  #drag-hints.active {display: block;}
  .drag-hint {
    position: absolute; box-sizing: border-box; border-radius: 12px;
    border: 1.5px dashed var(--muted); background: transparent;
    transition: background 0.1s, border-color 0.1s;
  }
  .drag-hint-label {
    position: absolute; right: 4px; top: 4px;
    padding: 1px 7px; border-radius: 999px;
    background: var(--card-bg); color: var(--muted);
    border: 1px solid currentColor;
    font: 11px/1.5 "Microsoft YaHei", sans-serif; white-space: nowrap;
  }
  .drag-hint.ok {border-color: var(--accent);}
  .drag-hint.ok .drag-hint-label {color: var(--accent);}
  .drag-hint.no {border-style: dotted;}
  .drag-hint.no .drag-hint-label {color: var(--hint);}
  .drag-hint.ok.over {
    border-style: solid; box-shadow: inset 0 0 0 2px var(--accent-soft);
    background: color-mix(in srgb, var(--accent) 10%, transparent);
  }
  .drag-hint.ok.over .drag-hint-label {
    background: var(--accent); color: var(--badge-ink-on-accent); border-color: var(--accent);
  }
  .drag-hint.no.over {
    border-style: solid; border-color: var(--danger);
    background: color-mix(in srgb, var(--danger) 12%, transparent);
  }
  .drag-hint.no.over .drag-hint-label {color: var(--danger); border-color: var(--danger);}
</style>
<style id="scrollbar-theme"></style>
</head>
<body class="@@BODY_CLASS@@">
<div id="storage-panel" class="@@BODY_CLASS@@">
  <div id="storage-head">
    <div id="storage-title">@@STORAGE_TITLE@@</div>
    <div id="storage-hint">@@STORAGE_HINT@@</div>
    <input id="storage-filter" type="text" placeholder="@@STORAGE_FILTER@@">
  </div>
  <div id="storage-list"></div>
</div>
<div id="storage-resizer"></div>
<div id="canvas-wrap" class="@@BODY_CLASS@@">
  <div id="canvas">
    <div id="empty-hint">@@EMPTY_HINT@@</div>
    <svg id="link-layer" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <marker id="link-arrow" viewBox="0 0 8 8" refX="7" refY="4"
          markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M0 1 L7 4 L0 7" fill="none" stroke="context-stroke"
            stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
        </marker>
      </defs>
    </svg>
  </div>
</div>
<div id="selection-box"></div>
<div id="selection-tag"></div>
<div id="drag-hints"></div>
<div id="node-handle" title="@@NODE_HANDLE_TITLE@@">⠿</div>
<div id="transform-button" title="@@TRANSFORM_TITLE@@">@@TRANSFORM_TEXT@@</div>
<div id="action-badge"></div>
<div id="card-menu"></div>
<button id="add-fab" type="button" title="@@ADD_TITLE@@">+</button>
<div id="snap-guide-v" class="snap-guide"></div>
<div id="snap-guide-h" class="snap-guide"></div>
<script>
const T = @@I18N@@;
const canvas = document.getElementById('canvas');
const badge = document.getElementById('action-badge');
const SVG_NS = 'http://www.w3.org/2000/svg';

function nodeTag(meta) {
  const type = meta.type || T.node;
  const depth = (meta.depth === undefined ? '?' : meta.depth);
  return T.node_layer.replace('{type}', type).replace('{depth}', depth);
}

let nodeMeta = {};
let selectedId = null;
let picked = new Set();
let selectionActions = [];
let hoverNode = null;
let hoverRect = null;
let actionTarget = null;
let dragState = null;
let dragHints = [];
let nodeDrag = null;
let suppressClickUntil = 0;
let typesetQueue = Promise.resolve();

function filterStorage() {
  const box = document.getElementById('storage-filter');
  const keyword = ((box && box.value) || '').trim();
  document.querySelectorAll('.storage-item').forEach(function (row) {
    row.style.display = (!keyword || row.textContent.indexOf(keyword) >= 0) ? '' : 'none';
  });
}

function setStorage(items) {
  const list = document.getElementById('storage-list');
  if (!list) return;
  list.innerHTML = '';
  (items || []).forEach(function (entry, index) {
    const row = document.createElement('div');
    row.className = 'storage-item';
    const body = document.createElement('div');
    body.className = 'storage-item-body';
    body.textContent = '$$' + entry.latex + '$$';
    row.addEventListener('click', function () {
      if (window.bridge && window.bridge.addFromStorage) {
        try { window.bridge.addFromStorage(index); } catch (err) {}
      }
    });
    row.appendChild(body);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'storage-item-delete';
    remove.textContent = '×';
    remove.title = T.storage_delete_title;
    remove.addEventListener('click', function (event) {
      event.preventDefault();
      event.stopPropagation();
      if (window.bridge && window.bridge.removeFromStorage) {
        try { window.bridge.removeFromStorage(index); } catch (err) {}
      }
    });
    row.appendChild(remove);
    list.appendChild(row);
  });
  filterStorage();
  if (items && items.length) {
    window.ensureMathJax().then(function () {
      return MathJax.typesetPromise([list]);
    }).catch(function () {});
  }
}

function registerMeta(itemId, meta) {
  const prefix = itemId + '__';
  for (const key of Object.keys(nodeMeta)) {
    if (key.indexOf(prefix) === 0) delete nodeMeta[key];
  }
  if (meta) Object.assign(nodeMeta, meta);
}

function unregisterMeta(itemId) {
  const prefix = itemId + '__';
  for (const key of Object.keys(nodeMeta)) {
    if (key.indexOf(prefix) === 0) delete nodeMeta[key];
  }
}

function colorToRgba(color, alpha) {
  const m = color.match(/\\d+/g);
  if (!m || m.length < 3) return 'rgba(9,105,218,' + alpha + ')';
  return 'rgba(' + m[0] + ',' + m[1] + ',' + m[2] + ',' + alpha + ')';
}

function hideSelection() {
  document.getElementById('selection-box').style.display = 'none';
  document.getElementById('selection-tag').style.display = 'none';
  document.getElementById('node-handle').style.display = 'none';
  document.getElementById('transform-button').style.display = 'none';
}

let activeGroup = null;

function highlightGroup(group) {
  activeGroup = group || null;
  canvas.querySelectorAll('.math-item').forEach(function (el) {
    el.classList.toggle('group-active', !!activeGroup && el.dataset.group === activeGroup);
  });
  updateGroupLinks();
}

function clearSelection(notify) {
  selectedId = null;
  hideSelection();
  highlightGroup(null);
  canvas.querySelectorAll('.math-item.selected').forEach(function (el) {
    el.classList.remove('selected');
  });
  if (notify && window.bridge && window.bridge.clear) {
    try { window.bridge.clear(); } catch (err) {}
  }
}

const MAX_HIT_NODES = 140;

function isBigFormula(item) {
  if (!item) return false;
  if (item.dataset.bigFormula === undefined) {
    const svg = item.querySelector('svg');
    const count = svg ? svg.querySelectorAll('g[id]').length : 0;
    item.dataset.bigFormula = count > MAX_HIT_NODES ? '1' : '0';
    if (count > MAX_HIT_NODES) item.title = T.big_formula;
  }
  return item.dataset.bigFormula === '1';
}

function installHitAreas(item) {
  if (item.classList.contains('collapsed')) return;
  if (isBigFormula(item)) return;
  const svg = item.querySelector('svg');
  if (!svg) return;
  const viewBox = svg.viewBox.baseVal;
  const svgRect = svg.getBoundingClientRect();
  const unitsPerPx = (viewBox && svgRect.width) ? viewBox.width / svgRect.width : 1;
  item.__unitsPerPx = unitsPerPx;
  const pad = 5 * unitsPerPx;
  const groups = Array.from(item.querySelectorAll('g[id]')).filter(function (group) {
    return group.id.indexOf('__l') >= 0;
  });
  const boxes = [];
  for (const group of groups) {
    let box = null;
    try { box = group.getBBox(); } catch (err) { box = null; }
    boxes.push([group, box]);
  }
  for (const [group, box] of boxes) {
    if (!box || !isFinite(box.width) || !isFinite(box.height)) continue;
    if (box.width <= 0 || box.height <= 0) continue;
    const area = {
      x: box.x - pad, y: box.y - pad,
      width: box.width + 2 * pad, height: box.height + 2 * pad
    };
    group.__hitBox = area;
    group.__padPx = 5;
    group.__unitsPerPx = unitsPerPx;
    const rect = document.createElementNS(SVG_NS, 'rect');
    rect.setAttribute('class', 'hit-area');
    rect.setAttribute('x', area.x);
    rect.setAttribute('y', area.y);
    rect.setAttribute('width', area.width);
    rect.setAttribute('height', area.height);
    rect.setAttribute('fill', 'transparent');
    rect.setAttribute('pointer-events', 'all');
    group.insertBefore(rect, group.firstChild);
  }
}

function setHover(group) {
  if (group === hoverNode) return;
  if (!group || !group.__hitBox) {
    if (hoverRect) hoverRect.remove();
    hoverNode = null;
    return;
  }
  if (!hoverRect) {
    hoverRect = document.createElementNS(SVG_NS, 'rect');
    hoverRect.setAttribute('fill-opacity', '0.08');
    hoverRect.setAttribute('pointer-events', 'none');
  }
  hoverRect.setAttribute('fill', themeValue('--hover-fill', '#000000'));
  const area = group.__hitBox;
  hoverRect.setAttribute('x', area.x);
  hoverRect.setAttribute('y', area.y);
  hoverRect.setAttribute('width', area.width);
  hoverRect.setAttribute('height', area.height);
  hoverRect.setAttribute('rx', 4 * (group.__unitsPerPx || 1));
  const first = group.firstChild;
  const anchor = (first && first.classList && first.classList.contains('hit-area'))
    ? first.nextSibling : first;
  group.insertBefore(hoverRect, anchor);
  hoverNode = group;
}

function themeValue(name, fallback) {
  const value = getComputedStyle(document.body).getPropertyValue(name);
  return (value || '').trim() || fallback;
}

function applyScrollbarTheme() {
  const thumb = themeValue('--scroll-thumb', '#c3c8cf');
  const hover = themeValue('--scroll-thumb-hover', '#a2a8b0');
  document.getElementById('scrollbar-theme').textContent =
    '#canvas-wrap::-webkit-scrollbar-thumb{background:' + thumb + ';border-radius:5px}' +
    '#canvas-wrap::-webkit-scrollbar-thumb:hover{background:' + hover + '}';
  const scroller = document.getElementById('canvas-wrap');
  if (scroller) {
    scroller.style.overflow = 'hidden';
    void scroller.offsetHeight;
    scroller.style.overflow = '';
  }
}

function setTheme(theme) {
  const dark = theme === 'dark';
  document.body.classList.toggle('dark', dark);
  document.documentElement.classList.toggle('dark', dark);
  document.documentElement.style.colorScheme = dark ? 'dark' : 'light';
  document.getElementById('canvas-wrap').classList.toggle('dark', dark);
  applyScrollbarTheme();
  setHover(null);
  hideBadge();
  refreshHitAreas();
}



function actionForMo(mo) {
  if (!mo) return null;
  const item = mo.closest('.math-item');
  if (!item) return null;
  const addGroup = mo.closest('g[id*="__l"]');
  const meta = addGroup ? nodeMeta[addGroup.id] : null;
  if (meta && meta.type === 'Add') {
    const use = mo.querySelector('use');
    const code = use ? use.getAttribute('data-c') : null;
    if (code === '2B' || code === '2212') {
      const operators = Array.from(addGroup.querySelectorAll('g[data-mml-node="mo"]')).filter(function (node) {
        if (node.closest('g[id*="__l"]') !== addGroup) return false;
        const glyph = node.querySelector('use');
        const value = glyph ? glyph.getAttribute('data-c') : null;
        return value === '2B' || value === '2212';
      });
      const index = operators.indexOf(mo);
      if (index >= 0) {
        return {kind: 'swap', id: addGroup.id, index: index, item: item.dataset.id};
      }
    }
  }
  const wrapper = mo.parentElement;
  if (wrapper) {
    const inner = wrapper.querySelector(':scope > g[id*="__l"]');
    const innerMeta = inner ? nodeMeta[inner.id] : null;
    if (innerMeta && innerMeta.type === 'Add' && innerMeta.expandable) {
      return {kind: 'expand', id: inner.id, index: -1, item: item.dataset.id};
    }
  }
  return null;
}

function installActionAreas(item) {
  if (item.classList.contains('collapsed')) return;
  if (isBigFormula(item)) return;
  const layer = item.querySelector('.action-layer');
  if (!layer) return;
  layer.textContent = '';
  const layerRect = layer.getBoundingClientRect();
  const pad = 8;
  const mos = Array.from(item.querySelectorAll('g[data-mml-node="mo"]'));
  const items = [];
  for (const mo of mos) {
    const action = actionForMo(mo);
    if (!action) continue;
    const rect = mo.getBoundingClientRect();
    if (!rect || rect.width <= 0 || rect.height <= 0) continue;
    items.push([action, rect]);
  }
  for (const [action, rect] of items) {
    const hit = document.createElement('div');
    hit.className = 'action-hit';
    hit.dataset.action = action.kind;
    hit.dataset.item = action.item;
    hit.dataset.node = action.id;
    hit.dataset.index = action.index;
    hit.style.left = (rect.left - layerRect.left - pad) + 'px';
    hit.style.top = (rect.top - layerRect.top - pad) + 'px';
    hit.style.width = (rect.width + 2 * pad) + 'px';
    hit.style.height = (rect.height + 2 * pad) + 'px';
    layer.appendChild(hit);
  }
}

function interactiveAt(target) {
  if (!target || !target.closest) return null;
  const hit = target.closest('.action-hit');
  if (hit) {
    return {
      kind: hit.dataset.action,
      id: hit.dataset.node,
      item: hit.dataset.item,
      index: Number(hit.dataset.index),
      rect: hit.getBoundingClientRect()
    };
  }
  const mo = target.closest('g[data-mml-node="mo"]');
  if (!mo || !mo.closest('.math-item')) return null;
  const action = actionForMo(mo);
  if (!action) return null;
  action.rect = mo.getBoundingClientRect();
  return action;
}

function showBadge(action) {
  actionTarget = action;
  badge.textContent = action.kind === 'swap' ? T.swap : T.expand;
  badge.style.display = 'block';
  const rect = action.rect;
  const width = badge.offsetWidth;
  const height = badge.offsetHeight;
  let left = rect.left + rect.width / 2 - width / 2;
  left = Math.max(4, Math.min(left, window.innerWidth - width - 4));
  let top = rect.top - height - 6;
  if (top < 4) top = rect.bottom + 6;
  badge.style.left = left + 'px';
  badge.style.top = top + 'px';
}

function hideBadge() {
  actionTarget = null;
  badge.style.display = 'none';
}

function performAction(action) {
  if (window.bridge) {
    try {
      if (action.kind === 'swap' && window.bridge.swap) {
        window.bridge.swap(action.item, action.id, action.index);
      } else if (action.kind === 'expand' && window.bridge.expand) {
        window.bridge.expand(action.item, action.id);
      }
    } catch (err) {}
  }
  hideBadge();
}

function selectNode(group, notify) {
  const id = group.id;
  const item = group.closest('.math-item');
  const meta = nodeMeta[id] || {};
  const padPx = group.__padPx || 0;
  const raw = group.getBoundingClientRect();
  const rect = {
    left: raw.left + padPx, top: raw.top + padPx,
    width: raw.width - 2 * padPx, height: raw.height - 2 * padPx
  };
  rect.right = rect.left + rect.width;
  rect.bottom = rect.top + rect.height;
  const color = getComputedStyle(group).color || '#0969da';
  const box = document.getElementById('selection-box');
  const tag = document.getElementById('selection-tag');
  box.style.display = 'block';
  box.style.left = (rect.left - 5) + 'px';
  box.style.top = (rect.top - 5) + 'px';
  box.style.width = (rect.width + 10) + 'px';
  box.style.height = (rect.height + 10) + 'px';
  box.style.borderColor = color;
  box.style.background = colorToRgba(color, 0.08);
  tag.style.display = 'block';
  tag.style.color = color;
  tag.textContent = nodeTag(meta);
  const above = rect.top - 28;
  tag.style.left = Math.max(4, rect.left) + 'px';
  tag.style.top = (above > 4 ? above : rect.bottom + 8) + 'px';
  const nodeHandle = document.getElementById('node-handle');
  nodeHandle.style.display = 'flex';
  nodeHandle.style.left = (rect.left - 10) + 'px';
  nodeHandle.style.top = (rect.top - 10) + 'px';
  nodeHandle.style.borderColor = color;
  nodeHandle.style.color = color;
  const transformButton = document.getElementById('transform-button');
  transformButton.style.display = 'flex';
  transformButton.style.left = (rect.right - 10) + 'px';
  transformButton.style.top = (rect.bottom - 10) + 'px';
  transformButton.style.borderColor = color;
  transformButton.style.color = color;
  selectedId = id;
  canvas.querySelectorAll('.math-item').forEach(function (el) {
    el.classList.toggle('selected', el === item);
  });
  if (notify !== false && window.bridge && window.bridge.select) {
    try { window.bridge.select(item ? item.dataset.id : '', id); } catch (err) {}
  }
}

function selectById(id, notify) {
  const group = document.getElementById(id);
  if (group) selectNode(group, notify);
}

function buildGhost(group, svg, svgRect) {
  const wrapper = document.createElement('div');
  wrapper.style.position = 'fixed';
  wrapper.style.left = svgRect.left + 'px';
  wrapper.style.top = svgRect.top + 'px';
  wrapper.style.width = svgRect.width + 'px';
  wrapper.style.height = svgRect.height + 'px';
  wrapper.style.pointerEvents = 'none';
  wrapper.style.zIndex = '40';
  wrapper.style.opacity = '0.8';
  const cloneSvg = document.createElementNS(SVG_NS, 'svg');
  cloneSvg.setAttribute('viewBox', '0 0 ' + svgRect.width + ' ' + svgRect.height);
  cloneSvg.setAttribute('width', svgRect.width);
  cloneSvg.setAttribute('height', svgRect.height);
  cloneSvg.setAttribute('fill', 'currentColor');
  cloneSvg.style.overflow = 'visible';
  const holder = document.createElementNS(SVG_NS, 'g');
  const parent = group.parentElement;
  const ctm = parent ? parent.getCTM() : null;
  if (ctm) {
    holder.setAttribute('transform', 'matrix(' + [ctm.a, ctm.b, ctm.c, ctm.d, ctm.e, ctm.f].join(',') + ')');
  }
  const clone = group.cloneNode(true);
  const sourceGroups = [group].concat(Array.from(group.querySelectorAll('g[id]')));
  const cloneGroups = [clone].concat(Array.from(clone.querySelectorAll('g[id]')));
  for (let i = 0; i < sourceGroups.length; i += 1) {
    const source = sourceGroups[i];
    const target = cloneGroups[i];
    if (!target) continue;
    try { target.style.color = getComputedStyle(source).color; } catch (err) {}
    if (target.id) target.removeAttribute('id');
  }
  clone.querySelectorAll('.hit-area').forEach(function (rect) { rect.remove(); });
  holder.appendChild(clone);
  cloneSvg.appendChild(holder);
  wrapper.appendChild(cloneSvg);
  return wrapper;
}

function startNodeDrag(event) {
  if (event.button !== 0 || !selectedId) return;
  const group = document.getElementById(selectedId);
  if (!group) return;
  const item = group.closest('.math-item');
  const svg = group.closest('svg');
  if (!item || !svg) return;
  event.preventDefault();
  event.stopPropagation();
  setHover(null);
  hideBadge();
  const svgRect = svg.getBoundingClientRect();
  const nodeRect = group.getBoundingClientRect();
  const ghost = buildGhost(group, svg, svgRect);
  document.body.appendChild(ghost);
  nodeDrag = {
    pointerId: event.pointerId,
    startX: event.clientX,
    startY: event.clientY,
    dx: 0,
    dy: 0,
    moved: false,
    groupRect: nodeRect,
    ghost: ghost,
    ghostBaseLeft: svgRect.left,
    ghostBaseTop: svgRect.top,
    itemId: item.dataset.id,
    nodeId: selectedId
  };
  try { event.currentTarget.setPointerCapture(event.pointerId); } catch (err) {}
}

function moveNodeDrag(event) {
  if (!nodeDrag) return;
  const dx = event.clientX - nodeDrag.startX;
  const dy = event.clientY - nodeDrag.startY;
  nodeDrag.dx = dx;
  nodeDrag.dy = dy;
  if (Math.abs(dx) + Math.abs(dy) > 3) nodeDrag.moved = true;
  nodeDrag.ghost.style.left = (nodeDrag.ghostBaseLeft + dx) + 'px';
  nodeDrag.ghost.style.top = (nodeDrag.ghostBaseTop + dy) + 'px';
}

function endNodeDrag(event) {
  if (!nodeDrag) return;
  const state = nodeDrag;
  nodeDrag = null;
  state.ghost.remove();
  try { event.currentTarget.releasePointerCapture(state.pointerId); } catch (err) {}
  if (!state.moved) return;
  suppressClickUntil = Date.now() + 300;
  const rect = {
    left: state.groupRect.left + state.dx,
    top: state.groupRect.top + state.dy,
    right: state.groupRect.right + state.dx,
    bottom: state.groupRect.bottom + state.dy
  };
  let target = null;
  let bestArea = 0;
  for (const item of canvas.querySelectorAll('.math-item')) {
    const r = item.getBoundingClientRect();
    const width = Math.min(rect.right, r.right) - Math.max(rect.left, r.left);
    const height = Math.min(rect.bottom, r.bottom) - Math.max(rect.top, r.top);
    if (width > 0 && height > 0) {
      const area = width * height;
      if (area > bestArea) {
        bestArea = area;
        target = item;
      }
    }
  }
  if (target && window.bridge && window.bridge.dropNode) {
    try { window.bridge.dropNode(state.itemId, state.nodeId, target.dataset.id); } catch (err) {}
    return;
  }
  if (!target && window.bridge && window.bridge.dropNodeOnCanvas) {
    const canvasRect = canvas.getBoundingClientRect();
    const x = Math.max(24, rect.left - canvasRect.left);
    const y = Math.max(24, rect.top - canvasRect.top);
    try { window.bridge.dropNodeOnCanvas(state.itemId, state.nodeId, x, y); } catch (err) {}
  }
}

function updateEmptyHint() {
  const hint = document.getElementById('empty-hint');
  if (!hint) return;
  hint.style.display = canvas.querySelector('.math-item') ? 'none' : 'block';
}

function overlapArea(a, b, gap) {
  const width = Math.min(a.right + gap, b.right) - Math.max(a.left - gap, b.left);
  const height = Math.min(a.bottom + gap, b.bottom) - Math.max(a.top - gap, b.top);
  return (width > 0 && height > 0) ? width * height : 0;
}

function overlappingItems(rect, item, gap) {
  const result = [];
  for (const other of canvas.querySelectorAll('.math-item')) {
    if (other === item) continue;
    const area = overlapArea(rect, other.getBoundingClientRect(), gap);
    if (area > 0) result.push({item: other, area: area});
  }
  result.sort(function (a, b) { return b.area - a.area; });
  return result;
}

const LAYOUT_PAD = 24;
const LAYOUT_GAP = 16;
const GROUP_PAD_X = 12;
const GROUP_PAD_TOP = 10;
const GROUP_HEADER_H = 18;
const GROUP_HEADER_GAP = 8;
const GROUP_GAP = 10;
const GROUP_PAD_BOTTOM = 12;
let layoutTimer = null;
let layoutCommit = false;
let layoutFocusId = null;
let groupBoxMap = new Map();
let layoutMode = 'auto';
let focusedGroup = null;
let hoveredGroup = null;

function ensureGroupBox(group) {
  let box = groupBoxMap.get(group);
  if (box) return box;
  box = document.createElement('div');
  box.className = 'group-box';
  box.dataset.group = group;
  const label = document.createElement('div');
  label.className = 'group-box-label';
  label.title = T.group_focus_tip || '';
  const dot = document.createElement('span');
  dot.className = 'group-box-dot';
  const text = document.createElement('span');
  label.appendChild(dot);
  label.appendChild(text);
  label.addEventListener('click', function (event) {
    event.preventDefault();
    event.stopPropagation();
    toggleGroupFocus(group);
  });
  box.appendChild(label);
  box._labelText = text;
  canvas.appendChild(box);
  groupBoxMap.set(group, box);
  return box;
}

function removeUnusedGroupBoxes(active) {
  groupBoxMap.forEach(function (box, group) {
    if (!active.has(group)) {
      box.remove();
      groupBoxMap.delete(group);
    }
  });
}

function isPinned(item) {
  return item.dataset.pinned === '1';
}

function applyPinnedVisual(item, pinned) {
  item.dataset.pinned = pinned ? '1' : '';
  item.classList.toggle('pinned', !!pinned);
  if (pinned) item.dataset.pinLabel = T.pinned_tag || '固定';
  else item.removeAttribute('data-pin-label');
}

function clearGroupHoverClasses() {
  canvas.querySelectorAll('.math-item.group-hover').forEach(function (el) {
    el.classList.remove('group-hover');
  });
  groupBoxMap.forEach(function (box) { box.classList.remove('group-hover'); });
}

function refreshGroupFocusClasses() {
  if (layoutMode !== 'auto') {
    focusedGroup = null;
    canvas.querySelectorAll('.math-item.group-dim').forEach(function (el) {
      el.classList.remove('group-dim');
    });
    groupBoxMap.forEach(function (box) { box.classList.remove('group-dim'); });
    return;
  }
  if (focusedGroup && !groupBoxMap.has(focusedGroup)) focusedGroup = null;
  const active = focusedGroup || null;
  canvas.querySelectorAll('.math-item').forEach(function (el) {
    el.classList.toggle('group-dim',
      !!active && (el.dataset.group || '') !== active);
  });
  groupBoxMap.forEach(function (box, group) {
    box.classList.toggle('group-dim', !!active && group !== active);
  });
}

function toggleGroupFocus(group) {
  if (layoutMode !== 'auto' || !group) return;
  focusedGroup = (focusedGroup === group) ? null : group;
  refreshGroupFocusClasses();
  updateGroupLinks();
}

function updateGroupLinks() {
  const layer = document.getElementById('link-layer');
  if (!layer) return;
  Array.from(layer.children).forEach(function (child) {
    if (child.tagName && child.tagName.toLowerCase() === 'path') child.remove();
  });
  const group = hoveredGroup || focusedGroup || activeGroup;
  if (!group) return;
  const canvasRect = canvas.getBoundingClientRect();
  const cards = Array.from(canvas.querySelectorAll('.math-item')).filter(function (el) {
    return (el.dataset.group || '') === group;
  });
  cards.forEach(function (card) {
    const sources = Array.isArray(card._sources) ? card._sources : [];
    if (!sources.length) return;
    const tr = card.getBoundingClientRect();
    const tx = tr.right - canvasRect.left;
    const ty = tr.top + tr.height / 2 - canvasRect.top;
    const targetBox = groupBoxMap.get(group);
    let lane = targetBox
      ? targetBox.offsetLeft + targetBox.offsetWidth - 4
      : tx + 14;
    sources.forEach(function (sourceId) {
      const source = canvas.querySelector(
        '.math-item[data-id="' + sourceId + '"]');
      if (!source || source === card) return;
      const sr = source.getBoundingClientRect();
      const sx = sr.right - canvasRect.left;
      const sy = sr.top + sr.height / 2 - canvasRect.top;
      const laneX = Math.max(lane, sx + 8, tx + 8);
      const color = (card.style.getPropertyValue('--group-color') || '').trim()
        || 'var(--accent)';
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', 'M ' + sx + ' ' + sy + ' C ' + laneX + ' ' + sy
        + ', ' + laneX + ' ' + ty + ', ' + tx + ' ' + ty);
      path.setAttribute('stroke', color);
      path.setAttribute('marker-end', 'url(#link-arrow)');
      layer.appendChild(path);
    });
  });
}

function buildClusters() {
  const items = Array.from(canvas.querySelectorAll('.math-item'));
  items.forEach(function (item) {
    if (!isPinned(item)) item.style.width = '';
  });
  const grouped = new Map();
  items.forEach(function (item) {
    if (isPinned(item)) return;
    const group = item.dataset.group || '';
    if (!group) return;
    if (!grouped.has(group)) grouped.set(group, []);
    grouped.get(group).push(item);
  });
  const visibleGroups = new Map();
  grouped.forEach(function (cards, group) {
    if (cards.length >= 2) visibleGroups.set(group, cards);
  });
  visibleGroups.forEach(function (cards) {
    let maxWidth = 0;
    cards.forEach(function (card) {
      const width = Math.ceil(card.getBoundingClientRect().width);
      if (width > maxWidth) maxWidth = width;
    });
    cards.forEach(function (card) { card.style.width = maxWidth + 'px'; });
  });
  const emitted = new Set();
  const clusters = [];
  items.forEach(function (item) {
    if (isPinned(item)) return;
    const group = item.dataset.group || '';
    if (group && visibleGroups.has(group)) {
      if (emitted.has(group)) return;
      emitted.add(group);
      const cards = visibleGroups.get(group);
      let innerWidth = 0;
      const heights = [];
      cards.forEach(function (card) {
        const rect = card.getBoundingClientRect();
        const width = Math.ceil(rect.width);
        const height = Math.ceil(rect.height) || 1;
        if (width > innerWidth) innerWidth = width;
        heights.push(height);
      });
      let contentHeight = 0;
      heights.forEach(function (height, index) {
        contentHeight += height + (index ? GROUP_GAP : 0);
      });
      const color = (cards[0].style.getPropertyValue('--group-color') || '').trim();
      clusters.push({
        kind: 'group', group: group, cards: cards, heights: heights,
        width: innerWidth + 2 * GROUP_PAD_X,
        headerHeight: GROUP_PAD_TOP + GROUP_HEADER_H + GROUP_HEADER_GAP,
        height: GROUP_PAD_TOP + GROUP_HEADER_H + GROUP_HEADER_GAP
          + contentHeight + GROUP_PAD_BOTTOM,
        color: color
      });
      return;
    }
    const rect = item.getBoundingClientRect();
    const height = Math.ceil(rect.height) || 1;
    clusters.push({
      kind: 'single', cards: [item], heights: [height],
      width: Math.max(1, Math.ceil(rect.width)), height: height
    });
  });
  return clusters;
}

function splitFreeRects(rects, used) {
  const pieces = [];
  rects.forEach(function (rect) {
    if (used.x >= rect.x + rect.w - 0.01 || used.x + used.w <= rect.x + 0.01
        || used.y >= rect.y + rect.h - 0.01 || used.y + used.h <= rect.y + 0.01) {
      pieces.push(rect);
      return;
    }
    if (used.x > rect.x + 0.01) {
      pieces.push({x: rect.x, y: rect.y, w: used.x - rect.x, h: rect.h});
    }
    if (used.x + used.w < rect.x + rect.w - 0.01) {
      pieces.push({
        x: used.x + used.w, y: rect.y,
        w: rect.x + rect.w - (used.x + used.w), h: rect.h
      });
    }
    if (used.y > rect.y + 0.01) {
      pieces.push({x: rect.x, y: rect.y, w: rect.w, h: used.y - rect.y});
    }
    if (used.y + used.h < rect.y + rect.h - 0.01) {
      pieces.push({
        x: rect.x, y: used.y + used.h, w: rect.w,
        h: rect.y + rect.h - (used.y + used.h)
      });
    }
  });
  const unique = new Map();
  pieces.forEach(function (rect) {
    if (rect.w <= 0.01 || rect.h <= 0.01) return;
    const key = [rect.x, rect.y, rect.w, rect.h].map(function (v) {
      return Math.round(v * 100) / 100;
    }).join(',');
    if (!unique.has(key)) unique.set(key, rect);
  });
  const list = Array.from(unique.values());
  const result = [];
  list.forEach(function (a) {
    let contained = false;
    list.forEach(function (b) {
      if (a === b) return;
      if (a.x >= b.x - 0.01 && a.y >= b.y - 0.01
          && a.x + a.w <= b.x + b.w + 0.01
          && a.y + a.h <= b.y + b.h + 0.01) {
        contained = true;
      }
    });
    if (!contained) result.push(a);
  });
  return result.length ? result : list;
}

function packClusters(clusters, contentWidth, obstacles) {
  const gap = LAYOUT_GAP;
  let free = [{x: 0, y: 0, w: contentWidth, h: 100000}];
  (obstacles || []).forEach(function (obstacle) {
    const x1 = Math.max(0, obstacle.x - gap);
    const y1 = Math.max(0, obstacle.y - gap);
    const x2 = Math.min(contentWidth, obstacle.x + obstacle.w + gap);
    const y2 = obstacle.y + obstacle.h + gap;
    if (x2 > x1 + 0.01 && y2 > y1 + 0.01) {
      free = splitFreeRects(free, {x: x1, y: y1, w: x2 - x1, h: y2 - y1});
    }
  });
  const places = [];
  clusters.forEach(function (cluster) {
    let best = null;
    free.forEach(function (rect) {
      if (rect.w + 0.01 < cluster.width || rect.h + 0.01 < cluster.height) return;
      if (!best || rect.y < best.y - 0.01
          || (Math.abs(rect.y - best.y) <= 0.01 && rect.x < best.x)) {
        best = {x: rect.x, y: rect.y};
      }
    });
    if (!best) {
      let bottom = 0;
      free.forEach(function (rect) {
        if (rect.y > bottom) bottom = rect.y;
      });
      best = {x: 0, y: bottom};
    }
    places.push(best);
    free = splitFreeRects(free, {
      x: best.x, y: best.y,
      w: cluster.width + gap, h: cluster.height + gap
    });
  });
  return places;
}

function runAutoLayout() {
  const wrap = document.getElementById('canvas-wrap');
  const clusters = buildClusters();
  if (!wrap) return [];
  const allItems = Array.from(canvas.querySelectorAll('.math-item'));
  const baseWidth = Math.max(280, Math.floor(wrap.clientWidth - 32));
  let maxClusterWidth = 0;
  clusters.forEach(function (cluster) {
    if (cluster.width > maxClusterWidth) maxClusterWidth = cluster.width;
  });
  const pad = Math.max(0, Math.min(LAYOUT_PAD,
    Math.floor((baseWidth - maxClusterWidth) / 2)));
  const pinned = [];
  let maxPinnedRight = 0;
  let maxPinnedBottom = 0;
  allItems.forEach(function (item) {
    if (!isPinned(item)) return;
    const rect = item.getBoundingClientRect();
    const width = Math.max(1, Math.ceil(rect.width));
    const height = Math.max(1, Math.ceil(rect.height));
    const left = parseFloat(item.style.left) || 0;
    const top = parseFloat(item.style.top) || 0;
    const relX = Math.max(0, left - pad);
    const relY = Math.max(0, top - pad);
    pinned.push({
      item: item, x: relX, y: relY, w: width, h: height,
      left: left, top: top
    });
    if (relX + width > maxPinnedRight) maxPinnedRight = relX + width;
    if (top + height > maxPinnedBottom) maxPinnedBottom = top + height;
  });
  const contentWidth = Math.max(baseWidth - 2 * pad, maxClusterWidth,
    maxPinnedRight);
  if (!clusters.length && !pinned.length) {
    removeUnusedGroupBoxes(new Set());
    canvas.style.width = baseWidth + 'px';
    canvas.style.height = Math.max(360, wrap.clientHeight - 32) + 'px';
    updateEmptyHint();
    return [];
  }
  const places = packClusters(clusters, contentWidth, pinned);
  const positions = [];
  const activeGroups = new Set();
  let maxBottom = maxPinnedBottom;
  clusters.forEach(function (cluster, index) {
    const x = pad + places[index].x;
    const y = pad + places[index].y;
    if (cluster.kind === 'group') {
      activeGroups.add(cluster.group);
      const box = ensureGroupBox(cluster.group);
      box.style.left = x + 'px';
      box.style.top = y + 'px';
      box.style.width = cluster.width + 'px';
      box.style.height = cluster.height + 'px';
      if (cluster.color) box.style.setProperty('--group-color', cluster.color);
      else box.style.removeProperty('--group-color');
      const label = (T.group_label || '步骤组 {group} · {count} 张')
        .replace('{group}', cluster.group)
        .replace('{count}', String(cluster.cards.length));
      if (box._labelText) box._labelText.textContent = label;
      let cardY = y + cluster.headerHeight;
      const cardX = x + GROUP_PAD_X;
      cluster.cards.forEach(function (card, cardIndex) {
        card.style.left = cardX + 'px';
        card.style.top = cardY + 'px';
        positions.push({
          id: card.dataset.id,
          x: Math.round(cardX),
          y: Math.round(cardY)
        });
        cardY += cluster.heights[cardIndex] + GROUP_GAP;
      });
      maxBottom = Math.max(maxBottom, y + cluster.height);
    } else {
      const card = cluster.cards[0];
      card.style.left = x + 'px';
      card.style.top = y + 'px';
      positions.push({
        id: card.dataset.id,
        x: Math.round(x),
        y: Math.round(y)
      });
      maxBottom = Math.max(maxBottom, y + cluster.height);
    }
  });
  pinned.forEach(function (entry) {
    positions.push({
      id: entry.item.dataset.id,
      x: Math.round(entry.left),
      y: Math.round(entry.top)
    });
  });
  removeUnusedGroupBoxes(activeGroups);
  const canvasWidth = Math.max(baseWidth, contentWidth + 2 * pad);
  const canvasHeight = Math.max(360, maxBottom);
  canvas.style.width = canvasWidth + 'px';
  canvas.style.height = canvasHeight + 'px';
  updateEmptyHint();
  return positions;
}

function sendPositions(positions, commit) {
  if (window.bridge && window.bridge.layoutItems) {
    try {
      window.bridge.layoutItems(JSON.stringify({
        items: positions, commit: !!commit
      }));
    } catch (err) {}
  }
}

function scheduleAutoLayout(commit, focusId) {
  if (layoutMode !== 'auto') return;
  if (commit) layoutCommit = true;
  if (focusId) layoutFocusId = focusId;
  if (layoutTimer !== null) clearTimeout(layoutTimer);
  layoutTimer = setTimeout(flushAutoLayout, 30);
}

function flushAutoLayout() {
  layoutTimer = null;
  if (layoutMode !== 'auto') {
    layoutCommit = false;
    layoutFocusId = null;
    return;
  }
  const commit = layoutCommit;
  const focusId = layoutFocusId;
  layoutCommit = false;
  layoutFocusId = null;
  const positions = runAutoLayout();
  if (selectedId) {
    const group = document.getElementById(selectedId);
    if (group) selectNode(group, false);
  }
  hideBadge();
  setHover(null);
  refreshGroupFocusClasses();
  updateGroupLinks();
  if (focusId) focusItem(focusId);
  sendPositions(positions, commit);
}

function ensureFreeCanvasSize() {
  const wrap = document.getElementById('canvas-wrap');
  if (!wrap) return;
  let maxRight = 0;
  let maxBottom = 0;
  canvas.querySelectorAll('.math-item').forEach(function (item) {
    const left = parseFloat(item.style.left) || 0;
    const top = parseFloat(item.style.top) || 0;
    const right = left + (item.offsetWidth || 0);
    const bottom = top + (item.offsetHeight || 0);
    if (right > maxRight) maxRight = right;
    if (bottom > maxBottom) maxBottom = bottom;
  });
  const width = Math.max(2200, Math.floor(wrap.clientWidth - 32), maxRight + 40);
  const height = Math.max(1400, Math.floor(wrap.clientHeight - 32), maxBottom + 40);
  canvas.style.width = width + 'px';
  canvas.style.height = height + 'px';
}

function findFreeSpot(item) {
  const rect = item.getBoundingClientRect();
  const width = Math.ceil(rect.width) || item.offsetWidth;
  const height = Math.ceil(rect.height) || item.offsetHeight;
  const wrap = document.getElementById('canvas-wrap');
  const viewWidth = wrap && wrap.clientWidth > 32 ? wrap.clientWidth - 32 : canvas.clientWidth;
  const maxX = Math.max(24, Math.min(canvas.clientWidth, viewWidth) - width - 24);
  const maxY = Math.max(24, canvas.clientHeight - height - 24);
  for (let y = 24; y <= maxY; y += 40) {
    for (let x = 24; x <= maxX; x += 40) {
      item.style.left = x + 'px';
      item.style.top = y + 'px';
      if (overlappingItems(item.getBoundingClientRect(), item, 12).length === 0) {
        return {x: x, y: y};
      }
    }
  }
  const fallbackY = Math.max(24, maxY + 40);
  item.style.left = '24px';
  item.style.top = fallbackY + 'px';
  return {x: 24, y: fallbackY};
}

function setLayoutMode(mode) {
  const next = (mode === 'free') ? 'free' : 'auto';
  if (layoutTimer !== null) {
    clearTimeout(layoutTimer);
    layoutTimer = null;
  }
  layoutCommit = false;
  layoutFocusId = null;
  layoutMode = next;
  canvas.classList.toggle('free-mode', layoutMode === 'free');
  clearGroupHoverClasses();
  hoveredGroup = null;
  if (layoutMode === 'free') {
    focusedGroup = null;
    removeUnusedGroupBoxes(new Set());
    refreshGroupFocusClasses();
    updateGroupLinks();
    ensureFreeCanvasSize();
    updateEmptyHint();
  } else {
    refreshGroupFocusClasses();
    scheduleAutoLayout(false);
  }
}

function refreshAutoLayout() {
  if (layoutMode === 'auto') scheduleAutoLayout(false);
  else setLayoutMode('auto');
}

function createItemElement(data) {
  const item = document.createElement('div');
  item.className = 'math-item';
  item.dataset.id = data.id;
  item.dataset.kind = data.kind || 'expression';
  item.dataset.role = data.role || '';
  item.dataset.group = data.group || '';
  item._sources = Array.isArray(data.sources) ? data.sources.map(String) : [];
  applyPinnedVisual(item, !!data.pinned);
  if (data.color) item.style.setProperty('--group-color', data.color);
  item.addEventListener('contextmenu', function (event) {
    event.preventDefault();
    event.stopPropagation();
    openCardMenu(item.dataset.id, event.clientX, event.clientY);
  });

  const handle = document.createElement('div');
  handle.className = 'drag-handle';
  handle.textContent = '⠿';
  handle.title = T.drag_handle;
  handle.addEventListener('pointerdown', startDrag);
  handle.addEventListener('pointermove', moveDrag);
  handle.addEventListener('pointerup', endDrag);
  handle.addEventListener('pointercancel', endDrag);
  handle.addEventListener('click', function (event) { event.stopPropagation(); });

  const title = document.createElement('div');
  title.className = 'card-title';
  title.textContent = data.title || '';
  title.title = T.edit_title;
  title.addEventListener('dblclick', function (event) {
    event.preventDefault();
    event.stopPropagation();
    startTitleEdit(item);
  });
  const top = document.createElement('div');
  top.className = 'card-top';
  top.appendChild(title);

  const content = document.createElement('div');
  content.className = 'item-content';
  content.textContent = '$$' + data.latex + '$$';

  const layer = document.createElement('div');
  layer.className = 'action-layer';

  const actions = document.createElement('div');
  actions.className = 'card-actions';
  const copyButton = document.createElement('button');
  copyButton.type = 'button';
  copyButton.className = 'card-button';
  copyButton.textContent = T.copy;
  copyButton.title = T.copy_title;
  copyButton.addEventListener('click', function (event) {
    event.preventDefault();
    event.stopPropagation();
    if (window.bridge && window.bridge.copyItem) {
      try { window.bridge.copyItem(item.dataset.id); } catch (err) {}
    }
  });
  const deleteButton = document.createElement('button');
  deleteButton.type = 'button';
  deleteButton.className = 'card-button delete';
  deleteButton.textContent = T.delete;
  deleteButton.title = T.delete_title;
  deleteButton.addEventListener('click', function (event) {
    event.preventDefault();
    event.stopPropagation();
    if (window.bridge && window.bridge.deleteItem) {
      try { window.bridge.deleteItem(item.dataset.id); } catch (err) {}
    }
  });
  const collapseButton = document.createElement('button');
  collapseButton.type = 'button';
  collapseButton.className = 'card-button collapse';
  collapseButton.textContent = T.collapse;
  collapseButton.title = T.collapse_title;
  collapseButton.addEventListener('click', function (event) {
    event.preventDefault();
    event.stopPropagation();
    toggleCollapse(item);
  });
  const storeButton = document.createElement('button');
  storeButton.type = 'button';
  storeButton.className = 'card-button store';
  storeButton.textContent = T.store_button;
  storeButton.title = T.store_button;
  storeButton.addEventListener('click', function (event) {
    event.preventDefault();
    event.stopPropagation();
    if (window.bridge && window.bridge.storeItem) {
      try { window.bridge.storeItem(item.dataset.id); } catch (err) {}
    }
  });
  actions.append(copyButton, storeButton, deleteButton, collapseButton);

  item.dataset.groupSize = (typeof data.group_size === 'number') ? String(data.group_size) : '1';
  item.dataset.source = data.latex || '';
  item.dataset.plain = data.plain || '';
  const origin = document.createElement('div');
  origin.className = 'card-origin';
  origin.textContent = (data.ref ? '#' + data.ref : '')
    + (data.origin ? '  ' + data.origin : '');
  origin.title = origin.textContent;
  const foot = document.createElement('div');
  foot.className = 'card-foot';
  foot.append(origin, actions);
  item.append(handle, top, content, layer, foot);
  const checkMark = data.check === 'ok' ? '✓' : (data.check === 'bad' ? '⚠' : '');
  const noteText = [checkMark, data.note || ''].filter(Boolean).join(' ');
  if (noteText) {
    const note = document.createElement('div');
    note.className = 'card-note';
    note.textContent = noteText;
    if (checkMark) {
      note.title = data.check === 'ok' ? T.check_ok : T.check_bad;
      if (data.check === 'bad') note.classList.add('failed');
    }
    top.appendChild(note);
  }
  const guards = Array.isArray(data.guards) ? data.guards : [];
  if (guards.length) {
    const guard = document.createElement('div');
    guard.className = 'card-guard';
    guard.textContent = guards.join('，');
    guard.title = T.guard_title.replace('{text}', guards.join('；'));
    item.insertBefore(guard, foot);
  }
  const pick = document.createElement('div');
  pick.className = 'card-pick';
  pick.title = T.pick_title;
  pick.addEventListener('click', function (event) {
    event.preventDefault();
    event.stopPropagation();
    togglePick(item.dataset.id);
  });
  item.appendChild(pick);
  item._actions = data.actions || [];
  item.dataset.caption = data.caption || '';
  if (data.collapsed) setCollapsed(item, true);
  item.addEventListener('click', function (event) {
    if (Date.now() < suppressClickUntil) return;
    if (event.target.closest('g[id]')) return;
    if (event.target.closest('.card-button, .card-title, .drag-handle, .title-input, .card-pick')) return;
    if (event.shiftKey) {
      togglePick(item.dataset.id);
    } else {
      picked.clear();
      picked.add(item.dataset.id);
      syncPicked();
    }
    if (window.bridge && window.bridge.selectCard) {
      try { window.bridge.selectCard(item.dataset.id); } catch (err) {}
    }
  });
  return item;
}

function startTitleEdit(item) {
  const title = item.querySelector('.card-title');
  if (!title || title.querySelector('input')) return;
  const previous = title.textContent || '';
  const input = document.createElement('input');
  input.className = 'title-input';
  input.type = 'text';
  input.value = previous;
  title.textContent = '';
  title.appendChild(input);
  input.focus();
  input.select();
  let done = false;
  const finish = function (save) {
    if (done) return;
    done = true;
    const text = save ? input.value.trim() : previous;
    title.textContent = text;
    if (save && window.bridge && window.bridge.setTitle) {
      try { window.bridge.setTitle(item.dataset.id, text); } catch (err) {}
    }
  };
  input.addEventListener('keydown', function (event) {
    if (event.key === 'Enter') { event.preventDefault(); finish(true); }
    else if (event.key === 'Escape') { event.preventDefault(); finish(false); }
  });
  input.addEventListener('blur', function () { finish(true); });
  input.addEventListener('click', function (event) { event.stopPropagation(); });
  input.addEventListener('dblclick', function (event) { event.stopPropagation(); });
}

function selectCardById(itemId) {
  clearSelection(false);
  let target = null;
  canvas.querySelectorAll('.math-item').forEach(function (el) {
    const matched = el.dataset.id === itemId;
    el.classList.toggle('selected', matched);
    if (matched) target = el;
  });
  highlightGroup(target ? target.dataset.group : null);
}

function focusItem(itemId) {
  const item = canvas.querySelector('.math-item[data-id="' + itemId + '"]');
  if (!item) return;
  const wrap = document.getElementById('canvas-wrap');
  if (!wrap) return;
  const ir = item.getBoundingClientRect();
  const wr = wrap.getBoundingClientRect();
  if (ir.right > wr.right) wrap.scrollLeft += ir.right - wr.right + 16;
  if (ir.left < wr.left) wrap.scrollLeft -= wr.left - ir.left + 16;
  if (ir.bottom > wr.bottom) wrap.scrollTop += ir.bottom - wr.bottom + 16;
  if (ir.top < wr.top) wrap.scrollTop -= wr.top - ir.top + 16;
}

function setItemMeta(itemId, ref, group, color, origin, groupSize, sourcesJson) {
  const item = canvas.querySelector('.math-item[data-id="' + itemId + '"]');
  if (!item) return;
  item.dataset.group = group || '';
  if (color) item.style.setProperty('--group-color', color);
  else item.style.removeProperty('--group-color');
  const target = item.querySelector('.card-origin');
  if (target) {
    target.textContent = (ref ? '#' + ref : '') + (origin ? '  ' + origin : '');
    target.title = target.textContent;
  }
  if (typeof groupSize === 'number') item.dataset.groupSize = String(groupSize);
  if (Array.isArray(sourcesJson)) {
    item._sources = sourcesJson.map(String);
  } else if (typeof sourcesJson === 'string') {
    try {
      const parsed = JSON.parse(sourcesJson);
      item._sources = Array.isArray(parsed) ? parsed.map(String) : [];
    } catch (err) {}
  }
  if (activeGroup) highlightGroup(activeGroup);
  scheduleAutoLayout(false);
  refreshGroupFocusClasses();
  updateGroupLinks();
}

function setCollapsedById(itemId, collapsed) {
  const item = document.querySelector('.math-item[data-id="' + itemId + '"]');
  if (!item) return;
  setCollapsed(item, !!collapsed);
  if (layoutMode === 'auto') scheduleAutoLayout(false);
  else ensureFreeCanvasSize();
}

function setCollapsed(item, collapsed) {
  item.classList.toggle('collapsed', collapsed);
  const button = item.querySelector('.card-button.collapse');
  if (button) button.textContent = collapsed ? T.expand_card : T.collapse_card;
}

async function toggleCollapse(item) {
  const collapsed = !item.classList.contains('collapsed');
  const content = item.querySelector('.item-content');
  if (collapsed) {
    clearSelection(false);
    setHover(null);
    hideBadge();
    item.querySelectorAll('.hit-area').forEach(function (rect) { rect.remove(); });
    const layer = item.querySelector('.action-layer');
    if (layer) layer.textContent = '';
  }
  setCollapsed(item, collapsed);
  content.textContent = '$$' + (item.dataset.source || '') + '$$';
  try {
    await queueTypeset(item);
    if (!collapsed) {
      installHitAreas(item);
      installActionAreas(item);
    }
  } catch (err) {
    content.classList.add('error');
    content.textContent = String(err);
  }
  if (window.bridge && window.bridge.setCollapsed) {
    try { window.bridge.setCollapsed(item.dataset.id, collapsed); } catch (err) {}
  }
  if (layoutMode === 'auto') scheduleAutoLayout(false);
  else ensureFreeCanvasSize();
}

function typesetItem(item) {
  const content = item.querySelector('.item-content');
  return window.ensureMathJax().then(function () {
    return MathJax.typesetPromise([content]);
  });
}

function queueTypeset(item) {
  const task = function () { return typesetItem(item); };
  typesetQueue = typesetQueue.then(task, task);
  return typesetQueue;
}

async function addItem(data) {
  const item = createItemElement(data);
  item.style.left = '0px';
  item.style.top = '0px';
  canvas.appendChild(item);
  registerMeta(data.id, data.meta);
  try {
    await queueTypeset(item);
    installHitAreas(item);
    installActionAreas(item);
  } catch (err) {
    const content = item.querySelector('.item-content');
    content.classList.add('error');
    content.textContent = String(err);
  }
  if (layoutMode === 'auto') {
    scheduleAutoLayout(true, item.dataset.id);
  } else {
    const pos = findFreeSpot(item);
    updateEmptyHint();
    focusItem(item.dataset.id);
    sendPositions([{id: item.dataset.id, x: pos.x, y: pos.y}], true);
  }
}

async function updateItem(itemId, source, meta, selectId, kind, note, plain, role) {
  const item = Array.from(canvas.querySelectorAll('.math-item')).find(function (el) {
    return el.dataset.id === itemId;
  });
  if (!item) return;
  clearSelection(false);
  setHover(null);
  hideBadge();
  registerMeta(itemId, meta);
  item.dataset.kind = kind || 'expression';
  item.dataset.role = role || '';
  let noteElement = item.querySelector('.card-note');
  if (note) {
    if (!noteElement) {
      noteElement = document.createElement('div');
      noteElement.className = 'card-note';
      const top = item.querySelector('.card-top');
      if (top) {
        top.appendChild(noteElement);
      } else {
        item.appendChild(noteElement);
      }
    }
    noteElement.textContent = note;
  } else if (noteElement) {
    noteElement.remove();
  }
  item.dataset.source = source;
  item.dataset.plain = plain || '';
  const content = item.querySelector('.item-content');
  content.classList.remove('error');
  content.textContent = '$$' + source + '$$';
  try {
    await queueTypeset(item);
    item.querySelectorAll('.hit-area').forEach(function (rect) { rect.remove(); });
    installHitAreas(item);
    installActionAreas(item);
    if (selectId) selectById(selectId);
  } catch (err) {
    content.classList.add('error');
    content.textContent = String(err);
  }
  if (layoutMode === 'auto') scheduleAutoLayout(false);
  else ensureFreeCanvasSize();
}

async function setCanvas(items) {
  clearCanvas();
  for (const data of items) {
    const item = createItemElement(data);
    item.style.left = (data.x || 0) + 'px';
    item.style.top = (data.y || 0) + 'px';
    canvas.appendChild(item);
    registerMeta(data.id, data.meta);
    try {
      await queueTypeset(item);
      installHitAreas(item);
      installActionAreas(item);
    } catch (err) {
      const content = item.querySelector('.item-content');
      content.classList.add('error');
      content.textContent = String(err);
    }
  }
  updateEmptyHint();
  if (layoutMode === 'auto') scheduleAutoLayout(false);
  else ensureFreeCanvasSize();
}

function clearCanvas() {
  clearSelection(false);
  setHover(null);
  hideBadge();
  picked.clear();
  selectionActions = [];
  canvas.querySelectorAll('.math-item').forEach(function (item) { item.remove(); });
  groupBoxMap.forEach(function (box) { box.remove(); });
  groupBoxMap.clear();
  nodeMeta = {};
  updateEmptyHint();
  updateGroupLinks();
  if (layoutMode === 'auto') scheduleAutoLayout(false);
  else ensureFreeCanvasSize();
  syncPicked();
}

function removeItem(itemId) {
  const item = Array.from(canvas.querySelectorAll('.math-item')).find(function (el) {
    return el.dataset.id === itemId;
  });
  if (!item) return;
  if (selectedId && selectedId.indexOf(itemId + '__') === 0) clearSelection(false);
  unregisterMeta(itemId);
  item.remove();
  if (picked.delete(itemId)) syncPicked();
  updateEmptyHint();
  updateGroupLinks();
  if (layoutMode === 'auto') scheduleAutoLayout(false);
  else ensureFreeCanvasSize();
}

function hideSnapGuides() {
  const vertical = document.getElementById('snap-guide-v');
  const horizontal = document.getElementById('snap-guide-h');
  if (vertical) vertical.style.display = 'none';
  if (horizontal) horizontal.style.display = 'none';
}

function snapDragPosition(item, left, top) {
  const GRID = 8;
  const THRESHOLD = 6;
  const canvasRect = canvas.getBoundingClientRect();
  const width = item.offsetWidth;
  const height = item.offsetHeight;
  const xs = [0, canvas.clientWidth / 2, canvas.clientWidth];
  const ys = [0, canvas.clientHeight / 2, canvas.clientHeight];
  canvas.querySelectorAll('.math-item').forEach(function (other) {
    if (other === item) return;
    const rect = other.getBoundingClientRect();
    const ox = rect.left - canvasRect.left;
    const oy = rect.top - canvasRect.top;
    xs.push(ox, ox + rect.width / 2, ox + rect.width);
    ys.push(oy, oy + rect.height / 2, oy + rect.height);
  });
  let snappedLeft = Math.round(left / GRID) * GRID;
  let snappedTop = Math.round(top / GRID) * GRID;
  let guideX = null;
  let guideY = null;
  const xEdges = [left, left + width / 2, left + width];
  let bestDx = THRESHOLD + 1;
  for (let i = 0; i < xEdges.length; i += 1) {
    for (let j = 0; j < xs.length; j += 1) {
      const dx = xs[j] - xEdges[i];
      if (Math.abs(dx) <= THRESHOLD && Math.abs(dx) < Math.abs(bestDx)) {
        bestDx = dx;
        guideX = xs[j];
      }
    }
  }
  if (guideX !== null) snappedLeft = left + bestDx;
  const yEdges = [top, top + height / 2, top + height];
  let bestDy = THRESHOLD + 1;
  for (let i = 0; i < yEdges.length; i += 1) {
    for (let j = 0; j < ys.length; j += 1) {
      const dy = ys[j] - yEdges[i];
      if (Math.abs(dy) <= THRESHOLD && Math.abs(dy) < Math.abs(bestDy)) {
        bestDy = dy;
        guideY = ys[j];
      }
    }
  }
  if (guideY !== null) snappedTop = top + bestDy;
  const maxLeft = Math.max(0, canvas.clientWidth - width);
  const maxTop = Math.max(0, canvas.clientHeight - height);
  snappedLeft = Math.max(0, Math.min(snappedLeft, maxLeft));
  snappedTop = Math.max(0, Math.min(snappedTop, maxTop));
  return {
    left: snappedLeft, top: snappedTop,
    guideX: guideX, guideY: guideY, canvasRect: canvasRect
  };
}

function showSnapGuides(snap) {
  const vertical = document.getElementById('snap-guide-v');
  const horizontal = document.getElementById('snap-guide-h');
  if (!vertical || !horizontal) return;
  if (snap.guideX !== null) {
    vertical.style.display = 'block';
    vertical.style.left = Math.round(snap.canvasRect.left + snap.guideX) + 'px';
    vertical.style.top = Math.round(snap.canvasRect.top) + 'px';
    vertical.style.height = Math.round(snap.canvasRect.height) + 'px';
  } else {
    vertical.style.display = 'none';
  }
  if (snap.guideY !== null) {
    horizontal.style.display = 'block';
    horizontal.style.top = Math.round(snap.canvasRect.top + snap.guideY) + 'px';
    horizontal.style.left = Math.round(snap.canvasRect.left) + 'px';
    horizontal.style.width = Math.round(snap.canvasRect.width) + 'px';
  } else {
    horizontal.style.display = 'none';
  }
}

function pointInRect(x, y, rect) {
  return x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom;
}

function groupHeaderAtPoint(clientX, clientY, excludeGroup) {
  let found = null;
  groupBoxMap.forEach(function (box, group) {
    if (group === excludeGroup) return;
    const rect = box.getBoundingClientRect();
    const headerBottom = rect.top + GROUP_PAD_TOP + GROUP_HEADER_H + GROUP_HEADER_GAP;
    if (clientX >= rect.left && clientX <= rect.right
        && clientY >= rect.top && clientY <= headerBottom) {
      found = group;
    }
  });
  return found;
}

function requestGroupChange(itemId, group) {
  if (window.bridge && window.bridge.setGroup) {
    try { window.bridge.setGroup(itemId, group || ''); } catch (err) {}
  }
}

function updatePinState(item, pinned, x, y) {
  applyPinnedVisual(item, pinned);
  if (pinned) {
    item.style.left = x + 'px';
    item.style.top = y + 'px';
  }
  if (window.bridge && window.bridge.setPinned) {
    try {
      window.bridge.setPinned(item.dataset.id, pinned ? x : 0, pinned ? y : 0, !!pinned);
    } catch (err) {}
  }
  scheduleAutoLayout(false);
}

function togglePinned(itemId) {
  const item = canvas.querySelector('.math-item[data-id="' + itemId + '"]');
  if (!item || layoutMode !== 'auto') return;
  if (isPinned(item)) {
    updatePinState(item, false, 0, 0);
  } else {
    const x = parseFloat(item.style.left) || 0;
    const y = parseFloat(item.style.top) || 0;
    updatePinState(item, true, x, y);
  }
  scheduleAutoLayout(false);
}

function dragPairKey(dragged, other) {
  const kindA = dragged.dataset.kind || 'expression';
  const kindB = other.dataset.kind || 'expression';
  const roleA = dragged.dataset.role || (kindA === 'expression' ? 'expression' : '');
  const roleB = other.dataset.role || (kindB === 'expression' ? 'expression' : '');
  if (kindA === 'point' && kindB === 'point') return 'point_pair';
  if ((kindA === 'point' && roleB === 'line') || (kindB === 'point' && roleA === 'line')) {
    return 'point_line';
  }
  if (kindA === 'equation' && kindB === 'equation') return 'system';
  if (roleA === 'expression' && roleB === 'expression') return 'expression_pair';
  return '';
}

function dragTargetEntry(item, entries, clientX, clientY) {
  if (!entries.length) return null;
  const atPointer = entries.find(function (entry) {
    return pointInRect(clientX, clientY, entry.item.getBoundingClientRect());
  });
  if (atPointer) return atPointer;
  const rect = item.getBoundingClientRect();
  const centerX = rect.left + rect.width / 2;
  const centerY = rect.top + rect.height / 2;
  const atCenter = entries.find(function (entry) {
    return pointInRect(centerX, centerY, entry.item.getBoundingClientRect());
  });
  if (atCenter) return atCenter;
  return entries[0];
}

function hideDragHints() {
  const layer = document.getElementById('drag-hints');
  if (!layer) return;
  layer.classList.remove('active');
  layer.innerHTML = '';
  dragHints = [];
}

function updateDragHints(item, clientX, clientY) {
  if (!dragHints.length) return;
  const rect = item.getBoundingClientRect();
  const overlaps = [];
  dragHints.forEach(function (entry) {
    const box = entry.item.getBoundingClientRect();
    entry.el.style.left = box.left + 'px';
    entry.el.style.top = box.top + 'px';
    entry.el.style.width = box.width + 'px';
    entry.el.style.height = box.height + 'px';
    entry.el.classList.remove('over');
    const area = overlapArea(rect, box, 8);
    if (area > 0) overlaps.push({item: entry.item, el: entry.el, area: area});
  });
  overlaps.sort(function (a, b) { return b.area - a.area; });
  const target = dragTargetEntry(item, overlaps, clientX, clientY);
  if (target) target.el.classList.add('over');
}

function showDragHints(item, clientX, clientY) {
  const layer = document.getElementById('drag-hints');
  if (!layer) return;
  layer.innerHTML = '';
  dragHints = [];
  canvas.querySelectorAll('.math-item').forEach(function (other) {
    if (other === item) return;
    const compatible = !!dragPairKey(item, other);
    const box = document.createElement('div');
    box.className = 'drag-hint ' + (compatible ? 'ok' : 'no');
    const label = document.createElement('span');
    label.className = 'drag-hint-label';
    label.textContent = compatible ? T.drag_ok : T.drag_no;
    box.appendChild(label);
    layer.appendChild(box);
    dragHints.push({item: other, el: box});
  });
  layer.classList.add('active');
  updateDragHints(item, clientX, clientY);
}

function startDrag(event) {
  if (event.button !== 0) return;
  const item = event.currentTarget.closest('.math-item');
  if (!item) return;
  event.preventDefault();
  event.stopPropagation();
  hideSnapGuides();
  dragState = {
    item: item,
    pointerId: event.pointerId,
    startX: event.clientX,
    startY: event.clientY,
    originLeft: parseFloat(item.style.left) || 0,
    originTop: parseFloat(item.style.top) || 0,
    moved: false
  };
  item.classList.add('dragging');
  item.style.zIndex = 9;
  try { event.currentTarget.setPointerCapture(event.pointerId); } catch (err) {}
  clearSelection(false);
  setHover(null);
  hideBadge();
  showDragHints(item, event.clientX, event.clientY);
}

function moveDrag(event) {
  if (!dragState) return;
  const dx = event.clientX - dragState.startX;
  const dy = event.clientY - dragState.startY;
  if (Math.abs(dx) + Math.abs(dy) > 3) dragState.moved = true;
  const item = dragState.item;
  let left = dragState.originLeft + dx;
  let top = dragState.originTop + dy;
  left = Math.max(0, Math.min(left, canvas.clientWidth - item.offsetWidth));
  top = Math.max(0, Math.min(top, canvas.clientHeight - item.offsetHeight));
  const snapped = snapDragPosition(item, left, top);
  item.style.left = snapped.left + 'px';
  item.style.top = snapped.top + 'px';
  showSnapGuides(snapped);
  updateDragHints(item, event.clientX, event.clientY);
}

function endDrag(event) {
  if (!dragState) return;
  const state = dragState;
  dragState = null;
  hideDragHints();
  hideSnapGuides();
  const item = state.item;
  item.classList.remove('dragging');
  item.style.zIndex = '';
  try { event.currentTarget.releasePointerCapture(state.pointerId); } catch (err) {}
  if (!state.moved) return;
  suppressClickUntil = Date.now() + 300;
  const storage = document.getElementById('storage-panel');
  if (storage) {
    const bounds = storage.getBoundingClientRect();
    if (event.clientX >= bounds.left && event.clientX <= bounds.right
        && event.clientY >= bounds.top && event.clientY <= bounds.bottom) {
      item.style.left = state.originLeft + 'px';
      item.style.top = state.originTop + 'px';
      if (window.bridge && window.bridge.storeItem) {
        try { window.bridge.storeItem(item.dataset.id); } catch (err) {}
      }
      return;
    }
  }
  if (layoutMode === 'auto') {
    const headerGroup = groupHeaderAtPoint(
      event.clientX, event.clientY, item.dataset.group || '');
    if (headerGroup) {
      if (isPinned(item)) updatePinState(item, false, 0, 0);
      requestGroupChange(item.dataset.id, headerGroup);
      item.style.left = state.originLeft + 'px';
      item.style.top = state.originTop + 'px';
      scheduleAutoLayout(false);
      return;
    }
  }
  const rect = item.getBoundingClientRect();
  const overlaps = overlappingItems(rect, item, 8);
  if (overlaps.length > 0) {
    item.style.left = state.originLeft + 'px';
    item.style.top = state.originTop + 'px';
    item.classList.add('collision');
    setTimeout(function () { item.classList.remove('collision'); }, 450);
    const target = dragTargetEntry(item, overlaps, event.clientX, event.clientY);
    const pairKey = target ? dragPairKey(item, target.item) : '';
    if (pairKey && window.bridge) {
      const draggedId = item.dataset.id;
      const targetId = target.item.dataset.id;
      try {
        if (pairKey === 'point_pair' && window.bridge.openPointPair) {
          window.bridge.openPointPair(draggedId, targetId);
        } else if (pairKey === 'point_line' && window.bridge.openPointLine) {
          const pointId = item.dataset.kind === 'point' ? draggedId : targetId;
          const lineId = item.dataset.kind === 'point' ? targetId : draggedId;
          window.bridge.openPointLine(pointId, lineId);
        } else if (pairKey === 'system' && window.bridge.openSystem) {
          window.bridge.openSystem(draggedId, targetId);
        } else if (pairKey === 'expression_pair' && window.bridge.openExpressionPair) {
          window.bridge.openExpressionPair(draggedId, targetId);
        }
      } catch (err) {}
    }
    return;
  }
  const dropX = parseFloat(item.style.left) || 0;
  const dropY = parseFloat(item.style.top) || 0;
  if (layoutMode === 'free') {
    if (window.bridge && window.bridge.moveItem) {
      try { window.bridge.moveItem(item.dataset.id, dropX, dropY); } catch (err) {}
    }
    ensureFreeCanvasSize();
    return;
  }
  const ownGroup = item.dataset.group || '';
  const wasPinned = isPinned(item);
  const ownBox = ownGroup ? groupBoxMap.get(ownGroup) : null;
  const inOwnBox = ownBox
    ? pointInRect(event.clientX, event.clientY, ownBox.getBoundingClientRect())
    : false;
  if (ownGroup && !inOwnBox && !wasPinned) {
    requestGroupChange(item.dataset.id, '');
  }
  if (!wasPinned && ownGroup && inOwnBox) {
    item.style.left = state.originLeft + 'px';
    item.style.top = state.originTop + 'px';
    scheduleAutoLayout(false);
    return;
  }
  updatePinState(item, true, dropX, dropY);
  scheduleAutoLayout(false);
}

document.addEventListener('click', function (event) {
  if (Date.now() < suppressClickUntil) return;
  if (badge.contains(event.target)) return;
  if (event.target.closest && event.target.closest('#toolbar')) return;
  const action = interactiveAt(event.target);
  if (action) {
    performAction(action);
    return;
  }
  const target = event.target;
  const group = target && target.closest ? target.closest('g[id*="__l"]') : null;
  if (group) {
    selectNode(group);
  } else if (!(target && target.closest && target.closest('.math-item'))) {
    clearPicked();
    clearSelection(true);
  }
});
document.addEventListener('mousemove', function (event) {
  if (dragState || nodeDrag) return;
  if (badge.contains(event.target)) return;
  const action = interactiveAt(event.target);
  if (action) {
    const group = document.getElementById(action.id);
    if (group) setHover(group);
    showBadge(action);
    return;
  }
  hideBadge();
  const target = event.target;
  const group = target && target.closest ? target.closest('g[id*="__l"]') : null;
  setHover(group);
});
document.addEventListener('mouseout', function (event) {
  if (!event.relatedTarget) {
    setHover(null);
    hideBadge();
  }
});
window.addEventListener('scroll', function () {
  hideSelection();
  hideBadge();
}, true);
window.addEventListener('resize', function () {
  if (selectedId) selectById(selectedId);
});
badge.addEventListener('click', function (event) {
  event.stopPropagation();
  if (actionTarget) performAction(actionTarget);
});
const transformButton = document.getElementById('transform-button');
transformButton.addEventListener('click', function (event) {
  event.stopPropagation();
  if (!selectedId) return;
  const group = document.getElementById(selectedId);
  const item = group ? group.closest('.math-item') : null;
  if (item && window.bridge && window.bridge.transform) {
    try { window.bridge.transform(item.dataset.id, selectedId); } catch (err) {}
  }
});
const nodeHandle = document.getElementById('node-handle');
nodeHandle.addEventListener('pointerdown', startNodeDrag);
nodeHandle.addEventListener('pointermove', moveNodeDrag);
nodeHandle.addEventListener('pointerup', endNodeDrag);
nodeHandle.addEventListener('pointercancel', endNodeDrag);
nodeHandle.addEventListener('click', function (event) { event.stopPropagation(); });

const storageFilter = document.getElementById('storage-filter');
if (storageFilter) storageFilter.addEventListener('input', filterStorage);

function setupBridge() {
  if (window.QWebChannel && window.qt && qt.webChannelTransport) {
    new QWebChannel(qt.webChannelTransport, function (channel) {
      window.bridge = channel.objects.bridge;
    });
  }
}

function refreshHitAreas() {
  hideBadge();
  setHover(null);
  canvas.querySelectorAll('.math-item').forEach(function (item) {
    item.querySelectorAll('.hit-area').forEach(function (rect) { rect.remove(); });
    installHitAreas(item);
    installActionAreas(item);
  });
  if (selectedId) selectById(selectedId);
}

function setFontSize(px) {
  const value = Math.max(24, Math.min(96, Number(px) || 42));
  canvas.style.fontSize = value + 'px';
  refreshHitAreas();
  if (layoutMode === 'auto') scheduleAutoLayout(false);
  else ensureFreeCanvasSize();
}

(function () {
  const wrap = document.getElementById('canvas-wrap');
  if (!wrap) return;
  if (typeof ResizeObserver !== 'undefined') {
    let lastWidth = wrap.clientWidth;
    const observer = new ResizeObserver(function () {
      const width = wrap.clientWidth;
      if (width === lastWidth) return;
      lastWidth = width;
      if (layoutMode === 'auto') scheduleAutoLayout(false);
      else ensureFreeCanvasSize();
    });
    observer.observe(wrap);
  } else {
    window.addEventListener('resize', function () {
      if (layoutMode === 'auto') scheduleAutoLayout(false);
      else ensureFreeCanvasSize();
    });
  }
})();

setupBridge();
applyScrollbarTheme();
updateEmptyHint();
scheduleAutoLayout(false);
let storageWidth = 260;

function setStorageWidth(width) {
  const value = Math.max(160, Math.min(520, Math.round(width)));
  storageWidth = value;
  const storage = document.getElementById('storage-panel');
  const wrap = document.getElementById('canvas-wrap');
  const resizer = document.getElementById('storage-resizer');
  if (storage) storage.style.width = value + 'px';
  if (wrap) wrap.style.left = value + 'px';
  if (resizer) resizer.style.left = value + 'px';
  if (layoutMode === 'auto') scheduleAutoLayout(false);
  else ensureFreeCanvasSize();
}

(function () {
  const resizer = document.getElementById('storage-resizer');
  if (!resizer) return;
  let dragging = false;
  let startX = 0;
  let startWidth = 0;
  resizer.addEventListener('pointerdown', function (event) {
    if (event.button !== 0) return;
    event.preventDefault();
    event.stopPropagation();
    dragging = true;
    startX = event.clientX;
    startWidth = storageWidth;
    try { resizer.setPointerCapture(event.pointerId); } catch (err) {}
  });
  resizer.addEventListener('pointermove', function (event) {
    if (!dragging) return;
    setStorageWidth(startWidth + event.clientX - startX);
  });
  resizer.addEventListener('pointerup', function (event) {
    if (!dragging) return;
    dragging = false;
    try { resizer.releasePointerCapture(event.pointerId); } catch (err) {}
    if (window.bridge && window.bridge.setStorageWidth) {
      try { window.bridge.setStorageWidth(storageWidth); } catch (err) {}
    }
  });
})();

document.getElementById('add-fab').addEventListener('click', function (event) {
  event.preventDefault();
  event.stopPropagation();
  if (window.bridge && window.bridge.openAdd) {
    try { window.bridge.openAdd(); } catch (err) {}
  }
});

function hideCardMenu() {
  const menu = document.getElementById('card-menu');
  if (menu) menu.style.display = 'none';
}

function syncPicked() {
  canvas.querySelectorAll('.math-item').forEach(function (el) {
    const active = picked.size >= 2 && picked.has(el.dataset.id);
    el.classList.toggle('picked', active);
    const marker = el.querySelector('.card-pick');
    if (marker) marker.textContent = active ? '✓' : '';
  });
  if (window.bridge && window.bridge.setPicked) {
    try { window.bridge.setPicked(JSON.stringify(Array.from(picked))); } catch (err) {}
  }
}

function togglePick(itemId) {
  if (!itemId) return;
  if (picked.has(itemId)) picked.delete(itemId); else picked.add(itemId);
  syncPicked();
}

function clearPicked() {
  if (picked.size === 0) return;
  picked.clear();
  syncPicked();
}

function setSelection(actions) {
  selectionActions = Array.isArray(actions) ? actions : [];
}

function setCardMeta(itemId, caption, actions) {
  const item = document.querySelector('.math-item[data-id="' + itemId + '"]');
  if (!item) return;
  item.dataset.caption = caption || '';
  item._actions = actions || [];
}

function menuHead(text) {
  const head = document.createElement('div');
  head.className = 'menu-head';
  head.textContent = text;
  return head;
}

function menuSeparator() {
  const sep = document.createElement('div');
  sep.className = 'sep';
  return sep;
}

function menuButton(label, action, options) {
  const opts = options || {};
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = (opts.disabled && opts.reason) ? label + '（' + opts.reason + '）' : label;
  if (opts.disabled) {
    button.classList.add('disabled');
    button.title = opts.reason || '';
  } else {
    button.addEventListener('click', function (event) {
      event.preventDefault();
      event.stopPropagation();
      hideCardMenu();
      action();
    });
  }
  if (opts.hint && !opts.disabled) button.title = opts.hint;
  if (opts.danger) button.style.color = 'var(--danger)';
  return button;
}

function runAction(key, ids) {
  if (!key) return;
  if (window.bridge && window.bridge.runAction) {
    try { window.bridge.runAction(key, JSON.stringify(ids || [])); } catch (err) {}
  }
}

const ACTION_LIMIT = 12;
const ACTION_GROUP_LIMIT = 6;

function appendActionGroups(menu, actions, itemId, clientX, clientY, expanded) {
  const visible = [];
  const perGroup = {};
  actions.forEach(function (entry) {
    if (expanded) { visible.push(entry); return; }
    const group = entry.group || '';
    perGroup[group] = (perGroup[group] || 0) + 1;
    if (visible.length >= ACTION_LIMIT) return;
    if (perGroup[group] > ACTION_GROUP_LIMIT) return;
    visible.push(entry);
  });
  let currentGroup = null;
  visible.forEach(function (entry) {
    if (entry.group !== currentGroup) {
      currentGroup = entry.group;
      menu.appendChild(menuHead(currentGroup || ''));
    }
    menu.appendChild(menuButton(entry.label, function () { runAction(entry.key, [itemId]); },
      {disabled: !entry.enabled, reason: entry.reason, hint: entry.hint}));
  });
  const hidden = actions.length - visible.length;
  if (hidden > 0) {
    menu.appendChild(menuButton(T.more_actions.replace('{count}', String(hidden)), function () {
      openCardMenu(itemId, clientX, clientY, true);
    }));
  }
}

function openCardMenu(itemId, clientX, clientY, expanded) {
  const menu = document.getElementById('card-menu');
  const item = document.querySelector('.math-item[data-id="' + itemId + '"]');
  if (!menu || !item) return;
  menu.innerHTML = '';
  const multi = picked.size >= 2 && picked.has(itemId) && (selectionActions || []).length > 0;
  if (multi) {
    menu.appendChild(menuHead(T.selection_head.replace('{count}', String(picked.size))));
    const ids = Array.from(picked);
    (selectionActions || []).forEach(function (entry) {
      menu.appendChild(menuButton(entry.label, function () { runAction(entry.key, ids); },
        {disabled: !entry.enabled, reason: entry.reason}));
    });
  } else {
    if (item.dataset.caption) menu.appendChild(menuHead(item.dataset.caption));
    appendActionGroups(menu, item._actions || [], itemId, clientX, clientY, false);
  }
  menu.appendChild(menuSeparator());
  menu.appendChild(menuButton(T.copy, function () {
    if (window.bridge && window.bridge.copyItem) {
      try { window.bridge.copyItem(itemId); } catch (err) {}
    }
  }));
  menu.appendChild(menuButton(picked.has(itemId) ? T.pick_remove : T.pick_add, function () {
    togglePick(itemId);
  }));
  if (Number(item.dataset.groupSize) > 1) {
    menu.appendChild(menuButton(T.fold_group, function () {
      runAction('collapse_group', [itemId]);
    }));
    menu.appendChild(menuButton(T.expand_group, function () {
      runAction('expand_group', [itemId]);
    }));
  }
  menu.appendChild(menuButton(item.classList.contains('collapsed') ? T.expand_card : T.collapse_card,
    function () { toggleCollapse(item); }));
  if (layoutMode === 'auto') {
    menu.appendChild(menuButton(isPinned(item) ? T.unpin : T.pin, function () {
      togglePinned(itemId);
    }));
  }
  const currentGroup = item.dataset.group || '';
  if (currentGroup) {
    menu.appendChild(menuButton(T.remove_group, function () {
      requestGroupChange(itemId, '');
      scheduleAutoLayout(false);
    }));
  }
  const groups = [];
  canvas.querySelectorAll('.math-item').forEach(function (other) {
    const group = other.dataset.group || '';
    if (group && group !== currentGroup && groups.indexOf(group) === -1) {
      groups.push(group);
    }
  });
  if (groups.length) {
    menu.appendChild(menuHead(T.join_group));
    groups.forEach(function (group) {
      menu.appendChild(menuButton(
        (T.join_group_item || '加入步骤组 {group}').replace('{group}', group),
        function () {
          if (isPinned(item)) updatePinState(item, false, 0, 0);
          requestGroupChange(itemId, group);
          scheduleAutoLayout(false);
        }));
    });
  }
  menu.appendChild(menuButton(T.delete, function () {
    if (window.bridge && window.bridge.deleteItem) {
      try { window.bridge.deleteItem(itemId); } catch (err) {}
    }
  }, {danger: true}));
  menu.style.display = 'block';
  const rect = menu.getBoundingClientRect();
  menu.style.left = Math.max(8, Math.min(clientX, window.innerWidth - rect.width - 8)) + 'px';
  menu.style.top = Math.max(8, Math.min(clientY, window.innerHeight - rect.height - 8)) + 'px';
}

document.addEventListener('click', hideCardMenu);
document.addEventListener('scroll', hideCardMenu, true);
document.addEventListener('keydown', function (event) {
  if (event.key === 'Escape') {
    hideCardMenu();
    if (focusedGroup) {
      focusedGroup = null;
      refreshGroupFocusClasses();
      updateGroupLinks();
    }
  }
});

canvas.addEventListener('mouseover', function (event) {
  const target = event.target;
  const card = target && target.closest ? target.closest('.math-item') : null;
  const box = target && target.closest ? target.closest('.group-box') : null;
  let group = '';
  if (card) group = card.dataset.group || '';
  else if (box) group = box.dataset.group || '';
  const next = group || null;
  if (next === hoveredGroup) return;
  hoveredGroup = next;
  clearGroupHoverClasses();
  if (hoveredGroup) {
    canvas.querySelectorAll('.math-item').forEach(function (el) {
      if ((el.dataset.group || '') === hoveredGroup) el.classList.add('group-hover');
    });
    const boxEl = groupBoxMap.get(hoveredGroup);
    if (boxEl) boxEl.classList.add('group-hover');
  }
  updateGroupLinks();
});

canvas.addEventListener('mouseleave', function () {
  if (!hoveredGroup) return;
  hoveredGroup = null;
  clearGroupHoverClasses();
  updateGroupLinks();
});

setTimeout(function () {
  window.ensureMathJax().catch(function () {});
}, 300);

</script>
</body>
</html>
"""


@dataclass
class CanvasItem:
    item_id: str
    tree: Expr
    x: float = 0.0
    y: float = 0.0
    note: str = ""


class SelectionBridge(QObject):
    changed = Signal(str, str)
    swapRequested = Signal(str, str, int)
    expandRequested = Signal(str, str)
    moved = Signal(str, float, float)
    placed = Signal(str, float, float)
    nodeDropped = Signal(str, str, str)
    transformRequested = Signal(str, str)
    copyRequested = Signal(str)
    deleteRequested = Signal(str)
    factorRequested = Signal(str)
    storeRequested = Signal(str)
    storageAddRequested = Signal(int)
    storageRemoveRequested = Signal(int)
    openAddRequested = Signal()
    storageWidthChanged = Signal(int)
    pointPairRequested = Signal(str, str)
    pointLineRequested = Signal(str, str)
    systemRequested = Signal(str, str)
    collapseToggled = Signal(str, bool)
    cardSelected = Signal(str)
    titleChanged = Signal(str, str)
    nodeCanvasDropped = Signal(str, str, float, float)
    expressionPairRequested = Signal(str, str)
    pickedChanged = Signal(str)
    actionRequested = Signal(str, str)
    pinRequested = Signal(str, float, float, bool)
    groupRequested = Signal(str, str)

    def __init__(self, window=None):
        super().__init__(window)
        self._window = window

    @Slot(str, str)
    def select(self, item_id: str, node_id: str) -> None:
        self.changed.emit(item_id, node_id)

    @Slot()
    def clear(self) -> None:
        self.changed.emit("", "")

    @Slot(str, str, int)
    def swap(self, item_id: str, node_id: str, index: int) -> None:
        self.swapRequested.emit(item_id, node_id, index)

    @Slot(str, str)
    def expand(self, item_id: str, node_id: str) -> None:
        self.expandRequested.emit(item_id, node_id)

    @Slot(str, float, float)
    def moveItem(self, item_id: str, x: float, y: float) -> None:
        self.moved.emit(item_id, x, y)

    @Slot(str, float, float)
    def placeItem(self, item_id: str, x: float, y: float) -> None:
        self.placed.emit(item_id, x, y)

    @Slot(str, str, str)
    def dropNode(self, source_id: str, node_id: str, target_id: str) -> None:
        self.nodeDropped.emit(source_id, node_id, target_id)

    @Slot(str, str)
    def transform(self, item_id: str, node_id: str) -> None:
        self.transformRequested.emit(item_id, node_id)

    @Slot(str)
    def copyItem(self, item_id: str) -> None:
        self.copyRequested.emit(item_id)

    @Slot(str)
    def deleteItem(self, item_id: str) -> None:
        self.deleteRequested.emit(item_id)

    @Slot(str)
    def factor(self, item_id: str) -> None:
        self.factorRequested.emit(item_id)

    @Slot(str)
    def storeItem(self, item_id: str) -> None:
        self.storeRequested.emit(item_id)

    @Slot(int)
    def addFromStorage(self, index: int) -> None:
        self.storageAddRequested.emit(index)

    @Slot(int)
    def removeFromStorage(self, index: int) -> None:
        self.storageRemoveRequested.emit(index)

    @Slot()
    def openAdd(self) -> None:
        self.openAddRequested.emit()

    @Slot(int)
    def setStorageWidth(self, width: int) -> None:
        self.storageWidthChanged.emit(width)

    @Slot(str, str)
    def openPointPair(self, first_id: str, second_id: str) -> None:
        self.pointPairRequested.emit(first_id, second_id)

    @Slot(str, str)
    def openPointLine(self, point_id: str, line_id: str) -> None:
        self.pointLineRequested.emit(point_id, line_id)

    @Slot(str, str)
    def openSystem(self, first_id: str, second_id: str) -> None:
        self.systemRequested.emit(first_id, second_id)

    @Slot(str, bool)
    def setCollapsed(self, item_id: str, collapsed: bool) -> None:
        self.collapseToggled.emit(item_id, collapsed)

    @Slot(str)
    def selectCard(self, item_id: str) -> None:
        self.cardSelected.emit(item_id)

    @Slot(str, str)
    def setTitle(self, item_id: str, title: str) -> None:
        self.titleChanged.emit(item_id, title)

    @Slot(str, str, float, float)
    def dropNodeOnCanvas(self, item_id: str, node_id: str, x: float, y: float) -> None:
        self.nodeCanvasDropped.emit(item_id, node_id, x, y)

    @Slot(str, str)
    def openExpressionPair(self, dragged_id: str, target_id: str) -> None:
        self.expressionPairRequested.emit(dragged_id, target_id)

    @Slot(str)
    def setPicked(self, payload: str) -> None:
        self.pickedChanged.emit(payload)

    @Slot(str, str)
    def runAction(self, key: str, ids: str) -> None:
        self.actionRequested.emit(key, ids)

    @Slot(str)
    def layoutItems(self, payload: str) -> None:
        if self._window is not None:
            self._window._on_layout_positions(payload)

    @Slot(str, float, float, bool)
    def setPinned(self, item_id: str, x: float, y: float, pinned: bool) -> None:
        self.pinRequested.emit(item_id, float(x), float(y), bool(pinned))

    @Slot(str, str)
    def setGroup(self, item_id: str, group: str) -> None:
        self.groupRequested.emit(item_id, group)


DIALOG_PAGE = """<!DOCTYPE html>
<html lang="@@LANG@@" class="@@BODY_CLASS@@" style="color-scheme: @@COLOR_SCHEME@@">
<head>
<meta charset="utf-8">
<script>window.MathJax = {
  tex: {displayMath: [['$$', '$$']]},
  svg: {fontCache: 'local'},
  startup: {typeset: false}
};</script>
@@MATHJAX_LOADER@@
<script src="qrc:///qtwebchannel/qwebchannel.js"></script>
<style>
  @@THEME_CSS@@
  html, body {margin: 0; height: 100%; background: var(--bg); overflow: hidden;}
  #stage {
    height: 100vh; box-sizing: border-box; padding: 18px;
    display: flex; align-items: center; justify-content: center; overflow: auto;
  }
  #stage::-webkit-scrollbar {width: 10px; height: 10px;}
  #stage::-webkit-scrollbar-thumb {
    background: #c3c8cf; border-radius: 5px;
  }
  #stage::-webkit-scrollbar-thumb:hover {background: #a2a8b0;}
  #formula {font-size: 34px; color: var(--ink); text-align: center;}
  svg {color: var(--ink);}
  g[id*="__l0-"] {color: var(--l0);}
  g[id*="__l1-"] {color: var(--l1);}
  g[id*="__l2-"] {color: var(--l2);}
  g[id*="__l3-"] {color: var(--l3);}
  g[id*="__l"] {cursor: pointer;}
  #formula.error {
    color: var(--danger); font: 14px/1.6 "Microsoft YaHei", sans-serif;
    white-space: pre-wrap; max-width: 520px;
  }
  #selection-box {
    position: fixed; display: none; pointer-events: none; z-index: 20;
    border: 1.5px dashed var(--accent); border-radius: 6px; box-sizing: border-box;
  }
  #selection-tag {
    position: fixed; display: none; pointer-events: none; z-index: 21;
    padding: 2px 7px; border-radius: 4px; background: var(--card-bg);
    border: 1px solid currentColor;
    font: 12px/1.4 "Microsoft YaHei", sans-serif; white-space: nowrap;
  }
</style>
<style id="scrollbar-theme"></style>
</head>
<body class="@@BODY_CLASS@@">
<div id="stage" class="@@BODY_CLASS@@"><div id="formula"></div></div>
<div id="selection-box"></div>
<div id="selection-tag"></div>
<script>
const T = @@I18N@@;
const SVG_NS = 'http://www.w3.org/2000/svg';
let nodeMeta = {};
let selectedId = null;
let hoverNode = null;
let hoverRect = null;

function nodeTag(meta) {
  const type = meta.type || T.node;
  const depth = (meta.depth === undefined ? '?' : meta.depth);
  return T.node_layer.replace('{type}', type).replace('{depth}', depth);
}

function hideSelection() {
  document.getElementById('selection-box').style.display = 'none';
  document.getElementById('selection-tag').style.display = 'none';
}

function clearSelection(notify) {
  selectedId = null;
  hideSelection();
  if (notify && window.bridge && window.bridge.clear) {
    try { window.bridge.clear(); } catch (err) {}
  }
}

function setHover(group) {
  if (group === hoverNode) return;
  if (!group || !group.__hitBox) {
    if (hoverRect) hoverRect.remove();
    hoverNode = null;
    return;
  }
  if (!hoverRect) {
    hoverRect = document.createElementNS(SVG_NS, 'rect');
    hoverRect.setAttribute('fill-opacity', '0.08');
    hoverRect.setAttribute('pointer-events', 'none');
  }
  hoverRect.setAttribute('fill', themeValue('--hover-fill', '#000000'));
  const area = group.__hitBox;
  hoverRect.setAttribute('x', area.x);
  hoverRect.setAttribute('y', area.y);
  hoverRect.setAttribute('width', area.width);
  hoverRect.setAttribute('height', area.height);
  hoverRect.setAttribute('rx', 4 * (group.__unitsPerPx || 1));
  const first = group.firstChild;
  const anchor = (first && first.classList && first.classList.contains('hit-area'))
    ? first.nextSibling : first;
  group.insertBefore(hoverRect, anchor);
  hoverNode = group;
}

function themeValue(name, fallback) {
  const value = getComputedStyle(document.body).getPropertyValue(name);
  return (value || '').trim() || fallback;
}

function applyScrollbarTheme() {
  const thumb = themeValue('--scroll-thumb', '#c3c8cf');
  const hover = themeValue('--scroll-thumb-hover', '#a2a8b0');
  document.getElementById('scrollbar-theme').textContent =
    '#stage::-webkit-scrollbar-thumb{background:' + thumb + ';border-radius:5px}' +
    '#stage::-webkit-scrollbar-thumb:hover{background:' + hover + '}';
  const scroller = document.getElementById('stage');
  if (scroller) {
    scroller.style.overflow = 'hidden';
    void scroller.offsetHeight;
    scroller.style.overflow = '';
  }
}

function setTheme(theme) {
  const dark = theme === 'dark';
  document.body.classList.toggle('dark', dark);
  document.documentElement.classList.toggle('dark', dark);
  document.documentElement.style.colorScheme = dark ? 'dark' : 'light';
  document.getElementById('stage').classList.toggle('dark', dark);
  applyScrollbarTheme();
  setHover(null);
  if (selectedId) selectById(selectedId);
}

function installHitAreas() {
  const host = document.getElementById('formula');
  const svg = host.querySelector('svg');
  if (!svg) return;
  host.querySelectorAll('.hit-area').forEach(function (rect) { rect.remove(); });
  const viewBox = svg.viewBox.baseVal;
  const svgRect = svg.getBoundingClientRect();
  const unitsPerPx = (viewBox && svgRect.width) ? viewBox.width / svgRect.width : 1;
  const pad = 5 * unitsPerPx;
  const groups = Array.from(host.querySelectorAll('g[id]')).filter(function (group) {
    return group.id.indexOf('__l') >= 0;
  });
  const boxes = [];
  for (const group of groups) {
    let box = null;
    try { box = group.getBBox(); } catch (err) { box = null; }
    boxes.push([group, box]);
  }
  for (const [group, box] of boxes) {
    if (!box || !isFinite(box.width) || !isFinite(box.height)) continue;
    if (box.width <= 0 || box.height <= 0) continue;
    const area = {
      x: box.x - pad, y: box.y - pad,
      width: box.width + 2 * pad, height: box.height + 2 * pad
    };
    group.__hitBox = area;
    group.__padPx = 5;
    group.__unitsPerPx = unitsPerPx;
    const rect = document.createElementNS(SVG_NS, 'rect');
    rect.setAttribute('class', 'hit-area');
    rect.setAttribute('x', area.x);
    rect.setAttribute('y', area.y);
    rect.setAttribute('width', area.width);
    rect.setAttribute('height', area.height);
    rect.setAttribute('fill', 'transparent');
    rect.setAttribute('pointer-events', 'all');
    group.insertBefore(rect, group.firstChild);
  }
}

function selectNode(group) {
  const id = group.id;
  const meta = nodeMeta[id] || {};
  const padPx = group.__padPx || 0;
  const raw = group.getBoundingClientRect();
  const rect = {
    left: raw.left + padPx, top: raw.top + padPx,
    width: raw.width - 2 * padPx, height: raw.height - 2 * padPx
  };
  rect.right = rect.left + rect.width;
  rect.bottom = rect.top + rect.height;
  const color = getComputedStyle(group).color || '#0969da';
  const box = document.getElementById('selection-box');
  const tag = document.getElementById('selection-tag');
  box.style.display = 'block';
  box.style.left = (rect.left - 5) + 'px';
  box.style.top = (rect.top - 5) + 'px';
  box.style.width = (rect.width + 10) + 'px';
  box.style.height = (rect.height + 10) + 'px';
  box.style.borderColor = color;
  box.style.background = 'transparent';
  tag.style.display = 'block';
  tag.style.color = color;
  tag.textContent = nodeTag(meta);
  const above = rect.top - 28;
  tag.style.left = Math.max(4, rect.left) + 'px';
  tag.style.top = (above > 4 ? above : rect.bottom + 8) + 'px';
  selectedId = id;
  if (window.bridge && window.bridge.select) {
    try { window.bridge.select(id); } catch (err) {}
  }
}

function selectById(id) {
  const group = document.getElementById(id);
  if (group) selectNode(group);
}

document.addEventListener('click', function (event) {
  const target = event.target;
  const group = target && target.closest ? target.closest('g[id*="__l"]') : null;
  if (group) {
    selectNode(group);
  } else {
    clearSelection(true);
  }
});
document.addEventListener('mousemove', function (event) {
  const target = event.target;
  const group = target && target.closest ? target.closest('g[id*="__l"]') : null;
  setHover(group);
});
window.addEventListener('scroll', hideSelection, true);

function setupBridge() {
  if (window.QWebChannel && window.qt && qt.webChannelTransport) {
    new QWebChannel(qt.webChannelTransport, function (channel) {
      window.bridge = channel.objects.bridge;
    });
  }
}

function renderFormula(source, meta) {
  nodeMeta = meta || {};
  const host = document.getElementById('formula');
  clearSelection(false);
  setHover(null);
  host.classList.remove('error');
  host.textContent = '$$' + source + '$$';
  return window.ensureMathJax()
    .then(function () { return MathJax.typesetPromise([host]); })
    .then(function () { installHitAreas(); })
    .catch(function (err) {
      host.classList.add('error');
      host.textContent = String(err);
    });
}

setupBridge();
applyScrollbarTheme();
setTimeout(function () {
  window.ensureMathJax().catch(function () {});
}, 300);
</script>
</body>
</html>
"""


class DialogBridge(QObject):
    selected = Signal(str)

    @Slot(str)
    def select(self, node_id: str) -> None:
        self.selected.emit(node_id)

    @Slot()
    def clear(self) -> None:
        self.selected.emit("")


class ExpressionDialog(QDialog):
    """在对话框内对表达式做节点级操作。"""

    BASE_OPERATIONS = (
        ("replace", QT_TRANSLATE_NOOP("expr_calculator", "替换")),
        ("add", QT_TRANSLATE_NOOP("expr_calculator", "加")),
        ("sub", QT_TRANSLATE_NOOP("expr_calculator", "减")),
        ("mul", QT_TRANSLATE_NOOP("expr_calculator", "乘")),
        ("div", QT_TRANSLATE_NOOP("expr_calculator", "除")),
        ("pow", QT_TRANSLATE_NOOP("expr_calculator", "乘方")),
    )
    DIV_OPERATIONS = (
        ("div_mul", QT_TRANSLATE_NOOP("expr_calculator", "上下同乘")),
        ("div_div", QT_TRANSLATE_NOOP("expr_calculator", "上下同除")),
    )

    def __init__(self, tree: Expr, source: Expr, parent=None) -> None:
        super().__init__(parent)
        self.tree = tree.copy()
        self.source = source.copy()
        self.result_tree = None
        self.node_map: dict = {}
        self.node_info: dict = {}
        self.selected_node = None
        self.operation = None
        self._loaded = False
        self._theme = _normalize_theme()
        self._lang = _page_language()

        self.setWindowTitle(_t("重叠的表达式"))
        self.resize(980, 580)
        self.setModal(True)

        main = QVBoxLayout(self)
        main.setContentsMargins(12, 12, 12, 10)
        main.setSpacing(8)

        body = QHBoxLayout()
        body.setSpacing(10)

        english = self._lang == "en"
        loading_title = "Preparing formula view…" if english else "正在准备公式视图…"
        loading_hint = ("Rendering expression nodes…" if english
                        else "正在渲染表达式节点…")
        self.view = create_webview(
            self, title=loading_title, hint=loading_hint, reveal_delay_ms=450
        )
        self.view.set_context_menu_enabled(False)
        body.addWidget(self.view, 1)

        panel = QWidget(self)
        panel.setFixedWidth(270)
        right = QVBoxLayout(panel)
        right.setContentsMargins(6, 0, 0, 0)
        right.setSpacing(7)

        title = QLabel(_t("可用操作"))
        title.setObjectName("panelTitle")
        right.addWidget(title)

        self.selection_label = QLabel(_t("在左侧点击选择节点"))
        self.selection_label.setObjectName("panelInfo")
        self.selection_label.setWordWrap(True)
        self.selection_label.setTextFormat(Qt.RichText)
        right.addWidget(self.selection_label)

        source_text = str(self.source)
        if len(source_text) > 48:
            source_text = source_text[:45] + "..."
        self.source_label = QLabel(_t("拖拽节点：") + type(self.source).__name__ + "\n" + source_text)
        self.source_label.setObjectName("panelHint")
        self.source_label.setWordWrap(True)
        right.addWidget(self.source_label)

        hint = QLabel(_t("运算顺序：选中节点 运算 拖拽节点"))
        hint.setObjectName("panelHint")
        hint.setWordWrap(True)
        right.addWidget(hint)

        self.ops_box = QWidget(panel)
        ops_layout = QVBoxLayout(self.ops_box)
        ops_layout.setContentsMargins(0, 4, 0, 0)
        ops_layout.setSpacing(6)
        self._ops = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for key, label in self.BASE_OPERATIONS:
            self._add_operation(ops_layout, key, _t(label))
        divider = QLabel(_t("Div 专用"))
        divider.setObjectName("panelHint")
        ops_layout.addWidget(divider)
        for key, label in self.DIV_OPERATIONS:
            self._add_operation(ops_layout, key, _t(label))
        self.ops_box.setVisible(False)
        right.addWidget(self.ops_box)
        right.addStretch(1)
        body.addWidget(panel)
        main.addLayout(body, 1)

        box = QDialogButtonBox(self)
        self.confirm_button = box.addButton(_t("确认"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        self.confirm_button.setEnabled(False)
        box.accepted.connect(self._confirm)
        box.rejected.connect(self.reject)
        main.addWidget(box)

        self._style = """
            QLabel#panelTitle {font-size: 14px; font-weight: 600; color: @ink@;}
            QLabel#panelInfo {color: @ink@; font-size: 12px;}
            QLabel#panelHint {color: @hint-ink@; font-size: 11px;}
            QPushButton#op {
                border: 1px solid @btn-border@; border-radius: 6px;
                padding: 5px 10px; background: @btn-bg@; color: @btn-ink@;
                text-align: left;
                font-size: 12px;
            }
            QPushButton#op:hover {background: @btn-hover@;}
            QPushButton#op:checked {
                background: @checked-bg@; border-color: @accent@; color: @checked-ink@;
            }
            QPushButton#op:disabled {color: @op-disabled@; background: @bg@;}
            """
        self.setStyleSheet(_qss(self._style, self._theme))

        self._bridge = DialogBridge(self)
        self._bridge.selected.connect(self._on_selected)
        self.view.set_bridge(self._bridge, "bridge")
        self.view.load_finished.connect(self._on_loaded)
        self.view.load_html(page_html(DIALOG_PAGE, self._theme), QUrl.fromLocalFile(str(BASE_DIR) + "/"))

    def done(self, result: int) -> None:
        self.setResult(result)
        self.hide()
        if result == QDialog.DialogCode.Accepted:
            self.accepted.emit()
        else:
            self.rejected.emit()
        self.finished.emit(result)

    def prepare(self, tree, source):
        self.tree = tree.copy()
        self.source = source.copy()
        self.result_tree = None
        self.node_map = {}
        self.node_info = {}
        self.selected_node = None
        self.setResult(0)
        self.selection_label.setText(_t("在左侧点击选择节点"))
        self.ops_box.setVisible(False)
        self._set_buttons_enabled(False, False)
        self._reset_operation()
        source_text = str(self.source)
        if len(source_text) > 48:
            source_text = source_text[:45] + "..."
        self.source_label.setText(
            _t("拖拽节点：") + type(self.source).__name__ + "\n" + source_text)
        if self._loaded:
            self._render_current()

    def set_theme(self, theme):
        self._theme = _normalize_theme(theme)
        self.setStyleSheet(_qss(self._style, self._theme))
        if self._loaded:
            self.view.runJavaScript("setTheme(" + json.dumps(self._theme) + ")")

    def _render_current(self):
        printer = LatexPrinter(colorize=True, id_prefix="dlg__")
        colored = printer.doprint(self.tree)
        self.node_map = printer.node_map
        self.node_info = printer.node_info
        script = (
            "renderFormula(" + json.dumps(colored) + ", "
            + json.dumps(printer.node_info, ensure_ascii=False) + ")"
        )
        self.view.runJavaScript(script)

    def _add_operation(self, layout, key: str, label: str) -> None:
        button = QPushButton(label)
        button.setObjectName("op")
        button.setCheckable(True)
        button.setEnabled(False)
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(partial(self._choose_operation, key))
        self._group.addButton(button)
        layout.addWidget(button)
        self._ops[key] = button

    @Slot(bool)
    def _on_loaded(self, ok: bool) -> None:
        if not ok:
            return
        self._loaded = True
        self._render_current()

    def _on_selected(self, node_id: str) -> None:
        if not node_id:
            self.selected_node = None
            self.selection_label.setText(_t("在左侧点击选择节点"))
            self.ops_box.setVisible(False)
            self._set_buttons_enabled(False, False)
            self._reset_operation()
            return
        node = self.node_map.get(node_id)
        if node is None:
            return
        self.selected_node = node
        info = self.node_info.get(node_id, {})
        text = info.get("text", str(node))
        if len(text) > 60:
            text = text[:57] + "..."
        self.selection_label.setText(
            _t("已选中：<b>{type}</b> · 第 {depth} 层<br>{text}").format(
                type=html_lib.escape(info.get("type", type(node).__name__)),
                depth=info.get("depth", "?"),
                text=html_lib.escape(text),
            )
        )
        is_div = isinstance(node, Div)
        self.ops_box.setVisible(True)
        self._set_buttons_enabled(True, is_div)
        if self.operation in dict(self.DIV_OPERATIONS) and not is_div:
            self._reset_operation()
        else:
            self.confirm_button.setEnabled(self.operation is not None)

    def _set_buttons_enabled(self, base: bool, div: bool) -> None:
        for key, _ in self.BASE_OPERATIONS:
            self._ops[key].setEnabled(base)
        for key, _ in self.DIV_OPERATIONS:
            self._ops[key].setEnabled(div)

    def _choose_operation(self, key: str) -> None:
        if self.selected_node is None:
            return
        if not self._ops[key].isEnabled():
            return
        self.operation = key
        self.confirm_button.setEnabled(True)

    def _reset_operation(self) -> None:
        self.operation = None
        self._group.setExclusive(False)
        for button in self._ops.values():
            button.setChecked(False)
        self._group.setExclusive(True)
        self.confirm_button.setEnabled(False)

    def _confirm(self) -> None:
        if self.selected_node is None or self.operation is None:
            return
        try:
            self._apply(self.selected_node, self.operation)
        except ZeroDivisionError:
            QMessageBox.warning(self, _t("无法执行"), _t("拖拽节点为零，不能作为除数或乘数。"))
            return
        except Exception as exc:
            QMessageBox.warning(self, _t("无法执行"), str(exc))
            return
        self.result_tree = self.tree
        self.accept()

    def _apply(self, node: Expr, kind: str) -> None:
        if kind in ("div_mul", "div_div") and getattr(self.source, "is_zero", False):
            raise ZeroDivisionError("zero")
        source = self.source.copy()
        if kind == "replace":
            new = source
        elif kind == "add":
            new = Add(node.copy(), source)
        elif kind == "sub":
            new = Add(node.copy(), Mul(Integer(-1), source))
        elif kind == "mul":
            new = Mul(node.copy(), source)
        elif kind == "div":
            new = Div(node.copy(), source)
        elif kind == "pow":
            new = Pow(node.copy(), source)
        elif kind == "div_mul":
            if not isinstance(node, Div):
                return
            new = Div(
                Mul(node.numerator.copy(), source),
                Mul(node.denominator.copy(), self.source.copy()),
            )
        elif kind == "div_div":
            if not isinstance(node, Div):
                return
            new = Div(
                Div(node.numerator.copy(), source),
                Div(node.denominator.copy(), self.source.copy()),
            )
        else:
            return
        parent = node.parent
        if parent is None:
            self.tree = new
            return
        index = next((i for i, child in enumerate(parent.args) if child is node), None)
        if index is None:
            return
        if isinstance(parent, Add) and isinstance(new, Add):
            parent.remove(index)
            for offset, term in enumerate(new.args):
                parent.insert(index + offset, term)
            return
        if isinstance(parent, Mul) and isinstance(new, Mul):
            parent.remove(index)
            for offset, factor in enumerate(new.args):
                parent.insert(index + offset, factor)
            return
        node.replace_with(new)


class TransformDialog(QDialog):
    """选择 SymPy 变形或节点操作方式。"""

    TRANSFORMS = (
        ("simplify", QT_TRANSLATE_NOOP("expr_calculator", "化简 simplify"), QT_TRANSLATE_NOOP("expr_calculator", "通用化简，尝试多种化简策略")),
        ("expand", QT_TRANSLATE_NOOP("expr_calculator", "展开 expand"), QT_TRANSLATE_NOOP("expr_calculator", "展开括号、幂与乘积")),
        ("factor", QT_TRANSLATE_NOOP("expr_calculator", "因式分解 factor"), QT_TRANSLATE_NOOP("expr_calculator", "把多项式分解为因式乘积")),
        ("cancel", QT_TRANSLATE_NOOP("expr_calculator", "约分 cancel"), QT_TRANSLATE_NOOP("expr_calculator", "约去分子与分母的公因式")),
        ("together", QT_TRANSLATE_NOOP("expr_calculator", "通分 together"), QT_TRANSLATE_NOOP("expr_calculator", "把和式合并为单个分式")),
        ("apart", QT_TRANSLATE_NOOP("expr_calculator", "拆分 apart"), QT_TRANSLATE_NOOP("expr_calculator", "部分分式分解")),
        ("trigsimp", QT_TRANSLATE_NOOP("expr_calculator", "三角化简 trigsimp"), QT_TRANSLATE_NOOP("expr_calculator", "使用三角恒等式化简")),
        ("radsimp", QT_TRANSLATE_NOOP("expr_calculator", "有理化 radsimp"), QT_TRANSLATE_NOOP("expr_calculator", "化简含根式的分母")),
    )
    OPERATIONS = (
        ("op_replace", QT_TRANSLATE_NOOP("expr_calculator", "替换"), QT_TRANSLATE_NOOP("expr_calculator", "用输入的表达式替换选中节点")),
        ("op_add", QT_TRANSLATE_NOOP("expr_calculator", "追加（选中 + 输入）"), QT_TRANSLATE_NOOP("expr_calculator", "在选中节点后追加输入表达式，即相加")),
        ("op_mul", QT_TRANSLATE_NOOP("expr_calculator", "追乘（选中 × 输入）"), QT_TRANSLATE_NOOP("expr_calculator", "在选中节点后乘上输入表达式")),
        ("op_recip", QT_TRANSLATE_NOOP("expr_calculator", "倒数（1 / 选中）"), QT_TRANSLATE_NOOP("expr_calculator", "把选中节点取倒数")),
        ("op_div", QT_TRANSLATE_NOOP("expr_calculator", "除以（选中 ÷ 输入）"), QT_TRANSLATE_NOOP("expr_calculator", "用选中节点除以输入表达式")),
        ("op_square", QT_TRANSLATE_NOOP("expr_calculator", "平方（选中²）"), QT_TRANSLATE_NOOP("expr_calculator", "把选中节点平方")),
        ("op_sqrt", QT_TRANSLATE_NOOP("expr_calculator", "算术平方根（√选中）"), QT_TRANSLATE_NOOP("expr_calculator", "对选中节点取算术平方根")),
        ("op_pow", QT_TRANSLATE_NOOP("expr_calculator", "乘方（选中 ^ 输入）"), QT_TRANSLATE_NOOP("expr_calculator", "以输入表达式为指数")),
        ("op_subs", QT_TRANSLATE_NOOP("expr_calculator", "换元"), QT_TRANSLATE_NOOP("expr_calculator", "输入换元符号 t 与换元式（如 x+1，即令 t = x+1），把整张卡片中的 x 换成 t 的表达式")),
    )
    NEEDS_INPUT = {"op_replace", "op_add", "op_mul", "op_div", "op_pow", "op_subs"}

    def __init__(self, node: Expr, info: dict, parent=None) -> None:
        super().__init__(parent)
        self.method = None
        self.input_tree = None
        self.replace_tree = None
        self.as_copy = False
        self.setWindowTitle(_t("选择变形方式"))
        self.resize(500, 580)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(8)

        text = info.get("text", str(node))
        if len(text) > 60:
            text = text[:57] + "..."
        info_label = QLabel(
            _t("选中节点：<b>{type}</b> · 第 {depth} 层<br>{text}").format(
                type=html_lib.escape(info.get("type", type(node).__name__)),
                depth=info.get("depth", "?"),
                text=html_lib.escape(text),
            )
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        self.list = QListWidget(self)
        self._add_group(_t("改写表达式"), self.TRANSFORMS)
        self._add_group(_t("节点运算"), self.OPERATIONS)
        self.list.currentItemChanged.connect(self._on_current_changed)
        self.list.itemDoubleClicked.connect(lambda *_: self.accept())
        layout.addWidget(self.list, 1)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.input_label = QLabel(_t("输入表达式"))
        self.input_label.setFixedWidth(72)
        self.input_edit = QLineEdit(self)
        self.input_edit.setPlaceholderText(_t("例如：x+1"))
        self.input_edit.setEnabled(False)
        input_row.addWidget(self.input_label)
        input_row.addWidget(self.input_edit, 1)
        layout.addLayout(input_row)

        self.replace_row = QWidget(self)
        replace_layout = QHBoxLayout(self.replace_row)
        replace_layout.setContentsMargins(0, 0, 0, 0)
        replace_layout.setSpacing(8)
        replace_label = QLabel(_t("换元式"))
        replace_label.setFixedWidth(72)
        self.replace_edit = QLineEdit(self.replace_row)
        self.replace_edit.setPlaceholderText(_t("例如：x+1（令 t = x+1）"))
        replace_layout.addWidget(replace_label)
        replace_layout.addWidget(self.replace_edit, 1)
        self.replace_row.setVisible(False)
        layout.addWidget(self.replace_row)

        self.desc_label = QLabel("")
        self.desc_label.setObjectName("transformDesc")
        self.desc_label.setWordWrap(True)
        layout.addWidget(self.desc_label)

        result_row = QHBoxLayout()
        result_row.setSpacing(10)
        result_row.addWidget(QLabel(_t("结果")))
        self.replace_radio = QRadioButton(_t("覆盖原表达式"))
        self.copy_radio = QRadioButton(_t("保存为副本"))
        self.replace_radio.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.replace_radio)
        group.addButton(self.copy_radio)
        result_row.addWidget(self.replace_radio)
        result_row.addWidget(self.copy_radio)
        result_row.addStretch(1)
        layout.addLayout(result_row)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

        self.setStyleSheet(_qss(
            "QLabel#transformDesc {color: @hint-ink@; font-size: 12px;}"
        ))
        self.list.setCurrentRow(1)
        _wire_line_edits(self, parent if parent is not None else self)

    def _add_group(self, title: str, entries) -> None:
        header = QListWidgetItem("— " + title + " —")
        header.setFlags(Qt.NoItemFlags)
        self.list.addItem(header)
        for key, label, description in entries:
            item = QListWidgetItem(_t(label))
            item.setData(Qt.UserRole, key)
            item.setData(Qt.UserRole + 1, _t(description))
            self.list.addItem(item)

    def _on_current_changed(self, current, _previous) -> None:
        if current is None:
            self.desc_label.setText("")
            self.input_edit.setEnabled(False)
            return
        key = current.data(Qt.UserRole)
        self.desc_label.setText(current.data(Qt.UserRole + 1) or "")
        self.input_edit.setEnabled(key in self.NEEDS_INPUT)
        substituting = key == "op_subs"
        self.input_label.setText(_t("换元符号") if substituting else _t("输入表达式"))
        self.input_edit.setPlaceholderText(_t("例如：t") if substituting else _t("例如：x+1"))
        self.replace_row.setVisible(substituting)

    def accept(self) -> None:
        item = self.list.currentItem()
        if item is None:
            return
        key = item.data(Qt.UserRole)
        if not key:
            return
        self.replace_tree = None
        if key in self.NEEDS_INPUT:
            text = self.input_edit.text().strip()
            if not text:
                QMessageBox.warning(self, _t("缺少表达式"), _t("当前操作需要输入一个表达式。"))
                return
            try:
                expression = parse_sympy(text)
                self.input_tree = from_sympy(expression, ordered=False)
            except Exception as exc:
                QMessageBox.warning(self, _t("表达式无效"), str(exc))
                return
            if key == "op_subs":
                replace_text = self.replace_edit.text().strip()
                if not replace_text:
                    QMessageBox.warning(self, _t("缺少换元式"), _t("请填写换元表达式，例如 x+1。"))
                    return
                try:
                    self.replace_tree = from_sympy(parse_sympy(replace_text), ordered=False)
                except Exception as exc:
                    QMessageBox.warning(self, _t("换元式无效"), str(exc))
                    return
        else:
            self.input_tree = None
        self.method = key
        self.as_copy = self.copy_radio.isChecked()
        super().accept()


def _normalize_equation_text(edit) -> None:
    """MathLive 返回 Eq(...) 时改写成 a = b，方便解析。"""
    text = edit.text().strip()
    if not text.startswith("Eq("):
        return
    try:
        expression = sympy.sympify(text)
    except Exception:
        return
    if isinstance(expression, sympy.Eq):
        edit.setText(str(expression.lhs) + " = " + str(expression.rhs))


def _open_formula_editor(edit) -> None:
    try:
        from core.math_input import open_formula_dialog
    except Exception as exc:
        QMessageBox.warning(edit.window(), _t("无法打开公式编辑器"), str(exc))
        return
    open_formula_dialog(edit)
    _normalize_equation_text(edit)


def _open_cache_dialog(edit) -> None:
    try:
        from ui.huancun import open_cache
    except Exception as exc:
        QMessageBox.warning(edit.window(), _t("无法打开缓存区"), str(exc))
        return
    open_cache(edit)


def _insert_into_cache(window, edit) -> None:
    text = edit.text().strip()
    if not text:
        return
    cache = getattr(window, "cache", None)
    if cache is None:
        return
    if text in cache:
        cache.remove(text)
    cache.insert(0, text)
    action = getattr(edit, "insert_action", None)
    if action is None:
        return
    original = action.icon()
    action.setIcon(QApplication.style().standardIcon(QStyle.SP_DialogApplyButton))
    QTimer.singleShot(800, lambda a=action, o=original: a.setIcon(o))


def _wire_line_edits(root, window) -> None:
    """与主程序一致：给每个文本框加可视化输入 / 打开缓存区 / 存入缓存区。"""
    for edit in root.findChildren(QLineEdit):
        if getattr(edit, "actions_wired", False):
            continue
        edit.actions_wired = True
        edit.input_action = QAction(QIcon.fromTheme("input-keyboard"), _t("可视化输入"), edit)
        edit.input_action.triggered.connect(
            lambda *_args, target=edit: _open_formula_editor(target)
        )
        edit.addAction(edit.input_action, QLineEdit.TrailingPosition)
        edit.cache_action = QAction(QIcon.fromTheme("document-open"), _t("打开缓存区"), edit)
        edit.cache_action.triggered.connect(
            lambda *_args, target=edit: _open_cache_dialog(target)
        )
        edit.addAction(edit.cache_action, QLineEdit.TrailingPosition)
        edit.insert_action = QAction(QIcon.fromTheme("list-add"), _t("存入缓存区"), edit)
        edit.insert_action.triggered.connect(
            lambda *_args, target=edit: _insert_into_cache(window, target)
        )
        edit.addAction(edit.insert_action, QLineEdit.TrailingPosition)


def _parse_point_text(text: str):
    """把 "(a, b)" 解析成 (x 树, y 树)，不是点则返回 None。"""
    text = text.strip()
    if not (text.startswith("(") and text.endswith(")")):
        return None
    inner = text[1:-1]
    depth = 0
    for index, char in enumerate(inner):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            left = inner[:index].strip()
            right = inner[index + 1:].strip()
            if not left or not right:
                return None
            try:
                return (
                    from_sympy(parse_sympy(left), ordered=False),
                    from_sympy(parse_sympy(right), ordered=False),
                )
            except Exception:
                return None
    return None


def _format_number(value) -> str:
    if value is sympy.oo:
        return "∞"
    if value is -sympy.oo:
        return "-∞"
    return str(value)


def _format_range(value) -> str:
    if isinstance(value, sympy.Interval):
        left = "(" if value.left_open else "["
        right = ")" if value.right_open else "]"
        return left + _format_number(value.start) + ", " + _format_number(value.end) + right
    if isinstance(value, sympy.Union):
        return " ∪ ".join(_format_range(argument) for argument in value.args)
    if isinstance(value, sympy.FiniteSet):
        if not value.args:
            return "∅"
        return "{" + ", ".join(_format_number(item) for item in value.args) + "}"
    return str(value)


def _finite_solution_roots(solutions):
    """从 solveset 的结果中提取有限个根；无限解集返回 None。"""
    if solutions is sympy.S.EmptySet or solutions == sympy.EmptySet:
        return []
    if getattr(solutions, "is_FiniteSet", False):
        return list(solutions)
    if isinstance(solutions, sympy.Intersection):
        roots = []
        for part in solutions.args:
            if getattr(part, "is_FiniteSet", False):
                roots.extend(list(part))
        return roots
    if isinstance(solutions, sympy.Union):
        roots = []
        for part in solutions.args:
            subset = _finite_solution_roots(part)
            if subset is None:
                return None
            roots.extend(subset)
        return roots
    return None


class SolveDialog(QDialog):
    """选择变量与求解范围，对方程节点求解。"""

    def __init__(self, node: Eq, info: dict, parent=None) -> None:
        super().__init__(parent)
        self.node = node
        self.roots = []
        self.setWindowTitle(_t("求解方程"))
        self.resize(520, 340)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        text = info.get("text", str(node))
        if len(text) > 80:
            text = text[:77] + "..."
        info_label = QLabel(
            _t("方程：<b>{text}</b>").format(text=html_lib.escape(text))
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        variables = sorted(node.free_symbols, key=lambda item: item.name)
        variable_row = QHBoxLayout()
        variable_row.addWidget(QLabel(_t("求解变量")))
        self.variable_box = QComboBox(self)
        for variable in variables:
            self.variable_box.addItem(variable.name)
        variable_row.addWidget(self.variable_box, 1)
        layout.addLayout(variable_row)

        domain_row = QHBoxLayout()
        domain_row.addWidget(QLabel(_t("求解范围")))
        self.domain_edit = QLineEdit("Reals", self)
        self.domain_edit.setPlaceholderText("Reals / Complexes / Interval(0, 1)")
        domain_row.addWidget(self.domain_edit, 1)
        layout.addLayout(domain_row)

        hint = QLabel(_t("范围使用 SymPy 集合：Reals（默认）、Complexes、Integers、Interval(a, b) 等"))
        hint.setObjectName("solveHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.preview_label = QLabel("")
        self.preview_label.setObjectName("solveHint")
        self.preview_label.setWordWrap(True)
        layout.addWidget(self.preview_label)

        box = QDialogButtonBox(self)
        self.solve_button = box.addButton(_t("求解"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

        self.setStyleSheet(_qss("QLabel#solveHint {color: @hint-ink@; font-size: 11px;}"))
        if not variables:
            self.solve_button.setEnabled(False)
            self.preview_label.setText(_t("方程中没有自由变量，无法求解。"))

    def _parse_domain(self, text: str):
        from sympy.parsing.sympy_parser import parse_expr
        locals_dict = {
            "S": sympy.S,
            "Reals": sympy.S.Reals,
            "Complexes": sympy.S.Complexes,
            "Integers": sympy.S.Integers,
            "Naturals": sympy.S.Naturals,
            "Naturals0": sympy.S.Naturals0,
            "Interval": sympy.Interval,
            "FiniteSet": sympy.FiniteSet,
            "Union": sympy.Union,
            "EmptySet": sympy.S.EmptySet,
            "oo": sympy.oo,
            "pi": sympy.pi,
            "E": sympy.E,
        }
        global_dict = {
            "__builtins__": {},
            "Symbol": sympy.Symbol,
            "Integer": sympy.Integer,
            "Float": sympy.Float,
            "Rational": sympy.Rational,
        }
        try:
            domain = parse_expr(text, local_dict=locals_dict,
                                global_dict=global_dict, evaluate=True)
        except Exception as exc:
            raise TypeError(
                _t("无法解析求解范围：{text}").format(text=text)) from exc
        if not isinstance(domain, sympy.Set):
            raise TypeError(_t("求解范围必须是一个 SymPy 集合"))
        return domain

    def _solve(self) -> bool:
        name = self.variable_box.currentText()
        if not name:
            QMessageBox.warning(self, _t("无法求解"), _t("请选择一个求解变量。"))
            return False
        try:
            domain = self._parse_domain(self.domain_edit.text().strip() or "Reals")
            equation = self.node.to_sympy()
            solutions = sympy.solveset(equation, sympy.Symbol(name), domain)
        except Exception as exc:
            QMessageBox.warning(self, _t("求解失败"), str(exc))
            return False
        roots = _finite_solution_roots(solutions)
        if roots is None:
            QMessageBox.information(
                self,
                _t("解集不是有限集"),
                _t("解集为：\n{solutions}\n\n当前只能把有限个根添加为卡片。").format(solutions=solutions),
            )
            return False
        if not roots:
            QMessageBox.information(self, _t("无解"), _t("方程在指定范围内没有解。"))
            return False
        seen = set()
        unique = []
        for value in roots:
            key = sympy.srepr(value)
            if key not in seen:
                seen.add(key)
                unique.append(value)
        trees = []
        for value in sorted(unique, key=sympy.default_sort_key):
            try:
                trees.append(from_sympy(value, ordered=True))
            except Exception as exc:
                QMessageBox.warning(self, _t("根转换失败"), str(exc))
                return False
        self.roots = trees
        return True

    def accept(self) -> None:
        if self._solve():
            super().accept()


COMMON_EQUATIONS = (
    (
        QT_TRANSLATE_NOOP("expr_calculator", "点"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "坐标点 P(x₀, y₀)"),
                "({x0}, {y0})",
                ("name", "x0", "y0"),
                QT_TRANSLATE_NOOP("expr_calculator", "name 用于卡片标题；x₀、y₀ 可为数值或符号，如 x1、y1"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "圆"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "标准方程 (x−a)²+(y−b)²=r²"),
                "(x-({a}))**2+(y-({b}))**2=({r})**2",
                ("a", "b", "r"),
                QT_TRANSLATE_NOOP("expr_calculator", "a、b 为圆心坐标，r 为半径"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "直线"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "一般式 Ax+By+C=0"),
                "({A})*x+({B})*y+({C})=0",
                ("A", "B", "C"),
                QT_TRANSLATE_NOOP("expr_calculator", "A、B 不同时为 0"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "斜截式 y=kx+m"),
                "y=({k})*x+({m})",
                ("k", "m"),
                QT_TRANSLATE_NOOP("expr_calculator", "k 为斜率，m 为纵截距"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "椭圆"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "横轴 x²/a²+y²/b²=1"),
                "x**2/(({a})**2)+y**2/(({b})**2)=1",
                ("a", "b"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为长半轴，b 为短半轴，焦点在 x 轴上"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "纵轴 y²/a²+x²/b²=1"),
                "y**2/(({a})**2)+x**2/(({b})**2)=1",
                ("a", "b"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为长半轴，b 为短半轴，焦点在 y 轴上"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "双曲线"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "横轴 x²/a²−y²/b²=1"),
                "x**2/(({a})**2)-y**2/(({b})**2)=1",
                ("a", "b"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为实半轴，b 为虚半轴"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "纵轴 y²/a²−x²/b²=1"),
                "y**2/(({a})**2)-x**2/(({b})**2)=1",
                ("a", "b"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为实半轴，b 为虚半轴"),
            ),
        ),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "抛物线"),
        (
            (
                QT_TRANSLATE_NOOP("expr_calculator", "开口向右 y²=2px"),
                "y**2=2*({p})*x",
                ("p",),
                QT_TRANSLATE_NOOP("expr_calculator", "p 为焦点参数"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "开口向左 y²=−2px"),
                "y**2=-2*({p})*x",
                ("p",),
                QT_TRANSLATE_NOOP("expr_calculator", "p 为焦点参数"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "开口向上 x²=2py"),
                "x**2=2*({p})*y",
                ("p",),
                QT_TRANSLATE_NOOP("expr_calculator", "p 为焦点参数"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "开口向下 x²=−2py"),
                "x**2=-2*({p})*y",
                ("p",),
                QT_TRANSLATE_NOOP("expr_calculator", "p 为焦点参数"),
            ),
            (
                QT_TRANSLATE_NOOP("expr_calculator", "顶点式 y=a(x−h)²+k"),
                "y=({a})*(x-({h}))**2+({k})",
                ("a", "h", "k"),
                QT_TRANSLATE_NOOP("expr_calculator", "a 为开口系数，顶点为 (h, k)"),
            ),
        ),
    ),
)


GENERAL_CONDITIONS = (
    (
        QT_TRANSLATE_NOOP("expr_calculator", "通过点"),
        (
            ("x0", QT_TRANSLATE_NOOP("expr_calculator", "横坐标"), QT_TRANSLATE_NOOP("expr_calculator", "例如 2")),
            ("y0", QT_TRANSLATE_NOOP("expr_calculator", "纵坐标"), QT_TRANSLATE_NOOP("expr_calculator", "例如 3")),
        ),
        QT_TRANSLATE_NOOP("expr_calculator", "曲线经过该点"),
        QT_TRANSLATE_NOOP("expr_calculator", "通过点 ({x0}, {y0})"),
    ),
    (
        QT_TRANSLATE_NOOP("expr_calculator", "参数关系"),
        (("relation", QT_TRANSLATE_NOOP("expr_calculator", "方程"), QT_TRANSLATE_NOOP("expr_calculator", "例如 a=2b")),),
        QT_TRANSLATE_NOOP("expr_calculator", "参数之间的关系式"),
        QT_TRANSLATE_NOOP("expr_calculator", "参数关系 {relation}"),
    ),
)

TYPE_CONDITIONS = {
    QT_TRANSLATE_NOOP("expr_calculator", "直线"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "斜率"),
            (("k", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 2")),),
            QT_TRANSLATE_NOOP("expr_calculator", "留空即保留参数 k"),
            QT_TRANSLATE_NOOP("expr_calculator", "斜率 = {k}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "截距"),
            (("m", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 -1")),),
            QT_TRANSLATE_NOOP("expr_calculator", "在 y 轴上的截距"),
            QT_TRANSLATE_NOOP("expr_calculator", "截距 = {m}"),
        ),
    ),
    QT_TRANSLATE_NOOP("expr_calculator", "圆"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "圆心所在直线"),
            (("line", QT_TRANSLATE_NOOP("expr_calculator", "方程"), QT_TRANSLATE_NOOP("expr_calculator", "例如 x=1")),),
            QT_TRANSLATE_NOOP("expr_calculator", "圆心 (a, b) 在这条直线上"),
            QT_TRANSLATE_NOOP("expr_calculator", "圆心在 {line}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "半径"),
            (("r", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 3")),),
            QT_TRANSLATE_NOOP("expr_calculator", "留空即保留参数 r"),
            QT_TRANSLATE_NOOP("expr_calculator", "半径 = {r}"),
        ),
    ),
    QT_TRANSLATE_NOOP("expr_calculator", "椭圆"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "离心率"),
            (("e", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 1/2")),),
            QT_TRANSLATE_NOOP("expr_calculator", "0 < e < 1"),
            QT_TRANSLATE_NOOP("expr_calculator", "离心率 = {e}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "长轴长"),
            (("L", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 6")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2a"),
            QT_TRANSLATE_NOOP("expr_calculator", "长轴长 = {L}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "短轴长"),
            (("S", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2b"),
            QT_TRANSLATE_NOOP("expr_calculator", "短轴长 = {S}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "焦距"),
            (("F", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2c，且 c² = a² − b²"),
            QT_TRANSLATE_NOOP("expr_calculator", "焦距 = {F}"),
        ),
    ),
    QT_TRANSLATE_NOOP("expr_calculator", "双曲线"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "离心率"),
            (("e", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 2")),),
            QT_TRANSLATE_NOOP("expr_calculator", "e > 1"),
            QT_TRANSLATE_NOOP("expr_calculator", "离心率 = {e}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "实轴长"),
            (("L", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2a"),
            QT_TRANSLATE_NOOP("expr_calculator", "实轴长 = {L}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "虚轴长"),
            (("S", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2b"),
            QT_TRANSLATE_NOOP("expr_calculator", "虚轴长 = {S}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "焦距"),
            (("F", QT_TRANSLATE_NOOP("expr_calculator", "数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 4")),),
            QT_TRANSLATE_NOOP("expr_calculator", "等于 2c，且 c² = a² + b²"),
            QT_TRANSLATE_NOOP("expr_calculator", "焦距 = {F}"),
        ),
    ),
    QT_TRANSLATE_NOOP("expr_calculator", "抛物线"): (
        (
            QT_TRANSLATE_NOOP("expr_calculator", "准线"),
            (("d", QT_TRANSLATE_NOOP("expr_calculator", "方程或数值"), QT_TRANSLATE_NOOP("expr_calculator", "例如 x=-2")),),
            QT_TRANSLATE_NOOP("expr_calculator", "标准形式下使用"),
            QT_TRANSLATE_NOOP("expr_calculator", "准线 {d}"),
        ),
        (
            QT_TRANSLATE_NOOP("expr_calculator", "焦点坐标"),
            (("f", QT_TRANSLATE_NOOP("expr_calculator", "坐标"), QT_TRANSLATE_NOOP("expr_calculator", "例如 (1, 0)")),),
            QT_TRANSLATE_NOOP("expr_calculator", "标准形式下使用"),
            QT_TRANSLATE_NOOP("expr_calculator", "焦点 {f}"),
        ),
    ),
}

STANDARD_PARABOLA_VARIANTS = (0, 1, 2, 3)


def _numeric_value(text: str):
    value = parse_sympy(text.strip())
    if not isinstance(value, sympy.Expr) or value.free_symbols:
        raise ValueError(_t("“{value}”不是有效数值").format(value=text.strip()))
    if value.is_real is False:
        raise ValueError(_t("“{value}”不是实数").format(value=text.strip()))
    return value


def _coordinate_value(text: str, horizontal: bool):
    cleaned = text.strip().strip("()（）").replace("，", ",")
    parts = [part for part in cleaned.split(",") if part.strip()]
    if not parts:
        raise ValueError(_t("请填写坐标，例如 (1, 0)"))
    values = [_numeric_value(part) for part in parts]
    if len(values) == 1:
        return values[0]
    return values[0] if horizontal else values[1]


def _directrix_value(text: str):
    expression = parse_sympy(text.strip())
    if isinstance(expression, sympy.Eq):
        left, right = expression.lhs, expression.rhs
        if left.free_symbols:
            left, right = right, left
        expression = left
    if expression.free_symbols:
        raise ValueError(_t("准线应写成 x=-2 或 y=1 这样的形式"))
    return expression


def _normalize_line(expression):
    x, y = sympy.Symbol("x"), sympy.Symbol("y")
    for _round in range(2):
        try:
            polynomial = sympy.Poly(expression, x, y)
        except sympy.PolynomialError:
            return expression
        if polynomial.total_degree() > 1:
            return expression
        coefficients = [item for item in polynomial.coeffs() if item != 0]
        if not coefficients:
            return expression
        factor = coefficients[0]
        for item in coefficients[1:]:
            factor = sympy.gcd(factor, item)
        if factor in (0, 1):
            return expression
        expression = sympy.expand(expression / factor)
    return expression


def _solution_is_real(solution, left, right, protected) -> bool:
    """过滤复参数解与退化解：半轴必须是实数且非零。"""
    for symbol, value in solution.items():
        if value.is_real is False:
            return False
        if symbol.name in protected and value.is_zero is True:
            return False
    for expression in (left, right):
        if expression.has(sympy.I) or expression.has(sympy.zoo) or expression.has(sympy.nan):
            return False
    return True


def _term_degree(term) -> int:
    try:
        return sympy.Poly(term, sympy.Symbol("x"), sympy.Symbol("y")).total_degree()
    except sympy.PolynomialError:
        return 1


def _order_terms(expression):
    """把负项排到后面、高次项排到前面，让解出的方程更接近书写习惯。"""
    if isinstance(expression, sympy.Add):
        terms = [_order_terms(child) for child in expression.args]
        indexed = list(enumerate(terms))
        indexed.sort(key=lambda pair: (
            -_term_degree(pair[1]),
            1 if pair[1].could_extract_minus_sign() else 0,
            0 if sympy.Symbol("x") in pair[1].free_symbols else 1,
            pair[0],
        ))
        return sympy.Add(*[term for _index, term in indexed], evaluate=False)
    if isinstance(expression, sympy.Mul):
        return sympy.Mul(*[_order_terms(child) for child in expression.args], evaluate=False)
    if isinstance(expression, sympy.Pow):
        return sympy.Pow(_order_terms(expression.base), _order_terms(expression.exp), evaluate=False)
    return expression


def _condition_equations(type_name, name, variant, param_names, base_expression, values):
    x, y = sympy.Symbol("x"), sympy.Symbol("y")
    params = {key: sympy.Symbol(key) for key in param_names}
    if name == "通过点":
        point = {x: _numeric_value(values["x0"]), y: _numeric_value(values["y0"])}
        return [base_expression.subs(point)]
    if name == "参数关系":
        expression = parse_sympy(values["relation"].strip())
        if isinstance(expression, sympy.Eq):
            expression = expression.lhs - expression.rhs
        if not isinstance(expression, sympy.Expr):
            raise ValueError(_t("关系式无法解析"))
        extra = expression.free_symbols - set(params.values())
        if extra:
            raise ValueError(_t("关系式只能包含参数：") + "、".join(param_names))
        return [expression]
    if name == "斜率":
        value = _numeric_value(values["k"])
        if "k" in params:
            return [params["k"] - value]
        return [-params["A"] - value * params["B"]]
    if name == "截距":
        value = _numeric_value(values["m"])
        if "m" in params:
            return [params["m"] - value]
        return [-params["C"] - value * params["B"]]
    if name == "圆心所在直线":
        line = parse_sympy(values["line"].strip())
        if isinstance(line, sympy.Eq):
            line = line.lhs - line.rhs
        if not isinstance(line, sympy.Expr):
            raise ValueError(_t("直线方程无法解析"))
        return [line.subs({x: params["a"], y: params["b"]})]
    if name == "半径":
        value = _numeric_value(values["r"])
        if not value > 0:
            raise ValueError(_t("半径必须是正数"))
        return [params["r"] - value]
    if name == "离心率":
        value = _numeric_value(values["e"])
        if type_name == "椭圆":
            if not 0 < value < 1:
                raise ValueError(_t("椭圆的离心率需满足 0 < e < 1"))
            return [params["a"] ** 2 * (1 - value ** 2) - params["b"] ** 2]
        if not value > 1:
            raise ValueError(_t("双曲线的离心率需大于 1"))
        return [params["a"] ** 2 * (value ** 2 - 1) - params["b"] ** 2]
    if name in ("长轴长", "实轴长"):
        value = _numeric_value(values["L"])
        if not value > 0:
            raise ValueError(_t("轴长必须是正数"))
        return [2 * params["a"] - value]
    if name in ("短轴长", "虚轴长"):
        value = _numeric_value(values["S"])
        if not value > 0:
            raise ValueError(_t("轴长必须是正数"))
        return [2 * params["b"] - value]
    if name == "焦距":
        value = _numeric_value(values["F"])
        if not value > 0:
            raise ValueError(_t("焦距必须是正数"))
        if type_name == "椭圆":
            return [params["a"] ** 2 - params["b"] ** 2 - (value / 2) ** 2]
        return [params["a"] ** 2 + params["b"] ** 2 - (value / 2) ** 2]
    if name == "准线":
        distance = _directrix_value(values["d"])
        sign = -2 if variant in (0, 2) else 2
        return [params["p"] - sign * distance]
    if name == "焦点坐标":
        horizontal = variant in (0, 1)
        value = _coordinate_value(values["f"], horizontal)
        sign = 2 if variant in (0, 2) else -2
        return [params["p"] - sign * value]
    raise ValueError(_t("未知条件：") + name)


PARABOLA_OPENINGS = {0: "+x", 1: "-x", 2: "+y", 3: "-y"}


def _check_curve_equation(equation, type_name, variant) -> None:
    if not isinstance(equation, sympy.Eq):
        return
    expression = sympy.expand(equation.lhs - equation.rhs)
    if expression.has(sympy.zoo, sympy.nan, sympy.oo):
        raise ValueError(_t("参数取值使分母为 0，请检查 a、b、r、p 等参数"))
    if type_name == "直线":
        try:
            Line.from_expression(expression)
        except Exception:
            raise ValueError(_t("A、B 不能同时为 0，否则不是直线")) from None
        return
    if type_name not in ("圆", "椭圆", "双曲线", "抛物线"):
        return
    try:
        conic = Conic(expression)
    except Exception as exc:
        raise ValueError(_t("生成的方程不是二次曲线：") + str(exc)) from None
    if type_name == "圆":
        if sympy.simplify(conic.a) == 0:
            raise ValueError(_t("半径必须大于 0"))
        return
    if type_name == "抛物线":
        if conic.p is None or sympy.simplify(conic.p) == 0:
            raise ValueError(_t("p 不能为 0，否则曲线退化成一条直线"))
        expected = PARABOLA_OPENINGS.get(variant)
        parameter = sympy.simplify(conic.p)
        if expected is not None and parameter.is_number and parameter.is_real is not False:
            try:
                opening = conic.focal_elements()["opening"]
            except Exception:
                opening = None
            if opening is not None and opening != expected:
                raise ValueError(
                    _t("条件解出的 p 为负，与所选开口方向相反：准线、焦点要与开口同侧"))
        return
    axis_a = sympy.simplify(conic.a)
    axis_b = sympy.simplify(conic.b)
    if axis_a == 0 or axis_b == 0:
        raise ValueError(_t("半轴不能为 0，请检查 a、b"))
    if type_name != "椭圆":
        return
    if axis_a == axis_b:
        raise ValueError(_t("a = b 时曲线是圆，请改用「圆」的方程形式"))
    long_axis, short_axis = (axis_a, axis_b) if variant == 0 else (axis_b, axis_a)
    difference = sympy.simplify(long_axis - short_axis)
    if difference.is_number and difference.is_negative:
        raise ValueError(_t("椭圆的 a 是长半轴，需要 a ≥ b；长轴在 y 轴时请选「纵轴」形式"))


def _tidy_expression(expression):
    """把模板解析出的数值项折叠：去掉 0 项、1 系数，并算出数值幂。"""
    if isinstance(expression, sympy.Eq):
        return sympy.Eq(
            _tidy_expression(expression.lhs),
            _tidy_expression(expression.rhs),
            evaluate=False,
        )
    if isinstance(expression, sympy.Add):
        terms = []
        for child in expression.args:
            child = _tidy_expression(child)
            if child.is_number and child == 0:
                continue
            terms.append(child)
        if not terms:
            return sympy.Integer(0)
        if len(terms) == 1:
            return terms[0]
        return sympy.Add(*terms, evaluate=False)
    if isinstance(expression, sympy.Mul):
        coefficient = sympy.Integer(1)
        factors = []
        for child in expression.args:
            child = _tidy_expression(child)
            if child.is_number and child.is_rational:
                coefficient = coefficient * child
                continue
            factors.append(child)
        if coefficient == 0:
            return sympy.Integer(0)
        if coefficient != 1:
            factors.insert(0, coefficient)
        if not factors:
            return sympy.Integer(1)
        if len(factors) == 1:
            return factors[0]
        return sympy.Mul(*factors, evaluate=False)
    if isinstance(expression, sympy.Pow):
        base = _tidy_expression(expression.base)
        exponent = _tidy_expression(expression.exp)
        if base.is_number and exponent.is_number:
            return base ** exponent
        return sympy.Pow(base, exponent, evaluate=False)
    return expression


class CommonEquationDialog(QDialog):
    """按三栏选择添加方式与对象：直接填参数，或用几何条件反推参数。"""

    def __init__(self, parent=None, embedded: bool = False) -> None:
        super().__init__(parent)
        self._embedded = embedded
        if not embedded:
            self.setWindowTitle(_t("添加常用方程"))
            self.resize(820, 520)
            self.setModal(True)

        self.result_trees: list = []
        self._values: dict = {}
        self._edits: dict = {}
        self._conditions: list = []
        self._condition_edits: dict = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(10)

        columns = QHBoxLayout()
        columns.setSpacing(10)

        method_box = QGroupBox(_t("添加方式"), self)
        method_layout = QVBoxLayout(method_box)
        method_layout.setContentsMargins(8, 8, 8, 8)
        self.method_list = QListWidget(method_box)
        self.method_list.addItem(QListWidgetItem(_t("直接输入参数")))
        self.method_list.addItem(QListWidgetItem(_t("通过条件创建")))
        self.method_list.setCurrentRow(0)
        method_layout.addWidget(self.method_list, 1)
        self.method_hint = self._hint_label(_t("直接填写参数数值"))
        method_layout.addWidget(self.method_hint)
        method_box.setFixedWidth(150)

        self.type_box = QGroupBox(_t("方程类型"), self)
        type_layout = QVBoxLayout(self.type_box)
        type_layout.setContentsMargins(8, 8, 8, 8)
        self.type_list = QListWidget(self.type_box)
        for name, _variants in COMMON_EQUATIONS:
            self.type_list.addItem(QListWidgetItem(_t(name)))
        type_layout.addWidget(self.type_list, 1)
        self.type_box.setFixedWidth(150)

        self.param_box = QGroupBox(_t("参数"), self)
        param_layout = QVBoxLayout(self.param_box)
        param_layout.setContentsMargins(10, 8, 10, 8)
        param_layout.setSpacing(8)

        form_row = QHBoxLayout()
        form_row.setSpacing(8)
        form_row.addWidget(QLabel(_t("形式")))
        self.variant_combo = QComboBox(self.param_box)
        form_row.addWidget(self.variant_combo, 1)
        param_layout.addLayout(form_row)

        self.stack = QStackedWidget(self.param_box)

        self.param_page = QWidget(self.stack)
        param_page_layout = QVBoxLayout(self.param_page)
        param_page_layout.setContentsMargins(0, 0, 0, 0)
        param_page_layout.setSpacing(8)
        self.param_area = QWidget(self.param_page)
        self.param_form = QFormLayout(self.param_area)
        self.param_form.setContentsMargins(0, 0, 0, 0)
        self.param_form.setSpacing(8)
        self.param_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        param_page_layout.addWidget(self.param_area)
        self.hint_label = self._hint_label("")
        param_page_layout.addWidget(self.hint_label)
        param_page_layout.addStretch(1)
        self.stack.addWidget(self.param_page)

        self.condition_page = QWidget(self.stack)
        condition_layout = QVBoxLayout(self.condition_page)
        condition_layout.setContentsMargins(0, 0, 0, 0)
        condition_layout.setSpacing(8)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(6)
        pick_row.addWidget(QLabel(_t("条件")))
        self.condition_combo = QComboBox(self.condition_page)
        pick_row.addWidget(self.condition_combo, 1)
        self.add_condition_button = QPushButton(_t("添加"), self.condition_page)
        self.add_condition_button.setFixedHeight(24)
        self.add_condition_button.clicked.connect(self._add_condition)
        pick_row.addWidget(self.add_condition_button)
        condition_layout.addLayout(pick_row)

        self.condition_area = QWidget(self.condition_page)
        self.condition_form = QFormLayout(self.condition_area)
        self.condition_form.setContentsMargins(0, 0, 0, 0)
        self.condition_form.setSpacing(6)
        self.condition_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.condition_area.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        condition_layout.addWidget(self.condition_area)

        self.condition_list = QListWidget(self.condition_page)
        self.condition_list.setMinimumHeight(96)
        condition_layout.addWidget(self.condition_list, 1)

        remove_row = QHBoxLayout()
        remove_row.setSpacing(6)
        self.remove_condition_button = QPushButton(_t("删除选中条件"), self.condition_page)
        self.remove_condition_button.setFixedHeight(24)
        self.remove_condition_button.clicked.connect(self._remove_condition)
        remove_row.addWidget(self.remove_condition_button)
        remove_row.addStretch(1)
        condition_layout.addLayout(remove_row)

        self.condition_hint = self._hint_label(_t("添加一个或多个条件，确定后联立求解参数"))
        condition_layout.addWidget(self.condition_hint)
        self.stack.addWidget(self.condition_page)

        param_layout.addWidget(self.stack, 1)

        columns.addWidget(method_box)
        columns.addWidget(self.type_box)
        columns.addWidget(self.param_box, 1)
        layout.addLayout(columns, 1)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        if self._embedded:
            box.hide()

        self.method_list.currentRowChanged.connect(self._on_method_changed)
        self.type_list.currentRowChanged.connect(self._on_type_changed)
        self.variant_combo.currentIndexChanged.connect(self._on_variant_changed)
        self.condition_combo.currentIndexChanged.connect(self._on_condition_changed)
        self.type_list.setCurrentRow(0)

    def _hint_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("commonHint")
        label.setWordWrap(True)
        label.setStyleSheet(_qss("QLabel#commonHint {color: @hint-ink@; font-size: 12px;}"))
        return label

    def _cache_owner(self):
        parent = self.parent()
        return parent if parent is not None and hasattr(parent, "cache") else self

    def _method_row(self) -> int:
        return max(self.method_list.currentRow(), 0)

    def _variant_index(self) -> int:
        return max(self.variant_combo.currentIndex(), 0)

    def _current_type(self) -> str:
        return COMMON_EQUATIONS[max(self.type_list.currentRow(), 0)][0]

    def _current_variant(self):
        return COMMON_EQUATIONS[max(self.type_list.currentRow(), 0)][1][self._variant_index()]

    def _on_method_changed(self, row: int) -> None:
        if row < 0:
            return
        if row == 1 and self._current_type() == "点":
            self.method_list.blockSignals(True)
            self.method_list.setCurrentRow(0)
            self.method_list.blockSignals(False)
            row = 0
        if row == 0:
            self.type_box.setTitle(_t("方程类型"))
            self.param_box.setTitle(_t("参数"))
            self.method_hint.setText(_t("直接填写参数数值"))
            self.stack.setCurrentWidget(self.param_page)
            return
        self.type_box.setTitle(_t("创建对象"))
        self.param_box.setTitle(_t("条件"))
        self.method_hint.setText(_t("用条件反推参数"))
        self.stack.setCurrentWidget(self.condition_page)
        self._rebuild_condition_combo()

    def _on_type_changed(self, row: int) -> None:
        if row < 0:
            return
        self._store_values()
        self.variant_combo.blockSignals(True)
        self.variant_combo.clear()
        for label, _template, _names, _hint in COMMON_EQUATIONS[row][1]:
            self.variant_combo.addItem(_t(label))
        self.variant_combo.setCurrentIndex(0)
        self.variant_combo.blockSignals(False)
        if self._current_type() == "点":
            self.method_list.item(1).setFlags(
                self.method_list.item(1).flags() & ~Qt.ItemIsEnabled)
            self.method_list.blockSignals(True)
            self.method_list.setCurrentRow(0)
            self.method_list.blockSignals(False)
            self._on_method_changed(0)
        else:
            self.method_list.item(1).setFlags(
                self.method_list.item(1).flags() | Qt.ItemIsEnabled)
        self._conditions = []
        self._refresh_condition_list()
        self._rebuild_fields()
        self._rebuild_condition_combo()

    def _on_variant_changed(self, _index: int) -> None:
        self._store_values()
        self._rebuild_fields()
        if self._method_row() == 1:
            self._prune_conditions()
            self._rebuild_condition_combo()

    def _store_values(self) -> None:
        for name, edit in self._edits.items():
            self._values[name] = edit.text()

    def _rebuild_fields(self) -> None:
        while self.param_form.rowCount():
            self.param_form.removeRow(0)
        self._edits = {}
        self._index_spin = None
        _label, _template, names, hint = self._current_variant()
        for name in names:
            edit = QLineEdit(self.param_area)
            edit.setPlaceholderText(_t("留空保留 {name}").format(name=name))
            edit.setText(self._values.get(name, ""))
            edit.returnPressed.connect(self.accept)
            self.param_form.addRow(self._field_label(name) + " =", edit)
            self._edits[name] = edit
        if "name" in names and "x0" in names and "y0" in names:
            spin = QSpinBox(self.param_area)
            spin.setRange(1, 99)
            spin.setValue(1)
            spin.valueChanged.connect(self._on_index_changed)
            self.param_form.insertRow(0, _t("编号"), spin)
            self._index_spin = spin
            if not self._edits["x0"].text():
                self._edits["x0"].setText("x1")
            if not self._edits["y0"].text():
                self._edits["y0"].setText("y1")
            hint = hint + _t("；调节编号会自动填入 xₙ、yₙ，也可直接输入坐标")
        self.hint_label.setText(_t(hint) + _t("；留空表示保留该参数符号。"))
        _wire_line_edits(self.param_area, self._cache_owner())
        if self._edits:
            next(iter(self._edits.values())).setFocus()

    def _field_label(self, name: str) -> str:
        return name

    def _on_index_changed(self, value: int) -> None:
        if "x0" in self._edits:
            self._edits["x0"].setText("x{}".format(value))
        if "y0" in self._edits:
            self._edits["y0"].setText("y{}".format(value))

    def _available_conditions(self) -> list:
        entries = list(GENERAL_CONDITIONS)
        entries.extend(TYPE_CONDITIONS.get(self._current_type(), ()))
        if self._current_type() == "抛物线" and self._variant_index() not in STANDARD_PARABOLA_VARIANTS:
            entries = [entry for entry in entries if entry[0] not in ("准线", "焦点坐标")]
        return entries

    def _condition_spec(self, name: str):
        for entry in self._available_conditions():
            if entry[0] == name:
                return entry
        return None

    def _rebuild_condition_combo(self) -> None:
        self.condition_combo.blockSignals(True)
        self.condition_combo.clear()
        for entry in self._available_conditions():
            self.condition_combo.addItem(_t(entry[0]), entry[0])
        self.condition_combo.blockSignals(False)
        self._rebuild_condition_fields()

    def _on_condition_changed(self, _index: int) -> None:
        self._rebuild_condition_fields()

    def _rebuild_condition_fields(self) -> None:
        while self.condition_form.rowCount():
            self.condition_form.removeRow(0)
        self._condition_edits = {}
        entry = self._condition_spec(self.condition_combo.currentData())
        if entry is None:
            return
        _name, fields, hint, _template = entry
        for key, label, placeholder in fields:
            edit = QLineEdit(self.condition_area)
            edit.setPlaceholderText(_t(placeholder))
            self.condition_form.addRow(_t(label), edit)
            self._condition_edits[key] = edit
        _wire_line_edits(self.condition_area, self._cache_owner())
        if self._condition_edits:
            next(iter(self._condition_edits.values())).setFocus()
        if not self._conditions:
            self.condition_hint.setText(_t(hint))

    def _condition_preview(self, name: str, values: dict):
        _label, template, names, _hint = self._current_variant()
        base = parse_sympy(template.format(**{key: key for key in names}), evaluate=False)
        return _condition_equations(
            self._current_type(),
            name,
            self._variant_index(),
            names,
            base.lhs - base.rhs,
            values,
        )

    def _add_condition(self) -> None:
        entry = self._condition_spec(self.condition_combo.currentData())
        if entry is None:
            return
        name, fields, hint, _template = entry
        values = {key: edit.text().strip() for key, edit in self._condition_edits.items()}
        if not any(values.values()):
            self.condition_hint.setText(_t("请先填写条件数值"))
            return
        if any(not text for text in values.values()):
            self.condition_hint.setText(_t("条件填写不完整，请补全或清空"))
            return
        try:
            self._condition_preview(name, values)
        except Exception as exc:
            self.condition_hint.setText(_t("条件不可用：") + str(exc))
            return
        self._conditions.append({"name": name, "values": values})
        for edit in self._condition_edits.values():
            edit.clear()
        self._refresh_condition_list()
        self.condition_hint.setText(_t(hint))

    def _refresh_condition_list(self) -> None:
        self.condition_list.clear()
        for item in self._conditions:
            entry = self._condition_spec(item["name"])
            if entry is None:
                continue
            self.condition_list.addItem(QListWidgetItem(_t(entry[3]).format(**item["values"])))

    def _remove_condition(self) -> None:
        row = self.condition_list.currentRow()
        if row < 0 or row >= len(self._conditions):
            return
        self._conditions.pop(row)
        self._refresh_condition_list()

    def _prune_conditions(self) -> None:
        available = {entry[0] for entry in self._available_conditions()}
        self._conditions = [item for item in self._conditions if item["name"] in available]
        self._refresh_condition_list()

    def build_text(self) -> str:
        _label, template, names, _hint = self._current_variant()
        mapping = {}
        for name in names:
            edit = self._edits.get(name)
            text = edit.text().strip() if edit is not None else ""
            mapping[name] = text or name
        return template.format(**mapping)

    def build_tree(self) -> Expr:
        expression = parse_sympy(self.build_text(), evaluate=False)
        if isinstance(expression, sympy.Eq):
            _check_curve_equation(expression, self._current_type(), self._variant_index())
            try:
                return from_sympy(_tidy_expression(expression), ordered=False)
            except ZeroDivisionError:
                raise ValueError(_t("参数取值使分母为 0，请检查 a、b 等分母参数")) from None
        if isinstance(expression, (tuple, list, sympy.Tuple)) and len(expression) == 2:
            coordinates = sympy.Tuple(*[sympy.sympify(item) for item in expression])
            return from_sympy(coordinates, ordered=False)
        raise ValueError(_t("生成的不是方程或点，请检查参数"))

    def build_condition_trees(self) -> list:
        if not self._conditions:
            raise ValueError(_t("请至少添加一个条件"))
        _label, template, names, _hint = self._current_variant()
        base_equation = parse_sympy(template.format(**{key: key for key in names}), evaluate=False)
        if not isinstance(base_equation, sympy.Eq):
            raise ValueError(_t("方程形式无法解析"))
        equations = []
        for item in self._conditions:
            equations.extend(self._condition_preview(item["name"], item["values"]))
        unknowns = [sympy.Symbol(key) for key in names]
        try:
            solutions = sympy.solve(equations, unknowns, dict=True)
        except Exception as exc:
            raise ValueError(_t("联立求解失败：") + str(exc)) from None
        if not solutions:
            raise ValueError(_t("这些条件互相矛盾，或不足以确定参数"))
        is_general_line = self._current_type() == "直线" and self._variant_index() == 0
        protected = {"a", "b", "r", "p"}
        trees = []
        seen = set()
        rejected = 0
        for solution in solutions:
            left = base_equation.lhs.subs(solution)
            right = base_equation.rhs.subs(solution)
            if not _solution_is_real(solution, left, right, protected):
                rejected += 1
                continue
            _check_curve_equation(sympy.Eq(left, right), self._current_type(),
                                  self._variant_index())
            if is_general_line:
                left = _normalize_line(left)
            left = _order_terms(left)
            right = _order_terms(right)
            key = sympy.srepr(left) + "|" + sympy.srepr(right)
            if key in seen:
                continue
            seen.add(key)
            equation = _tidy_expression(sympy.Eq(left, right, evaluate=False))
            trees.append(from_sympy(equation, ordered=False))
        if not trees:
            if rejected:
                hints = {
                    "椭圆": _t("椭圆需要 焦距 < 长轴长 且 0 < e < 1。"),
                    "双曲线": _t("双曲线需要 焦距 > 实轴长 且 e > 1。"),
                    "抛物线": _t("抛物线需要 p > 0，且准线、焦点与所选开口方向同侧。"),
                    "圆": _t("圆需要半径大于 0。"),
                }
                raise ValueError(
                    _t("这些条件在实数范围内无解：解出的参数为虚数、零或与图形不符。")
                    + hints.get(self._current_type(), ""))
            raise ValueError(_t("条件没有产生新的方程"))
        return trees

    def build_trees(self) -> list:
        if self._method_row() == 0:
            return [self.build_tree()]
        return self.build_condition_trees()

    def accept(self) -> None:
        try:
            self.result_trees = self.build_trees()
            name_edit = self._edits.get("name")
            title = name_edit.text().strip() if name_edit is not None else ""
            self.result_titles = [title] if title else []
        except Exception as exc:
            QMessageBox.warning(self, _t("无法生成对象"), str(exc))
            return
        if self._embedded:
            return
        super().accept()


class AddObjectDialog(QDialog):
    """两个标签页：直接输入表达式/方程/函数，或按常用几何对象创建。"""

    def __init__(self, parent=None, geometry_sources=None) -> None:
        super().__init__(parent)
        self.result_trees: list = []
        self.result_titles: list = []
        self.setWindowTitle(_t("添加"))
        self.resize(840, 560)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        self.tabs = QTabWidget(self)
        first = QWidget(self)
        first_layout = QVBoxLayout(first)
        first_layout.setContentsMargins(16, 16, 16, 16)
        first_layout.setSpacing(8)

        hint = QLabel(
            _t("输入表达式、方程或含函数的表达式，例如 2*(x+1)、x^2=4、sin(x)+1；"
               "输入 (a, b) 添加点。"), first)
        hint.setWordWrap(True)
        first_layout.addWidget(hint)

        self.input_edit = QLineEdit(first)
        self.input_edit.setPlaceholderText(_t("例如：2*(x+1) + 1/(x-1) 或 x^2=4"))
        self.input_edit.returnPressed.connect(self.accept)
        first_layout.addWidget(self.input_edit)

        self.preview_label = QLabel("")
        self.preview_label.setWordWrap(True)
        self.preview_label.setObjectName("addPreview")
        first_layout.addWidget(self.preview_label)
        first_layout.addStretch(1)
        self.object_page = CommonEquationDialog(self, embedded=True)
        self.object_page.setWindowFlags(Qt.Widget)
        self.tabs.addTab(self.object_page, _t("常用几何对象"))
        self.tabs.addTab(first, _t("表达式 / 方程 / 函数"))

        sources = geometry_sources or {}
        self.geometry_page = GeometryDialog(
            sources.get("points", []), sources.get("equations", []),
            sources.get("expressions", []), self, embedded=True)
        self.geometry_page.setWindowFlags(Qt.Widget)
        self.tabs.addTab(self.geometry_page, _t("几何表达式"))
        layout.addWidget(self.tabs)

        self.input_edit.textChanged.connect(self._update_preview)
        _wire_line_edits(self, self)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)

    def _parse_input(self):
        text = self.input_edit.text().strip()
        if not text:
            raise ValueError(_t("请输入表达式或方程"))
        coordinates = _parse_point_text(text)
        if coordinates is not None:
            return [Point(coordinates[0], coordinates[1])], [""]
        return [from_sympy(parse_sympy(text), ordered=False)], [""]

    def _update_preview(self, *_args) -> None:
        try:
            trees, _titles = self._parse_input()
            previews = []
            for tree in trees:
                latex = LatexPrinter(colorize=False).doprint(tree)
                previews.append(str(tree) + ("  |  " + latex if latex != str(tree) else ""))
            self.preview_label.setText(_t("预览：") + "、".join(previews))
        except Exception as exc:
            self.preview_label.setText(str(exc))

    def accept(self) -> None:
        try:
            index = self.tabs.currentIndex()
            if index == 0:
                self.result_trees = self.object_page.build_trees()
                name_edit = self.object_page._edits.get("name")
                title = name_edit.text().strip() if name_edit is not None else ""
                self.result_titles = [title] if title else []
            elif index == 1:
                self.result_trees, self.result_titles = self._parse_input()
            else:
                self.result_trees = [self.geometry_page._compute()]
                self.result_titles = [""]
        except Exception as exc:
            QMessageBox.warning(self, _t("无法添加"), str(exc))
            return
        super().accept()


GEOMETRY_TYPES = (
    (
        "distance",
        QT_TRANSLATE_NOOP("expr_calculator", "点到直线距离"),
        QT_TRANSLATE_NOOP("expr_calculator", "点 P 到直线的距离"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P"), "point", "p"),
            (QT_TRANSLATE_NOOP("expr_calculator", "直线"), "line", "line"),
        ),
    ),
    (
        "intersection",
        QT_TRANSLATE_NOOP("expr_calculator", "两直线交点"),
        QT_TRANSLATE_NOOP("expr_calculator", "两条直线的交点坐标"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "直线 1"), "line", "line1"),
            (QT_TRANSLATE_NOOP("expr_calculator", "直线 2"), "line", "line2"),
        ),
    ),
    (
        "midpoint",
        QT_TRANSLATE_NOOP("expr_calculator", "交点线段中点"),
        QT_TRANSLATE_NOOP("expr_calculator", "直线与二次曲线的两个交点为端点的线段中点"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "直线"), "line", "line"),
            (QT_TRANSLATE_NOOP("expr_calculator", "二次曲线"), "curve", "curve"),
        ),
    ),
    (
        "area3",
        QT_TRANSLATE_NOOP("expr_calculator", "三角形面积（三点）"),
        QT_TRANSLATE_NOOP("expr_calculator", "三个点围成的三角形面积"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P1"), "point", "p1"),
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P2"), "point", "p2"),
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P3"), "point", "p3"),
        ),
    ),
    (
        "area_lc",
        QT_TRANSLATE_NOOP("expr_calculator", "三角形面积（直线+曲线+点）"),
        QT_TRANSLATE_NOOP("expr_calculator", "直线与曲线的两个交点，再与给定点围成三角形"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "直线"), "line", "line"),
            (QT_TRANSLATE_NOOP("expr_calculator", "二次曲线"), "curve", "curve"),
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P"), "point", "p"),
        ),
    ),
    (
        "slope",
        QT_TRANSLATE_NOOP("expr_calculator", "两点斜率"),
        QT_TRANSLATE_NOOP("expr_calculator", "两点连线的斜率，坐标可含符号（如 (x1, y1)）"),
        (
            (QT_TRANSLATE_NOOP("expr_calculator", "点 P"), "point", "p"),
            (QT_TRANSLATE_NOOP("expr_calculator", "点 Q"), "point", "q"),
        ),
    ),
)


def _line_expression(text: str):
    expression = parse_sympy(text.strip())
    if isinstance(expression, sympy.Eq):
        expression = expression.lhs - expression.rhs
    if not isinstance(expression, sympy.Expr):
        raise ValueError(_t("直线方程无法解析"))
    expression = sympy.expand(expression)
    x, y = sympy.Symbol("x"), sympy.Symbol("y")
    try:
        polynomial = sympy.Poly(expression, x, y)
    except sympy.PolynomialError:
        raise ValueError(_t("直线方程必须是 x、y 的一次式")) from None
    if polynomial.total_degree() > 1:
        raise ValueError(_t("直线方程必须是 x、y 的一次式"))
    if polynomial.total_degree() == 0:
        raise ValueError(_t("直线方程不能是常数"))
    return expression


def _line_coefficients(text: str):
    x, y = sympy.Symbol("x"), sympy.Symbol("y")
    expression = _line_expression(text)
    polynomial = sympy.Poly(expression, x, y)
    return (
        polynomial.coeff_monomial(x),
        polynomial.coeff_monomial(y),
        polynomial.coeff_monomial(1),
    )


def _curve_expression(text: str):
    expression = parse_sympy(text.strip())
    if isinstance(expression, sympy.Eq):
        expression = expression.lhs - expression.rhs
    if not isinstance(expression, sympy.Expr):
        raise ValueError(_t("曲线方程无法解析"))
    return sympy.expand(expression)


def _intersections(first, second, x, y):
    try:
        solutions = sympy.solve([first, second], [x, y], dict=True)
    except Exception as exc:
        raise ValueError(_t("求解交点失败：") + str(exc)) from None
    points = []
    seen = set()
    for solution in solutions:
        if x not in solution or y not in solution:
            continue
        key = (sympy.srepr(solution[x]), sympy.srepr(solution[y]))
        if key in seen:
            continue
        seen.add(key)
        points.append((sympy.simplify(solution[x]), sympy.simplify(solution[y])))
    return points


def _point_line_distance(point, line_text: str):
    a, b, c = _line_coefficients(line_text)
    x0, y0 = point
    return sympy.simplify(sympy.Abs(a * x0 + b * y0 + c) / sympy.sqrt(a ** 2 + b ** 2))


def _triangle_area(first, second, third):
    value = (
        first[0] * (second[1] - third[1])
        + second[0] * (third[1] - first[1])
        + third[0] * (first[1] - second[1])
    ) / 2
    return sympy.simplify(sympy.Abs(value))


class GeometryDialog(QDialog):
    """按几何类型选择点/直线/曲线，计算距离、交点、中点或面积。"""

    def __init__(self, points, equations=None, expressions=None, parent=None,
                 embedded: bool = False) -> None:
        super().__init__(parent)
        self._embedded = embedded
        self.points = list(points)
        self.equations = list(equations or [])
        self.expressions = list(expressions or [])
        self.result_tree = None
        self._widgets = {}
        if not embedded:
            self.setWindowTitle(_t("添加几何表达式"))
            self.resize(600, 380)
            self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        type_row = QHBoxLayout()
        type_row.setSpacing(8)
        type_row.addWidget(QLabel(_t("几何量")))
        self.type_combo = QComboBox(self)
        for _key, label, _hint, _fields in GEOMETRY_TYPES:
            self.type_combo.addItem(_t(label))
        type_row.addWidget(self.type_combo, 1)
        layout.addLayout(type_row)

        self.form_area = QWidget(self)
        self.form = QFormLayout(self.form_area)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setSpacing(8)
        self.form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.form_area.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        layout.addWidget(self.form_area)

        self.hint_label = QLabel("")
        self.hint_label.setObjectName("geometryHint")
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)
        layout.addStretch(1)

        box = QDialogButtonBox(self)
        box.addButton(_t("确定"), QDialogButtonBox.ButtonRole.AcceptRole)
        box.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        if self._embedded:
            box.hide()

        self.setStyleSheet(_qss("QLabel#geometryHint {color: @hint-ink@; font-size: 12px;}"))
        self.type_combo.currentIndexChanged.connect(self._rebuild_fields)
        self._rebuild_fields()

    def _editable_combo(self, items, placeholder):
        combo = QComboBox(self.form_area)
        combo.setEditable(True)
        for text in items:
            combo.addItem(text)
        combo.setCurrentIndex(0 if items else -1)
        combo.lineEdit().setPlaceholderText(placeholder)
        return combo

    def _point_combo(self):
        return self._editable_combo(self.points, _t("输入坐标 (a, b)，或从下拉选择已有的点"))

    def _line_combo(self):
        return self._editable_combo(self.equations, _t("输入直线方程，或从下拉选择已有的方程卡片"))

    def _curve_combo(self):
        items = list(self.equations)
        items.extend(text for text in self.expressions if text not in items)
        return self._editable_combo(items, _t("输入曲线方程，或从下拉选择已有的卡片"))

    def _rebuild_fields(self, *_args) -> None:
        while self.form.rowCount():
            self.form.removeRow(0)
        self._widgets = {}
        spec = GEOMETRY_TYPES[max(self.type_combo.currentIndex(), 0)]
        for label, kind, name in spec[3]:
            if kind == "point":
                widget = self._point_combo()
            elif kind == "line":
                widget = self._line_combo()
            else:
                widget = self._curve_combo()
            self.form.addRow(_t(label), widget)
            self._widgets[name] = widget
        self.hint_label.setText(_t(spec[2]))
        _wire_line_edits(self.form_area, self._cache_owner())
        if self._widgets:
            next(iter(self._widgets.values())).setFocus()

    def _point_value(self, combo):
        text = combo.currentText().strip()
        parsed = _parse_point_text(text)
        if parsed is None:
            raise ValueError(_t("点坐标应写成 (a, b)，当前为：") + (text or _t("空")))
        return parsed[0].to_sympy(), parsed[1].to_sympy()

    def _cache_owner(self):
        parent = self.parent()
        return parent if parent is not None and hasattr(parent, "cache") else self

    def _compute(self):
        spec = GEOMETRY_TYPES[max(self.type_combo.currentIndex(), 0)]
        key = spec[0]
        widgets = self._widgets
        x, y = sympy.Symbol("x"), sympy.Symbol("y")
        if key == "distance":
            point = self._point_value(widgets["p"])
            value = _point_line_distance(point, widgets["line"].currentText())
            return from_sympy(value, ordered=True)
        if key == "intersection":
            first = _line_expression(widgets["line1"].currentText())
            second = _line_expression(widgets["line2"].currentText())
            points = _intersections(first, second, x, y)
            if not points:
                raise ValueError(_t("两条直线没有交点（可能平行）"))
            return Point(from_sympy(points[0][0], ordered=True), from_sympy(points[0][1], ordered=True))
        if key == "midpoint":
            line = _line_expression(widgets["line"].currentText())
            curve = _curve_expression(widgets["curve"].currentText())
            points = _intersections(line, curve, x, y)
            if len(points) != 2:
                raise ValueError(_t("直线与二次曲线应有 2 个交点，实际得到 {count} 个").format(count=len(points)))
            middle_x = sympy.simplify((points[0][0] + points[1][0]) / 2)
            middle_y = sympy.simplify((points[0][1] + points[1][1]) / 2)
            return Point(from_sympy(middle_x, ordered=True), from_sympy(middle_y, ordered=True))
        if key == "area3":
            first = self._point_value(widgets["p1"])
            second = self._point_value(widgets["p2"])
            third = self._point_value(widgets["p3"])
            return from_sympy(_triangle_area(first, second, third), ordered=True)
        if key == "area_lc":
            line = _line_expression(widgets["line"].currentText())
            curve = _curve_expression(widgets["curve"].currentText())
            points = _intersections(line, curve, x, y)
            if len(points) != 2:
                raise ValueError(_t("直线与二次曲线应有 2 个交点，实际得到 {count} 个").format(count=len(points)))
            third = self._point_value(widgets["p"])
            value = _triangle_area(points[0], points[1], third)
            return from_sympy(value, ordered=True)
        if key == "slope":
            first = self._point_value(widgets["p"])
            second = self._point_value(widgets["q"])
            delta_x = sympy.simplify(second[0] - first[0])
            if delta_x == 0:
                raise ValueError(_t("两点横坐标相同，斜率不存在"))
            value = sympy.simplify((second[1] - first[1]) / delta_x)
            return from_sympy(value, ordered=True)
        raise ValueError(_t("未知几何量"))

    def accept(self) -> None:
        try:
            self.result_tree = self._compute()
        except Exception as exc:
            QMessageBox.warning(self, _t("无法计算"), str(exc))
            return
        super().accept()


def _state_layout_mode(state) -> str:
    if not isinstance(state, dict):
        return "free"
    if "layout_mode" not in state:
        return "free"
    return "free" if str(state.get("layout_mode") or "").strip().lower() == "free" else "auto"


class MainWindow(QMainWindow):
    SELECTION_HINT = QT_TRANSLATE_NOOP(
        "expr_calculator",
        "拖拽左上角红圈移动表达式 · 点击 + / − 交换相邻项 · 点击括号展开 · 点击节点查看结构",
    )

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(_t("表达式画布 — 分层着色、节点操作与拖拽布局"))
        self.resize(1060, 860)
        self._items: list[CanvasItem] = []
        self._item_infos: dict = {}
        self._item_maps: dict = {}
        self._node_ids: dict = {}
        self._next_item_id = 1
        self._dialog = None
        self._dialog_item = None
        self._expr_dialog = None
        self._transform_dialog = None
        self._system_dialog = None
        self._equation_dialog = None
        self._pair_dialog = None
        self._geometry_dialog = None
        self._tool_dialog = None
        self._add_dialog = None
        self._group_item_ids: set = set()
        self._pinned: set = set()
        self._layout_mode = "auto"
        self._picked: list = []
        self._role_cache: dict = {}
        self._items_revision = 0
        self._context_cache = (-1, None)
        self._history: list = [[]]
        self._history_index = 0
        self._collapsed: set = set()
        self.cache: list = []
        self.fs: dict = {}
        self._titles: dict = {}
        self._groups: dict = {}
        self._sources: dict = {}
        self._guards: dict = {}
        self._checks: dict = {}
        self._methods: dict = {}
        self._group_seq = 1
        self._range_cache: dict = {}
        self._stored: list = []
        self._storage_width = 260
        self.font_size = 42
        self._page_loaded = False
        self._pending_state = None
        self.theme = _normalize_theme()
        self._build_ui()
        self.view.load_finished.connect(self._on_page_loaded)

    def _build_ui(self) -> None:
        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(18, 14, 18, 12)
        layout.setSpacing(8)

        self.count_label = QLabel(_t("{count} 个表达式").format(count=0))
        self.count_label.setObjectName("count")

        self.undo_button = QPushButton(_t("撤销"))
        self.redo_button = QPushButton(_t("重做"))
        for button in (self.undo_button, self.redo_button):
            button.setObjectName("history")
            button.setFixedHeight(26)
            button.setEnabled(False)
            button.setCursor(Qt.PointingHandCursor)
        self.undo_button.clicked.connect(self.undo)
        self.redo_button.clicked.connect(self.redo)

        self.clear_button = QPushButton(_t("清空计算区"))
        self.clear_button.setObjectName("clearCanvas")
        self.clear_button.setFixedHeight(26)
        self.clear_button.setCursor(Qt.PointingHandCursor)
        self.clear_button.clicked.connect(self._clear_computation_area)

        english = _page_language() == "en"
        loading_title = "Loading geometry canvas…" if english else "正在加载解几画布…"
        loading_hint = ("First launch may take a few seconds; later opens are faster."
                        if english else "首次打开需要几秒，之后会更快")
        self.view = create_webview(
            title=loading_title, hint=loading_hint, reveal_delay_ms=180
        )
        self.view.setMinimumHeight(360)

        self.toolbox_panel = self._build_toolbox_panel()
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.addWidget(self.view)
        self.splitter.addWidget(self.toolbox_panel)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setSizes([760, 220])

        self.properties_title = QLabel(_t("属性"))
        self.properties_title.setObjectName("propertiesTitle")
        self.properties_label = QLabel(_t("选中节点或卡片后在此显示属性"))
        self.properties_label.setObjectName("propertiesBody")
        self.properties_label.setWordWrap(True)
        self.properties_label.setTextFormat(Qt.PlainText)
        self.properties_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.history_list = QListWidget()
        self.history_list.setObjectName("historyList")
        self.history_list.itemClicked.connect(self._on_history_clicked)
        self.process_view = WorkflowView()
        self.process_view.setObjectName("processView")

        self.bottom_tabs = QTabWidget()
        property_tab = QWidget()
        property_layout = QVBoxLayout(property_tab)
        property_layout.setContentsMargins(10, 8, 10, 8)
        property_layout.setSpacing(6)
        property_layout.addWidget(self.properties_title)
        property_layout.addWidget(self.properties_label)
        record_tab = QWidget()
        record_layout = QHBoxLayout(record_tab)
        record_layout.setContentsMargins(8, 6, 8, 6)
        record_split = QSplitter(Qt.Horizontal)
        record_split.addWidget(self.history_list)
        record_split.addWidget(self.process_view)
        record_split.setStretchFactor(0, 1)
        record_split.setStretchFactor(1, 1)
        record_split.setSizes([280, 520])
        record_layout.addWidget(record_split)
        self.bottom_tabs.addTab(property_tab, _t("选中内容"))
        self.bottom_tabs.addTab(record_tab, _t("解题记录"))
        self.bottom_tabs.setMinimumHeight(64)

        self.vertical_splitter = QSplitter(Qt.Vertical)
        self.vertical_splitter.addWidget(self.splitter)
        self.vertical_splitter.addWidget(self.bottom_tabs)
        self.vertical_splitter.setChildrenCollapsible(False)
        self.vertical_splitter.setStretchFactor(0, 1)
        self.vertical_splitter.setStretchFactor(1, 0)
        self.vertical_splitter.setSizes([700, 110])

        self.selection_label = QLabel("")
        self.selection_label.setObjectName("selection")
        self.selection_label.setTextFormat(Qt.RichText)
        self.selection_label.setWordWrap(True)

        self.status_label = QLabel("")
        self.status_label.setObjectName("status")
        self.status_label.setWordWrap(True)

        layout.addWidget(self.vertical_splitter, 1)
        layout.addWidget(self.selection_label)
        layout.addWidget(self.status_label)

        self.setCentralWidget(central)
        self.setStyleSheet(_qss(_QSS, self.theme))

        self._bridge = SelectionBridge(self)
        self._bridge.changed.connect(self._on_selection)
        self._bridge.swapRequested.connect(self._on_swap)
        self._bridge.expandRequested.connect(self._on_expand)
        self._bridge.moved.connect(self._on_moved)
        self._bridge.placed.connect(self._on_placed)
        self._bridge.nodeDropped.connect(self._on_node_dropped)
        self._bridge.transformRequested.connect(self._on_transform)
        self._bridge.copyRequested.connect(self._on_copy_item)
        self._bridge.deleteRequested.connect(self._on_delete_item)
        self._bridge.factorRequested.connect(self._on_factor_item)
        self._bridge.storeRequested.connect(self._store_card)
        self._bridge.storageAddRequested.connect(self._add_from_storage)
        self._bridge.storageRemoveRequested.connect(self._remove_from_storage)
        self._bridge.openAddRequested.connect(self._on_add_dialog)
        self._bridge.storageWidthChanged.connect(self._set_storage_width)
        self._bridge.pointPairRequested.connect(self._on_point_pair)
        self._bridge.pointLineRequested.connect(self._on_point_line)
        self._bridge.systemRequested.connect(self._on_system_requested)
        self._bridge.collapseToggled.connect(self._on_collapsed)
        self._bridge.cardSelected.connect(self._on_card_selected)
        self._bridge.titleChanged.connect(self._on_title_changed)
        self._bridge.nodeCanvasDropped.connect(self._on_node_canvas_dropped)
        self._bridge.expressionPairRequested.connect(self._on_expression_pair)
        self._bridge.pickedChanged.connect(self._on_picked)
        self._bridge.actionRequested.connect(self._run_action)
        self._bridge.pinRequested.connect(self._on_pin_requested)
        self._bridge.groupRequested.connect(self._on_group_changed)
        self.view.set_bridge(self._bridge, "bridge")
        self.view.load_html(page_html(PAGE, self.theme), QUrl.fromLocalFile(str(BASE_DIR) + "/"))

        self._shortcuts = []
        for sequence, slot in (
            (QKeySequence(QKeySequence.StandardKey.Undo), self.undo),
            (QKeySequence(QKeySequence.StandardKey.Redo), self.redo),
            (QKeySequence("Ctrl+Shift+Z"), self.redo),
            (QKeySequence("Ctrl+K"), self._open_action_catalog),
        ):
            shortcut = QShortcut(sequence, self)
            shortcut.activated.connect(slot)
            self._shortcuts.append(shortcut)

        _wire_line_edits(self, self)
        self._refresh_layout_mode_ui()
        self.selection_label.setText(_t(self.SELECTION_HINT))
        if not MATHJAX_FILE.exists():
            self.status_label.setText(_t("未找到 MathJax 文件：{path}").format(path=MATHJAX_FILE))

    def _build_toolbox_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("toolbox")
        panel.setMinimumWidth(180)
        panel.setMaximumWidth(340)
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(14, 12, 14, 12)
        panel_layout.setSpacing(6)
        title = QLabel(_t("工具箱"))
        self.toolbox_title = title
        title.setObjectName("propertiesTitle")
        panel_layout.addWidget(title)
        panel_layout.addWidget(self.count_label)

        selection_title = QLabel(_t("选择"))
        self.selection_title = selection_title
        selection_title.setObjectName("propertiesTitle")
        panel_layout.addWidget(selection_title)
        self.selection_summary = QLabel(_t("未选择卡片"))
        self.selection_summary.setObjectName("count")
        self.selection_summary.setWordWrap(True)
        panel_layout.addWidget(self.selection_summary)
        self.selection_hint = QLabel(_t("单击卡片查看可用操作，Shift+单击可多选"))
        self.selection_hint.setObjectName("hint")
        self.selection_hint.setWordWrap(True)
        panel_layout.addWidget(self.selection_hint)
        self.selection_box = QWidget(panel)
        self.selection_actions_layout = QVBoxLayout(self.selection_box)
        self.selection_actions_layout.setContentsMargins(0, 2, 0, 0)
        self.selection_actions_layout.setSpacing(4)
        panel_layout.addWidget(self.selection_box)
        panel_layout.addStretch(1)

        actions_title = QLabel(_t("画布"))
        self.actions_title = actions_title
        actions_title.setObjectName("propertiesTitle")
        panel_layout.addWidget(actions_title)
        font_row = QHBoxLayout()
        font_row.setContentsMargins(0, 0, 0, 0)
        font_row.setSpacing(6)
        self.font_label = QLabel(_t("字号"))
        self.font_label.setObjectName("count")
        self.font_slider = QSlider(Qt.Horizontal)
        self.font_slider.setRange(24, 96)
        self.font_slider.setSingleStep(2)
        self.font_slider.setValue(self.font_size)
        self.font_slider.valueChanged.connect(self._set_font_size)
        font_row.addWidget(self.font_label)
        font_row.addWidget(self.font_slider, 1)
        panel_layout.addLayout(font_row)
        self.layout_mode_button = QPushButton(_t("布局：自动排布"))
        self.layout_mode_button.setObjectName("history")
        self.layout_mode_button.setFixedHeight(26)
        self.layout_mode_button.setCursor(Qt.PointingHandCursor)
        self.layout_mode_button.clicked.connect(self._toggle_layout_mode)
        panel_layout.addWidget(self.layout_mode_button)
        self.auto_layout_button = QPushButton(_t("自动排布"))
        self.auto_layout_button.setObjectName("history")
        self.auto_layout_button.setFixedHeight(26)
        self.auto_layout_button.setCursor(Qt.PointingHandCursor)
        self.auto_layout_button.clicked.connect(self._on_auto_layout)
        panel_layout.addWidget(self.auto_layout_button)
        for button in (self.undo_button, self.redo_button, self.clear_button):
            panel_layout.addWidget(button)
        self.arrange_button = QPushButton(_t("折叠中间步骤"))
        self.arrange_button.setObjectName("history")
        self.arrange_button.setFixedHeight(26)
        self.arrange_button.setCursor(Qt.PointingHandCursor)
        self.arrange_button.clicked.connect(self._arrange_groups)
        panel_layout.addWidget(self.arrange_button)
        self.catalog_button = QPushButton(_t("全部操作（Ctrl+K）"))
        self.catalog_button.setObjectName("history")
        self.catalog_button.setFixedHeight(26)
        self.catalog_button.setCursor(Qt.PointingHandCursor)
        self.catalog_button.clicked.connect(self._open_action_catalog)
        panel_layout.addWidget(self.catalog_button)
        return panel

    def _find_item(self, item_id: str):
        return next((item for item in self._items if item.item_id == item_id), None)

    def _item_number(self, item_id: str):
        digits = item_id[1:] if item_id.startswith("c") else item_id
        return int(digits) if digits.isdigit() else item_id

    def _item_label(self, item_id: str) -> str:
        item = self._find_item(item_id)
        if item is None:
            return "#{}".format(self._item_number(item_id))
        title = self._titles.get(item_id, "")
        if not title:
            title = str(item.tree)
            if len(title) > 18:
                title = title[:16] + "…"
        return "#{} {}".format(self._item_number(item_id), title)

    def _origin_text(self, item_id: str) -> str:
        sources = self._sources.get(item_id, [])
        if not sources:
            return ""
        return _t("来源：") + "、".join(self._item_label(source) for source in sources)

    def _group_color(self, group: str) -> str:
        if not group:
            return ""
        digits = group[1:] if group.startswith("g") else group
        index = int(digits) - 1 if digits.isdigit() else len(group)
        return _GROUP_COLORS[index % len(_GROUP_COLORS)]

    def _item_meta(self, item_id: str) -> dict:
        group = self._groups.get(item_id, "")
        return {
            "ref": self._item_number(item_id),
            "group": group,
            "color": self._group_color(group),
            "origin": self._origin_text(item_id),
            "sources": list(self._sources.get(item_id, [])),
        }

    def _apply_item_meta(self, item_ids) -> None:
        for item_id in dict.fromkeys(item_ids):
            if self._find_item(item_id) is None:
                continue
            payload = self._item_meta(item_id)
            script = "setItemMeta(" + json.dumps(item_id) + ", " + json.dumps(
                payload["ref"]) + ", " + json.dumps(payload["group"]) + ", " + json.dumps(
                payload["color"]) + ", " + json.dumps(
                payload["origin"], ensure_ascii=False) + ", " + str(
                len(self._group_members(item_id))) + ", " + json.dumps(
                payload["sources"]) + ")"
            self.view.runJavaScript(script)

    def _merge_groups(self, group: str, other: str) -> None:
        for item_id, value in list(self._groups.items()):
            if value == other:
                self._groups[item_id] = group

    def _assign_origin(self, item_ids, source_ids, method: str = "") -> None:
        sources = [source for source in source_ids if self._find_item(source) is not None]
        if not sources:
            return
        groups = {self._groups[source] for source in sources if source in self._groups}
        group = next(iter(groups), "")
        if not group:
            group = "g{}".format(self._group_seq)
            self._group_seq += 1
        before_groups = {item.item_id: self._groups.get(item.item_id, "")
                         for item in self._items}
        for other in groups - {group}:
            self._merge_groups(group, other)
        for item_id in list(item_ids) + sources:
            self._groups[item_id] = group
        for item_id in item_ids:
            self._sources[item_id] = list(sources)
            self._methods[item_id] = method
        changed = [item_id for item_id, old_group in before_groups.items()
                   if self._groups.get(item_id, "") != old_group]
        self._apply_item_meta(list(item_ids) + sources + changed)
        self._refresh_workflow()

    def _set_storage_width(self, width: int) -> None:
        self._storage_width = int(width)

    def _send_storage_width(self) -> None:
        if not self._page_loaded:
            return
        self.view.runJavaScript(
            "setStorageWidth(" + json.dumps(self._storage_width) + ")")

    def _send_storage(self) -> None:
        if not self._page_loaded:
            return
        self.view.runJavaScript(
            "setStorage(" + json.dumps(self._stored, ensure_ascii=False) + ")")

    def _store_card(self, item_id: str) -> None:
        item = self._find_item(item_id)
        if item is None:
            return
        text = str(item.tree)
        if any(entry.get("expr") == text for entry in self._stored):
            self.status_label.setText(_t("该表达式已在存储区"))
            return
        latex = LatexPrinter(colorize=False).doprint(item.tree)
        self._stored.append({"expr": text, "latex": latex})
        self._send_storage()
        self.status_label.setText(_t("已存入存储区"))

    def _add_from_storage(self, index: int) -> None:
        if index < 0 or index >= len(self._stored):
            return
        entry = self._stored[index]
        text = entry.get("expr", "")
        try:
            coordinates = _parse_point_text(text)
            if coordinates is not None:
                tree = Point(coordinates[0], coordinates[1])
            else:
                tree = from_sympy(parse_sympy(text), ordered=False)
        except Exception as exc:
            self.status_label.setText(_t("无法从存储区恢复：") + str(exc))
            return
        self._add_item(tree)
        self.status_label.setText(_t("已从存储区加入计算区"))

    def _remove_from_storage(self, index: int) -> None:
        if index < 0 or index >= len(self._stored):
            return
        self._stored.pop(index)
        self._send_storage()
        self.status_label.setText(_t("已从存储区删除"))

    def _item_payload(self, item: CanvasItem):
        printer = LatexPrinter(colorize=True, id_prefix=item.item_id + "__")
        colored = printer.doprint(item.tree)
        return colored, printer.node_info, printer.node_map

    def _store_item(self, item: CanvasItem):
        colored, info, node_map = self._item_payload(item)
        self._item_infos[item.item_id] = info
        self._item_maps[item.item_id] = node_map
        self._node_ids = {id(node): node_id for node_id, node in node_map.items()}
        return colored, info, node_map

    def _item_kind(self, item: CanvasItem) -> str:
        if isinstance(item.tree, Eq):
            return "equation"
        if isinstance(item.tree, Point):
            return "point"
        return "expression"

    def _card_facts(self, item: CanvasItem):
        text = str(item.tree)
        record = self._role_cache.get(item.item_id)
        if record is not None and record[0] == text:
            return record[1], record[2]
        role = _card_role(item.tree)
        flag = _has_intersection_symbols(item.tree)
        self._role_cache[item.item_id] = (text, role, flag)
        return role, flag

    def _role_of(self, item: CanvasItem) -> str:
        return self._card_facts(item)[0]

    def _bump_items(self) -> None:
        self._items_revision += 1

    def _action_context(self) -> dict:
        revision, cached = self._context_cache
        if cached is not None and revision == self._items_revision:
            return cached
        roles = []
        flags = []
        for item in self._items:
            role, flag = self._card_facts(item)
            roles.append(role)
            flags.append(flag)
        context = {
            "roles": roles,
            "counts": {role: roles.count(role) for role in set(roles)},
            "has_target": any(flags),
        }
        self._context_cache = (self._items_revision, context)
        return context

    def _roles(self) -> list:
        return list(self._action_context()["roles"])

    def _card_actions(self, item: CanvasItem) -> list:
        context = self._action_context()
        counts = context["counts"]
        role = self._role_of(item)
        actions = []

        def add(key, label, enabled=True, reason=""):
            spec = CONIC_ACTIONS.get(key)
            actions.append({
                "key": key,
                "label": label,
                "group": _t(spec.intent) if spec is not None else _t("变形"),
                "hint": _t(spec.hint) if spec is not None and spec.hint else "",
                "enabled": bool(enabled),
                "reason": "" if enabled else reason,
            })

        has_line = counts.get("line", 0) > 0
        has_curve = counts.get("curve", 0) > 0
        has_target = context["has_target"]
        if role in ("curve", "line"):
            missing = []
            if role == "curve" and not has_line:
                missing.append(_t("还缺直线卡"))
            if role == "line" and not has_curve:
                missing.append(_t("还缺曲线卡"))
            if not has_target:
                missing.append(_t("还缺含 x1…y2 的卡"))
            add("vieta", _t("韦达代入…"), not missing, "、".join(missing))
        elif role in ("equation", "expression"):
            if _has_intersection_symbols(item.tree):
                missing = []
                if not has_line:
                    missing.append(_t("还缺直线卡"))
                if not has_curve:
                    missing.append(_t("还缺曲线卡"))
                add("vieta", _t("韦达代入…"), not missing, "、".join(missing))
            else:
                add("vieta", _t("韦达代入…"), False, _t("本卡不含 x1…y2"))
        if role == "curve":
            add("focal", _t("焦点与准线…"))
            add("parametrization", _t("参数方程"))
        if role == "line":
            partners = [other for other in self._items
                        if other.item_id != item.item_id
                        and not isinstance(other.tree, Point)]
            add("fixed", _t("含参定点…"), bool(partners), _t("还缺参数关系卡"))
        if role in ("equation", "expression"):
            names = _expression_symbols(item)
            add("extremum", _t("求最值…"), bool(names), _t("本卡不含参数"))
        if role == "point":
            add("split_point", _t("拆出坐标"))
            add("point_pair", _t("两点关系（距离 / 斜率 / 直线方程）"),
                counts.get("point", 0) >= 2, _t("还缺点卡"))
            add("point_line", _t("点与直线操作"),
                counts.get("line", 0) + counts.get("equation", 0) >= 1, _t("还缺直线卡"))
        if isinstance(item.tree, Eq):
            equations = sum(1 for other in self._items if isinstance(other.tree, Eq))
            add("system", _t("联立方程"), equations >= 2, _t("还缺方程卡"))
        if role == "expression":
            add("expression_pair", _t("组合表达式"),
                counts.get("expression", 0) >= 2, _t("还缺表达式卡"))
        if role != "point":
            add("factor", _t("因式分解"))
        return _sort_actions(actions)

    def _check_text(self, item_id: str) -> str:
        value = self._checks.get(item_id)
        if value is True:
            return "ok"
        if value is False:
            return "bad"
        return ""

    def _card_caption(self, item: CanvasItem) -> str:
        role = self._role_of(item)
        label = _t(_ROLE_LABELS.get(role, "表达式"))
        if role == "curve":
            detail = _conic_label(item.tree)
            if detail:
                label = "{} · {}".format(label, _t(detail))
        return _t("{label} · {count} 项操作").format(
            label=label, count=len(self._card_actions(item)))

    def _refresh_card_actions(self, skip: str = "") -> None:
        if not self._page_loaded:
            return
        parts = []
        for item in self._items:
            if item.item_id == skip:
                continue
            parts.append("setCardMeta({}, {}, {});".format(
                json.dumps(item.item_id),
                json.dumps(self._card_caption(item), ensure_ascii=False),
                json.dumps(self._card_actions(item), ensure_ascii=False)))
        if parts:
            self.view.runJavaScript("".join(parts))

    def _selection_actions(self, item_ids) -> list:
        items = [self._find_item(item_id) for item_id in item_ids]
        items = [item for item in items if item is not None]
        if len(items) < 2:
            return []

        def entry(key, label, enabled=True, reason=""):
            spec = CONIC_ACTIONS.get(key)
            return {"key": key,
                    "label": label,
                    "group": _t(spec.intent) if spec is not None else _t("判定"),
                    "hint": _t(spec.hint) if spec is not None and spec.hint else "",
                    "enabled": bool(enabled),
                    "reason": "" if enabled else reason}

        roles = [_gate_role(self._role_of(item)) for item in items]
        counts = {role: roles.count(role) for role in set(roles)}
        has_target = self._action_context()["has_target"]
        actions = []
        if counts.get("curve", 0) >= 1 and counts.get("point", 0) >= 1:
            actions.append(entry("point_on_curve", _t("把点代入曲线方程…")))
            actions.append(entry("polar", _t("极线 / 切线…")))
            actions.append(entry("midpoint_chord", _t("中点弦…")))
            actions.append(entry("focal_radius", _t("焦半径…")))
            actions.append(entry("homogenize", _t("平移齐次化…")))
        if counts.get("curve", 0) >= 1 and counts.get("line", 0) >= 1:
            if has_target:
                actions.append(entry("vieta", _t("韦达代入…")))
            actions.append(entry("chord", _t("弦长与判别式…")))
            actions.append(entry("range", _t("参数范围…")))
            if counts.get("point", 0) >= 1:
                actions.append(entry("area", _t("三角形面积…")))
        if counts.get("curve", 0) >= 2:
            actions.append(entry("family", _t("二次曲线系…")))
            actions.append(entry("intersect", _t("两曲线交点…")))
        if counts.get("expression", 0) >= 2:
            actions.append(entry("expression_pair", _t("组合表达式")))
            actions.append(entry("relation_reduce", _t("按关系化简…")))
        parametric = [item for item in items
                      if _is_coordinate_card(item.tree)
                      or _gate_role(_card_role(item.tree)) == "expression"]
        if len(parametric) >= 2:
            shared = _shared_symbols(parametric)
            actions.append(entry("locus", _t("轨迹方程…"), bool(shared),
                                 _t("两张卡没有公共参数")))
        if counts.get("point", 0) >= 2:
            actions.append(entry("ratio_point", _t("按比例取点…")))
            actions.append(entry("point_combination", _t("点的线性组合…")))
        if counts.get("point", 0) >= 3:
            actions.append(entry("segment_ratio", _t("线段比值…")))
        if len(items) == 2 and counts.get("point", 0) == 2:
            actions.append(entry("point_pair", _t("两点关系（距离 / 斜率 / 直线方程）")))
        if len(items) == 2 and counts.get("point", 0) == 1 and counts.get("line", 0) == 1:
            actions.append(entry("point_line", _t("点与直线操作")))
        equations = [item for item in items if isinstance(item.tree, Eq)]
        if len(equations) >= 2:
            actions.append(entry("system", _t("联立方程…")))
        if not actions:
            actions.append(entry("", _t("暂无可用操作"), False, _t("换一种组合")))
        return _sort_actions(actions)

    def _refresh_selection_panel(self) -> None:
        if not hasattr(self, "selection_actions_layout"):
            return
        while self.selection_actions_layout.count():
            widget = self.selection_actions_layout.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        existing = {item.item_id for item in self._items}
        self._picked = [item_id for item_id in self._picked if item_id in existing]
        items = [self._find_item(item_id) for item_id in self._picked]
        items = [item for item in items if item is not None]
        if not items:
            self.selection_summary.setText(_t("未选择卡片"))
            self.selection_hint.setText(_t("单击卡片查看可用操作，Shift+单击可多选"))
            return
        labels = [_t(_ROLE_LABELS.get(_card_role(item.tree), "表达式")) for item in items]
        if len(items) == 1:
            self.selection_summary.setText(_t("已选：{label}").format(label=labels[0]))
            self.selection_hint.setText(_t("Shift+单击可多选"))
        else:
            self.selection_summary.setText(_t("已选 {count} 张：{labels}").format(
                count=len(items), labels="、".join(labels)))
            self.selection_hint.setText(_t("右键或点下方按钮执行"))
        actions = self._selection_actions(self._picked) if len(items) > 1 else self._card_actions(items[0])
        current_group = None
        for action in actions:
            if action["group"] != current_group:
                current_group = action["group"]
                heading = QLabel(current_group)
                heading.setObjectName("count")
                self.selection_actions_layout.addWidget(heading)
            button = QPushButton(action["label"])
            button.setObjectName("toolAction")
            button.setCursor(Qt.PointingHandCursor)
            button.setEnabled(action["enabled"])
            tip = action.get("hint") or ""
            if not action["enabled"] and action["reason"]:
                tip = "{}（{}）".format(tip, action["reason"]) if tip else action["reason"]
            if tip:
                button.setToolTip(tip)
            key = action["key"]
            if key:
                button.clicked.connect(
                    lambda _checked=False, name=key: self._run_action(name, list(self._picked)))
            self.selection_actions_layout.addWidget(button)

    def _on_picked(self, payload: str) -> None:
        try:
            values = json.loads(payload)
        except Exception:
            values = []
        self._picked = [str(item) for item in values if isinstance(item, str)]
        self._refresh_selection_panel()
        actions = self._selection_actions(self._picked) if len(self._picked) > 1 else []
        script = "setSelection(" + json.dumps(actions, ensure_ascii=False) + ")"
        self.view.runJavaScript(script)

    def _split_point_line(self, item_ids):
        point_id = ""
        line_id = ""
        for item_id in item_ids:
            item = self._find_item(item_id)
            if item is None:
                continue
            if isinstance(item.tree, Point):
                point_id = item_id
            elif not line_id:
                line_id = item_id
        return point_id, line_id

    def _group_members(self, item_id: str) -> list:
        group = self._groups.get(item_id)
        if not group:
            return [item_id]
        return [item.item_id for item in self._items
                if self._groups.get(item.item_id) == group]

    def _set_collapsed(self, item_id: str, collapsed: bool) -> None:
        if collapsed:
            self._collapsed.add(item_id)
        else:
            self._collapsed.discard(item_id)
        self.view.runJavaScript("setCollapsedById({}, {});".format(
            json.dumps(item_id), "true" if collapsed else "false"))

    def _fold_targets(self, members) -> list:
        used = set()
        for member in members:
            used.update(self._sources.get(member, []))
        produced = [member for member in members if member not in used]
        return produced[:-1] if len(produced) > 1 else []

    def _collapse_group(self, item_id: str, collapse: bool = True) -> None:
        members = self._group_members(item_id)
        if len(members) < 2:
            self.status_label.setText(_t("这张卡不属于多卡步骤"))
            return
        if collapse:
            targets = self._fold_targets(members)
            if not targets:
                self.status_label.setText(_t("这组没有可折叠的中间步骤"))
                return
        else:
            targets = members
        for member in targets:
            self._set_collapsed(member, collapse)
        self.status_label.setText(
            _t("已折叠 {count} 张中间步骤卡").format(count=len(targets)) if collapse
            else _t("已展开 {count} 张卡").format(count=len(targets)))

    def _refresh_layout_mode_ui(self) -> None:
        if not hasattr(self, "layout_mode_button"):
            return
        auto = getattr(self, "_layout_mode", "auto") != "free"
        self.layout_mode_button.setText(
            _t("布局：自动排布") if auto else _t("布局：自由定位"))
        self.layout_mode_button.setToolTip(_t("点击切换自动排布 / 自由定位"))
        self.auto_layout_button.setText(_t("自动排布"))
        self.arrange_button.setText(_t("折叠中间步骤"))

    def _write_layout_mode(self, mode) -> None:
        self._layout_mode = "free" if mode == "free" else "auto"
        self._refresh_layout_mode_ui()
        if self._page_loaded:
            self.view.runJavaScript(
                "setLayoutMode(" + json.dumps(self._layout_mode) + ")")

    def _set_layout_mode(self, mode, announce=True) -> None:
        target = "free" if mode == "free" else "auto"
        changed = target != getattr(self, "_layout_mode", "auto")
        self._write_layout_mode(target)
        if announce:
            self.status_label.setText(
                _t("已切换到自动排布") if target == "auto"
                else _t("已切换到自由定位"))
        if not changed and target == "auto" and self._page_loaded:
            self.view.runJavaScript("refreshAutoLayout()")

    def _toggle_layout_mode(self) -> None:
        self._set_layout_mode(
            "free" if getattr(self, "_layout_mode", "auto") == "auto" else "auto")

    def _on_auto_layout(self) -> None:
        was_free = getattr(self, "_layout_mode", "auto") == "free"
        if was_free:
            self._write_layout_mode("auto")
        elif self._page_loaded:
            self.view.runJavaScript("refreshAutoLayout()")
        self.status_label.setText(_t("已自动排布"))

    def _on_pin_requested(self, item_id: str, x: float, y: float, pinned: bool) -> None:
        item = self._find_item(item_id)
        if item is None:
            return
        if pinned:
            self._pinned.add(item_id)
            item.x = float(x)
            item.y = float(y)
            self.status_label.setText(_t("已固定位置"))
        else:
            self._pinned.discard(item_id)
            self.status_label.setText(_t("已取消固定"))
        if (self._history
                and self._history_index < len(self._history)
                and self._snapshot() != self._history[self._history_index]):
            self._push_history()

    def _on_group_changed(self, item_id: str, group: str) -> None:
        item = self._find_item(item_id)
        if item is None:
            return
        new_group = str(group or "")
        old_group = self._groups.get(item_id, "")
        if old_group == new_group:
            return
        if new_group and new_group not in set(self._groups.values()):
            return
        if new_group:
            self._groups[item_id] = new_group
        else:
            self._groups.pop(item_id, None)
        affected = {item_id}
        for other in self._items:
            member_group = self._groups.get(other.item_id, "")
            if member_group and member_group in (old_group, new_group):
                affected.add(other.item_id)
        self._apply_item_meta(affected)
        self._push_history()
        if new_group:
            self.status_label.setText(
                _t("已加入步骤组 {group}").format(group=new_group))
        else:
            self.status_label.setText(_t("已移出步骤组"))

    def _arrange_groups(self) -> None:
        groups = {}
        for item in self._items:
            group = self._groups.get(item.item_id)
            if group:
                groups.setdefault(group, []).append(item.item_id)
        folded = 0
        for members in groups.values():
            if len(members) < 2:
                continue
            for member in self._fold_targets(members):
                if member not in self._collapsed:
                    self._set_collapsed(member, True)
                    folded += 1
        self.status_label.setText(
            _t("已折叠 {count} 张中间步骤卡").format(count=folded) if folded
            else _t("没有可折叠的中间步骤"))

    _ROLE_LABEL_KEYS = {"point": "点卡", "line": "直线卡", "curve": "曲线卡",
                        "expression": "表达式卡", "equation": "方程卡"}

    def _catalog_entries(self) -> list:
        counts = {}
        for item in self._items:
            role = _gate_role(self._role_of(item))
            counts[role] = counts.get(role, 0) + 1
        entries = []
        for key, spec in CONIC_ACTIONS.items():
            needed = {}
            for role in spec.roles:
                if counts.get(role, 0) == 0:
                    needed[role] = needed.get(role, 0) + 1
            missing = ["{}{}".format(self._role_label(role),
                                     " ×{}".format(number) if number > 1 else "")
                       for role, number in needed.items()]
            entries.append({
                "key": key,
                "label": _t(spec.label),
                "group": _t(spec.intent),
                "hint": _t(spec.hint) if spec.hint else "",
                "aliases": list(spec.aliases),
                "missing": missing,
            })
        order = {_t(intent): index for index, intent in enumerate(INTENT_ORDER)}
        return sorted(entries, key=lambda entry: order.get(entry["group"], len(order)))

    def _role_label(self, role: str) -> str:
        return _t(self._ROLE_LABEL_KEYS.get(role, role))

    def _open_action_catalog(self) -> None:
        from expr_calculator.canvas_tools import ActionCatalogDialog

        dialog = ActionCatalogDialog(self._catalog_entries(), self)
        self._tool_dialog = dialog
        dialog.finished.connect(self._clear_tool_dialog)
        if dialog.exec() == QDialog.Accepted and dialog.result_key:
            self._run_action(dialog.result_key, list(self._picked))

    def _card_catalog(self) -> list:
        return [(item.item_id, str(item.tree), _gate_role(self._role_of(item)))
                for item in self._items]

    def _select_for_spec(self, items, spec):
        ordered = []
        remaining = list(items)
        for role in spec.roles:
            match = next((item for item in remaining
                          if _gate_role(self._role_of(item)) == role), None)
            if match is None:
                return None
            ordered.append(match)
            remaining.remove(match)
        for role in spec.optional:
            match = next((item for item in remaining
                          if _gate_role(self._role_of(item)) == role), None)
            if match is not None:
                ordered.append(match)
                remaining.remove(match)
        return ordered

    def _open_conic_action(self, key: str, item_ids) -> None:
        from expr_calculator.canvas_tools import ActionDialog
        from expr_calculator.conic_actions import ACTIONS

        spec = ACTIONS.get(key)
        if spec is None:
            return
        items = [self._find_item(item_id) for item_id in item_ids]
        items = [item for item in items if item is not None]
        chosen = items if spec.any_roles else self._select_for_spec(items, spec)
        if chosen is None and not spec.any_roles:
            pool = list(items)
            for item in self._items:
                if item not in pool:
                    pool.append(item)
            chosen = self._select_for_spec(pool, spec)
        if chosen is None:
            missing = [role for role in spec.roles
                       if not any(_gate_role(self._role_of(item)) == role
                                  for item in self._items)]
            if missing:
                labels = {"point": _t("点卡"), "line": _t("直线卡"),
                          "curve": _t("曲线卡"), "expression": _t("表达式卡"),
                          "equation": _t("方程卡")}
                self.status_label.setText(_t("还需要：{items}").format(
                    items="、".join(labels.get(role, role) for role in missing)))
            else:
                self.status_label.setText(_t("所选卡片与该操作不匹配"))
            return
        dialog = ActionDialog(spec, chosen, self, catalog=self._card_catalog())
        self._tool_dialog = dialog
        dialog.accepted.connect(lambda: self._apply_conic_action(dialog, spec, chosen))
        dialog.finished.connect(self._clear_tool_dialog)
        dialog.open()

    def _replace_with_result(self, target: CanvasItem, tree, sources, method: str) -> None:
        target.tree = tree
        self._update_item(target)
        self._assign_origin([target.item_id], sources, method)
        self._push_history()
        hints = self._next_step_hint([target.item_id])
        self.status_label.setText(_t("已用{method}改写目标卡").format(method=method)
                                  + (_t(" · 下一步：{hint}").format(hint=hints) if hints else ""))

    _NEXT_STEP_PREFERENCE = {
        "expression": ("extremum", "factor", "relation_reduce", "vieta"),
        "equation": ("factor", "extremum"),
        "curve": ("focal", "parametrization"),
        "line": ("fixed",),
        "point": ("split_point", "point_pair", "ratio_point"),
    }

    def _next_step_hint(self, item_ids) -> str:
        hints = []
        for item_id in item_ids:
            item = self._find_item(item_id)
            if item is None:
                continue
            role = _gate_role(self._role_of(item))
            available = {entry["key"]: entry for entry in self._card_actions(item)
                         if entry["enabled"]}
            number = self._item_number(item_id)
            for key in self._NEXT_STEP_PREFERENCE.get(role, ()):
                entry = available.get(key)
                if entry is None:
                    continue
                if key == "fixed" and not _has_free_parameters(item.tree):
                    continue
                hints.append(_t("{ref} 可{action}").format(
                    ref="#{}".format(number) if number else "",
                    action=entry["label"].rstrip("…")))
                break
            if len(hints) >= 2:
                break
        return "；".join(hints)

    def _apply_conic_action(self, dialog, spec, items) -> None:
        trees = []
        titles = []
        guards = []
        checks = []
        for entry in dialog.selected:
            try:
                tree = from_sympy(entry.expression, ordered=True)
            except Exception:
                continue
            trees.append(tree)
            titles.append(entry.title)
            guards.append(entry.guards)
            checks.append(entry.check)
        if not trees:
            return
        options = getattr(dialog, "options", {}) or {}
        if str(options.get("target_mode") or "").startswith("覆盖") and len(trees) == 1:
            target = next((item for item in items
                           if _has_intersection_symbols(item.tree)), None)
            if target is not None:
                sources = [item.item_id for item in items if item.item_id != target.item_id]
                self._replace_with_result(target, trees[0], sources, spec.label)
                return
        created = self._add_tool_results(trees, titles, [item.item_id for item in items],
                                         spec.label, guards, checks)
        hints = self._next_step_hint(created or [])
        if hints:
            self.status_label.setText(_t("已添加 {count} 张卡片 · 下一步：{hint}").format(
                count=len(created or []), hint=hints))

    def _run_action(self, key: str, item_ids) -> None:
        if isinstance(item_ids, str):
            try:
                item_ids = json.loads(item_ids)
                if isinstance(item_ids, str):
                    item_ids = json.loads(item_ids)
            except Exception:
                item_ids = []
        ids = [str(item) for item in item_ids if isinstance(item, str)]
        ids = [item for item in ids if self._find_item(item) is not None]
        if not key:
            return
        if key in CONIC_KEYS:
            self._open_conic_action(key, ids)
            return
        if not ids:
            return
        if key == "factor":
            self._on_factor_item(ids[0])
        elif key == "store":
            self._store_card(ids[0])
        elif key == "collapse_group":
            self._collapse_group(ids[0], True)
        elif key == "expand_group":
            self._collapse_group(ids[0], False)

    def _update_count(self) -> None:
        self.count_label.setText(_t("{count} 个表达式").format(count=len(self._items)))
        self._refresh_workflow()

    def _refresh_workflow(self) -> None:
        if not hasattr(self, "process_view"):
            return
        nodes, edges = build_flow_data(
            self._items, self._sources, self._methods, self._titles)
        self.process_view.update_graph(nodes, edges)

    def _clear_selection(self) -> None:
        self.view.runJavaScript("clearSelection(false)")
        self.selection_label.setText(_t(self.SELECTION_HINT))
        self._update_properties(None)

    def _on_add_dialog(self) -> None:
        points = []
        equations = []
        expressions = []
        for item in self._items:
            if isinstance(item.tree, Point):
                text = "(" + str(item.tree.x) + ", " + str(item.tree.y) + ")"
                if text not in points:
                    points.append(text)
                continue
            text = str(item.tree)
            if isinstance(item.tree, Eq):
                if text not in equations:
                    equations.append(text)
            elif text not in expressions:
                expressions.append(text)
        dialog = AddObjectDialog(
            self, {"points": points, "equations": equations,
                   "expressions": expressions})
        self._add_dialog = dialog
        dialog.accepted.connect(lambda: self._add_from_dialog(dialog))
        dialog.finished.connect(self._clear_add_dialog)
        dialog.open()

    def _clear_add_dialog(self, *_args) -> None:
        self._add_dialog = None

    def _add_from_dialog(self, dialog) -> None:
        trees = getattr(dialog, "result_trees", None) or []
        if not trees:
            return
        titles = getattr(dialog, "result_titles", None) or []
        self.status_label.setText("")
        if len(trees) == 1:
            new_id = self._add_item(trees[0], title=titles[0] if titles else "")
            self._methods[new_id] = _t("新建对象")
            self.status_label.setText(_t("已添加对象"))
            return
        self._group_item_ids = set()
        for index, tree in enumerate(trees):
            new_id = self._add_item(
                tree, title=titles[index] if index < len(titles) else "")
            self._methods[new_id] = _t("新建对象")
            self._group_item_ids.add(new_id)
        self.status_label.setText(_t("已添加 {count} 个对象").format(count=len(trees)))

    def add_current(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        coordinates = _parse_point_text(text)
        if coordinates is not None:
            self.status_label.setText("")
            self.input.clear()
            self._add_item(Point(coordinates[0], coordinates[1]))
            self.status_label.setText(_t("已添加点"))
            self.input.setFocus()
            return
        try:
            expression = parse_sympy(text)
            tree = from_sympy(expression, ordered=False)
        except Exception as exc:
            self.status_label.setText(_t("解析失败：") + str(exc))
            return
        self.status_label.setText("")
        self.input.clear()
        self._add_item(tree)
        self.input.setFocus()

    def _add_tool_results(self, trees, titles, sources, method: str = "",
                          guards=None, checks=None) -> None:
        item_ids = []
        for index, tree in enumerate(trees or []):
            title = titles[index] if index < len(titles or []) else ""
            item_guards = guards[index] if guards and index < len(guards) else None
            item_check = checks[index] if checks and index < len(checks) else None
            item_ids.append(self._add_item(tree, title=title, guards=item_guards,
                                           check=item_check))
        if item_ids:
            self._group_item_ids.update(item_ids)
        self._assign_origin(item_ids, sources, method)
        self.status_label.setText(
            _t("已添加 {count} 张卡片").format(count=len(item_ids)))
        return item_ids

    def _on_point_pair(self, first_id: str, second_id: str) -> None:
        self._run_action("point_pair", [first_id, second_id])

    def _on_point_line(self, point_id: str, line_id: str) -> None:
        self._run_action("point_line", [point_id, line_id])

    def _clear_tool_dialog(self, *_args) -> None:
        self._tool_dialog = None
        self._add_dialog = None

    def _on_factor_item(self, item_id: str) -> None:
        item = self._find_item(item_id)
        if item is None:
            return
        try:
            expression = item.tree.to_sympy()
            if isinstance(expression, sympy.Eq):
                result = sympy.Eq(sympy.factor(expression.lhs, extension=True),
                                  sympy.factor(expression.rhs, extension=True),
                                  evaluate=False)
            else:
                result = sympy.factor(expression, extension=True)
            item.tree = from_sympy(result, ordered=True)
        except Exception as exc:
            QMessageBox.warning(self, _t("因式分解失败"), str(exc))
            return
        self._methods[item_id] = _t("因式分解")
        self._update_item(item)
        self._push_history()
        self._refresh_workflow()
        self.status_label.setText(_t("已因式分解"))

    def _on_common_equation(self) -> None:
        dialog = CommonEquationDialog(self)
        self._equation_dialog = dialog
        dialog.accepted.connect(lambda: self._add_common_equation(dialog))
        dialog.finished.connect(self._clear_equation_dialog)
        dialog.open()

    def _add_common_equation(self, dialog) -> None:
        trees = getattr(dialog, "result_trees", None) or []
        if not trees:
            return
        titles = getattr(dialog, "result_titles", None) or []
        self.status_label.setText("")
        if len(trees) == 1:
            title = titles[0] if titles else ""
            self._add_item(trees[0], title=title)
            self.status_label.setText(
                _t("已添加点") if isinstance(trees[0], Point) else _t("已添加常用方程"))
            return
        self._group_item_ids = {
            self._add_item(tree, title=titles[index] if index < len(titles) else "")
            for index, tree in enumerate(trees)
        }
        self.status_label.setText(_t("已添加 {count} 张方程卡片").format(count=len(trees)))

    def _clear_equation_dialog(self, *_args) -> None:
        self._equation_dialog = None

    def _on_collapsed(self, item_id: str, collapsed: bool) -> None:
        if collapsed:
            self._collapsed.add(item_id)
        else:
            self._collapsed.discard(item_id)

    def _on_geometry(self) -> None:
        points = []
        equations = []
        expressions = []
        for item in self._items:
            if isinstance(item.tree, Point):
                text = "(" + str(item.tree.x) + ", " + str(item.tree.y) + ")"
                if text not in points:
                    points.append(text)
                continue
            text = str(item.tree)
            if isinstance(item.tree, Eq):
                if text not in equations:
                    equations.append(text)
            elif text not in expressions:
                expressions.append(text)
        dialog = GeometryDialog(points, equations, expressions, self)
        self._geometry_dialog = dialog
        dialog.accepted.connect(lambda: self._add_geometry_result(dialog))
        dialog.finished.connect(self._clear_geometry_dialog)
        dialog.open()

    def _add_geometry_result(self, dialog) -> None:
        tree = dialog.result_tree
        if tree is None:
            return
        self.status_label.setText("")
        self._add_item(tree)
        self.status_label.setText(_t("已添加点") if isinstance(tree, Point) else _t("已添加几何表达式"))

    def _clear_geometry_dialog(self, *_args) -> None:
        self._geometry_dialog = None

    def _on_node_canvas_dropped(self, item_id: str, node_id: str, x: float, y: float) -> None:
        item = self._find_item(item_id)
        node = self._item_maps.get(item_id, {}).get(node_id)
        if item is None or node is None:
            return
        self._add_item(node.copy(), x=x, y=y)
        self.status_label.setText(_t("已用选中部分生成新卡片"))

    def _on_expression_pair(self, dragged_id: str, target_id: str) -> None:
        self._run_action("expression_pair", [target_id, dragged_id])

    def _clear_pair_dialog(self, *_args) -> None:
        self._pair_dialog = None

    def _on_card_selected(self, item_id: str) -> None:
        item = self._find_item(item_id)
        if item is None:
            return
        self.view.runJavaScript("selectCardById(" + json.dumps(item_id) + ")")
        label = self._titles.get(item_id) or item_id
        self.selection_label.setText(_t("已选中卡片：<b>{label}</b>").format(label=html_lib.escape(label)))
        self._update_properties(item)

    def _on_title_changed(self, item_id: str, title: str) -> None:
        if title:
            self._titles[item_id] = title
        else:
            self._titles.pop(item_id, None)
        if self.selection_label.text().startswith(_t("已选中卡片：")):
            item = self._find_item(item_id)
            if item is not None:
                self._update_properties(item)

    def _update_properties(self, item) -> None:
        self._properties_source = item
        if item is None:
            self.properties_label.setText(_t("选中节点或卡片后在此显示属性"))
            return
        rows = []
        title = self._titles.get(item.item_id, "")
        if title:
            rows.append(_t("标题") + "　" + title)
        if isinstance(item.tree, Point):
            rows.append(_t("坐标") + "　({}，{})".format(
                str(item.tree.x), str(item.tree.y)))
            self.properties_label.setText("\n".join(rows))
            return
        text = str(item.tree)
        if len(text) > 80:
            text = text[:78] + "…"
        rows.append(_t("表达式") + "　" + text)
        symbols = sorted(item.tree.free_symbols, key=lambda symbol: symbol.name)
        if symbols:
            rows.append(_t("变量") + "　" + _t("、").join(symbol.name for symbol in symbols))
        rows.append(_t("取值范围") + "　" + self._range_text(item))
        self.properties_label.setText("\n".join(rows))

    def _range_text(self, item: CanvasItem) -> str:
        key = str(item.tree)
        cached = self._range_cache.get(key)
        if cached is None:
            cached = self._compute_range(item.tree)
            self._range_cache[key] = cached
        return cached

    def _compute_range(self, tree: Expr) -> str:
        try:
            expression = tree.to_sympy()
        except Exception:
            return _t("无法计算")
        if isinstance(expression, sympy.Eq):
            return _t("方程暂无取值范围")
        symbols = sorted(expression.free_symbols, key=lambda symbol: symbol.name)
        if not symbols:
            return str(expression)
        if len(symbols) > 1:
            return _t("含多个变量，暂不支持")
        if sympy.count_ops(expression) > 60:
            return _t("表达式较复杂，暂不计算")
        try:
            from sympy.calculus.util import function_range
            value = function_range(expression, symbols[0], sympy.S.Reals)
        except Exception:
            return _t("无法计算")
        return _format_range(value)

    def _add_item(
        self,
        tree: Expr,
        note: str = "",
        collapsed: bool = False,
        title: str = "",
        x=None,
        y=None,
        guards=None,
        check=None,
    ) -> None:
        item_id = f"c{self._next_item_id}"
        self._next_item_id += 1
        item = CanvasItem(item_id, tree, note=note)
        self._items.append(item)
        if collapsed:
            self._collapsed.add(item_id)
        if title:
            self._titles[item_id] = title
        if guards:
            self._guards[item_id] = list(guards)
        if check is not None:
            self._checks[item_id] = bool(check)
        colored, info, _ = self._store_item(item)
        payload = {
            "id": item_id,
            "latex": colored,
            "plain": str(item.tree),
            "meta": info,
            "kind": self._item_kind(item),
            "role": self._role_of(item),
            "note": item.note,
            "title": title,
            "collapsed": item_id in self._collapsed,
            "ref": self._item_number(item_id),
            "group": self._groups.get(item_id, ""),
            "color": self._group_color(self._groups.get(item_id, "")),
            "origin": self._origin_text(item_id),
            "caption": self._card_caption(item),
            "actions": self._card_actions(item),
            "guards": self._guards.get(item_id, []),
            "check": self._check_text(item_id),
            "group_size": len(self._group_members(item_id)),
            "sources": list(self._sources.get(item_id, [])),
            "pinned": item_id in self._pinned,
        }
        if x is not None and y is not None:
            payload["x"] = float(x)
            payload["y"] = float(y)
        script = "addItem(" + json.dumps(payload, ensure_ascii=False) + ")"
        self.view.runJavaScript(script)
        self._bump_items()
        self._refresh_card_actions(skip=item_id)
        self._refresh_selection_panel()
        self._update_count()
        return item_id

    def _on_placed(self, item_id: str, x: float, y: float) -> None:
        item = self._find_item(item_id)
        if item is None:
            return
        item.x = float(x)
        item.y = float(y)
        if item_id in self._group_item_ids:
            self._group_item_ids.discard(item_id)
            if not self._group_item_ids:
                self._push_history()
            return
        self._push_history()

    def _on_layout_positions(self, payload: str) -> None:
        try:
            data = json.loads(payload)
        except Exception:
            return
        if isinstance(data, dict):
            entries = data.get("items") or []
            commit = bool(data.get("commit"))
        else:
            entries = data
            commit = False
        if not isinstance(entries, list):
            return
        touched = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            item = self._find_item(str(entry.get("id", "")))
            if item is None:
                continue
            try:
                x = float(entry.get("x"))
                y = float(entry.get("y"))
            except (TypeError, ValueError):
                continue
            touched.append(item.item_id)
            if abs(item.x - x) > 0.01 or abs(item.y - y) > 0.01:
                item.x = x
                item.y = y
        if not commit:
            return
        for item_id in touched:
            self._group_item_ids.discard(item_id)
        if self._group_item_ids:
            return
        if not self._history or self._history_index >= len(self._history):
            self._push_history()
            return
        if self._snapshot() != self._history[self._history_index]:
            self._push_history()

    def _on_transform(self, item_id: str, node_id: str) -> None:
        item = self._find_item(item_id)
        node = self._item_maps.get(item_id, {}).get(node_id)
        if item is None or node is None:
            return
        if isinstance(node, Point):
            self.status_label.setText(_t("点是几何对象，暂不支持变形"))
            return
        info = self._item_infos.get(item_id, {}).get(node_id, {})
        if isinstance(node, Eq):
            dialog = SolveDialog(node, info, self)
            self._transform_dialog = dialog
            dialog.accepted.connect(
                lambda: self._add_solution_cards(dialog.roots, item_id))
            dialog.finished.connect(self._clear_transform_dialog)
            dialog.open()
            return
        dialog = TransformDialog(node, info, self)
        self._transform_dialog = dialog
        dialog.accepted.connect(
            lambda: self._apply_transform(
                item, node, dialog.method, dialog.input_tree, dialog.as_copy, dialog.replace_tree
            )
        )
        dialog.finished.connect(self._clear_transform_dialog)
        dialog.open()

    def _on_copy_item(self, item_id: str) -> None:
        item = self._find_item(item_id)
        if item is None:
            return
        new_id = self._add_item(
            item.tree.copy(),
            note=item.note,
            collapsed=item.item_id in self._collapsed,
            title=self._titles.get(item.item_id, ""),
        )
        self._assign_origin([new_id], [item.item_id], _t("复制"))
        self.status_label.setText(_t("已复制卡片"))

    def _on_delete_item(self, item_id: str) -> None:
        item = self._find_item(item_id)
        if item is None:
            return
        self._items = [other for other in self._items if other.item_id != item_id]
        self._item_infos.pop(item_id, None)
        self._item_maps.pop(item_id, None)
        self._group_item_ids.discard(item_id)
        self._pinned.discard(item_id)
        self._collapsed.discard(item_id)
        self._titles.pop(item_id, None)
        self._groups.pop(item_id, None)
        self._sources.pop(item_id, None)
        self._guards.pop(item_id, None)
        self._checks.pop(item_id, None)
        self.view.runJavaScript("removeItem(" + json.dumps(item_id) + ")")
        self._clear_selection()
        self._bump_items()
        self._refresh_card_actions()
        self._refresh_selection_panel()
        self._update_count()
        self._push_history()
        self.status_label.setText(_t("已删除卡片"))

    def _on_system_requested(self, first_id: str, second_id: str) -> None:
        self._run_action("system", [first_id, second_id])

    def _add_solution_cards(self, roots, source_id: str) -> None:
        if not roots:
            return
        item_ids = [self._add_item(root) for root in roots]
        self._assign_origin(item_ids, [source_id], _t("解方程"))
        self._group_item_ids = set(item_ids)
        self.status_label.setText(_t("已添加 {count} 个根卡片").format(count=len(roots)))

    def _clear_transform_dialog(self, *_args) -> None:
        self._transform_dialog = None

    def _apply_transform(
        self, item: CanvasItem, node: Expr, method, input_tree=None, as_copy=False, replace_tree=None
    ) -> None:
        if not method:
            return
        if method == "op_subs":
            self._apply_substitution(item, input_tree, replace_tree, as_copy)
            return
        try:
            if method.startswith("op_"):
                transformed = self._node_operation(node, method, input_tree)
                if transformed is None:
                    return
            else:
                result = getattr(sympy, method)(node.to_sympy())
                transformed = from_sympy(result, ordered=True)
        except Exception as exc:
            QMessageBox.warning(self, _t("变形失败"), str(exc))
            return
        if as_copy:
            copy_item = CanvasItem(item.item_id, item.tree.copy(), item.x, item.y, item.note)
            path = self._node_path(node)
            copy_node = self._node_at(copy_item.tree, path)
            if self._replace_node(copy_item, copy_node, transformed) is None:
                return
            new_id = self._add_item(
                copy_item.tree,
                note=item.note,
                title=self._titles.get(item.item_id, ""),
            )
            self._assign_origin([new_id], [item.item_id], _t("变形"))
            self.status_label.setText(_t("已保存为副本"))
            return
        target = self._replace_node(item, node, transformed)
        if target is None:
            return
        self.status_label.setText("")
        self._update_item(item, select=target)
        self._push_history()

    def _apply_substitution(self, item: CanvasItem, input_tree, replace_tree, as_copy: bool = False) -> None:
        if not isinstance(input_tree, Symbol):
            QMessageBox.warning(self, _t("无法换元"), _t("请只输入一个符号，例如 t。"))
            return
        if replace_tree is None:
            return
        name = input_tree.name
        card_names = {symbol.name for symbol in item.tree.free_symbols}
        candidates = sorted({symbol.name for symbol in replace_tree.free_symbols} & card_names)
        if not candidates:
            QMessageBox.warning(self, _t("无法换元"), _t("换元式里的变量没有出现在表达式中。"))
            return
        if len(candidates) > 1:
            QMessageBox.warning(self, _t("无法换元"), _t("换元式只能包含一个变量，例如 x+1。"))
            return
        variable_name = candidates[0]
        if name in card_names - {variable_name}:
            QMessageBox.warning(
                self, _t("无法换元"), _t("符号 {name} 已在表达式中使用，请换一个符号。").format(name=name)
            )
            return
        variable = sympy.Symbol(variable_name)
        try:
            solutions = sympy.solve(
                sympy.Eq(sympy.Symbol(name), replace_tree.to_sympy()),
                variable,
                dict=True,
            )
        except Exception as exc:
            QMessageBox.warning(self, _t("无法换元"), _t("解换元式失败：") + str(exc))
            return
        if not solutions:
            QMessageBox.warning(
                self, _t("无法换元"),
                _t("无法从换元式解出 {variable}，请检查换元式。").format(variable=variable_name),
            )
            return
        if len(solutions) > 1:
            QMessageBox.warning(
                self,
                _t("无法换元"),
                _t("换元式对 {variable} 有多组解（如平方），暂不支持，请改用一次式。").format(variable=variable_name),
            )
            return
        replacement = from_sympy(solutions[0][variable], ordered=True)
        base_tree = item.tree.copy() if as_copy else item.tree
        substituted = base_tree.subs(Symbol(variable_name), replacement)
        try:
            substituted = from_sympy(sympy.expand(substituted.to_sympy()), ordered=True)
        except Exception:
            pass
        definition = f"{name} = {replace_tree}"
        if len(definition) > 34:
            definition = definition[:32] + "…"
        note = (item.note + "；" + definition) if item.note else definition
        if as_copy:
            self._add_item(substituted, note=note, title=self._titles.get(item.item_id, ""))
            self.status_label.setText(_t("已换元并保存副本：{definition}").format(definition=definition))
            return
        item.tree = substituted
        item.note = note
        self.status_label.setText(_t("已换元：{definition}").format(definition=definition))
        self._update_item(item)
        self._push_history()

    def _node_operation(self, node: Expr, method: str, input_tree):
        if method == "op_replace":
            return input_tree.copy() if input_tree is not None else None
        if method in ("op_add", "op_mul", "op_div", "op_pow") and input_tree is None:
            return None
        if method == "op_add":
            return Add(node.copy(), input_tree.copy())
        if method == "op_mul":
            return Mul(node.copy(), input_tree.copy())
        if method == "op_recip":
            return Div(Integer(1), node.copy())
        if method == "op_div":
            return Div(node.copy(), input_tree.copy())
        if method == "op_square":
            return Pow(node.copy(), Integer(2))
        if method == "op_sqrt":
            return Pow(node.copy(), Rational(1, 2))
        if method == "op_pow":
            return Pow(node.copy(), input_tree.copy())
        return None

    def _node_path(self, node: Expr) -> list:
        path = []
        current = node
        while current.parent is not None:
            path.append(current.index_in_parent)
            current = current.parent
        path.reverse()
        return path

    def _node_at(self, tree: Expr, path) -> Expr:
        current = tree
        for index in path:
            current = current.args[index]
        return current

    def _replace_node(self, item: CanvasItem, node: Expr, new: Expr):
        parent = node.parent
        if parent is None:
            item.tree = new
            return new
        index = next((i for i, child in enumerate(parent.args) if child is node), None)
        if index is None:
            return None
        if isinstance(parent, Add) and isinstance(new, Add):
            parent.remove(index)
            for offset, term in enumerate(new.args):
                parent.insert(index + offset, term)
            item.tree = parent.root
            return parent
        if isinstance(parent, Mul) and isinstance(new, Mul):
            parent.remove(index)
            for offset, factor in enumerate(new.args):
                parent.insert(index + offset, factor)
            item.tree = parent.root
            return parent
        target = node.replace_with(new)
        item.tree = target.root
        return target

    def _on_node_dropped(self, source_id: str, node_id: str, target_id: str) -> None:
        item = self._find_item(target_id)
        source = self._item_maps.get(source_id, {}).get(node_id)
        if item is None or source is None:
            return
        if self._dialog is not None:
            return
        dialog = self._expr_dialog
        if dialog is not None and (
            dialog._lang != _page_language()
            or getattr(dialog.view, "_failure_emitted", False)
        ):
            dialog.close()
            dialog.deleteLater()
            dialog = None
            self._expr_dialog = None
        if dialog is None:
            dialog = ExpressionDialog(item.tree, source, self)
            dialog.finished.connect(self._on_expr_dialog_finished)
            self._expr_dialog = dialog
        else:
            dialog.set_theme(_normalize_theme())
            dialog.prepare(item.tree, source)
        self._dialog = dialog
        self._dialog_item = item
        dialog.open()

    def _on_expr_dialog_finished(self, result: int = 0) -> None:
        dialog = self._dialog
        item = self._dialog_item
        self._dialog = None
        self._dialog_item = None
        if (
            dialog is not None
            and item is not None
            and result == QDialog.DialogCode.Accepted
        ):
            self._apply_dialog_result(item, dialog)

    def _apply_dialog_result(self, item, dialog) -> None:
        if dialog.result_tree is None:
            return
        item.tree = dialog.result_tree
        self._update_item(item)
        self._push_history()
        self._clear_selection()

    def _clear_dialog(self, *_args) -> None:
        self._dialog = None
        self._dialog_item = None

    def _on_moved(self, item_id: str, x: float, y: float) -> None:
        item = self._find_item(item_id)
        if item is None:
            return
        if abs(item.x - x) < 0.5 and abs(item.y - y) < 0.5:
            return
        item.x = float(x)
        item.y = float(y)
        self._push_history()

    def _on_selection(self, item_id: str, node_id: str) -> None:
        info = self._item_infos.get(item_id, {}).get(node_id) if node_id else None
        node = self._item_maps.get(item_id, {}).get(node_id) if node_id else None
        if info is None or node is None:
            self.selection_label.setText(_t(self.SELECTION_HINT))
            self._update_properties(None)
            return
        text = info["text"]
        if len(text) > 80:
            text = text[:77] + "..."
        self.selection_label.setText(
            _t("已选中：<b>{type}</b> · 第 {depth} 层 · {text}").format(
                type=html_lib.escape(info["type"]),
                depth=info["depth"],
                text="<span style='color:" + _display_color(info["color"], self.theme) + "'>"
                + html_lib.escape(text) + "</span>",
            )
        )
        self._update_properties(self._find_item(item_id))

    def _id_for(self, node_map: dict, node):
        reverse = getattr(self, "_node_ids", None)
        if reverse is not None:
            return reverse.get(id(node))
        for node_id, candidate in node_map.items():
            if candidate is node:
                return node_id
        return None

    def _update_item(self, item: CanvasItem, select=None) -> None:
        colored, info, node_map = self._store_item(item)
        select_id = self._id_for(node_map, select) if select is not None else None
        script = (
            "updateItem(" + json.dumps(item.item_id) + ", "
            + json.dumps(colored) + ", "
            + json.dumps(info, ensure_ascii=False) + ", "
            + json.dumps(select_id) + ", "
            + json.dumps(self._item_kind(item)) + ", "
            + json.dumps(item.note, ensure_ascii=False) + ", "
            + json.dumps(str(item.tree)) + ", "
            + json.dumps(self._role_of(item)) + ")"
        )
        self.view.runJavaScript(script)
        self._refresh_card_actions()
        self._refresh_selection_panel()
        if select_id:
            self._on_selection(item.item_id, select_id)

    def _on_swap(self, item_id: str, node_id: str, index: int) -> None:
        item = self._find_item(item_id)
        node = self._item_maps.get(item_id, {}).get(node_id)
        if item is None or not isinstance(node, Add):
            return
        if index < 0 or index + 1 >= len(node.args):
            return
        node.swap(index, index + 1)
        item.tree = node.root
        self._update_item(item, select=node)
        self._push_history()

    def _on_expand(self, item_id: str, node_id: str) -> None:
        item = self._find_item(item_id)
        node = self._item_maps.get(item_id, {}).get(node_id)
        if item is None or not isinstance(node, Add):
            return
        parent = node.parent
        if isinstance(parent, Mul):
            index = next((i for i, child in enumerate(parent.args) if child is node), None)
            if index is None:
                return
            expanded = parent.expand(index)
        elif isinstance(parent, Pow):
            expanded = parent.expand()
        else:
            return
        self._apply_expansion(item, parent, expanded)

    def _apply_expansion(self, item: CanvasItem, parent, expanded) -> None:
        grand = parent.parent
        if isinstance(grand, Add) and isinstance(expanded, Add):
            position = next((i for i, child in enumerate(grand.args) if child is parent), None)
            if position is None:
                return
            grand.remove(position)
            for offset, term in enumerate(expanded.args):
                grand.insert(position + offset, term)
            item.tree = grand.root
            self._update_item(item, select=grand)
            self._push_history()
            return
        if grand is None:
            item.tree = expanded
            self._update_item(item, select=expanded)
            self._push_history()
            return
        target = parent.replace_with(expanded)
        item.tree = target.root
        self._update_item(item, select=target)
        self._push_history()

    def _snapshot(self):
        return [
            (item.item_id, item.tree.copy(), item.x, item.y, item.note,
             self._titles.get(item.item_id, ""),
             item.item_id in self._collapsed,
             self._groups.get(item.item_id, ""),
             list(self._sources.get(item.item_id, [])),
             self._methods.get(item.item_id, ""))
            for item in self._items
        ]

    def _push_history(self) -> None:
        self._history = self._history[: self._history_index + 1]
        self._history.append(self._snapshot())
        self._history_index = len(self._history) - 1
        self._update_history_buttons()
        self._refresh_history()

    def _refresh_history(self) -> None:
        if not hasattr(self, "history_list"):
            return
        self.history_list.blockSignals(True)
        self.history_list.clear()
        for index, snapshot in enumerate(self._history):
            names = []
            for entry in snapshot[:3]:
                title = entry[5]
                names.append(title or str(entry[1]))
            suffix = "、" .join(names)
            text = "{}: {} 张{}".format(index, len(snapshot),
                                       " · " + suffix if suffix else "")
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, index)
            self.history_list.addItem(item)
        if 0 <= self._history_index < self.history_list.count():
            self.history_list.setCurrentRow(self._history_index)
        self.history_list.blockSignals(False)

    def _on_history_clicked(self, entry) -> None:
        index = entry.data(Qt.UserRole)
        if not isinstance(index, int) or index < 0 or index >= len(self._history):
            return
        self._history_index = index
        self._restore_history()
        self._update_history_buttons()

    def _update_history_buttons(self) -> None:
        self.undo_button.setEnabled(self._history_index > 0)
        self.redo_button.setEnabled(0 <= self._history_index < len(self._history) - 1)

    def _restore_history(self) -> None:
        self._group_item_ids.clear()
        snapshot = self._history[self._history_index]
        self._items = [
            CanvasItem(item_id, tree.copy(), x, y, note)
            for (item_id, tree, x, y, note, _title, _collapsed, _group, _sources, _method) in snapshot
        ]
        self._titles = {item_id: title
                        for (item_id, _tree, _x, _y, _note, title, _c, _g, _s, _m) in snapshot
                        if title}
        self._collapsed = {item_id
                           for (item_id, _tree, _x, _y, _note, _title, collapsed, _g, _s, _m) in snapshot
                           if collapsed}
        self._groups = {item_id: group
                        for (item_id, _tree, _x, _y, _note, _title, _c, group, _s, _m) in snapshot
                        if group}
        self._sources = {item_id: list(sources)
                         for (item_id, _tree, _x, _y, _note, _title, _c, _g, sources, _m) in snapshot
                         if sources}
        self._methods = {item_id: method
                        for (item_id, _tree, _x, _y, _note, _title, _c, _g, _s, method) in snapshot
                        if method}
        self._pinned = {item_id for item_id in self._pinned
                        if any(entry[0] == item_id for entry in snapshot)}
        self._render_all_items()
        self._clear_selection()
        self._update_count()

    def _clear_computation_area(self) -> None:
        if not self._items:
            return
        answer = QMessageBox.question(
            self,
            _t("清空计算区"),
            _t("确定清空右侧计算区的所有卡片吗？\n存储区不受影响，此操作可以撤销。"),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        if not self._history or self._snapshot() != self._history[self._history_index]:
            self._push_history()
        self._items = []
        self._item_infos = {}
        self._item_maps = {}
        self._titles = {}
        self._groups = {}
        self._sources = {}
        self._methods = {}
        self._collapsed = set()
        self._pinned = set()
        self._group_item_ids = set()
        self._range_cache = {}
        self._clear_selection()
        self.view.runJavaScript("clearCanvas()")
        self._update_count()
        self._push_history()
        self.status_label.setText(_t("已清空计算区"))

    def undo(self) -> None:
        if self._history_index <= 0:
            return
        self._history_index -= 1
        self._restore_history()
        self._update_history_buttons()

    def redo(self) -> None:
        if self._history_index >= len(self._history) - 1:
            return
        self._history_index += 1
        self._restore_history()
        self._update_history_buttons()

    def _render_all_items(self) -> None:
        payload = []
        self._item_infos = {}
        self._item_maps = {}
        for item in self._items:
            colored, info, _ = self._store_item(item)
            payload.append({
                "id": item.item_id,
                "latex": colored,
                "plain": str(item.tree),
                "meta": info,
                "kind": self._item_kind(item),
                "role": self._role_of(item),
                "note": item.note,
                "title": self._titles.get(item.item_id, ""),
                "x": item.x,
                "y": item.y,
                "collapsed": item.item_id in self._collapsed,
                "ref": self._item_number(item.item_id),
                "group": self._groups.get(item.item_id, ""),
                "color": self._group_color(self._groups.get(item.item_id, "")),
                "origin": self._origin_text(item.item_id),
                "caption": self._card_caption(item),
                "actions": self._card_actions(item),
                "guards": self._guards.get(item.item_id, []),
                "check": self._check_text(item.item_id),
                "sources": list(self._sources.get(item.item_id, [])),
                "pinned": item.item_id in self._pinned,
            })
        script = "setCanvas(" + json.dumps(payload, ensure_ascii=False) + ")"
        self.view.runJavaScript(script)
        self._picked = []
        self._refresh_selection_panel()

    def export_state(self) -> dict:
        items = []
        for item in self._items:
            items.append({
                "id": item.item_id,
                "expr": str(item.tree),
                "note": item.note,
                "title": self._titles.get(item.item_id, ""),
                "x": item.x,
                "y": item.y,
                "collapsed": item.item_id in self._collapsed,
                "ref": self._item_number(item.item_id),
                "group": self._groups.get(item.item_id, ""),
                "color": self._group_color(self._groups.get(item.item_id, "")),
                "origin": self._origin_text(item.item_id),
                "guards": list(self._guards.get(item.item_id, [])),
                "check": self._checks.get(item.item_id),
                "pinned": item.item_id in self._pinned,
            })
        return {"items": items, "next_id": self._next_item_id,
                "groups": dict(self._groups), "sources": dict(self._sources),
                "methods": dict(self._methods),
                "group_seq": self._group_seq,
                "storage": [dict(entry) for entry in self._stored],
                "storage_width": self._storage_width,
                "font_size": self.font_size,
                "layout_mode": self._layout_mode,
                "bottom_sizes": list(self.vertical_splitter.sizes()),
                "toolbox_sizes": list(self.splitter.sizes())}

    def import_state(self, state) -> None:
        if not isinstance(state, dict):
            return
        if not self._page_loaded:
            self._pending_state = state
            return
        self._apply_state(state)

    def _apply_state(self, state) -> None:
        self._items = []
        self._titles = {}
        self._guards = {}
        self._checks = {}
        self._collapsed = set()
        self._item_infos = {}
        self._item_maps = {}
        self._groups = {}
        self._sources = {}
        self._group_seq = 1
        self._pinned = set()
        self._next_item_id = 1
        skipped = 0
        entries = state.get("items", [])
        if not isinstance(entries, list):
            entries = []
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                continue
            text = str(entry.get("expr", "")).strip()
            if not text:
                continue
            try:
                coordinates = _parse_point_text(text)
                if coordinates is not None:
                    tree = Point(coordinates[0], coordinates[1])
                else:
                    tree = from_sympy(parse_sympy(text), ordered=False)
            except Exception:
                skipped += 1
                continue
            item_id = str(entry.get("id") or "c{}".format(index + 1))
            x = entry.get("x")
            y = entry.get("y")
            if x is None or y is None:
                x = 60 + (index % 3) * 420
                y = 60 + (index // 3) * 240
            item = CanvasItem(item_id, tree, float(x), float(y), entry.get("note", ""))
            self._items.append(item)
            title = entry.get("title", "")
            if title:
                self._titles[item_id] = title
            if entry.get("collapsed"):
                self._collapsed.add(item_id)
            saved_guards = entry.get("guards")
            if isinstance(saved_guards, list) and saved_guards:
                self._guards[item_id] = [str(item) for item in saved_guards]
            if isinstance(entry.get("check"), bool):
                self._checks[item_id] = entry.get("check")
            if entry.get("pinned"):
                self._pinned.add(item_id)
            digits = item_id[1:] if item_id.startswith("c") else item_id
            if digits.isdigit():
                self._next_item_id = max(self._next_item_id, int(digits) + 1)
        try:
            self._next_item_id = max(self._next_item_id, int(state.get("next_id", 1)))
        except (TypeError, ValueError):
            pass
        groups = state.get("groups")
        if isinstance(groups, dict):
            self._groups = {str(key): str(value) for key, value in groups.items()}
        sources = state.get("sources")
        if isinstance(sources, dict):
            self._sources = {
                str(key): [str(item) for item in value]
                for key, value in sources.items() if isinstance(value, list)
            }
        try:
            self._group_seq = max(1, int(state.get("group_seq", 1)))
        except (TypeError, ValueError):
            self._group_seq = 1
        methods = state.get("methods")
        if isinstance(methods, dict):
            self._methods = {str(key): str(value) for key, value in methods.items()}
        self._history = [self._snapshot()]
        self._history_index = 0
        stored = state.get("storage")
        if isinstance(stored, list):
            self._stored = [dict(entry) for entry in stored
                            if isinstance(entry, dict) and "expr" in entry]
        try:
            self._storage_width = int(state.get("storage_width", 260))
        except (TypeError, ValueError):
            self._storage_width = 260
        bottom_sizes = state.get("bottom_sizes")
        if isinstance(bottom_sizes, list) and len(bottom_sizes) == 2:
            self.vertical_splitter.setSizes([int(value) for value in bottom_sizes])
        toolbox_sizes = state.get("toolbox_sizes")
        if isinstance(toolbox_sizes, list) and len(toolbox_sizes) == 2:
            self.splitter.setSizes([int(value) for value in toolbox_sizes])
        try:
            font_size = int(state.get("font_size", self.font_size))
        except (TypeError, ValueError):
            font_size = self.font_size
        font_size = max(self.font_slider.minimum(), min(self.font_slider.maximum(), font_size))
        if font_size != self.font_size:
            self.font_slider.setValue(font_size)
        self._layout_mode = _state_layout_mode(state)
        self._refresh_layout_mode_ui()
        self.view.runJavaScript(
            "setLayoutMode(" + json.dumps(self._layout_mode) + ")")
        self._render_all_items()
        self._update_count()
        self._send_storage_width()
        self._send_storage()
        if skipped:
            self.status_label.setText(_t("有 {count} 张卡片无法恢复").format(count=skipped))

    @Slot(bool)
    def _set_font_size(self, value: int) -> None:
        self.font_size = int(value)
        if self._page_loaded:
            self.view.runJavaScript("setFontSize({})".format(self.font_size))

    def _on_page_loaded(self, ok: bool) -> None:
        if not ok:
            self.status_label.setText(_t("页面加载失败，请检查 ../assets/mathjax/es5/tex-svg.js 是否存在。"))
            return
        self._page_loaded = True
        self.view.runJavaScript("setFontSize({})".format(self.font_size))
        self.view.runJavaScript("setTheme(" + json.dumps(self.theme) + ")")
        self.view.runJavaScript(
            "setLayoutMode(" + json.dumps(getattr(self, "_layout_mode", "auto")) + ")")
        self._picked = []
        self._refresh_selection_panel()
        if self._pending_state is not None:
            state = self._pending_state
            self._pending_state = None
            self._apply_state(state)
            return
        self._update_count()
        self._send_storage_width()
        self._send_storage()
        if self._items:
            self._render_all_items()

    def set_theme(self, theme) -> None:
        self.theme = _normalize_theme(theme)
        self.setStyleSheet(_qss(_QSS, self.theme))
        self._update_properties(getattr(self, "_properties_source", None))
        if self._page_loaded:
            self.view.runJavaScript(
                "setTheme(" + json.dumps(self.theme) + ")"
            )

    def retranslate(self) -> None:
        self.setWindowTitle(_t("表达式画布 — 分层着色、节点操作与拖拽布局"))
        self.toolbox_title.setText(_t("工具箱"))
        self.selection_title.setText(_t("选择"))
        self.actions_title.setText(_t("画布"))
        self.undo_button.setText(_t("撤销"))
        self.clear_button.setText(_t("清空计算区"))
        self.auto_layout_button.setText(_t("自动排布"))
        self.arrange_button.setText(_t("折叠中间步骤"))
        self._refresh_layout_mode_ui()
        self.catalog_button.setText(_t("全部操作（Ctrl+K）"))
        self.redo_button.setText(_t("重做"))
        self.properties_title.setText(_t("属性"))
        self.bottom_tabs.setTabText(0, _t("选中内容"))
        self.bottom_tabs.setTabText(1, _t("解题记录"))
        self.font_label.setText(_t("字号"))
        self._update_count()
        self.status_label.setText("")
        if not MATHJAX_FILE.exists():
            self.status_label.setText(_t("未找到 MathJax 文件：{path}").format(path=MATHJAX_FILE))
        self._clear_selection()
        for edit in self.findChildren(QLineEdit):
            for attr, key in (
                ("input_action", "可视化输入"),
                ("cache_action", "打开缓存区"),
                ("insert_action", "存入缓存区"),
            ):
                action = getattr(edit, attr, None)
                if action is not None:
                    action.setText(_t(key))
        self.view.load_html(page_html(PAGE, self.theme), QUrl.fromLocalFile(str(BASE_DIR) + "/"))


def main() -> int:
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    app.setApplicationName(_t("表达式画布"))
    app.setFont(QFont("Microsoft YaHei", 10))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
