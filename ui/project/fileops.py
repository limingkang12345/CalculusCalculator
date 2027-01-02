"""存档文件读写与保存/打开入口。"""

import json
import os
import tempfile

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QDialog, QMessageBox

from ui.project.capture import collect_project
from ui.project.restore import _apply_load, _prepare_load


def _t(text):
    """存档相关提示的统一词条上下文（与 ui/dialogs/archives.py 一致）。"""
    return QCoreApplication.translate("archives", text)


def _write_json(filename, data):
    """写入 JSON：先写同目录临时文件再原子替换，避免中途失败损坏原存档。

    返回 (是否成功, 错误信息)；不在此处弹窗，由调用方决定提示方式。
    """
    directory = os.path.dirname(os.path.abspath(filename)) or os.getcwd()
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".cca-", suffix=".tmp")
        with os.fdopen(fd, mode="w", encoding="utf-8") as file:
            file.write(json.dumps(data))
        os.replace(tmp_path, filename)
        tmp_path = None
        return True, ""
    except Exception as exc:
        return False, str(exc)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _default_archive_name(main_class):
    """保存对话框里的默认存档名：沿用当前存档名，没有则用 Project。"""
    path = getattr(main_class, "archive_path", "") or ""
    stem = os.path.splitext(os.path.basename(path))[0] if path else ""
    return stem or "Project"


def savefile(main_class, target=None):
    """保存为：target 为空时弹出对话框（软件数据目录 / 自定义位置二选一）。

    main_class(class):主窗口类
    target(str|None):直接写入的路径，供命令行与测试使用
    返回 bool：是否真正写盘成功。
    """
    if target is None:
        from ui.dialogs.archives import SaveArchiveDialog
        dialog = SaveArchiveDialog(main_class, _default_archive_name(main_class))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        target = dialog.target_path()
    if not target:
        return False

    try:
        data = collect_project(main_class)
    except Exception as exc:
        QMessageBox.warning(main_class, _t("保存存档"),
                            _t("保存失败：{error}").format(error=exc))
        return False

    ok, error = _write_json(target, data)
    if not ok:
        QMessageBox.warning(main_class, _t("保存存档"),
                            _t("保存失败：{error}").format(error=error))
        return False

    main_class.archive_path = target
    QMessageBox.information(main_class, _t("保存存档"),
                            _t("保存成功！已保存到：{path}").format(path=target))
    return True


def confirm_save_before_open(main_class):
    """打开新存档前询问是否保存当前环境。返回 False 表示用户取消。"""
    from ui.dialogs.archives import ask_yes_no_cancel
    answer = ask_yes_no_cancel(
        main_class, _t("打开存档"),
        _t("打开新存档会替换当前环境，是否先保存当前环境？"),
        _t("保存"), _t("不保存"), _t("取消"))
    if answer == "cancel":
        return False
    if answer == "yes":
        return savefile(main_class)
    return True


def openfile(main_class, path=None):
    """打开存档：先在列表中挑（数据目录）或从文件对话框选，再询问是否保存当前环境。

    main_class(class):主窗口类
    path(str|None):直接打开的路径，给出时跳过选择对话框（仍会询问是否保存）
    返回 bool：是否完成加载。
    """
    if path is None:
        from ui.dialogs.archives import OpenArchiveDialog
        dialog = OpenArchiveDialog(main_class)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        path = dialog.target_path()
    if not path:
        return False
    if not confirm_save_before_open(main_class):
        return False
    return load_from_path(main_class, path)


def load_from_path(main_class, filename):
    """从指定路径加载存档（.cca / .json，内容均为 JSON 格式）。

    供打开对话框（openfile）与启动时命令行参数（run.py）共用。
    读取与解析失败时给出具体原因，界面保持打开前的状态；返回是否加载成功。
    """
    try:
        with open(filename, mode="r", encoding="utf-8-sig") as file:
            json_data = json.loads(file.read())
    except OSError as exc:
        QMessageBox.warning(main_class, "警告", "无法读取存档文件：{}".format(exc))
        return False
    except ValueError as exc:
        QMessageBox.warning(main_class, "警告", "存档内容不是有效的 JSON：{}".format(exc))
        return False
    if not isinstance(json_data, dict):
        QMessageBox.warning(main_class, "警告", "存档内容格式错误")
        return False

    try:
        prepared = _prepare_load(main_class, json_data)
    except Exception as exc:
        QMessageBox.warning(main_class, "警告", "提供的配置文件错误：{}".format(exc))
        return False

    try:
        _apply_load(main_class, json_data, prepared)
    except Exception as exc:
        QMessageBox.warning(main_class, "警告", "读档过程中出现错误：{}".format(exc))
        if main_class.ui.tabWidget.count() == 0:
            main_class.create_tab(0)
        return False
    main_class.archive_path = filename
    return True
