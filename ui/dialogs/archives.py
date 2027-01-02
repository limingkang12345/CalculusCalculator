import os
import time

from PySide6.QtCore import Qt, QCoreApplication
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox,
                               QFileDialog, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QRadioButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from infra.archives import (archive_dir, archive_path, list_archives,
                            validate_archive_name)
from infra.paths import data_dir


def _t(text):
    return QCoreApplication.translate("archives", text)


def _filters():
    return QCoreApplication.translate(
        "archives", "CalculusCalculator 存档 (*.cca);;JSON 文件 (*.json)")


def ask_yes_no_cancel(parent, title, text, yes_label, no_label, cancel_label):
    """三按钮询问框：返回 'yes' / 'no' / 'cancel'（关闭窗口视为取消）。"""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setText(text)
    yes = box.addButton(yes_label, QMessageBox.ButtonRole.YesRole)
    no = box.addButton(no_label, QMessageBox.ButtonRole.NoRole)
    cancel = box.addButton(cancel_label, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes)
    box.setEscapeButton(cancel)
    box.exec()
    clicked = box.clickedButton()
    if clicked is yes:
        return "yes"
    if clicked is no:
        return "no"
    return "cancel"


def ask_confirm(parent, title, text, ok_label, cancel_label):
    """二按钮确认框：点击 ok_label 返回 True。"""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setText(text)
    ok = box.addButton(ok_label, QMessageBox.ButtonRole.AcceptRole)
    cancel = box.addButton(cancel_label, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(ok)
    box.setEscapeButton(cancel)
    box.exec()
    return box.clickedButton() is ok


def _name_error(reason):
    """把存档名校验的原因代码翻译成提示文本。"""
    if reason == "empty":
        return _t("请输入存档名。")
    if reason == "long":
        return _t("存档名过长，请控制在 60 个字符以内。")
    return _t("存档名不能包含斜杠、冒号、星号、问号、双引号、尖括号或竖线。")


class SaveArchiveDialog(QDialog):
    """保存为：写进软件数据目录（填存档名），或选择自定义位置。"""

    def __init__(self, parent=None, default_name="Project"):
        super().__init__(parent)
        self.setWindowTitle(_t("保存存档"))
        self.resize(560, 320)
        self._target = ""
        self._custom_path = ""

        layout = QVBoxLayout(self)

        self.data_radio = QRadioButton(_t("保存到软件数据目录"))
        self.data_radio.setChecked(True)
        layout.addWidget(self.data_radio)

        self.data_group = QWidget(self)
        data_layout = QVBoxLayout(self.data_group)
        name_row = QHBoxLayout()
        self.name_label = QLabel(_t("存档名"))
        self.name_edit = QLineEdit(default_name)
        self.name_edit.setPlaceholderText(_t("例如：圆锥曲线期中复习"))
        name_row.addWidget(self.name_label)
        name_row.addWidget(self.name_edit, 1)
        data_layout.addLayout(name_row)
        self.dir_label = QLabel(_t("位置：{path}").format(path=archive_dir()))
        self.dir_label.setObjectName("archivePath")
        self.dir_label.setWordWrap(True)
        data_layout.addWidget(self.dir_label)
        layout.addWidget(self.data_group)

        self.custom_radio = QRadioButton(_t("保存到自定义位置"))
        layout.addWidget(self.custom_radio)

        self.custom_group = QWidget(self)
        custom_layout = QHBoxLayout(self.custom_group)
        self.custom_label = QLabel(_t("未选择文件"))
        self.custom_label.setWordWrap(True)
        custom_layout.addWidget(self.custom_label, 1)
        self.browse_button = QPushButton(_t("浏览…"))
        custom_layout.addWidget(self.browse_button)
        layout.addWidget(self.custom_group)

        layout.addStretch(1)

        buttons = QDialogButtonBox(self)
        self.save_button = buttons.addButton(_t("保存"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.cancel_button = buttons.addButton(_t("取消"), QDialogButtonBox.ButtonRole.RejectRole)
        self.save_button.setDefault(True)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.data_radio.toggled.connect(self._sync_mode)
        self.custom_radio.toggled.connect(self._sync_mode)
        self.browse_button.clicked.connect(self._choose_custom)
        self._sync_mode()

    def _sync_mode(self, *_args):
        data_mode = self.data_radio.isChecked()
        self.data_group.setEnabled(data_mode)
        self.custom_group.setEnabled(not data_mode)
        if data_mode:
            self.name_edit.setFocus()

    def _choose_custom(self):
        suggested = (self.name_edit.text().strip() or "Project") + ".cca"
        path, _selected = QFileDialog.getSaveFileName(
            self, _t("保存存档"),
            os.path.join(os.path.expanduser("~"), suggested), _filters())
        if not path:
            return
        if not path.lower().endswith((".cca", ".json")):
            path += ".cca"
        self.custom_path = path
        self.custom_label.setText(path)

    @property
    def custom_path(self):
        return self._custom_path

    @custom_path.setter
    def custom_path(self, path):
        self._custom_path = path or ""

    def resolve_target(self):
        """按当前选择算出目标路径；数据目录模式下名称非法时返回 None。"""
        if self.custom_radio.isChecked():
            return self._custom_path or None
        ok, _reason = validate_archive_name(self.name_edit.text())
        if not ok:
            return None
        return archive_path(self.name_edit.text())

    def _on_accept(self):
        if self.custom_radio.isChecked():
            if not self._custom_path:
                self._choose_custom()
            if not self._custom_path:
                return
            self._target = self._custom_path
            self.accept()
            return

        ok, reason = validate_archive_name(self.name_edit.text())
        if not ok:
            QMessageBox.warning(self, _t("保存存档"), _name_error(reason))
            self.name_edit.setFocus()
            return
        path = archive_path(self.name_edit.text())
        if not path:
            QMessageBox.warning(self, _t("保存存档"), _name_error("empty"))
            self.name_edit.setFocus()
            return
        if os.path.exists(path) and not ask_confirm(
                self, _t("保存存档"),
                _t("「{name}」已存在，是否覆盖？").format(name=os.path.basename(path)),
                _t("覆盖"), _t("取消")):
            return
        self._target = path
        self.accept()

    def target_path(self):
        return self._target


class OpenArchiveDialog(QDialog):
    """打开：从软件数据目录的存档列表中挑一个，或改用文件对话框。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_t("打开存档"))
        self.resize(700, 430)
        self._target = ""
        self._rows = []

        layout = QVBoxLayout(self)
        hint = QLabel(_t("数据目录：{path}").format(path=archive_dir()))
        hint.setObjectName("archivePath")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.table = QTableWidget(0, 4, self)
        self.table.setHorizontalHeaderLabels(
            [_t("存档名"), _t("保存时间"), _t("版本号"), _t("状态")])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2, 3):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table, 1)

        self.empty_label = QLabel(_t("数据目录中暂无存档"))
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_label)

        row = QHBoxLayout()
        self.browse_button = QPushButton(_t("从文件选择…"))
        self.cancel_button = QPushButton(_t("取消"))
        self.open_button = QPushButton(_t("打开"))
        self.open_button.setDefault(True)
        row.addWidget(self.browse_button)
        row.addStretch(1)
        row.addWidget(self.cancel_button)
        row.addWidget(self.open_button)
        layout.addLayout(row)

        self.open_button.clicked.connect(self._open_selected)
        self.cancel_button.clicked.connect(self.reject)
        self.browse_button.clicked.connect(self._browse)
        self.table.itemDoubleClicked.connect(lambda _item: self._open_selected())
        self.reload()

    def reload(self):
        """重新扫描数据目录并填充列表（按修改时间倒序）。"""
        self._rows = list_archives()
        self.table.setRowCount(len(self._rows))
        for row, info in enumerate(self._rows):
            self.table.setItem(row, 0, QTableWidgetItem(info["name"]))
            self.table.setItem(row, 1, QTableWidgetItem(_format_time(info)))
            version = QTableWidgetItem(info["version"] or "—")
            if not info["version"] and not info["broken"]:
                version.setToolTip(_t("旧版本存档未记录版本号"))
            self.table.setItem(row, 2, version)
            self.table.setItem(row, 3, QTableWidgetItem(_status_text(info)))
            if info["broken"]:
                for column in range(4):
                    self.table.item(row, column).setToolTip(
                        _t("该存档已损坏，无法读取。"))
        has_rows = bool(self._rows)
        self.table.setVisible(has_rows)
        self.empty_label.setVisible(not has_rows)
        if has_rows:
            self.table.selectRow(0)

    def _selected_info(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._rows):
            return None
        return self._rows[row]

    def _open_selected(self):
        info = self._selected_info()
        if info is None:
            return
        if info["broken"]:
            QMessageBox.warning(self, _t("打开存档"), _t("该存档已损坏，无法读取。"))
            return
        self._target = info["path"]
        self.accept()

    def _browse(self):
        path, _selected = QFileDialog.getOpenFileName(
            self, _t("打开存档"), data_dir(), _filters())
        if not path:
            return
        self._target = path
        self.accept()

    def target_path(self):
        return self._target


def _format_time(info):
    """保存时间优先用存档内记录的 saved_at，旧存档回退到文件修改时间。"""
    if info.get("saved_at"):
        return info["saved_at"]
    mtime = info.get("mtime") or 0
    if mtime <= 0:
        return "—"
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime))


def _status_text(info):
    if info.get("broken"):
        return _t("损坏")
    if not info.get("version"):
        return _t("旧版本")
    return _t("正常")
