"""输入表引擎与单元格交互控件。"""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QBrush, QWheelEvent
from PySide6.QtWidgets import QApplication, QComboBox, QLineEdit, QSpinBox, QTableWidgetItem


class _CellClickFilter(QObject):
    """单元格控件的鼠标按下监听：把用户点击转换为一次回调。"""

    def __init__(self, widget, slot):
        super().__init__(widget)
        self._slot = slot
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.MouseButtonPress:
            obj.setFocus(Qt.MouseFocusReason)
            self._slot()
        return False


class _CellWheelFilter(QObject):
    """把单元格控件上的滚轮事件转交给所在表格。

    下拉框 / 数字框自身响应滚轮会改变取值，且会让单元格显示为聚焦状态；
    改为转发给表格视口，滚轮用于滚动表格，控件内容保持不变。
    """

    def __init__(self, widget, table):
        super().__init__(widget)
        self._viewport = table.viewport()
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() != QEvent.Type.Wheel:
            return False
        forwarded = QWheelEvent(event.position(), event.globalPosition(),
                                event.pixelDelta(), event.angleDelta(),
                                event.buttons(), event.modifiers(),
                                event.phase(), event.inverted())
        QApplication.sendEvent(self._viewport, forwarded)
        return True


class _CellReturnFilter(QObject):
    """下拉框 / 数字框上的回车监听：把回车转成一次提交回调。"""

    def __init__(self, widget, slot):
        super().__init__(widget)
        self._slot = slot
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._slot()
            return True
        return False


class _SplitterHandleFilter(QObject):
    """分割条把手的双击监听：恢复默认宽度比例。"""

    def __init__(self, parent, slot):
        super().__init__(parent)
        self._slot = slot

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.MouseButtonDblClick:
            self._slot()
            return True
        return False


def field_text(field):
    """取行定义的初始文本：下拉框取首项，其余取默认值。"""

    _title, default, role = field
    return default[0] if role == SELECT else str(default)


def attr_default(attr):
    """兼容旧二元组属性定义的默认值取值。"""

    value = attr[1]
    return value[0] if isinstance(value, list) else value


def int_value(text, default = 1):
    """把文本解析为整数，无法解析时取 default。"""

    try:
        return int(str(text).strip())
    except Exception:
        return int(default)


def clip_text(text, limit):
    """压缩空白并截断过长文本，超出时以省略号结尾。"""

    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[:max(limit - 1, 0)] + "…"


def source_text(source):
    """读取控件内容：下拉框返回其数据项（原文，与语言无关）。"""

    if isinstance(source, QComboBox):
        if source.isEditable():
            text = source.currentText()
            index = source.findText(text)
            if index >= 0:
                data = source.itemData(index)
                return text if data is None else str(data)
            return text
        data = source.currentData()
        return source.currentText() if data is None else str(data)
    if isinstance(source, QSpinBox):
        return str(source.value())
    if isinstance(source, QLineEdit):
        return source.text()
    if isinstance(source, QTableWidgetItem):
        return source.text()
    return ""


def get_cell_text(table, row, col = 0):
    """读取单元格文本：自定义控件优先，无控件时退回普通表格项。"""

    widget = table.cellWidget(row, col)
    return source_text(widget if widget is not None else table.item(row, col))


def set_widget_text(widget, text):
    """写入控件取值：下拉框按数据项匹配，缺失时补入选项，空值则不选中。"""

    if isinstance(widget, QComboBox):
        index = widget.findData(text)
        if index < 0 and text == "":
            widget.setCurrentIndex(-1)
            return
        if index < 0:
            widget.addItem(text, text)
            index = widget.count() - 1
        widget.setCurrentIndex(index)
    elif isinstance(widget, QSpinBox):
        widget.setValue(int_value(text, widget.minimum()))
    elif isinstance(widget, QLineEdit):
        widget.setText(text)


def connect_cell_clicked(widget, slot):
    """在用户点击单元格控件时回调 slot。"""

    widget.click_filter = _CellClickFilter(widget, slot)


def connect_cell_wheel(widget, table):
    """把单元格控件上的滚轮事件转交给表格，避免滚轮改变控件取值。"""

    widget.wheel_filter = _CellWheelFilter(widget, table)


def connect_cell_changed(widget, slot):
    """在单元格控件内容变化时回调 slot。"""

    if isinstance(widget, QComboBox):
        widget.currentIndexChanged.connect(slot)
    elif isinstance(widget, QSpinBox):
        widget.valueChanged.connect(slot)
    elif isinstance(widget, QLineEdit):
        widget.textChanged.connect(slot)


def clear_table(table):
    """清空表格中的普通项与单元格控件。"""

    for row in range(table.rowCount()):
        table.removeCellWidget(row, 0)
    table.clearContents()


