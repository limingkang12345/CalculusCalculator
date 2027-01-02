"""UI 包：标签页登记表与页面类的按需加载。"""

import importlib

__all__ = ["tabs_list", "tabs_dict"]

_tab_registry = [
    ("pages.home", "Shouye"),
    ("pages.help", "Help"),
    ("pages.settings", "Shezhi"),
    ("pages.cache", "Huancun"),
    ("pages.blockly", "Blockly"),
    ("pages.functions", "Functions"),
    ("pages.expr", "Expr"),
]

tabs_dict = {
    "首页": 0,   "帮助": 1,
    "设置": 2,  "缓存区": 3,  "积木编辑器": 4, "功能集成": 5,
    "解几计算器": 6
}

_tab_class_cache: dict = {}


def _get_tab_class(index):
    """导入并缓存下标对应的标签页类。"""
    if index not in _tab_class_cache:
        submodule_name, class_name = _tab_registry[index]
        module = importlib.import_module(__name__ + "." + submodule_name)
        _tab_class_cache[index] = getattr(module, class_name)
    return _tab_class_cache[index]


class _LazyTabList:
    """按索引惰性加载标签页类，兼容 tabs_list[index](parent, fs) 与 len(tabs_list)。"""

    def __getitem__(self, index):
        return _get_tab_class(index)

    def __len__(self):
        return len(_tab_registry)


tabs_list = _LazyTabList()
