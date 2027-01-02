"""多语言翻译：QTranslator 的安装/卸载、.qm 定位与语言选择持久化。"""

import os

from PySide6.QtCore import QTranslator, QCoreApplication

from infra.paths import qm_dir
from infra.settings import _read_settings, _write_settings

_translator = None
_current = "zh_CN"


def current_language():
    """返回当前语言代码（如 'zh_CN' / 'en_US'）。"""
    return _current


def apply_language(lang):
    """安装或卸载翻译器。

    lang 为 None / '' / 'zh_CN' 时卸载翻译器（使用源语言）；
    其它值（如 'en_US'）时加载对应 .qm 并安装。
    """
    global _translator, _current
    _current = lang or "zh_CN"

    app = QCoreApplication.instance()
    if app is None:
        return

    if _translator is not None:
        app.removeTranslator(_translator)
        _translator.deleteLater()
        _translator = None

    if _current in ("zh_CN", "zh", ""):
        return

    qm = os.path.join(qm_dir(), _current + ".qm")
    if not os.path.exists(qm):
        return

    tr = QTranslator()
    if tr.load(qm):
        app.installTranslator(tr)
        _translator = tr


def load_saved_language():
    """从持久化文件读取上次选择的语言，默认 'zh_CN'。"""
    return _read_settings().get("language", "zh_CN")


def save_language(lang):
    """将语言选择写入持久化文件（合并历史设置，避免覆盖主题等其它项）。"""
    global _current
    _current = lang or "zh_CN"
    data = _read_settings()
    data["language"] = _current
    _write_settings(data)