class _TypeCombo(QComboBox):
    """类型下拉框：索引始终是类型下标，显示顺序按分组与最近使用重排。"""

    def spec_index(self, item_index = None):
        """真实项下标对应的类型下标；分隔项返回 -1。"""

        if item_index is None:
            item_index = super().currentIndex()
        data = self.itemData(item_index, Qt.ItemDataRole.UserRole)
        if data is None:
            return -1
        return int(data)

    def item_index_of(self, spec):
        """类型下标对应的真实项下标；不存在时返回 -1。"""

        if spec is None or spec < 0:
            return -1
        for i in range(self.count()):
            if self.itemData(i, Qt.ItemDataRole.UserRole) == spec:
                return i
        return -1

    def currentIndex(self):
        return self.spec_index()

    def setCurrentIndex(self, index):
        super().setCurrentIndex(self.item_index_of(index))

    def setItemText(self, index, text):
        return

    def populate(self, names, groups, recent):
        """按分组与最近使用重排选项并恢复当前选中项。"""

        current = self.currentIndex()
        group_order = []
        for group in groups:
            if group not in group_order:
                group_order.append(group)
        base = sorted(range(len(names)), key = lambda i: (group_order.index(groups[i]), i))
        order = []
        for spec in recent:
            if 0 <= spec < len(names) and spec not in order:
                order.append(spec)
        for spec in base:
            if spec not in order:
                order.append(spec)
        self.blockSignals(True)
        super().clear()
        previous = None
        for position, spec in enumerate(order):
            group = groups[spec]
            if position and group != previous:
                super().insertSeparator(self.count())
            super().addItem(names[spec], spec)
            previous = group
        target = current if self.item_index_of(current) >= 0 else 0
        super().setCurrentIndex(self.item_index_of(target))
        self.blockSignals(False)


