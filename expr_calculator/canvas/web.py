"""画布页面模板、文案替换与资源定位。"""

from __future__ import annotations

import html as html_lib
import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
MATHJAX_FILE = BASE_DIR.parent / "assets" / "mathjax" / "es5" / "tex-svg.js"


def _page_texts() -> dict:
    return {
        "empty_hint": _t("点击右下角「＋」添加对象；卡片自动排布，拖动卡片可组合或收纳。"),
        "size_label": _t("字号"),
        "node_handle_title": _t("拖拽选中节点"),
        "transform_title": _t("变形选中节点"),
        "transform_text": _t("变"),
        "title_placeholder": _t("双击设置标题"),
        "swap": _t("⇄ 交换"),
        "expand": _t("⤢ 展开"),
        "node": _t("节点"),
        "node_layer": _t("{type} · 第 {depth} 层"),
        "drag_handle": _t("拖拽移动（第 0 层）"),
        "edit_title": _t("双击编辑标题"),
        "copy": _t("复制"),
        "copy_title": _t("复制这张卡片"),
        "delete": _t("删除"),
        "delete_title": _t("删除这张卡片"),
        "collapse": _t("折叠"),
        "collapse_title": _t("折叠或展开这张卡片"),
        "expand_card": _t("展开"),
        "collapse_card": _t("折叠"),
        "storage_title": _t("存储区"),
        "storage_hint": _t("点击表达式加入右侧计算区"),
        "storage_filter": _t("过滤存储区"),
        "storage_delete_title": _t("从存储区删除"),
        "store_button": _t("存储"),
        "add_title": _t("添加对象"),
        "pick_title": _t("多选（Shift+单击）"),
        "drag_ok": _t("可操作"),
        "drag_no": _t("不可操作"),
        "selection_head": _t("对已选 {count} 张卡"),
        "pick_add": _t("多选加入"),
        "pick_remove": _t("取消多选"),
        "check_ok": _t("已通过数值校验"),
        "check_bad": _t("校验未通过，请检查前提"),
        "guard_title": _t("成立前提：{text}"),
        "big_formula": _t("公式较大，已关闭节点级交互（可只看结果或折叠该卡）"),
        "more_actions": _t("更多（还有 {count} 项）"),
        "fold_group": _t("折叠同组中间步骤"),
        "expand_group": _t("展开同组"),
        "group_label": _t("步骤组 {group} · {count} 张"),
        "pin": _t("固定位置"),
        "unpin": _t("取消固定"),
        "pinned_tag": _t("固定"),
        "join_group": _t("加入步骤组"),
        "join_group_item": _t("加入步骤组 {group}"),
        "remove_group": _t("移出分组"),
        "group_focus_tip": _t("点击聚焦本组推导链，再次点击取消"),
    }


def _page_language() -> str:
    try:
        from infra.i18n import current_language
        lang = current_language()
    except Exception:
        lang = "zh_CN"
    return "en" if str(lang).lower().startswith("en") else "zh-CN"


_MATHJAX_LOADER = """<script>
window.ensureMathJax = function () {
  if (window.MathJax && MathJax.startup && MathJax.startup.promise) {
    return MathJax.startup.promise;
  }
  if (window.__mathJaxPromise) {
    return window.__mathJaxPromise;
  }
  window.__mathJaxPromise = new Promise(function (resolve, reject) {
    var script = document.createElement('script');
    script.src = '../assets/mathjax/es5/tex-svg.js';
    script.onload = function () {
      if (window.MathJax && MathJax.startup && MathJax.startup.promise) {
        MathJax.startup.promise.then(resolve, reject);
      } else {
        reject(new Error('MathJax init failed'));
      }
    };
    script.onerror = function () {
      window.__mathJaxPromise = null;
      reject(new Error('MathJax load failed'));
    };
    document.head.appendChild(script);
  });
  return window.__mathJaxPromise;
};
</script>"""


def page_html(template: str, theme=None) -> str:
    texts = _page_texts()
    theme = _normalize_theme(theme)
    page = template.replace("@@THEME_CSS@@", _THEME_CSS)
    page = page.replace("@@MATHJAX_LOADER@@", _MATHJAX_LOADER)
    page = page.replace("@@BODY_CLASS@@", "dark" if theme == "dark" else "")
    page = page.replace("@@COLOR_SCHEME@@", theme)
    page = page.replace("@@LANG@@", _page_language())
    page = page.replace("@@ADD_TITLE@@", html_lib.escape(texts["add_title"]))
    page = page.replace("@@STORAGE_TITLE@@", html_lib.escape(texts["storage_title"]))
    page = page.replace("@@STORAGE_HINT@@", html_lib.escape(texts["storage_hint"]))
    page = page.replace("@@STORAGE_FILTER@@", html_lib.escape(texts["storage_filter"]))
    page = page.replace("@@STORE_BUTTON@@", html_lib.escape(texts["store_button"]))
    page = page.replace("@@TITLE_PLACEHOLDER@@", _css_text(texts["title_placeholder"]))
    page = page.replace("@@EMPTY_HINT@@", _html_text(texts["empty_hint"]))
    page = page.replace("@@SIZE_LABEL@@", html_lib.escape(texts["size_label"]))
    page = page.replace("@@NODE_HANDLE_TITLE@@", html_lib.escape(texts["node_handle_title"]))
    page = page.replace("@@TRANSFORM_TITLE@@", html_lib.escape(texts["transform_title"]))
    page = page.replace("@@TRANSFORM_TEXT@@", html_lib.escape(texts["transform_text"]))
    return page.replace("@@I18N@@", json.dumps(texts, ensure_ascii=False))


from expr_calculator.canvas.theme import _THEME_CSS, _normalize_theme
from expr_calculator.canvas.tokens import _css_text, _html_text, _t


_PAGE_DIR = Path(__file__).resolve().parent / "page"


def _read_template(name: str) -> str:
    return (_PAGE_DIR / name).read_text(encoding="utf-8")


PAGE = _read_template("canvas.html")
DIALOG_PAGE = _read_template("dialog.html")
