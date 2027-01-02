import json
from PySide6.QtWidgets import QDialog, QVBoxLayout, QDialogButtonBox, QMessageBox
from PySide6.QtCore import QUrl, QEventLoop, QTimer, QCoreApplication

from infra.webview import create_webview


def _warn(parent, text):
    """以提示框显示转换失败原因（GUI 程序里 print 不可见）。"""
    box = QMessageBox(parent)
    box.setWindowTitle(QCoreApplication.translate("math_input", "Sympy 转换失败"))
    box.setText(str(text))
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.exec()


class MathLiveDialog(QDialog):
    """使用 MathLive 的公式输入对话框（缩小尺寸，键盘始终显示）

    LaTeX 的花括号补全在页面脚本中完成（见 math_input.html 的 normalizeLatex）：
    MathLive 取值时会把单字符参数写成 \\sqrt3、\\frac12 这类省略花括号的形式，
    sympify 无法解析。页面显示与回填都使用补全后的结果。

    toolbar_groups 控制页面工具栏按钮的可见性（'edit' 决定"清空"按钮），
    show_output 控制 LaTeX 预览行是否显示，zoom 为页面缩放比例。
    """
    def __init__(self, parent=None, title="", initial_text="",
                 toolbar_groups=None, show_output=True, zoom=1.0):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        # 缩小对话框尺寸，类似普通提示框
        self.resize(580, 480)   # 宽度适中，高度含键盘
        self._result_latex = ""
        self._show_output = bool(show_output)
        self._toolbar_groups = toolbar_groups

        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        layout.setContentsMargins(8, 8, 8, 8)

        from infra.i18n import current_language
        from infra.paths import assets_path
        english = current_language() == "en_US"
        loading_title = "Preparing formula editor…" if english else "正在准备公式编辑器…"
        loading_hint = ("First launch may take a few seconds; later opens are faster."
                        if english else "首次打开需要几秒，之后会更快")
        self.webview = create_webview(
            title=loading_title, hint=loading_hint, reveal_delay_ms=100
        )
        try:
            factor = float(zoom)
        except (TypeError, ValueError):
            factor = 1.0
        if factor > 0 and factor != 1.0:
            self.webview.set_zoom(factor)
        # 按当前语言加载公式编辑器页面（zh_CN / en_US）；页面与 MathLive 都在 assets/
        html_name = "math_input_en.html" if english else "math_input.html"
        self.webview.load_url(QUrl.fromLocalFile(assets_path(html_name)))
        # 让 WebView 占据大部分空间，但保留按钮区域
        layout.addWidget(self.webview, stretch=1)

        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        button_box.accepted.connect(self._on_ok)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

        self._initial_text = initial_text
        self.webview.load_finished.connect(self._on_load_finished)

    def _on_load_finished(self):
        """页面加载完成后设置初始公式，并按参数裁剪工具栏/预览行。"""
        steps = []
        if self._initial_text:
            # LaTeX 中的反斜杠必须转义，否则 \sqrt 在 JS 字符串里会被当作转义序列
            # 丢掉反斜杠，MathLive 就会把 \sqrt{3} 显示成 sqrt3
            steps.append('mf.value = %s;' % json.dumps(self._initial_text))
            steps.append('mf.dispatchEvent(new Event("input", {bubbles: true}));')
        if not self._show_output:
            steps.append("var out = document.querySelector('.output');"
                         "if (out) { out.style.display = 'none'; }")
        if self._toolbar_groups is not None and 'edit' not in self._toolbar_groups:
            steps.append("var clearBtn = document.getElementById('clearBtn');"
                         "if (clearBtn) { clearBtn.style.display = 'none'; }")
        if not steps:
            return
        js = ("(function(){var mf = document.getElementById('mf');"
              "if (!mf) { return; }" + "".join(steps) + "})();")
        self.webview.runJavaScript(js)

    def _on_ok(self):
        """点击确定时获取公式并关闭对话框"""
        loop = QEventLoop()
        result = [None]

        def callback(value):
            result[0] = value
            loop.quit()

        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(loop.quit)
        timer.start(5000)

        # mathInputValue() 返回补全花括号后的 LaTeX
        self.webview.runJavaScript(
            'window.mathInputValue ? window.mathInputValue() : "";',
            callback
        )
        loop.exec()
        timer.stop()
        self._result_latex = result[0] if result[0] is not None else ""
        self.accept()

    def result_latex(self):
        return self._result_latex


def open_formula_dialog(parent, is_return = False):
    """
    打开公式输入对话框，与原有接口完全兼容。
    获取的 LaTeX 会通过 sympify 转换为表达式再设置回去。
    """
    from sympy import latex
    from core.sympify import sympify

    initial = parent.text() if hasattr(parent, 'text') else ""
    try:
        initial_latex = latex(sympify(initial, {}))
    except Exception:
        initial_latex = ""

    dlg = MathLiveDialog(
        parent=parent,
        title=QCoreApplication.translate("MainWindow", "插入公式"),
        initial_text=initial_latex,
        toolbar_groups=["struct", "greek", "edit", "operators", "functions"],
        show_output=True,
        zoom=1.2
    )

    if is_return:
        if dlg.exec() == QDialog.Accepted:
            latex_str = dlg.result_latex()
            try:
                return str(sympify('$' + latex_str, {}))
            except Exception as e:
                _warn(parent, e)
                return latex_str

    else:
        if dlg.exec() == QDialog.Accepted:
            latex_str = dlg.result_latex()
            try:
                expr = sympify('$' + latex_str, {})
                parent.setText(str(expr))
            except Exception as e:
                _warn(parent, e)
                parent.setText(latex_str)