class _InputTable:
    """输入表格控制器：定义区与计算区共用。

    按规格生成行控件、缓存各选择组合下的取值，并在下拉框 / 数量行变化时重建表格。
    """

    def __init__(self, page, table, specs, on_preview = None, on_return = None, status_label = None):
        self.page = page
        self.table = table
        self.specs = specs
        self.on_preview = on_preview
        self.on_return = on_return
        self.status_label = status_label
        self.invalid_row = -1
        self.index = 0
        self.cache = {}
        self.keys = {}
        self.key = ()

    def spec(self):
        return self.specs[self.index]

    def rows(self, values = None):
        """当前类型的行定义；values 为 None 时按默认组合生成。"""

        if values is None:
            values = self.values()
        return self.spec().rows(values)

    def values(self):
        """当前选择组合下的取值缓存，缺失时按该组合的默认值初始化。"""

        store = self.cache.setdefault(self.index, {})
        if self.key not in store:
            rows = self.spec().rows(self.seed_values(self.key))
            values = [field_text(field) for field in rows]
            # 下拉框行取当前所选组合（field_text 只给出首项）
            for pos, row in enumerate(self.spec().selects):
                if row < len(values):
                    values[row] = self.key[pos]
            if self.spec().name_default is not None:
                values[0] = self.spec().name_default(values)
            store[self.key] = values
        return store[self.key]

    def initial_key(self):
        """该类型的默认选择组合。"""

        rows = self.spec().rows(None)
        return tuple(field_text(rows[row]) for row in self.spec().selects)

    def seed_values(self, key):
        """按给定的选择组合生成一份取值模板（仅用于推导后续下拉框的选项）。"""

        values = [field_text(field) for field in self.spec().rows(None)]
        for pos, row in enumerate(self.spec().selects):
            if row < len(values):
                values[row] = key[pos]
        return values

    def current_key(self, changed_row):
        """由下拉框控件推导选择组合。

        改动行之前的下拉框沿用原值，改动行读控件取值，其后的下拉框则按新组合
        重新取首项（改动后其选项列表尚未重建，控件里仍是被替换掉的旧选项）。
        """

        spec = self.spec()
        key = list(self.key)
        for pos, row in enumerate(spec.selects):
            if row < changed_row:
                continue
            if row > changed_row:
                probe = spec.rows(self.seed_values(tuple(key)))
                key[pos] = field_text(probe[row])
                continue
            widget = self.table.cellWidget(row, 0)
            if isinstance(widget, QComboBox):
                key[pos] = source_text(widget)
        return tuple(key)

    def read(self):
        """把表格当前取值写回缓存（下拉框行的取值由组合键决定，不在此缓存）。"""

        values = self.values()
        selects = self.spec().selects
        for i in range(min(self.table.rowCount(), len(values))):
            if i not in selects:
                values[i] = get_cell_text(self.table, i)

    def fill(self, index = None, reset = False, keep_rows = 0, blank_name = False):
        """重建表格：重设行数与行标题，逐行生成控件并回填缓存取值。"""

        if index is not None:
            self.keys[self.index] = self.key
            self.index = index
            self.key = self.keys.get(index) or self.initial_key()
        if reset:
            clear_table(self.table)
        self.clear_invalid()

        spec = self.spec()
        values = self.values()
        rows = spec.rows(values)
        # 默认名称已被占用时留空，避免保存时静默覆盖已有对象
        if blank_name and values[0] in self.page.occupied_names(spec):
            values[0] = ""

        self.table.setRowCount(len(rows))
        self.table.setVerticalHeaderLabels([tr("functions", row[0]) for row in rows])

        for i, field in enumerate(rows):
            if i < keep_rows and self.table.cellWidget(i, 0) is not None:
                continue
            widget = self.page.make_cell_widget(field, spec)
            widget.setFixedHeight(self.table.rowHeight(i))
            set_widget_text(widget, values[i] if i < len(values) else field_text(field))
            self.table.setCellWidget(i, 0, widget)
            if self.on_preview is not None:
                connect_cell_clicked(widget, lambda w=widget: self.on_preview(w))
            if self.on_return is not None:
                if isinstance(widget, QLineEdit):
                    widget.returnPressed.connect(self.on_return)
                else:
                    widget.return_filter = _CellReturnFilter(widget, self.on_return)
            connect_cell_wheel(widget, self.table)
            connect_cell_changed(widget, lambda *_args, w=widget: self.on_changed(w))

    def reset(self):
        """丢弃当前选择组合下的取值缓存（选择组合本身保留）。"""

        self.cache.setdefault(self.index, {}).pop(self.key, None)

    def on_changed(self, widget):
        """单元格内容变化：下拉框切换组合，数量行改变行数，其余触发预览。"""

        spec = self.spec()
        rows = spec.rows(self.values())
        row = self.row_of(widget)
        if row < 0 or row >= len(rows):
            return
        self.clear_invalid()
        self.set_status("")

        if row in spec.selects:
            self.read()
            self.key = self.current_key(row)
            self.fill()
        elif rows[row][2] == QUANTITY:
            self.values()[row] = get_cell_text(self.table, row)
            self.resize(row)
            self.fill(keep_rows = row + 1)
        elif self.on_preview is not None:
            self.on_preview(widget)

    def resize(self, row):
        """按数量行的新取值调整其后的行缓存，保留已填内容。"""

        values = self.values()
        start = row + 1
        values[start:] = [get_cell_text(self.table, start + i)
                          for i in range(len(values) - start)]
        rows = self.spec().rows(values)
        values[start:] = values[start:][:len(rows) - start]
        while len(values) < len(rows):
            values.append(field_text(rows[len(values)]))

    def row_of(self, widget):
        """控件所在的行号，未找到时返回 -1。"""

        for row in range(self.table.rowCount()):
            if self.table.cellWidget(row, 0) is widget:
                return row
        return -1

    def empty_row(self):
        """首个取值为空的行号，全部已填时返回 -1。"""

        for row in range(self.table.rowCount()):
            if not get_cell_text(self.table, row).strip():
                return row
        return -1

    def row_title(self, row):
        """行标题文本。"""

        item = self.table.verticalHeaderItem(row)
        return item.text() if item is not None else ""

    def mark_invalid(self, row):
        """标红指定行的行标题。"""

        self.clear_invalid()
        if row < 0:
            return
        item = self.table.verticalHeaderItem(row)
        if item is not None:
            item.setData(Qt.ItemDataRole.ForegroundRole, QBrush(self.page.error_color()))
        self.invalid_row = row

    def clear_invalid(self):
        """清除行标题的标红状态。"""

        if self.invalid_row >= 0:
            item = self.table.verticalHeaderItem(self.invalid_row)
            if item is not None:
                item.setData(Qt.ItemDataRole.ForegroundRole, None)
        self.invalid_row = -1

    def focus_row(self, row):
        """把焦点移到指定行的单元格控件。"""

        self.table.scrollTo(self.table.model().index(row, 0))
        widget = self.table.cellWidget(row, 0)
        if widget is None:
            return
        widget.setFocus(Qt.FocusReason.OtherFocusReason)
        if isinstance(widget, QLineEdit):
            widget.selectAll()
        elif isinstance(widget, QComboBox) and widget.isEditable() and widget.lineEdit() is not None:
            widget.lineEdit().selectAll()

    def set_status(self, text, error = False):
        """在分区底部状态行显示提示。"""

        if self.status_label is not None:
            self.page.set_status(self.status_label, text, error)

    def report_empty(self):
        """存在空参数时标红该行、聚焦并给出提示，返回是否有空参数。"""

        row = self.empty_row()
        if row < 0:
            return False
        self.mark_invalid(row)
        self.set_status(tr("functions", "请填写：") + self.row_title(row), True)
        self.focus_row(row)
        return True


from ui.pages.functions.specs import QUANTITY, SELECT, tr
