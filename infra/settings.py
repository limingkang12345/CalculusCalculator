"""设置持久化：主题、界面尺寸、最近使用类型、存档过滤与版本记录。"""

import json
import os
import tempfile

from infra.paths import _settings_path

_theme = None

APP_VERSION = "2.3.2"

SAVE_FILTER_KEYS = (
    "fs", "eqs", "rels", "vs", "cache", "pjs", "ljs",
    "blockly", "expr", "texts", "combos", "views", "save_settings",
)


def _read_settings():
    """读取设置字典；文件不存在或损坏时返回 {}。"""
    p = _settings_path()
    try:
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def _write_settings(data):
    """把设置字典写入新路径（确保目录存在）。

    先写同目录临时文件再原子替换：写入中途崩溃或断电时原文件保持完整。
    """
    p = _settings_path()
    directory = os.path.dirname(p)
    try:
        os.makedirs(directory, exist_ok=True)
    except Exception:
        pass
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".settings-", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp_path, p)
        tmp_path = None
    except Exception:
        pass
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


def current_theme():
    """返回当前主题（'light' / 'dark'）。

    首次调用时才读取持久化值，使设置文件路径在 QApplication 就绪后再解析，
    避免模块导入时机过早导致路径缓存到错误位置。
    """
    global _theme
    if _theme is None:
        _theme = load_saved_theme()
    return _theme


def load_saved_theme():
    """从持久化文件读取上次选择的主题，默认 'light'（浅色）。"""
    return _read_settings().get("theme", "light")


def save_theme(theme):
    """将主题选择写入持久化文件（合并历史设置，避免覆盖语言等其它项）。"""
    global _theme
    _theme = theme or "light"
    data = _read_settings()
    data["theme"] = _theme
    _write_settings(data)


def load_area_sizes():
    """读取功能集成页三区宽度；无记录或格式不符时返回 None。"""
    sizes = _read_settings().get("area_sizes")
    if (isinstance(sizes, list) and len(sizes) == 3
            and all(isinstance(s, int) and not isinstance(s, bool) and s > 0 for s in sizes)):
        return list(sizes)
    return None


def save_area_sizes(sizes):
    """保存功能集成页三区宽度到持久化设置（合并历史设置）。"""
    data = _read_settings()
    data["area_sizes"] = [int(s) for s in sizes]
    _write_settings(data)


def load_recent_types(name):
    """读取功能集成页某下拉框最近用到的类型下标列表。"""
    data = _read_settings().get("recent_types")
    if not isinstance(data, dict):
        return []
    values = data.get(name)
    if not isinstance(values, list):
        return []
    return [v for v in values if isinstance(v, int) and not isinstance(v, bool)]


def save_recent_types(name, values):
    """保存功能集成页某下拉框最近用到的类型下标列表。"""
    data = _read_settings()
    recent = data.get("recent_types")
    if not isinstance(recent, dict):
        recent = {}
    recent[name] = [int(v) for v in values]
    data["recent_types"] = recent
    _write_settings(data)


def default_save_filters():
    """存档过滤设置的默认值：全部勾选（与设置页列表顺序一致）。"""
    return {key: True for key in SAVE_FILTER_KEYS}


def load_save_filters():
    """读取存档过滤设置；文件缺失、损坏或键缺失时按默认（勾选）补齐。"""
    saved = _read_settings().get("save_filters")
    filters = default_save_filters()
    if isinstance(saved, dict):
        for key in SAVE_FILTER_KEYS:
            if isinstance(saved.get(key), bool):
                filters[key] = saved[key]
    return filters


def save_save_filters(filters):
    """将存档过滤设置写入持久化文件（合并历史设置，避免覆盖语言等其它项）。"""
    data = _read_settings()
    merged = load_save_filters()
    if isinstance(filters, dict):
        for key in SAVE_FILTER_KEYS:
            if isinstance(filters.get(key), bool):
                merged[key] = filters[key]
    data["save_filters"] = merged
    _write_settings(data)


def load_initialized():
    """读取“是否已初始化（看过引导）”标记，默认 False。

    没有设置文件、文件损坏或该键缺失时均视为未完成初始化，应显示引导。
    """
    return _read_settings().get("hasInitialized", False)


def save_initialized(val=True):
    """将“是否已初始化”标记写入持久化文件（合并不覆盖其它项）。"""
    data = _read_settings()
    data["hasInitialized"] = bool(val)
    _write_settings(data)


def load_saved_version():
    """从持久化文件读取上次写入的应用版本号；无则返回 None。"""
    return _read_settings().get("version")


def save_version(version=APP_VERSION):
    """将应用版本号写入持久化设置文件（合并不覆盖其它项）。

    在每次启动时调用，便于记录“最近一次运行的版本”，
    可用于检查是否升级或排查配置兼容性问题。
    仅在版本号发生变化时才写盘：正常启动（版本未变）直接返回，
    避免每次启动都重写设置文件而拖慢启动速度。
    """
    if not version:
        return
    data = _read_settings()
    if data.get("version") == str(version):
        return
    data["version"] = str(version)
    _write_settings(data)


def clear_settings_file():
    """删除持久化的设置文件（如果存在）。

    仅负责删除文件本身；内存中的当前语言/主题不受影响，
    由调用方（如设置页）决定删除后是否恢复默认值或刷新界面。
    删除失败时静默忽略（如文件不存在或无权限）。
    """
    p = _settings_path()
    try:
        if os.path.exists(p):
            os.remove(p)
    except Exception:
        pass
