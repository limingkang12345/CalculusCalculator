"""存档目录、名称校验与存档列表。"""

import json
import os

from infra.paths import data_dir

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
