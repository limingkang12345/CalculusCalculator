"""功能集成页（定义区、计算区、绘图区）。"""

import re

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QCompleter,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.dialogs.math_input import open_formula_dialog
from infra.render import setGraphicsView, setGraphicsViewTheme
from infra.settings import load_area_sizes, load_recent_types, save_area_sizes, save_recent_types
from ui.dialogs.cache import open_cache
from ui.generated.ui_functions import Ui_functions


class Functions(QWidget, Ui_functions):
    """功能集成页：定义区与计算区共用一套输入表引擎。"""

    def __init__(self, parent, fs):
        super(Functions, self).__init__(parent)
        self.setupUi(self)
        self.def_type = self.install_type_combo(self.def_type, self.def_groupbox, self.gridLayout)
        self.calc_function = self.install_type_combo(self.calc_function, self.calc_groupbox, self.gridLayout_2)

        # 1. 初始化对象字典
        self.fs = parent.fs
        self.vs = parent.vs
        self.ss = parent.ss
        self.geo_plane_dict = {}
        self.geo_solid_dict = {}
        self.main_window = parent
        if not hasattr(parent, "pjs"):
            parent.pjs = {}
        if not hasattr(parent, "ljs"):
            parent.ljs = {}

        self.def_status = QLabel(self.def_groupbox)
        self.def_status.setWordWrap(True)
        self.def_status.setVisible(False)
        self.gridLayout.addWidget(self.def_status, 10, 0, 1, 2)
        self.calc_status = QLabel(self.calc_groupbox)
        self.calc_status.setWordWrap(True)
        self.calc_status.setVisible(False)
        self.gridLayout_2.addWidget(self.calc_status, 8, 0, 1, 2)
        self.calc_recent_label = QLabel(self.calc_groupbox)
        self.calc_recent_label.setObjectName("calc_recent_label")
        self.gridLayout_2.addWidget(self.calc_recent_label, 9, 0, 1, 2)
        self.calc_recent = QListWidget(self.calc_groupbox)
        self.calc_recent.setObjectName("calc_recent")
        self.calc_recent.setMaximumHeight(96)
        self.gridLayout_2.addWidget(self.calc_recent, 10, 0, 1, 2)
        self.def_editing = False
        self.def_editing_name = ""
        self.calc_history = []

        self.type_order_timer = QTimer(self)
        self.type_order_timer.setSingleShot(True)
        self.type_order_timer.setInterval(0)
        self.type_order_timer.timeout.connect(self.refresh_type_combos)
        self.draw_timer = QTimer(self)
        self.draw_timer.setSingleShot(True)
        self.draw_timer.setInterval(200)
        self.draw_timer.timeout.connect(lambda: self.draw_objects(silent = True))
        self.draw_checked = {}

        # 2. 初始化预览定时器
        self.def_preview_text = ""
        self.def_preview_timer = QTimer(self)
        self.def_preview_timer.setSingleShot(True)
        self.def_preview_timer.setInterval(250)
        self.def_preview_timer.timeout.connect(self.update_def_preview)

        # 3. 初始化定义区输入表
        self.specify_row_height(self.def_input)
        self.def_table = _InputTable(self, self.def_input, self.make_def_specs(),
                                     self.schedule_def_preview, self.click_def_save,
                                     status_label = self.def_status)
        self.def_table.fill(0)
        self.populate_def_combo()

        # 4. 初始化计算区输入表
        self.specify_row_height(self.calc_input)
        self.calc_table = _InputTable(self, self.calc_input, self.make_calc_specs(),
                                      on_return = self.click_calc_calc,
                                      status_label = self.calc_status)
        self.calc_table.fill(0)
        self.populate_calc_combo()

        # 5. 初始化绘图区
        self.draw_canvas = None
        self.draw_toolbar = None
        self.object_snapshot = ()
        self.calc_value = None
        self.draw_layout = QVBoxLayout(self.draw_output)
        self.draw_layout.setContentsMargins(0, 0, 0, 0)
        # 画布占据主要空间，对象列表保持较小的可滚动区域
        self.verticalLayout.setStretchFactor(self.draw_objs, 1)
        self.verticalLayout.setStretchFactor(self.draw_output, 3)
        # 树状列表第一列容纳对象名与属性名，初始给宽一些避免显示不全
        self.def_objs.setColumnWidth(0, 220)
        setGraphicsViewTheme(self, parent)
        self.build_draw_tools()
        self.populate_draw_combo()
        self.update_draw_objs()

        # 6. 指定槽函数
        self.def_type.currentIndexChanged.connect(self.on_def_type_changed)
        self.def_save.clicked.connect(self.click_def_save)
        self.def_clear.clicked.connect(self.clear_def_input)
        self.def_edit.clicked.connect(self.click_def_edit)
        self.def_del.clicked.connect(self.click_def_del)
        self.def_objs.itemClicked.connect(self.preview_def_item)
        self.def_objs.itemDoubleClicked.connect(self.double_click_def_item)
        self.def_objs.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.def_objs.customContextMenuRequested.connect(self.show_def_menu)
        self.def_preview_mode.currentIndexChanged.connect(lambda *_: self.update_def_preview())
        self.calc_function.currentIndexChanged.connect(self.on_calc_type_changed)
        self.calc_clear.clicked.connect(self.clear_calc_input)
        self.calc_calc.clicked.connect(self.click_calc_calc)
        self.calc_recent.itemClicked.connect(self.click_recent_item)
        self.calc_recent.itemDoubleClicked.connect(self.use_recent_item)
        self.calc_recent.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.calc_recent.customContextMenuRequested.connect(self.show_recent_menu)
        self.draw_mode.currentIndexChanged.connect(self.on_draw_mode_changed)
        self.draw_draw.clicked.connect(lambda *_args: self.draw_objects())
        self.setup_shortcuts()

        # 7. 三个区域之间可拖拽调整宽度
        self.area_splitter = self.enable_area_splitter()
        self.area_splitter_ready = False
        self.area_save_timer = QTimer(self)
        self.area_save_timer.setSingleShot(True)
        self.area_save_timer.setInterval(400)
        self.area_save_timer.timeout.connect(self.persist_area_sizes)
        self.area_splitter.splitterMoved.connect(lambda *_args: self.area_save_timer.start())

    def install_type_combo(self, old, parent, layout):
        """把 .ui 生成的普通下拉框替换为按类型下标取值的下拉框。"""

        combo = _TypeCombo(parent)
        combo.setObjectName(old.objectName())
        index = layout.indexOf(old)
        row, column, row_span, column_span = layout.getItemPosition(index)
        layout.removeWidget(old)
        old.deleteLater()
        layout.addWidget(combo, row, column, row_span, column_span)
        return combo

    def on_def_type_changed(self, item_index):
        """定义类型下拉框切换：真实项下标换算为类型下标后重建输入表。"""

        spec = self.def_type.spec_index(item_index)
        if spec >= 0:
            self.update_def_input(spec)

    def on_calc_type_changed(self, item_index):
        """计算类型下拉框切换：真实项下标换算为类型下标后重建输入表。"""

        spec = self.calc_function.spec_index(item_index)
        if spec >= 0:
            self.update_calc_input(spec)

    def recent_types(self, name, count):
        """某类型下拉框最近用到的类型下标（排在显示顺序最前）。"""

        return [i for i in load_recent_types(name) if 0 <= i < count][:RECENT_TYPE_LIMIT]

    def remember_type(self, name, spec, count):
        """记录最近用到的类型下标，变化时写入持久化设置。"""

        if spec is None or spec < 0 or spec >= count:
            return
        current = [i for i in load_recent_types(name) if 0 <= i < count][:RECENT_TYPE_LIMIT]
        updated = [spec] + [i for i in current if i != spec]
        updated = updated[:RECENT_TYPE_LIMIT]
        if updated != current:
            save_recent_types(name, updated)

    def refresh_type_combos(self):
        """按最新最近使用记录重排两个类型下拉框。"""

        self.populate_def_combo()
        self.populate_calc_combo()

    def setup_shortcuts(self):
        """页面级快捷键：Ctrl+回车提交当前区，Esc 清空当前区。"""

        bindings = ((self.def_groupbox, self.click_def_save, self.clear_def_input),
                    (self.calc_groupbox, self.click_calc_calc, self.clear_calc_input))
        self._shortcuts = []
        for box, submit, clear in bindings:
            enter = QShortcut(QKeySequence("Ctrl+Return"), box)
            enter.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            enter.activated.connect(submit)
            escape = QShortcut(QKeySequence("Esc"), box)
            escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            escape.activated.connect(clear)
            self._shortcuts += [enter, escape]

    def error_color(self):
        """当前主题下的错误提示色。"""

        return QColor("#ff8a80") if getattr(self.main_window, "theme", "light") == "dark" else QColor("#c62828")

    def set_status(self, label, text, error = False):
        """在分区底部状态行显示或清除一条提示。"""

        if not text:
            label.setText("")
            label.setStyleSheet("")
            label.setVisible(False)
            return
        label.setStyleSheet("color: {};".format(self.error_color().name()) if error else "")
        label.setText(text)
        label.setVisible(True)

    def enable_area_splitter(self):
        """把定义区、计算区、绘图区放进水平分割器，便于拖拽调整各区宽度。

        .ui 中三个区域是顶层网格布局的三个列，搬进分割器后初始宽度仍按原来的
        比例（定义区略宽、绘图区次之）；把手取6 像素便于拖拽，子控件不可折叠，
        避免某个区域被拖到看不见。样式沿用当前主题调色板，明暗主题都协调。
        """

        layout = self.layout()
        boxes = (self.def_groupbox, self.calc_groupbox, self.draw)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setObjectName("area_splitter")
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(6)
        for box, weight in zip(boxes, AREA_WEIGHTS):
            layout.removeWidget(box)
            splitter.addWidget(box)
            # 伸缩因子与初始权重一致，窗口缩放时三区比例得以保持
            splitter.setStretchFactor(splitter.count() - 1, weight * 100)
        splitter.setSizes([1] * len(boxes))
        layout.addWidget(splitter, 0, 0, 1, max(layout.columnCount(), 1))
        self.area_handle_filters = []
        for i in range(1, splitter.count()):
            handle = splitter.handle(i)
            handle_filter = _SplitterHandleFilter(handle, self.reset_area_layout)
            handle.installEventFilter(handle_filter)
            self.area_handle_filters.append(handle_filter)
        return splitter

    def reset_area_sizes(self):
        """按权重重新分配三个区域的宽度（首次显示时布局已就绪，setSizes 才会生效）。"""

        splitter = self.area_splitter
        boxes = (self.def_groupbox, self.calc_groupbox, self.draw)
        avail = splitter.width() - (len(boxes) - 1) * splitter.handleWidth()
        if avail <= 0:
            return
        sizes = [max(int(avail * weight), box.minimumSizeHint().width())
                 for weight, box in zip(AREA_WEIGHTS, boxes)]
        splitter.setSizes(sizes)

    def reset_area_layout(self):
        """双击把手：恢复默认宽度比例并保存。"""

        self.reset_area_sizes()
        self.persist_area_sizes()

    def persist_area_sizes(self):
        """把当前三区宽度写入设置，下次打开沿用。"""

        self.area_save_timer.stop()
        save_area_sizes(self.area_splitter.sizes())

    def specify_row_height(self, table):
        """设定输入表的行高与悬停样式。

        行高固定为控件的自然高度：随表格可用高度伸缩时单元格控件会被拉伸或压缩
        （下拉框尤其明显）。同时取消行悬停高亮，鼠标扫过表格时不会出现单元格被
        选中的观感。
        """

        probes = (QComboBox(self), QLineEdit(self), QSpinBox(self))
        height = max(probe.sizeHint().height() for probe in probes)
        for probe in probes:
            probe.deleteLater()

        header = table.verticalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setDefaultSectionSize(height + 2)

        table.setStyleSheet("QTableWidget::item:hover { background: transparent; }")

    def geometry_snapshot(self):
        """已定义对象的快照（函数名 + 几何对象的名称与类别），用于判断列表是否需要刷新。"""

        return (tuple(sorted(self.main_window.fs)),
                tuple(sorted((name, value[0])
                            for name, value in self.main_window.pjs.items())),
                tuple(sorted((name, value[0])
                             for name, value in self.main_window.ljs.items())))

    def showEvent(self, event):
        """切换至本页时同步对象列表与参数下拉框（仅在对象集合变化时重建）。"""

        super().showEvent(event)
        # 首次显示时定尺寸：此时布局已完成，setSizes 才会生效
        if not self.area_splitter_ready:
            self.area_splitter_ready = True
            sizes = load_area_sizes()
            if sizes is not None:
                self.area_splitter.setSizes(sizes)
            else:
                self.reset_area_sizes()
        if self.geometry_snapshot() != self.object_snapshot:
            self.refresh_objects()

    def refresh_def_objects(self):
        """几何对象集合变化后重建定义表，使参数下拉框的选项同步。"""

        self.def_table.read()
        self.def_table.fill(reset = True)

    def refresh_calc_objects(self):
        """几何对象集合变化后重建计算表，使参数下拉框的选项同步。"""

        self.calc_table.read()
        self.calc_table.fill(reset = True)

    def refresh_objects(self):
        """几何对象集合变化后同步绘图列表与两区的对象下拉框。"""

        self.update_draw_objs()
        self.refresh_def_objects()
        self.refresh_calc_objects()

    def make_def_specs(self):
        """定义区的全部类型：函数 / 集合 / 向量为固定行，平面 / 立体几何随创建方式变化。"""

        return [
            _Spec("函数", [
                ("名称", "f", VALUE),
                ("表达式", "", VALUE),
                ("定义域", "Reals", VALUE),
                ("自变量", "x", VALUE),
            ], store = self.fs, group = "代数"),
            _Spec("集合", [
                ("名称", "set", VALUE),
                ("表达式", "", VALUE),
            ], store = self.ss, group = "代数"),
            _Spec("向量", [
                ("名称", "vec", VALUE),
                ("x", "", VALUE),
                ("y", "", VALUE),
            ], store = self.vs, group = "代数"),
            _Spec("平面几何", lambda values: geometry_rows("plane", values),
                  store = self.geo_plane_dict, selects = (1, 2), dim = "plane",
                  name_default = lambda values: self.free_name("plane", values), group = "几何"),
            _Spec("立体几何", lambda values: geometry_rows("solid", values),
                  store = self.geo_solid_dict, selects = (1, 2), dim = "solid",
                  name_default = lambda values: self.free_name("solid", values), group = "几何"),
        ]

    def free_name(self, dim, values):
        """所选对象类型下一个可用的默认名称：前缀 + 序号（序号从 1 开始）。"""

        table = GEOMETRY[dim]
        obj_type = values[1] if len(values) > 1 and values[1] in table else next(iter(table))
        base = NAME_PREFIX.get(obj_type)
        if base is None:
            return ""

        store = self.main_window.pjs if dim == "plane" else self.main_window.ljs
        used = {name for name, value in store.items() if value[0] == obj_type}
        number = 1
        while base + str(number) in used:
            number += 1
        return base + str(number)

    def next_name(self, spec, values):
        """保存 / 复制后的下一个可用名称：几何类型按类型前缀编号，其余在原名称后加序号。"""

        if spec.name_default is not None:
            return spec.name_default(values)
        base = field_text(spec.rows(values)[0])
        store = spec.store
        if base not in store:
            return base
        number = 2
        while base + str(number) in store:
            number += 1
        return base + str(number)

    def make_calc_specs(self):
        """计算区的全部类型：几何计算随「对象类型 + 计算方式」变化，
        方程组 / 不等式组的成员行按数量重复。"""

        equation = [("方程{}左式", "", VALUE), ("方程{}右式", "0", VALUE)]
        inequality = [("不等式{}左式", "", VALUE), ("不等式{}不等号", ["!=", ">", ">=", "<", "<="], SELECT),
                      ("不等式{}右式", "0", VALUE)]
        return [
            _Spec("计算", lambda values: calc_rows(values), selects = (0,), group = "代数"),
            _Spec("求导", [("表达式", "", VALUE), ("求导变量", "x", VALUE), ("求导次数", "1", VALUE)],
                  group = "代数"),
            _Spec("积分", [("表达式", "", VALUE), ("积分变量", "x", VALUE)], group = "代数"),
            _Spec("解方程", [("左式", "", VALUE), ("右式", "0", VALUE),
                          ("求解变量", "x", VALUE), ("求解定义域", "Reals", VALUE)], group = "方程与不等式"),
            _Spec("解不等式", [("左式", "", VALUE), ("不等号", ["!=", ">", ">=", "<", "<="], SELECT),
                            ("右式", "0", VALUE), ("求解变量", "x", VALUE),
                            ("求解定义域", "Reals", VALUE)], group = "方程与不等式"),
            _Spec("解方程组", group_rows([("方程数量", 2, QUANTITY), ("求解变量", "x,y", VALUE)], equation),
                  group = "方程与不等式"),
            _Spec("解不等式组", group_rows([("不等式数量", 2, QUANTITY), ("求解变量", "x", VALUE)], inequality),
                  group = "方程与不等式"),
            _Spec("平面计算", lambda values: geometry_op_rows("plane", values),
                  selects = (0, 1), dim = "plane", group = "几何"),
            _Spec("立体计算", lambda values: geometry_op_rows("solid", values),
                  selects = (0, 1), dim = "solid", group = "几何"),
            _Spec("变形", lambda values: transform_rows(values), selects = (0,), group = "代数"),
            _Spec("解三角形", triangle_rows(), group = "几何"),
        ]

    def populate_def_combo(self):
        """按分组与最近使用重建定义类型下拉框，并补齐树状列表的类型节点。"""

        names = [tr("functions", name) for name in DEF_TYPE_NAMES]
        specs = self.def_table.specs
        self.def_type.populate(names, [spec.group for spec in specs],
                               self.recent_types("def", len(names)))

        while self.def_objs.topLevelItemCount() < len(DEF_TYPE_NAMES):
            QTreeWidgetItem(self.def_objs)
        sorting = self.def_objs.isSortingEnabled()
        self.def_objs.setSortingEnabled(False)
        for i, name in enumerate(DEF_TYPE_NAMES):
            self.def_objs.topLevelItem(i).setText(0, tr("functions", name))
        self.def_objs.setSortingEnabled(sorting)

    def populate_calc_combo(self):
        """按分组与最近使用重建计算功能下拉框。"""

        names = [tr("functions", name) for name in CALC_FUNCTION_NAMES]
        specs = self.calc_table.specs
        self.calc_function.populate(names, [spec.group for spec in specs],
                                    self.recent_types("calc", len(names)))

    def retranslateUi(self, widget):
        """语言切换时重刷各下拉框并重建表格（行标题随语言变化）。"""

        super().retranslateUi(widget)
        if not hasattr(self, "def_table"):
            return
        self.populate_def_combo()
        self.populate_calc_combo()
        self.populate_draw_combo()
        self.def_table.read()
        self.def_table.fill(reset = True)
        self.calc_table.read()
        self.calc_table.fill(reset = True)
        self.update_def_objs()
        self.retranslate_extra()
        self.set_def_editing(self.def_editing, self.def_editing_name)
        self.set_status(self.def_status, "")
        self.set_status(self.calc_status, "")
        self.set_status(self.draw_status, "")

    def object_names(self, spec, role):
        """当前维度下某类别已定义几何对象的名称列表。"""

        if spec is None or spec.dim is None:
            return []
        store = self.main_window.pjs if spec.dim == "plane" else self.main_window.ljs
        return [name for name, value in store.items()
                if value[0] == ROLE_CATEGORY[role]]

    def object_entries(self, spec, role):
        """当前维度下某类别已定义几何对象：(名称, 描述摘要)。"""

        if spec is None or spec.dim is None:
            return []
        store = self.main_window.pjs if spec.dim == "plane" else self.main_window.ljs
        entries = []
        for name, value in store.items():
            if value[0] != ROLE_CATEGORY[role]:
                continue
            entries.append((name, self.object_caption(value[1])))
        return entries

    def object_caption(self, obj):
        """几何对象的单行简短描述，过长时截断。"""

        try:
            text = " ".join(str(describe(obj)).split())
        except Exception:
            text = ""
        if len(text) > 18:
            text = text[:17] + "…"
        return text

    def set_def_editing(self, editing, name = ""):
        """切换定义区按钮文案，区分新建与更新已有定义。"""

        self.def_editing = editing
        self.def_editing_name = name if editing else ""
        self.def_save.setText(tr("functions", "更新定义") if editing else tr("functions", "保存输入"))

    def occupied_names(self, spec):
        """该类型下已被占用的名称集合（几何类型取 pjs / ljs，其余取自身字典）。"""

        if spec.dim is None:
            return spec.store
        return self.main_window.pjs if spec.dim == "plane" else self.main_window.ljs

    def make_cell_widget(self, field, spec = None):
        """按行的角色生成单元格控件。

        SELECT：固定选项下拉框；几何对象角色（点 / 直线 / 线段 / 三角形 / 平面）：
        以已定义对象名称作为选项的下拉框；QUANTITY：数字框；其余：输入框。
        """

        title, default, role = field
        if role == SELECT:
            combo = QComboBox(self)
            for option in default:
                combo.addItem(tr("functions", option), option)
            return combo

        if role in ROLE_CATEGORY:
            combo = QComboBox(self)
            entries = self.object_entries(spec, role)
            if not entries:
                combo.addItem(tr("functions", "（尚未定义{}）").format(tr("functions", ROLE_CATEGORY[role])), "")
                model = combo.model()
                if hasattr(model, "item") and model.item(0) is not None:
                    model.item(0).setEnabled(False)
                combo.setCurrentIndex(0)
                return combo
            for name, caption in entries:
                combo.addItem(name if not caption else "{} ({})".format(name, caption), name)
            if len(entries) > 20:
                combo.setEditable(True)
                combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
                completer = QCompleter([combo.itemText(i) for i in range(combo.count())], combo)
                completer.setFilterMode(Qt.MatchFlag.MatchContains)
                completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
                combo.setCompleter(completer)
                combo.currentTextChanged.connect(lambda text, c=combo: self.match_object_text(c, text))
            return combo

        if role == QUANTITY:
            spin = QSpinBox(self)
            spin.setRange(1, 20)
            return spin

        lineedit = QLineEdit(str(default), self)

        def action(index):
            def run(*_args):
                if index == 0:
                    open_formula_dialog(lineedit)
                elif index == 1:
                    open_cache(lineedit)
                else:
                    self.main_window._on_insert_cache(lineedit)
            return run

        lineedit.input_action = QAction(QIcon.fromTheme("input-keyboard"), tr("MainWindow", "可视化输入"), lineedit)
        lineedit.input_action.triggered.connect(action(0))
        lineedit.addAction(lineedit.input_action, QLineEdit.TrailingPosition)
        lineedit.cache_action = QAction(QIcon.fromTheme("document-open"), tr("MainWindow", "打开缓存区"), lineedit)
        lineedit.cache_action.triggered.connect(action(1))
        lineedit.addAction(lineedit.cache_action, QLineEdit.TrailingPosition)
        lineedit.insert_action = QAction(QIcon.fromTheme("list-add"), tr("MainWindow", "存入缓存区"), lineedit)
        lineedit.insert_action.triggered.connect(action(2))
        lineedit.addAction(lineedit.insert_action, QLineEdit.TrailingPosition)
        lineedit.actions_wired = True
        return lineedit

    def match_object_text(self, combo, text):
        """对象下拉框输入匹配到完整选项时同步选中项，保证取值仍是对象名称。"""

        index = combo.findText(text)
        if index >= 0 and index != combo.currentIndex():
            combo.setCurrentIndex(index)

    def update_def_input(self, idx, is_temp = True):
        """切换定义区类型并重建输入表。"""

        # 1. 缓存当前类型的输入
        if is_temp:
            self.def_table.read()
        self.set_def_editing(False)
        self.set_status(self.def_status, "")
        self.remember_type("def", idx, len(DEF_TYPE_NAMES))

        # 2. 切换类型并重建表格
        self.def_table.fill(idx, reset = True, blank_name = is_temp)
        self.type_order_timer.start()

    def clear_def_input(self):
        """清空定义区输入表。"""

        # 1. 丢弃当前类型的缓存
        self.def_table.reset()

        # 2. 重建表格并写入默认值（默认名称被占用时留空）
        clear_table(self.def_input)
        self.def_table.fill(blank_name = True)
        self.set_def_editing(False)
        self.set_status(self.def_status, "")

    # ========== 定义区保存 / 编辑 / 删除 ==========

    def def_values(self):
        """当前定义区表格的完整取值。"""

        return [get_cell_text(self.def_input, i) for i in range(self.def_input.rowCount())]

    def geo_lookup(self, dim):
        """几何对象查找：按角色与名称取出已创建的对象。"""

        store = self.main_window.pjs if dim == "plane" else self.main_window.ljs

        def lookup(role, name):
            name = name.strip()
            if name in store and store[name][0] == ROLE_CATEGORY[role]:
                return store[name][1]
            return None

        return lookup

    def click_def_save(self):
        """保存定义：几何类型按创建方式构造对象，其余直接存入对象字典。"""

        if self.def_table.report_empty():
            return
        self.set_status(self.def_status, "")
        values = [value.strip() for value in self.def_values()]
        spec = self.def_table.spec()
        name = values[0]
        if spec.dim is not None:
            try:
                category, obj = build_geometry(spec.dim, values[1], values[2], values[3:],
                                               self.fs, self.geo_lookup(spec.dim))
            except Exception as e:
                self.set_status(self.def_status, tr("functions", "创建几何对象失败：\n") + str(e), True)
                return
            if isinstance(obj, str):
                self.set_status(self.def_status, tr("functions", "创建几何对象失败：\n") + obj, True)
                return
            store = self.main_window.pjs if spec.dim == "plane" else self.main_window.ljs
            store[name] = (category, obj)

        spec.store[name] = values
        self.update_def_objs()
        self.update_draw_objs()
        self.refresh_calc_objects()
        self.continue_def(spec, values)
        self.set_status(self.def_status, tr("functions", "已保存：") + name)
        self.schedule_draw_redraw()

    def continue_def(self, spec, values):
        """保存后保留参数，只把名称换成下一个可用名称，便于连续定义。"""

        values = list(values)
        values[0] = self.next_name(spec, values)
        self.def_table.cache.setdefault(self.def_table.index, {})[self.def_table.key] = values
        self.def_table.fill()
        self.set_def_editing(False)

    def def_object_node(self, item):
        """取树中某项所属的对象节点：类型层返回 None，属性层返回其父对象节点。"""

        if item is None:
            return None
        parent = item.parent()
        if parent is None:
            return None
        return item if parent.parent() is None else parent

    def click_def_edit(self):
        """编辑定义：把树中所选对象的取值载入输入表。"""

        current = self.def_objs.currentItem()
        if current is None:
            self.set_status(self.def_status, tr("functions", "请先选择要编辑的对象"), True)
            return
        self.edit_def_object(current, False)

    def edit_def_object(self, item, copy = False):
        """把对象取值载入输入表；copy 为真时改用下一个可用名称作为新对象。"""

        node = self.def_object_node(item)
        if node is None:
            self.set_status(self.def_status, tr("functions", "不能编辑类型节点，请选择具体的对象"), True)
            return
        item_type = self.def_objs.indexOfTopLevelItem(node.parent())
        if item_type < 0:
            return
        self.def_table.read()
        self.def_type.setCurrentIndex(item_type)
        spec = self.def_table.spec()
        values = spec.store.get(node.text(0))
        if not values:
            return
        values = list(values)
        if copy:
            values[0] = self.next_name(spec, values)
        rows = spec.rows(values)
        self.def_table.key = tuple(values[row] for row in spec.selects)
        self.def_table.cache.setdefault(item_type, {})[self.def_table.key] = [
            values[i] if i < len(values) else field_text(rows[i]) for i in range(len(rows))
        ]
        self.def_table.fill(blank_name = False)
        self.set_status(self.def_status, "")
        self.set_def_editing(not copy, values[0])

    def double_click_def_item(self, item, _column = 0):
        """双击树中对象或属性行，等同于编辑该对象。"""

        self.edit_def_object(item, False)

    def show_def_menu(self, pos):
        """对象树右键菜单：编辑、复制、加入计算区、绘制、删除。"""

        node = self.def_object_node(self.def_objs.itemAt(pos))
        if node is None:
            return
        name = node.text(0)
        menu = QMenu(self.def_objs)
        act_edit = menu.addAction(tr("functions", "编辑定义"))
        act_copy = menu.addAction(tr("functions", "复制为新对象"))
        act_send = menu.addAction(tr("functions", "加入计算区"))
        act_draw = menu.addAction(tr("functions", "绘此对象"))
        menu.addSeparator()
        act_del = menu.addAction(tr("functions", "删除定义"))
        act_send.setEnabled(self.can_send_to_calc(name))
        chosen = menu.exec(self.def_objs.viewport().mapToGlobal(pos))
        if chosen is act_edit:
            self.edit_def_object(node, False)
        elif chosen is act_copy:
            self.edit_def_object(node, True)
        elif chosen is act_send:
            self.send_def_to_calc(name)
        elif chosen is act_draw:
            self.draw_def_object(name)
        elif chosen is act_del:
            self.delete_def_object(name)

    def can_send_to_calc(self, name):
        """对象是否可送入计算区：函数或带几何类别的对象。"""

        if name in self.main_window.fs:
            return True
        for dim in GEOMETRY:
            store = self.main_window.pjs if dim == "plane" else self.main_window.ljs
            if name in store and store[name][0] in CATEGORY_ROLE and store[name][0] in OPS[dim]:
                return True
        return False

    def send_def_to_calc(self, name):
        """把对象带到计算区：函数填为计算表达式，几何对象选好计算类型与参数。"""

        if name in self.main_window.fs:
            var = self.main_window.fs[name][3] or "x"
            self.switch_calc_type(0)
            self.calc_table.key = (CALC_ENGINE_NAMES[2],)
            self.calc_table.cache.setdefault(0, {})[self.calc_table.key] = [
                CALC_ENGINE_NAMES[2], "{}({})".format(name, var)
            ]
            self.calc_table.fill(reset = True)
            self.set_status(self.calc_status, "")
            return
        for dim in GEOMETRY:
            store = self.main_window.pjs if dim == "plane" else self.main_window.ljs
            if name not in store:
                continue
            category = store[name][0]
            role = CATEGORY_ROLE.get(category)
            table = OPS[dim]
            if role is None or category not in table:
                return
            operation = None
            for candidate in table[category]:
                if any(field[2] == role for field in candidate[2]):
                    operation = candidate
                    break
            if operation is None:
                return
            self.switch_calc_type(7 if dim == "plane" else 8)
            self.calc_table.key = (category, operation[0])
            values = self.calc_table.values()
            expanded = expand_rows(operation[2], values, 2)
            position = next(i for i, field in enumerate(expanded) if field[2] == role)
            values[2 + position] = name
            self.calc_table.fill(reset = True)
            self.set_status(self.calc_status, "")
            return

    def switch_calc_type(self, index):
        """切换计算类型下拉框并重建计算表，不重复触发信号。"""

        self.calc_function.blockSignals(True)
        self.calc_function.setCurrentIndex(index)
        self.calc_function.blockSignals(False)
        self.update_calc_input(index)

    def draw_def_object(self, name):
        """切到该对象对应的绘图模式，只勾选它并立即绘制。"""

        if name in self.main_window.pjs:
            mode = 0
        elif name in self.main_window.ljs:
            mode = 1
        elif name in self.main_window.fs:
            mode = DRAW_FUNC_INDEX
        else:
            return
        self.draw_mode.blockSignals(True)
        self.draw_mode.setCurrentIndex(mode)
        self.draw_mode.blockSignals(False)
        self.draw_func_panel.setVisible(mode == DRAW_FUNC_INDEX)
        self.update_draw_objs()
        self.draw_objs.blockSignals(True)
        for i in range(self.draw_objs.count()):
            item = self.draw_objs.item(i)
            checked = item.data(Qt.ItemDataRole.UserRole) == name
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.draw_checked[self.draw_checked_key(item)] = checked
        self.draw_objs.blockSignals(False)
        self.draw_objects()

    def click_def_del(self):
        """删除定义：同时移除几何类型在 pjs / ljs 中的对象。"""

        current = self.def_objs.currentItem()
        if current is None:
            self.set_status(self.def_status, tr("functions", "请先选择要删除的对象"), True)
            return
        if current.parent() is None:
            self.set_status(self.def_status, tr("functions", "不能删除类型节点，请选择具体的对象"), True)
            return
        node = self.def_object_node(current)
        self.delete_def_object(node.text(0))

    def delete_def_object(self, obj_name):
        """按名称删除对象并同步列表与下拉框。"""

        deleted = False
        for spec in self.def_table.specs:
            if obj_name in spec.store:
                del spec.store[obj_name]
                deleted = True
        for dim in GEOMETRY:
            store = self.main_window.pjs if dim == "plane" else self.main_window.ljs
            if obj_name in store:
                del store[obj_name]
                deleted = True
        if not deleted:
            self.set_status(self.def_status, tr("functions", "删除失败，请检查您选中的是否为对象"), True)
            return
        if self.def_editing and self.def_editing_name == obj_name:
            self.set_def_editing(False)
        self.update_def_objs()
        self.refresh_objects()
        self.set_status(self.def_status, tr("functions", "已删除：") + obj_name)
        self.schedule_draw_redraw()

    def update_def_objs(self):
        """更新树状列表（三层结构：类型 → 对象 → 属性）。"""

        def update_item(item, titles, values):
            while item.childCount() > len(values):
                item.removeChild(item.child(item.childCount() - 1))
            while item.childCount() < len(values):
                QTreeWidgetItem(item)
            for i, (title, value) in enumerate(zip(titles, values)):
                child = item.child(i)
                child.setText(0, title)
                child.setText(1, str(value))

        for index, spec in enumerate(self.def_table.specs):
            top_item = self.def_objs.topLevelItem(index)
            names = list(spec.store)
            for i in range(top_item.childCount() - 1, -1, -1):
                if top_item.child(i).text(0) not in names:
                    top_item.removeChild(top_item.child(i))
            existing = {top_item.child(i).text(0): top_item.child(i)
                        for i in range(top_item.childCount())}
            for name, values in spec.store.items():
                item = existing.get(name)
                if item is None:
                    item = QTreeWidgetItem([name, ""])
                    top_item.addChild(item)
                titles = [tr("functions", row[0]) for row in spec.rows(values)]
                update_item(item, titles, values)

    def preview_def_item(self, item, _column = 0):
        """点击树中的属性行时把该属性值渲染到预览框（类型层与对象层不处理）。"""

        from core.sympify import sympify
        from sympy import latex

        # 1. 只处理第三层（对象 → 属性）
        if item is None or item.parent() is None or item.parent().parent() is None:
            return
        text = item.text(1).strip()
        if not text:
            return

        # 2. 渲染属性值：能解析为表达式则渲染 LaTeX，否则按原文显示
        expr = sympify(text, self.fs)
        setGraphicsView("", expr if isinstance(expr, str) else latex(expr), self.def_preview)
        self.def_output.setText(text)

    # ========== 定义区预览 ==========

    def preview_def_cell(self, source):
        """点击单元格时立即预览其内容。"""

        self.def_preview_text = source_text(source)
        self.def_preview_timer.stop()
        self.update_def_preview()

    def schedule_def_preview(self, source):
        """输入过程中触发预览：记下待预览文本并重置节流定时器。"""

        self.def_preview_text = source_text(source)
        self.def_preview_timer.start()

    def geo_preview_text(self, spec):
        """几何类型的预览文本：参数不全时为 ""，构造失败时为错误信息。"""

        values = self.def_values()
        if not values[0].strip() or not all(values[3:]):
            return ""
        try:
            _category, obj = build_geometry(spec.dim, values[1], values[2], values[3:],
                                            self.fs, self.geo_lookup(spec.dim))
        except Exception as e:
            return str(e)
        return obj if isinstance(obj, str) else describe(obj)

    def update_def_preview(self):
        """预览当前输入：几何类型预览所构造的对象，其余预览最后一次输入的表达式。"""

        from core.sympify import sympify
        from sympy import latex

        # 1. 取出待预览文本
        spec = self.def_table.spec()
        if spec.dim is not None:
            text = self.geo_preview_text(spec)
            if text is None:
                return
            if text == "":
                setGraphicsView("", tr("functions", "请先填写全部参数"), self.def_preview)
                self.def_output.setText("")
                return
        else:
            text = self.def_preview_text
            if text == "":
                return

        # 2. 渲染预览
        try:
            expr = sympify(text, self.fs if self.def_preview_mode.currentIndex() == 1 else {})
        except Exception:
            setGraphicsView("", tr("functions", "不是合法的表达式"), self.def_preview)
            self.def_output.setText("")
            return
        if isinstance(expr, str):
            setGraphicsView("", expr, self.def_preview)
            self.def_output.setText(text)
            return
        setGraphicsView("", latex(expr), self.def_preview)
        self.def_output.setText(str(expr))

    # ========== 绘图区 ==========

    def draw_store(self):
        """当前绘图模式对应的对象字典与绘制函数。"""

        if self.draw_mode.currentIndex() == 0:
            from core.geometry import draw2d
            return self.main_window.pjs, draw2d
        from core.geometry import draw3d
        return self.main_window.ljs, draw3d

    def draw_list_entries(self):
        """当前绘图模式下列表中的条目：(名称, 类别或 None)。"""

        if self.draw_mode.currentIndex() == DRAW_FUNC_INDEX:
            return [(name, None) for name in self.main_window.fs]
        objects = (self.main_window.pjs
                   if self.draw_mode.currentIndex() == 0
                   else self.main_window.ljs)
        return [(name, value[0]) for name, value in objects.items()]

    def make_plain_edit(self, parent, name, text):
        """绘图区的轻量输入框：保存键取对象名，不挂公式 / 缓存区按钮。"""

        edit = QLineEdit(text, parent)
        edit.setObjectName(name)
        edit.actions_wired = True
        return edit

    def build_draw_tools(self):
        """绘图区附加控件：函数模式的范围与临时表达式、对象列表工具栏与状态行。"""

        self.draw_func_panel = QWidget(self.draw)
        self.draw_func_panel.setObjectName("draw_func_panel")
        panel = QGridLayout(self.draw_func_panel)
        panel.setContentsMargins(0, 0, 0, 0)
        self.draw_x_label = QLabel(self.draw_func_panel)
        self.draw_x_range = self.make_plain_edit(self.draw_func_panel, "draw_x_range", "-10, 10")
        self.draw_y_label = QLabel(self.draw_func_panel)
        self.draw_y_range = self.make_plain_edit(self.draw_func_panel, "draw_y_range", "-10, 10")
        self.draw_temp_label = QLabel(self.draw_func_panel)
        self.draw_temp_expr = self.make_plain_edit(self.draw_func_panel, "draw_temp_expr", "")
        panel.addWidget(self.draw_x_label, 0, 0)
        panel.addWidget(self.draw_x_range, 0, 1)
        panel.addWidget(self.draw_y_label, 0, 2)
        panel.addWidget(self.draw_y_range, 0, 3)
        panel.addWidget(self.draw_temp_label, 1, 0)
        panel.addWidget(self.draw_temp_expr, 1, 1, 1, 3)
        self.draw_func_panel.setVisible(self.draw_mode.currentIndex() == DRAW_FUNC_INDEX)
        self.verticalLayout.insertWidget(self.verticalLayout.indexOf(self.draw_draw) + 1,
                                         self.draw_func_panel)

        self.draw_bar = QWidget(self.draw)
        self.draw_bar.setObjectName("draw_bar")
        bar = QHBoxLayout(self.draw_bar)
        bar.setContentsMargins(0, 0, 0, 0)
        self.draw_search = self.make_plain_edit(self.draw_bar, "draw_search", "")
        self.draw_search.setClearButtonEnabled(True)
        self.draw_search.no_save = True
        self.draw_all = QPushButton(self.draw_bar)
        self.draw_invert = QPushButton(self.draw_bar)
        self.draw_save = QPushButton(self.draw_bar)
        bar.addWidget(self.draw_search, 1)
        bar.addWidget(self.draw_all)
        bar.addWidget(self.draw_invert)
        bar.addWidget(self.draw_save)
        self.verticalLayout.insertWidget(self.verticalLayout.indexOf(self.draw_objs), self.draw_bar)

        self.draw_status = QLabel(self.draw)
        self.draw_status.setWordWrap(True)
        self.draw_status.setVisible(False)
        self.verticalLayout.addWidget(self.draw_status)

        self.draw_search.textChanged.connect(self.filter_draw_objs)
        self.draw_all.clicked.connect(lambda *_args: self.set_visible_draw_checks(True))
        self.draw_invert.clicked.connect(self.invert_draw_checks)
        self.draw_save.clicked.connect(self.save_draw_image)
        self.draw_objs.itemChanged.connect(self.on_draw_item_changed)
        self.retranslate_extra()

    def retranslate_extra(self):
        """刷新动态创建控件的文案与最近结果列表。"""

        self.calc_recent_label.setText(tr("functions", "最近结果："))
        self.draw_x_label.setText(tr("functions", "x范围"))
        self.draw_y_label.setText(tr("functions", "y范围"))
        self.draw_temp_label.setText(tr("functions", "临时表达式"))
        self.draw_temp_expr.setPlaceholderText(tr("functions", "输入表达式参与绘图，如 sin(x)"))
        self.draw_search.setPlaceholderText(tr("functions", "搜索对象"))
        self.draw_all.setText(tr("functions", "全选"))
        self.draw_invert.setText(tr("functions", "反选"))
        self.draw_save.setText(tr("functions", "另存为图片"))
        self.refresh_recent_list()

    def draw_checked_key(self, item):
        """对象勾选状态在记忆表中的键：绘图模式 + 对象名称。"""

        return (self.draw_mode.currentIndex(), item.data(Qt.ItemDataRole.UserRole))

    def update_draw_objs(self):
        """按当前绘图模式刷新可绘制对象列表，勾选状态跨模式按名称保留。"""

        mode = self.draw_mode.currentIndex()
        self.draw_objs.blockSignals(True)
        self.draw_objs.clear()
        for name, category in self.draw_list_entries():
            text = name if category is None else "[{}] {}".format(category, name)
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = self.draw_checked.get((mode, name), True)
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.draw_objs.addItem(item)
        self.draw_objs.blockSignals(False)
        self.filter_draw_objs(self.draw_search.text())
        self.object_snapshot = self.geometry_snapshot()

    def filter_draw_objs(self, text = ""):
        """按搜索文本过滤对象列表，只隐藏不匹配项，不影响勾选。"""

        query = text.strip().lower()
        for i in range(self.draw_objs.count()):
            item = self.draw_objs.item(i)
            item.setHidden(bool(query) and query not in item.text().lower())

    def set_visible_draw_checks(self, checked):
        """把当前可见条目的勾选统一设为 checked。"""

        self.draw_objs.blockSignals(True)
        for i in range(self.draw_objs.count()):
            item = self.draw_objs.item(i)
            if item.isHidden():
                continue
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.draw_checked[self.draw_checked_key(item)] = checked
        self.draw_objs.blockSignals(False)
        self.schedule_draw_redraw()

    def invert_draw_checks(self, *_args):
        """反转当前可见条目的勾选状态。"""

        self.draw_objs.blockSignals(True)
        for i in range(self.draw_objs.count()):
            item = self.draw_objs.item(i)
            if item.isHidden():
                continue
            checked = item.checkState() != Qt.CheckState.Checked
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.draw_checked[self.draw_checked_key(item)] = checked
        self.draw_objs.blockSignals(False)
        self.schedule_draw_redraw()

    def on_draw_item_changed(self, item):
        """勾选变化：记录状态并防抖重绘已有画布。"""

        self.draw_checked[self.draw_checked_key(item)] = item.checkState() == Qt.CheckState.Checked
        self.schedule_draw_redraw()

    def schedule_draw_redraw(self):
        """已有画布时在防抖窗口后按当前勾选重绘。"""

        if self.draw_canvas is not None:
            self.draw_timer.start()

    def on_draw_mode_changed(self, _index):
        """切换绘图模式后刷新列表与函数模式控件；若已有画布则按新模式当前勾选重绘。"""

        self.draw_func_panel.setVisible(self.draw_mode.currentIndex() == DRAW_FUNC_INDEX)
        self.update_draw_objs()
        if self.draw_canvas is not None:
            self.draw_objects(silent = True)

    def populate_draw_combo(self):
        """补齐绘图模式下拉框（.ui 中只有平面 / 立体两项）。"""

        while self.draw_mode.count() < len(DRAW_MODE_NAMES):
            self.draw_mode.addItem("")
        for i, name in enumerate(DRAW_MODE_NAMES):
            self.draw_mode.setItemText(i, tr("functions", name))

    def clear_draw(self):
        """销毁上次绘制的画布与导航工具栏。"""

        for widget in (self.draw_canvas, self.draw_toolbar):
            if widget is not None:
                self.draw_layout.removeWidget(widget)
                widget.deleteLater()
        self.draw_canvas = None
        self.draw_toolbar = None

    def draw_objects(self, silent = False):
        """绘制列表中勾选的对象；构建失败或无可绘制内容时保留原画布。"""

        try:
            if self.draw_mode.currentIndex() == DRAW_FUNC_INDEX:
                fig = self.build_function_figure()
            else:
                fig = self.build_geometry_figure()
        except Exception as e:
            if not silent:
                self.set_status(self.draw_status, tr("functions", "绘制时出错：\n") + str(e), True)
            return
        if fig is None:
            if not silent:
                self.set_status(self.draw_status, tr("functions", "没有可绘制的对象"))
            return
        angles = self.draw_view_angles()
        self.replace_draw_canvas(fig, angles)
        self.set_status(self.draw_status, "")

    def build_geometry_figure(self):
        """按当前几何模式与勾选对象构建图窗；没有可绘制对象时返回 None。"""

        store, painter = self.draw_store()
        objects = []
        for i in range(self.draw_objs.count()):
            item = self.draw_objs.item(i)
            if item.checkState() != Qt.CheckState.Checked:
                continue
            name = item.data(Qt.ItemDataRole.UserRole)
            if name in store:
                objects.append((store[name][1], {'label': name}))
        if not objects:
            return None
        return painter(objects, figsize=(6.0, 5.1), dpi=100,
                       theme=getattr(self.main_window, 'theme', 'light'))

    def build_function_figure(self):
        """按勾选的自定义函数与临时表达式、坐标范围构建图窗。"""

        from core.geometry import draw_functions
        entries = self.function_draw_entries()
        if not entries:
            return None
        xlim = self.parse_axis_range(self.draw_x_range.text(), (-10.0, 10.0), False)
        ylim = self.parse_axis_range(self.draw_y_range.text(), None, True)
        return draw_functions(entries, figsize=(6.0, 5.1), dpi=100,
                              xlim = xlim, ylim = ylim,
                              theme=getattr(self.main_window, 'theme', 'light'))

    def function_draw_entries(self):
        """解析函数模式待绘制的条目：勾选的已定义函数 + 临时表达式。"""

        from core.sympify import sympify

        entries = []
        for i in range(self.draw_objs.count()):
            item = self.draw_objs.item(i)
            if item.checkState() != Qt.CheckState.Checked:
                continue
            name = item.data(Qt.ItemDataRole.UserRole)
            if name not in self.main_window.fs:
                continue
            expr = sympify(self.main_window.fs[name][1], self.main_window.fs, is_simplify = True)
            entries.append((name, expr, self.main_window.fs[name][3]))
        temp = self.draw_temp_expr.text().strip()
        if temp:
            expr = sympify(temp, self.main_window.fs, is_simplify = True)
            if isinstance(expr, str):
                raise ValueError(tr("functions", "临时表达式无效：") + temp)
            symbols = sorted(expr.free_symbols, key = str)
            var = str(symbols[0]) if symbols else "x"
            entries.append((temp, expr, var))
        return entries

    def parse_axis_range(self, text, default, auto = False):
        """解析坐标范围文本「下限, 上限」，支持表达式；留空或 auto 取默认值。"""

        from core.sympify import sympify

        text = text.strip()
        if not text or text.lower() == "auto":
            return None if auto else default
        parts = [part.strip() for part in re.split(r"[,，]", text) if part.strip()]
        if len(parts) != 2:
            raise ValueError(tr("functions", "坐标范围格式应为：下限, 上限"))
        bounds = []
        for part in parts:
            try:
                value = sympify(part, self.main_window.fs)
            except Exception:
                value = ""
            if isinstance(value, str):
                raise ValueError(tr("functions", "无法计算范围端点：") + part)
            try:
                bounds.append(float(value))
            except Exception:
                raise ValueError(tr("functions", "无法计算范围端点：") + part)
        if bounds[0] >= bounds[1]:
            raise ValueError(tr("functions", "坐标范围下限必须小于上限"))
        return tuple(bounds)

    def draw_view_angles(self):
        """当前 3D 画布的视角 (elev, azim)，无 3D 坐标轴时返回 None。"""

        if self.draw_canvas is None:
            return None
        try:
            for ax in self.draw_canvas.figure.axes:
                if hasattr(ax, "elev") and hasattr(ax, "azim"):
                    return (ax.elev, ax.azim)
        except Exception:
            pass
        return None

    def replace_draw_canvas(self, fig, angles = None):
        """用新图窗替换旧画布，并在 3D 情况下沿用旧视角。"""

        if angles is not None:
            for ax in fig.axes:
                if hasattr(ax, "view_init"):
                    try:
                        ax.view_init(elev = angles[0], azim = angles[1])
                    except Exception:
                        pass
        self.clear_draw()
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
        from infra.render import attach_plot_toolbar
        self.draw_canvas = FigureCanvas(fig)
        self.draw_toolbar = attach_plot_toolbar(self.draw_layout, self.draw_canvas, self,
                                                wheel_zoom = self.draw_mode.currentIndex() != 1)
        self.draw_layout.addWidget(self.draw_canvas)

    def save_draw_image(self, *_args):
        """把当前绘图区的图窗另存为图片文件。"""

        if self.draw_canvas is None:
            self.set_status(self.draw_status, tr("functions", "尚未绘制图像"), True)
            return
        path, _selected = QFileDialog.getSaveFileName(
            self, tr("functions", "另存为图片"), "plot.png",
            "PNG (*.png);;PDF (*.pdf);;SVG (*.svg)")
        if not path:
            return
        try:
            self.draw_canvas.figure.savefig(path, bbox_inches = "tight")
            self.set_status(self.draw_status, tr("functions", "图片已保存：") + path)
        except Exception as e:
            self.set_status(self.draw_status, tr("functions", "保存图片失败：") + str(e), True)

    def set_theme(self, theme):
        """主题切换后按新配色重绘上次的图表，并刷新状态提示配色。"""

        for label in (self.def_status, self.calc_status, self.draw_status):
            if not label.isHidden():
                color = self.error_color().name()
                label.setStyleSheet("color: {};".format(color) if label.styleSheet() else "")
        if self.draw_canvas is not None:
            try:
                self.draw_objects(silent = True)
            except Exception:
                pass

    # ========== 计算区 ==========

    def update_calc_input(self, idx, is_temp = True):
        """切换计算区类型并重建输入表。"""

        # 1. 缓存当前类型的输入
        if is_temp:
            self.calc_table.read()
        self.set_status(self.calc_status, "")
        self.remember_type("calc", idx, len(CALC_FUNCTION_NAMES))

        # 2. 切换类型并重建表格
        self.calc_table.fill(idx, reset = True)
        self.type_order_timer.start()

    def clear_calc_input(self):
        """清空计算区输入表。"""

        # 1. 丢弃当前类型的缓存
        self.calc_table.reset()
        self.set_status(self.calc_status, "")

        # 2. 重建表格并写入默认值
        clear_table(self.calc_input)
        self.calc_table.fill()

    def click_calc_calc(self):
        """按计算类型执行运算并渲染结果。"""

        from core.sympify import sympify
        from sympy import Eq, Rel, latex

        # 1. 提取输入的数据
        inputs = [get_cell_text(self.calc_input, i) for i in range(self.calc_input.rowCount())]

        # 2. 检查数据是否完整
        if self.calc_table.report_empty():
            return
        self.set_status(self.calc_status, "")
        inputs = [value.strip() for value in inputs]

        try:
            # 3. 根据计算类型执行运算
            as_latex, output = False, None
            if self.calc_table.index in CALC_GEO_INDEX:
                result = self.compute_geometry_result(inputs)
            elif self.calc_table.index == CALC_TRIANGLE_INDEX:
                result, output = self.solve_triangle(inputs)
                as_latex = True
            elif self.calc_table.index == CALC_TRANSFORM_INDEX:
                result = self.transform_algebra(inputs)
            elif self.calc_table.index == 0:
                result, as_latex, output = self.compute_algebra(inputs)
            elif self.calc_table.index == 1:
                from core.algebra import derivative
                result = derivative(inputs[0], inputs[1], inputs[2], "", self.fs)
            elif self.calc_table.index == 2:
                from core.algebra import integral
                result = integral(inputs[0], inputs[1], self.fs)
            elif self.calc_table.index == 3:
                from core.algebra import solve_fangcheng
                result = solve_fangcheng(Eq(sympify(inputs[0], self.fs), sympify(inputs[1], self.fs)),
                                         inputs[2], inputs[3], self.fs)
            elif self.calc_table.index == 4:
                from core.algebra import solve_budengshi
                result = solve_budengshi(Rel(sympify(inputs[0], self.fs), sympify(inputs[2], self.fs), inputs[1]),
                                         inputs[3], inputs[4], self.fs)
            else:
                result = self.solve_group(inputs)

            # 4. 渲染结果至预览框
            text = result if as_latex else latex(result)
            if self.calc_table.index == 5:
                text = text.replace(':', "=")
            setGraphicsView("", text, self.calc_preview)
            output_text = output if output is not None else (text if as_latex else str(result))
            self.calc_output.setText(output_text)
            self.calc_value = None if as_latex else result

            # 5. 记录最近结果并执行「保存为」
            self.add_history_entry(self.make_history_entry(inputs, as_latex, output_text, text))
            self.save_calc_result()
            self.schedule_draw_redraw()

        # 6. 错误处理
        except Exception as e:
            self.calc_value = None
            self.set_status(self.calc_status, str(e), True)
            self.calc_output.setText(str(e))

    def make_history_entry(self, inputs, as_latex, output_text, latex_text):
        """组装一条最近结果记录：类型、输入摘要、LaTeX 与纯文本结果及结果对象。"""

        return {
            "kind": CALC_FUNCTION_NAMES[self.calc_table.index],
            "summary": "，".join(inputs),
            "latex": latex_text,
            "text": output_text,
            "value": None if as_latex else self.calc_value,
        }

    def add_history_entry(self, entry):
        """写入最近结果列表（去重、置顶、限制条数）并刷新列表显示。"""

        key = (entry["kind"], entry["summary"], entry["text"])
        self.calc_history = [item for item in self.calc_history
                             if (item["kind"], item["summary"], item["text"]) != key]
        self.calc_history.insert(0, entry)
        del self.calc_history[RECENT_RESULT_LIMIT:]
        self.refresh_recent_list()

    def refresh_recent_list(self):
        """重建最近结果列表：无记录时显示禁用占位行。"""

        self.calc_recent.blockSignals(True)
        self.calc_recent.clear()
        if not self.calc_history:
            placeholder = QListWidgetItem(tr("functions", "（暂无最近结果）"))
            placeholder.setFlags(Qt.ItemFlag.NoItemFlags)
            self.calc_recent.addItem(placeholder)
        for entry in self.calc_history:
            text = "[{}] {} → {}".format(tr("functions", entry["kind"]),
                                         clip_text(entry["summary"], 18),
                                         clip_text(entry["text"], 26))
            item = QListWidgetItem(clip_text(text, 72))
            item.setToolTip("{}\n{}".format(entry["summary"], entry["text"]))
            self.calc_recent.addItem(item)
        self.calc_recent.blockSignals(False)

    def history_entry(self, item):
        """列表项对应的最近结果记录，占位行或越界时返回 None。"""

        index = self.calc_recent.row(item)
        if index < 0 or index >= len(self.calc_history):
            return None
        return self.calc_history[index]

    def click_recent_item(self, item):
        """单击最近结果：回填预览、输出框与当前结果对象。"""

        entry = self.history_entry(item)
        if entry is None:
            return
        try:
            setGraphicsView("", entry["latex"], self.calc_preview)
        except Exception:
            pass
        self.calc_output.setText(entry["text"])
        self.calc_value = entry["value"]

    def use_recent_item(self, item):
        """双击最近结果：结果可还原为单个表达式时回填到计算区输入表。"""

        entry = self.history_entry(item)
        if entry is None:
            return
        candidates = result_candidates(entry["value"])
        if not candidates:
            self.set_status(self.calc_status, tr("functions", "该结果不是表达式，无法回填"), True)
            return
        if len(candidates) > 1:
            self.set_status(self.calc_status, tr("functions", "该结果包含多个分量，请右键选择分量"), True)
            return
        self.fill_calc_expression(str(candidates[0][1]))
        self.set_status(self.calc_status, tr("functions", "已回填为输入"))

    def fill_calc_expression(self, text):
        """把一条表达式文本填回「计算」类型的 Sympy 引擎输入表。"""

        self.switch_calc_type(0)
        self.calc_table.key = (CALC_ENGINE_NAMES[2],)
        self.calc_table.cache.setdefault(0, {})[self.calc_table.key] = [CALC_ENGINE_NAMES[2], text]
        self.calc_table.fill(reset = True)

    def show_recent_menu(self, pos):
        """最近结果右键菜单：复制、存入缓存区、存为函数、送入定义区。"""

        entry = self.history_entry(self.calc_recent.itemAt(pos))
        if entry is None:
            return
        candidates = result_candidates(entry["value"])
        menu = QMenu(self.calc_recent)
        act_latex = menu.addAction(tr("functions", "复制 LaTeX"))
        act_text = menu.addAction(tr("functions", "复制文本"))
        act_cache = menu.addAction(tr("functions", "存入缓存区"))
        menu.addSeparator()
        choices = {}
        self.add_candidate_actions(menu, tr("functions", "存为函数"), "func", candidates, choices)
        self.add_candidate_actions(menu, tr("functions", "送入定义区"), "def", candidates, choices)
        chosen = menu.exec(self.calc_recent.viewport().mapToGlobal(pos))
        if chosen is None:
            return
        if chosen is act_latex:
            QApplication.clipboard().setText(entry["latex"])
            self.set_status(self.calc_status, tr("functions", "已复制"))
        elif chosen is act_text:
            QApplication.clipboard().setText(entry["text"])
            self.set_status(self.calc_status, tr("functions", "已复制"))
        elif chosen is act_cache:
            lineedit = QLineEdit()
            lineedit.setText(entry["text"])
            self.main_window._on_insert_cache(lineedit)
            lineedit.deleteLater()
            self.set_status(self.calc_status, tr("functions", "已存入缓存区"))
        elif id(chosen) in choices:
            kind, expr = choices[id(chosen)]
            if kind == "func":
                self.save_history_expression(expr)
            else:
                self.load_into_def(expr)

    def add_candidate_actions(self, menu, title, kind, candidates, choices):
        """把可保存的表达式分量挂到菜单：单个直接成项，多个收进子菜单。"""

        if not candidates:
            action = menu.addAction(title)
            action.setEnabled(False)
            return
        if len(candidates) == 1:
            action = menu.addAction(title)
            choices[id(action)] = (kind, candidates[0][1])
            return
        submenu = menu.addMenu(title)
        for label, expr in candidates[:20]:
            text = "{} = {}".format(label, expr) if label else str(expr)
            action = submenu.addAction(clip_text(text, 40))
            choices[id(action)] = (kind, expr)

    def free_function_name(self):
        """函数表下一个可用的默认名称。"""

        base = "f"
        if base not in self.fs:
            return base
        number = 2
        while base + str(number) in self.fs:
            number += 1
        return base + str(number)

    def save_history_expression(self, expr):
        """把从最近结果中选出的表达式存为自定义函数。"""

        name = self.free_function_name()
        symbols = sorted(expr.free_symbols, key = str)
        var = str(symbols[0]) if symbols else "x"
        self.fs[name] = [name, str(expr), "Reals", var]
        self.update_def_objs()
        self.refresh_objects()
        self.set_status(self.calc_status, tr("functions", "已保存：") + name)
        self.schedule_draw_redraw()

    def load_into_def(self, expr):
        """把从最近结果中选出的表达式送入定义区，预填为函数定义。"""

        symbols = sorted(expr.free_symbols, key = str)
        var = str(symbols[0]) if symbols else "x"
        self.def_table.read()
        self.def_type.blockSignals(True)
        self.def_type.setCurrentIndex(0)
        self.def_type.blockSignals(False)
        self.def_table.keys[self.def_table.index] = self.def_table.key
        self.def_table.index = 0
        self.def_table.key = self.def_table.initial_key()
        self.def_table.cache.setdefault(0, {})[self.def_table.key] = [
            self.free_function_name(), str(expr), "Reals", var
        ]
        self.def_table.fill(reset = True, blank_name = False)
        self.set_def_editing(False)
        self.set_status(self.def_status, tr("functions", "已送入定义区"))
        self.set_status(self.calc_status, "")

    def save_calc_result(self):
        """把刚算出的结果按「保存为」栏中的名称存为自定义函数。

        名称栏为空表示本次不打算保存，静默跳过；结果可能来自解集或元组等
        结构，仅在可提取出唯一表达式分量时保存，多分量时提示从最近结果选取。
        """

        # 1. 未填名称则不处理
        name = self.calc_result.text().strip()
        if not name:
            return

        # 2. 结果无法提取表达式分量
        candidates = result_candidates(self.calc_value)
        if not candidates:
            self.set_status(self.calc_status, tr("functions", "该结果不是表达式，无法保存为函数"), True)
            return

        # 3. 分量不唯一时保留输入并提示
        if len(candidates) > 1:
            self.set_status(self.calc_status, tr("functions", "该结果包含多个分量，请右键选择分量"), True)
            return

        # 4. 名称已被占用
        if name in self.fs:
            self.set_status(self.calc_status, tr("functions", "名称已存在，请更换：") + name, True)
            return

        # 5. 以结果的自由符号（缺省 x）作为自变量存入函数表
        expr = candidates[0][1]
        symbols = sorted(expr.free_symbols, key = str)
        var = str(symbols[0]) if symbols else "x"
        self.fs[name] = [name, str(expr), "Reals", var]

        # 6. 同步定义区各处列表
        self.update_def_objs()
        self.refresh_objects()
        self.calc_result.clear()

    def compute_algebra(self, inputs):
        """按所选计算引擎计算代数式。

        返回 (结果, 结果是否已是 LaTeX, 输出框文本或 None)。
        Mpmath 的结果对象离开 workdps 后 str() 会退回默认精度，故输出文本在
        精度上下文内取出，与「计算」标签页一致。
        """

        from core.sympify import sympify
        from sympy import latex, radsimp
        engine, expr = inputs[0], inputs[1]

        if engine == CALC_ENGINE_NAMES[0]:
            import sys
            sys.set_int_max_str_digits(0)
            return eval(expr), False, None

        if engine == CALC_ENGINE_NAMES[1]:
            import mpmath as mp
            from mpmath import (sin, cos, tan, cot, sec, csc, sinh, cosh, tanh, coth,
                                sech, csch, exp, log, ln, sqrt, root, pi, e, phi)
            with mp.workdps(int_value(inputs[2], 16)):
                result = eval(expr)
                text = str(result)
            return result, False, text

        if engine == CALC_ENGINE_NAMES[2]:
            import sys
            sys.set_int_max_str_digits(0)
            return radsimp(sympify(expr, self.fs, is_simplify = True)), False, None

        code = latex(sympify(expr, fs = {}))
        return code, True, code

    def transform_algebra(self, inputs):
        """按所选变形方法变形代数式。"""

        from core.algebra import simplifies
        method = TRANSFORM_NAMES.index(inputs[0])
        zhuyuan = inputs[2] if len(inputs) > 2 else None
        huanyuan = inputs[3] if len(inputs) > 3 else None
        huanyuanshi = inputs[4] if len(inputs) > 4 else None
        return simplifies(inputs[1], method, zhuyuan, huanyuan, huanyuanshi, self.fs)

    def solve_triangle(self, inputs):
        """解三角形：返回 (LaTeX 结果, 输出文本)。

        inputs 每两个元素是一组「条件类型 + 条件值」，与「解三角形」标签页一致。
        """

        from core.algebra import solve_sanjiaoxing
        from core.sympify import sympify
        from sympy import latex

        # 1. 解析三组条件
        angles, sides = {}, {}
        for i in range(0, len(inputs) - 1, 2):
            index = TRIANGLE_PARTS.index(inputs[i])
            text = inputs[i + 1].strip()
            if index == 0 or not text:
                continue
            try:
                value = sympify(text, self.fs)
            except Exception:
                raise ValueError(tr("functions", "条件值格式错误"))
            # core.sympify 解析失败时返回字符串而非抛异常，需另行判断
            if isinstance(value, str):
                raise ValueError(tr("functions", "条件值格式错误"))
            key = TRIANGLE_KEYS[index]
            (angles if key.isupper() else sides)[key] = value
        if len(angles) + len(sides) != 3:
            raise ValueError(tr("functions", "请填入恰好3个有效且不重复的条件"))

        # 2. 求解
        result = solve_sanjiaoxing(angles, sides, self.fs)
        if not result:
            raise ValueError(tr("functions", "无解"))
        if isinstance(result, str):
            raise ValueError(result)

        # 3. 多解时逐条编号，结果与「解三角形」标签页排版一致
        lines, flat = [], []
        for i, (res_angles, res_sides) in enumerate(result):
            parts = ["{} = {}".format(k, latex(v)) for k, v in res_angles.items()]
            parts += ["{} = {}".format(k, latex(v)) for k, v in res_sides.items()]
            prefix = r"\text{" + tr("functions", "解") + "}" + str(i + 1) + r":\ " if len(result) > 1 else ""
            lines.append(prefix + r",\ ".join(parts))
            flat.append(" | ".join("{} = {}".format(k, v)
                                   for k, v in list(res_angles.items()) + list(res_sides.items())))
        return r" \\ ".join(lines), "  ||  ".join(flat)

    def compute_geometry_result(self, inputs):
        """按当前「对象类型 + 计算方式」对已定义几何对象执行运算。"""

        dim = CALC_GEO_INDEX[self.calc_table.index]
        obj_type, op_title = inputs[0], inputs[1]
        params = op_params(dim, obj_type, op_title)
        args = resolve_args(params, inputs[2:], self.geo_lookup(dim))
        return compute_geometry(dim, obj_type, op_title, args, self.fs)

    def solve_group(self, inputs):
        """求解方程组 / 不等式组（数量 + 求解变量 + 每项的左右式）。"""

        count = int_value(inputs[0])
        from core.algebra import solve_fangchengzu, solve_budengshizu
        from core.sympify import sympify
        from sympy import Eq, Rel, Symbol
        try:
            if self.calc_table.index == 5:
                equations = [Eq(sympify(inputs[2 + 2 * i], self.fs), sympify(inputs[3 + 2 * i], self.fs))
                             for i in range(count)]
                return solve_fangchengzu(equations, [Symbol(v.strip()) for v in inputs[1].split(',')], self.fs)
            relations = [Rel(sympify(inputs[2 + 3 * i], self.fs), sympify(inputs[4 + 3 * i], self.fs),
                             inputs[3 + 3 * i]) for i in range(count)]
            return solve_budengshizu(relations, Symbol(inputs[1].strip()), self.fs) \
                or tr("functions", "无解")
        except Exception:
            return tr("functions", "无解")


