"""画布与页面之间的桥接对象。"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal, Slot

from expr_calculator.expr_tree import Expr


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
