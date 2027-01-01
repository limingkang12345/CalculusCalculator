"""多语言翻译辅助模块。

集中管理 QTranslator 的安装/卸载、.qm 文件定位，以及语言选择的持久化。
- 开发环境：.qm 位于项目根目录下的 i18n/。
- 冻结后（cx_Freeze）：.qm 由 include_files 复制到可执行文件同级的 i18n/。
"""

import os
import sys
import json
import tempfile

from PySide6.QtCore import QTranslator, QCoreApplication

# 当前已安装的翻译器（单例）；None 表示使用源语言（zh_CN）
_translator = None
_current = "zh_CN"
# 当前主题：'light' / 'dark'，默认浅色
_theme = None

# 应用版本号（单源）。首次运行时也会写入设置文件，便于检查更新与排查问题。
APP_VERSION = "2.3.0"

# 存档过滤项：顺序必须与 ui/shezhi.ui 中 shezhi_cundang 列表一致，
# 设置页按序号读取勾选状态，存档按同一套键决定写入哪些数据。
SAVE_FILTER_KEYS = (
    "fs", "eqs", "rels", "vs", "cache", "pjs", "ljs",
    "blockly", "expr", "texts", "combos", "views", "save_settings",
)


def _qm_dir():
    """定位 .qm 所在目录，兼容开发环境与冻结后环境。"""
    # 开发环境：core/settings.py 的上级目录（项目根）下应有 i18n/
    here = os.path.dirname(os.path.abspath(__file__))      # .../core
    pkg_root = os.path.dirname(here)                        # 项目根
    cand = os.path.join(pkg_root, "i18n")
    if os.path.isdir(cand):
        return cand
    # 冻结环境：可执行文件同级目录
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    cand2 = os.path.join(exe_dir, "i18n")
    if os.path.isdir(cand2):
        return cand2
    return cand


# 设置文件路径缓存：_settings_path() 的结果只计算一次。
# 必须在 run.py 设置好 QCoreApplication 的组织/应用名之后再触发首次计算，
# 否则无 QApplication 与有 QApplication 时 QStandardPaths 会解析出不同路径，
# 导致“保存”与“读取”指向不同文件（主题/语言无法持久化，历史 bug）。
_SETTINGS_PATH_CACHE = None


def _settings_path():
    """语言/主题设置的持久化文件路径，优先使用 Qt 标准配置目录。结果会被缓存。"""
    global _SETTINGS_PATH_CACHE
    if _SETTINGS_PATH_CACHE is not None:
        return _SETTINGS_PATH_CACHE
    path = None
    try:
        from PySide6.QtCore import QStandardPaths
        d = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
        if d:
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, "settings.json")
    except Exception:
        pass
    if not path:
        try:
            path = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "settings.json")
        except Exception:
            path = os.path.join(os.getcwd(), "settings.json")
    _SETTINGS_PATH_CACHE = path
    return path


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

    # 先移除并释放旧翻译器，否则界面不会回退/切换
    if _translator is not None:
        app.removeTranslator(_translator)
        _translator.deleteLater()
        _translator = None

    if _current in ("zh_CN", "zh", ""):
        return

    qm = os.path.join(_qm_dir(), _current + ".qm")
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


def data_dir():
    """软件数据目录：设置文件所在目录，内部存档也放在它下面。"""
    return os.path.dirname(_settings_path())


def assets_dir():
    """定位打包资源目录（帮助文档、MathJax、MathLive 与公式输入页）。

    开发环境为项目根下的 assets/；冻结后优先找可执行文件同级的 assets/，
    再找 cx_Freeze 放置资源的 lib/assets/。都找不到时返回开发环境的候选路径。
    """
    here = os.path.dirname(os.path.abspath(__file__))        # .../core 或 lib/core
    candidates = [os.path.join(os.path.dirname(here), "assets")]
    try:
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates.append(os.path.join(exe_dir, "assets"))
        candidates.append(os.path.join(exe_dir, "lib", "assets"))
    except Exception:
        pass
    for path in candidates:
        if os.path.isdir(path):
            return path
    return candidates[0]


def assets_path(*parts):
    """拼出资源目录内的完整路径（不检查是否存在）。"""
    return os.path.join(assets_dir(), *parts)


ARCHIVE_SUBDIR = "archives"
ARCHIVE_BAD_CHARS = '\\/:*?"<>|'
ARCHIVE_NAME_LIMIT = 60
ARCHIVE_SUFFIXES = (".cca", ".json")


def archive_dir():
    """数据目录下的存档目录，不存在时创建；创建失败时返回计算出的路径。"""
    path = os.path.join(data_dir(), ARCHIVE_SUBDIR)
    try:
        os.makedirs(path, exist_ok=True)
    except Exception:
        pass
    return path


def validate_archive_name(name):
    """校验存档名，返回 (是否合法, 原因代码)。原因：empty / long / chars。"""
    stem = (name or "").strip()
    if not stem:
        return False, "empty"
    if len(stem) > ARCHIVE_NAME_LIMIT:
        return False, "long"
    if stem in (".", ".."):
        return False, "chars"
    for ch in stem:
        if ch in ARCHIVE_BAD_CHARS or ord(ch) < 32:
            return False, "chars"
    return True, ""


def archive_path(name):
    """由存档名生成存档目录内的完整路径；名称为空时返回 None。

    名称已带 .cca / .json 后缀时原样使用，否则补 .cca。
    """
    stem = (name or "").strip()
    if not stem:
        return None
    if not stem.lower().endswith(ARCHIVE_SUFFIXES):
        stem += ".cca"
    return os.path.join(archive_dir(), stem)


def list_archives():
    """列出存档目录中的存档，按修改时间倒序。

    每项包含 name / file / path / version / saved_at / mtime / broken：
    - 保存时间优先取存档内记录的 saved_at，缺失时回退到文件修改时间；
    - 旧版本存档没有 version / saved_at 字段，按缺省处理，不算损坏；
    - 无法解析为 JSON 对象的存档标记 broken，供列表显示"损坏"。
    """
    items = []
    directory = archive_dir()
    try:
        entries = sorted(os.listdir(directory))
    except Exception:
        return items
    for entry in entries:
        if not entry.lower().endswith(ARCHIVE_SUFFIXES):
            continue
        path = os.path.join(directory, entry)
        if not os.path.isfile(path):
            continue
        info = {"name": os.path.splitext(entry)[0], "file": entry, "path": path,
                "version": None, "saved_at": None, "mtime": 0.0, "broken": False}
        try:
            info["mtime"] = os.path.getmtime(path)
        except Exception:
            info["mtime"] = 0.0
        try:
            with open(path, encoding="utf-8-sig") as handle:
                content = json.load(handle)
            if not isinstance(content, dict):
                info["broken"] = True
            else:
                version = content.get("version")
                info["version"] = str(version) if version else None
                saved_at = content.get("saved_at")
                info["saved_at"] = str(saved_at) if saved_at else None
        except Exception:
            info["broken"] = True
        items.append(info)
    items.sort(key=lambda item: item["mtime"], reverse=True)
    return items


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
