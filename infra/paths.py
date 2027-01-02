"""运行路径与目录定位：项目根、数据目录、资源与翻译文件位置。"""

import os
import sys

_SETTINGS_PATH_CACHE = None


def project_root():
    """安装根目录：开发环境为仓库根，冻结后为资源所在目录（lib/）。"""
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(here)


def executable_dir():
    try:
        return os.path.dirname(os.path.abspath(sys.executable))
    except Exception:
        return ""


def app_icon_file():
    """按“可执行文件同级 / 项目根”解析应用图标文件，找不到返回 None。"""
    candidates = []
    if getattr(sys, "frozen", False):
        exe_dir = executable_dir()
        if exe_dir:
            candidates.append(os.path.join(exe_dir, "favicon.ico"))
    candidates.append(os.path.join(project_root(), "favicon.ico"))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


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


def config_path():
    """设置文件的完整路径。"""
    return _settings_path()


def data_dir():
    """软件数据目录：设置文件所在目录，内部存档也放在它下面。"""
    return os.path.dirname(_settings_path())


def qm_dir():
    """定位 .qm 所在目录，兼容开发环境与冻结后环境。"""
    cand = os.path.join(project_root(), "i18n")
    if os.path.isdir(cand):
        return cand
    cand2 = os.path.join(executable_dir(), "i18n")
    if os.path.isdir(cand2):
        return cand2
    return cand


def assets_dir():
    """定位打包资源目录（帮助文档、MathJax、MathLive 与公式输入页）。

    开发环境为项目根下的 assets/；冻结后优先找可执行文件同级的 assets/，
    再找 cx_Freeze 放置资源的 lib/assets/。都找不到时返回开发环境的候选路径。
    """
    candidates = [os.path.join(project_root(), "assets")]
    exe_dir = executable_dir()
    if exe_dir:
        candidates.append(os.path.join(exe_dir, "assets"))
        candidates.append(os.path.join(exe_dir, "lib", "assets"))
    for path in candidates:
        if os.path.isdir(path):
            return path
    return candidates[0]


def assets_path(*parts):
    """拼出资源目录内的完整路径（不检查是否存在）。"""
    return os.path.join(assets_dir(), *parts)