from ui.pages.functions.dispatch import (
    build_geometry,
    compute_geometry,
    describe,
    op_params,
    resolve_args,
    result_candidates,
)
from ui.pages.functions.specs import (
    AREA_WEIGHTS,
    CALC_ENGINE_NAMES,
    CALC_FUNCTION_NAMES,
    CALC_GEO_INDEX,
    CALC_TRANSFORM_INDEX,
    CALC_TRIANGLE_INDEX,
    CATEGORY_ROLE,
    DEF_TYPE_NAMES,
    DRAW_FUNC_INDEX,
    DRAW_MODE_NAMES,
    GEOMETRY,
    NAME_PREFIX,
    OPS,
    QUANTITY,
    RECENT_RESULT_LIMIT,
    RECENT_TYPE_LIMIT,
    ROLE_CATEGORY,
    SELECT,
    TRANSFORM_NAMES,
    TRIANGLE_KEYS,
    TRIANGLE_PARTS,
    VALUE,
    _Spec,
    calc_rows,
    expand_rows,
    geometry_op_rows,
    geometry_rows,
    group_rows,
    tr,
    transform_rows,
    triangle_rows,
)
from ui.pages.functions.table import (
    _InputTable,
    _SplitterHandleFilter,
    _TypeCombo,
    clear_table,
    clip_text,
    field_text,
    get_cell_text,
    int_value,
    source_text,
)
