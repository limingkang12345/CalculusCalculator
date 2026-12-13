from ui.ui_shezhi import *
from PySide6.QtWidgets import QWidget, QMessageBox
from PySide6.QtCore import Qt
from core.settings import (
    current_language, current_theme, clear_settings_file,
    SAVE_FILTER_KEYS, default_save_filters, save_save_filters,
)


class Shezhi(QWidget, Ui_shezhi):
    def __init__(self, parent, fs):
        super(Shezhi, self).__init__(parent)
        del fs  # 设置页不直接使用共享 fs
        self.setupUi(self)
        self.main_window = parent
        # 根据当前语言预选单选按钮，避免每次打开都回到默认
        if current_language() == "en_US":
            self.shezhi_yingwen.setChecked(True)
        else:
            self.shezhi_zhongwen.setChecked(True)
        # 根据当前主题预选单选按钮（默认浅色）
        if current_theme() == "dark":
            self.shezhi_shense.setChecked(True)
        else:
            self.shezhi_qianse.setChecked(True)
        # 恢复上次存档过滤设置（首次使用时所有项全勾选）
        saved = getattr(self.main_window, 'save_filters', None)
        self._apply_saved_filters(saved if isinstance(saved, dict) else default_save_filters())
        self.shezhi_yingyong.clicked.connect(self.on_apply)
        self.shezhi_qingchu.clicked.connect(self.on_clear_settings)

    def _apply_saved_filters(self, saved):
        """将已保存的过滤设置还原到 QListWidget 的勾选状态。"""
        for index in range(self.shezhi_cundang.count()):
            key = SAVE_FILTER_KEYS[index] if index < len(SAVE_FILTER_KEYS) else None
            checked = key is None or saved.get(key, True)
            self.shezhi_cundang.item(index).setCheckState(
                Qt.Checked if checked else Qt.Unchecked)

    def on_apply(self):
        # 语言切换
        lang = "en_US" if self.shezhi_yingwen.isChecked() else "zh_CN"
        # 主题切换
        theme = "dark" if self.shezhi_shense.isChecked() else "light"
        if self.main_window is not None:
            if hasattr(self.main_window, "change_language"):
                self.main_window.change_language(lang)
            if theme == "dark":
                self.main_window.dark()
            else:
                self.main_window.light()
        from core.settings import save_theme
        save_theme(theme)

        # 存档设置：将勾选状态写入 MainWindow.save_filters，
        # 供 saves.py 存档/读档时决定哪些数据类别生效，并持久化到设置文件
        def _checked(index):
            it = self.shezhi_cundang.item(index)
            return it is None or it.checkState() == Qt.Checked

        filters = {key: _checked(index) for index, key in enumerate(SAVE_FILTER_KEYS)}
        if self.main_window is not None:
            self.main_window.save_filters = filters
        save_save_filters(filters)

    def on_clear_settings(self):
        """清除设置文件：先警告，再二次确认；确认后删除文件并恢复默认界面。"""
        _t = lambda zh, en: en if (current_language() or "").startswith("en") else zh

        # 第一次：破坏性操作警告
        first = QMessageBox.warning(
            self,
            _t("清除设置文件", "Clear Settings File"),
            _t("此操作将删除设置文件（语言、主题、存档过滤等所有偏好），且无法撤销。\n确定要继续吗？",
               "This deletes the settings file (language, theme, save filters and all "
               "preferences). This cannot be undone.\nDo you want to continue?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if first != QMessageBox.StandardButton.Yes:
            return

        # 第二次：二次确认
        second = QMessageBox.question(
            self,
            _t("二次确认", "Confirm Again"),
            _t("再次确认：真的要清除所有设置并恢复默认吗？",
               "Confirm again: really clear all settings and restore defaults?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if second != QMessageBox.StandardButton.Yes:
            return

        # 先应用默认界面（语言 + 主题），这会因保存而重新写入设置文件
        if self.main_window is not None and hasattr(self.main_window, "change_language"):
            self.main_window.change_language("zh_CN")
            self.main_window.light()
        # 删除刚写入的设置文件，达到“清除”效果
        clear_settings_file()

        # 存档设置同时回到默认（全部勾选），避免内存里还留着旧的过滤条件
        defaults = default_save_filters()
        if self.main_window is not None:
            self.main_window.save_filters = defaults
        self._apply_saved_filters(defaults)

        # 同步本页单选按钮到默认（中文 / 浅色）
        self.shezhi_zhongwen.setChecked(True)
        self.shezhi_yingwen.setChecked(False)
        self.shezhi_shense.setChecked(False)
        self.shezhi_qianse.setChecked(True)

        QMessageBox.information(
            self,
            _t("完成", "Done"),
            _t("设置文件已清除，已恢复默认（重新启动程序以完全生效）。",
               "Settings cleared; defaults restored (restart the app to take full effect)."),
        )
