"""画布主窗口与入口。"""

from __future__ import annotations

import html as html_lib
import json
import sys

from PySide6.QtCore import QCoreApplication, QT_TRANSLATE_NOOP, QUrl, Qt, Slot
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
import sympy

from infra.webview import create_webview
from expr_calculator.conic_actions import ACTIONS as CONIC_ACTIONS, CONIC_KEYS, INTENT_ORDER
from expr_calculator.expr_tree import (
    Add,
    Div,
    Eq,
    Expr,
    Integer,
    LatexPrinter,
    Mul,
    Point,
    Pow,
    Rational,
    Symbol,
    from_sympy,
    parse_sympy,
)
from expr_calculator.workflow_graph import WorkflowView, build_flow_data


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


from expr_calculator.canvas.bridges import CanvasItem, SelectionBridge
from expr_calculator.canvas.dialogs.equation import CommonEquationDialog
from expr_calculator.canvas.dialogs.expression import (
    ExpressionDialog,
    TransformDialog,
    _wire_line_edits,
)
from expr_calculator.canvas.dialogs.geometry import GeometryDialog
from expr_calculator.canvas.dialogs.objects import AddObjectDialog
from expr_calculator.canvas.dialogs.solve import SolveDialog, _format_range, _parse_point_text
from expr_calculator.canvas.theme import _GROUP_COLORS, _QSS, _display_color, _normalize_theme, _qss
from expr_calculator.canvas.tokens import (
    _ROLE_LABELS,
    _card_role,
    _conic_label,
    _expression_symbols,
    _gate_role,
    _has_free_parameters,
    _has_intersection_symbols,
    _is_coordinate_card,
    _shared_symbols,
    _sort_actions,
    _t,
)
from expr_calculator.canvas.web import BASE_DIR, MATHJAX_FILE, PAGE, _page_language, page_html
