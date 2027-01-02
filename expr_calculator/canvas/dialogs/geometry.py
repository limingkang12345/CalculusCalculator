"""几何量计算对话框。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
import sympy

from expr_calculator.expr_tree import Point, from_sympy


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


from expr_calculator.canvas.dialogs.expression import _wire_line_edits
from expr_calculator.canvas.dialogs.objects import (
    GEOMETRY_TYPES,
    _curve_expression,
    _intersections,
    _line_expression,
    _point_line_distance,
    _triangle_area,
)
from expr_calculator.canvas.dialogs.solve import _parse_point_text
from expr_calculator.canvas.theme import _qss
from expr_calculator.canvas.tokens import _t
