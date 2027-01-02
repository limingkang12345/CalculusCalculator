"""初始化引导（新手引导教学）对话框。

通过分步向导带领新用户了解软件各功能区，内容与帮助文档（help.html）对应。
文案采用双语内嵌字典，按当前界面语言（infra.i18n.current_language）取用，
避免与 .ts/.qm 长文本匹配出错；首次启动或用户点击“关于 → 引导”时显示。

第 1 步为“语言与主题”设置：用户可在向导最前面选择语言与主题色，
选择后立即应用（回调 MainWindow.change_language / dark / light）。
语言选项无论当前语言为何，均固定以“中文 (Chinese)” / “English (中文)” 形式显示。
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextBrowser, QFrame, QSizePolicy, QRadioButton, QWidget, QButtonGroup,
    QProgressBar, QLineEdit,
)
from PySide6.QtCore import Qt

from sympy import sympify, SympifyError

from infra.i18n import current_language
from infra.settings import current_theme, save_initialized

from ui.shell.guide_content import (
    _GUIDE_STEPS,
    _GUIDE_EXERCISES,
    _SETTINGS_STEP_TITLE,
    _SETUP_LABELS,
)


def _guide_text(d):
    """按当前语言从双语字典取文本，回退到中文。"""
    lang = (current_language() or "").lower()
    return d.get("en" if lang.startswith("en") else "zh", d["zh"])


class GuideDialog(QDialog):
    """分步引导教学对话框，首步为语言/主题选择（即时应用）。"""

    def __init__(self, parent=None, open_help_callback=None,
                 apply_language_callback=None, apply_theme_callback=None):
        super(GuideDialog, self).__init__(parent)
        self._steps = _GUIDE_STEPS
        self._idx = 0
        self._open_help = open_help_callback
        self._apply_lang = apply_language_callback
        self._apply_theme_cb = apply_theme_callback
        self.setWindowTitle(_guide_text({
            "zh": "初始化引导",
            "en": "Getting Started",
        }))
        self.setMinimumSize(640, 560)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self._build_ui()
        self._apply_theme()
        self._show_step(0)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        # 标题
        self._title = QLabel("")
        self._title.setObjectName("guideTitle")
        f = self._title.font()
        f.setPointSize(16)
        f.setBold(True)
        self._title.setFont(f)
        root.addWidget(self._title)

        # 分隔线
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        root.addWidget(line)

        # 设置页（第 1 步：语言与主题选择）
        self._setup_page = QWidget()
        self._setup_page.setObjectName("guideSetup")
        self._build_setup_page(self._setup_page)
        root.addWidget(self._setup_page, 1)

        # 正文
        self._body = QTextBrowser()
        self._body.setOpenExternalLinks(False)
        self._body.setReadOnly(True)
        self._body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        root.addWidget(self._body, 1)

        # “动手试试”互动练习区
        self._build_exercise_ui(root)

        # 底部：进度 + 按钮
        bottom = QHBoxLayout()
        bottom.setSpacing(8)

        self._progress = QProgressBar()
        self._progress.setObjectName("guideProgress")
        self._progress.setTextVisible(True)
        self._progress.setFixedWidth(220)
        bottom.addWidget(self._progress)

        bottom.addStretch(1)

        self._btn_skip = QPushButton(_guide_text({
            "zh": "跳过引导", "en": "Skip",
        }))
        self._btn_back = QPushButton(_guide_text({
            "zh": "上一步", "en": "Back",
        }))
        self._btn_next = QPushButton(_guide_text({
            "zh": "下一步", "en": "Next",
        }))
        self._btn_finish = QPushButton(_guide_text({
            "zh": "完成", "en": "Finish",
        }))

        self._btn_skip.clicked.connect(self._on_skip)
        self._btn_back.clicked.connect(self._on_back)
        self._btn_next.clicked.connect(self._on_next)
        self._btn_finish.clicked.connect(self._on_finish)

        bottom.addWidget(self._btn_skip)
        bottom.addWidget(self._btn_back)
        bottom.addWidget(self._btn_next)
        bottom.addWidget(self._btn_finish)
        root.addLayout(bottom)

    def _build_setup_page(self, page):
        """构建“语言与主题”设置页。语言选项始终以“中文 (Chinese)”形式显示。"""
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(12)

        lang_hint = QLabel(_SETUP_LABELS["lang"])
        lang_hint.setObjectName("guideSubTitle")
        layout.addWidget(lang_hint)

        # 语言选项：无论当前语言，均固定以“中文 (English)”形式显示
        self._lang_group = QButtonGroup(self)
        self._lang_group.setExclusive(True)
        self._lang_zh = QRadioButton("中文 (Chinese)")
        self._lang_en = QRadioButton("英文 (English)")
        self._lang_group.addButton(self._lang_zh)
        self._lang_group.addButton(self._lang_en)
        layout.addWidget(self._lang_zh)
        layout.addWidget(self._lang_en)

        theme_hint = QLabel(_SETUP_LABELS["theme"])
        theme_hint.setObjectName("guideSubTitle")
        layout.addWidget(theme_hint)

        # 主题选项单独成组，与语言组互不干扰（否则四个单选会互斥只能选一个）
        self._theme_group = QButtonGroup(self)
        self._theme_group.setExclusive(True)
        self._theme_light = QRadioButton(_SETUP_LABELS["light"])
        self._theme_dark = QRadioButton(_SETUP_LABELS["dark"])
        self._theme_group.addButton(self._theme_light)
        self._theme_group.addButton(self._theme_dark)
        layout.addWidget(self._theme_light)
        layout.addWidget(self._theme_dark)

        layout.addStretch(1)

        # 初始勾选（连接信号前设置，避免触发回调）
        self._lang_zh.setChecked(current_language() != "en_US")
        self._lang_en.setChecked(current_language() == "en_US")
        self._theme_light.setChecked(current_theme() != "dark")
        self._theme_dark.setChecked(current_theme() == "dark")

        self._lang_zh.toggled.connect(lambda c: self._on_lang_pick("zh_CN", c))
        self._lang_en.toggled.connect(lambda c: self._on_lang_pick("en_US", c))
        self._theme_light.toggled.connect(lambda c: self._on_theme_pick("light", c))
        self._theme_dark.toggled.connect(lambda c: self._on_theme_pick("dark", c))

    # ---------------------------------------------------------- exercise UI
    def _build_exercise_ui(self, root):
        """构建“动手试试”互动练习区（不再包含多选题）。"""
        self._exercise_box = QWidget()
        self._exercise_box.setObjectName("guideExercise")
        box = QVBoxLayout(self._exercise_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        box.addWidget(sep)

        self._exercise_hint = QLabel("")
        self._exercise_hint.setObjectName("guideExerciseHint")
        self._exercise_hint.setWordWrap(True)
        box.addWidget(self._exercise_hint)

        self._exercise_input = QLineEdit()
        self._exercise_input.setObjectName("guideExerciseInput")
        self._exercise_input.setPlaceholderText("x**2+2*x+1")
        self._exercise_input.returnPressed.connect(self._on_exercise_check)
        box.addWidget(self._exercise_input)

        ex_btns = QHBoxLayout()
        ex_btns.setSpacing(6)
        self._btn_ex_check = QPushButton("")
        self._btn_ex_check.clicked.connect(self._on_exercise_check)
        ex_btns.addWidget(self._btn_ex_check)
        ex_btns.addStretch(1)
        box.addLayout(ex_btns)

        self._exercise_feedback = QLabel("")
        self._exercise_feedback.setObjectName("guideExerciseFeedback")
        self._exercise_feedback.setWordWrap(True)
        box.addWidget(self._exercise_feedback)

        root.addWidget(self._exercise_box)

    # ---------------------------------------------------------- lang/theme
    def _on_lang_pick(self, lang, checked):
        """语言选择即时应用：仅当选中（checked=True）且与当前不同才处理。"""
        if not checked:
            return
        if lang == (current_language() or "zh_CN"):
            return
        if callable(self._apply_lang):
            self._apply_lang(lang)
        # 重新渲染当前步骤：标题/正文/进度/按钮均按新语言刷新
        self._show_step(self._idx)

    def _on_theme_pick(self, theme, checked):
        """主题选择即时应用。"""
        if not checked:
            return
        if theme == current_theme():
            return
        if callable(self._apply_theme_cb):
            self._apply_theme_cb(theme)
        self._apply_theme()

    # -------------------------------------------------------------- theme
    def _apply_theme(self):
        dark = current_theme() == "dark"
        if dark:
            self._body.setStyleSheet(
                "QTextBrowser { background-color: #202020; color: #e6e6e6; border: none; }")
            self._title.setStyleSheet("color: #e6e6e6;")
            self._progress.setStyleSheet(
                "QProgressBar { color: #e6e6e6; background-color: #2c2c2c; "
                "border: 1px solid #444; border-radius: 4px; text-align: center; }"
                "QProgressBar::chunk { background-color: #8c52dc; border-radius: 3px; }")
            self._exercise_hint.setStyleSheet("color: #e6e6e6; font-weight: bold;")
        else:
            self._body.setStyleSheet(
                "QTextBrowser { background-color: #ffffff; color: #1a1a1a; border: none; }")
            self._title.setStyleSheet("color: #1a1a1a;")
            self._progress.setStyleSheet(
                "QProgressBar { color: #1a1a1a; background-color: #e8e8e8; "
                "border: 1px solid #c8c8c8; border-radius: 4px; text-align: center; }"
                "QProgressBar::chunk { background-color: #0078d4; border-radius: 3px; }")
            self._exercise_hint.setStyleSheet("color: #1a1a1a; font-weight: bold;")

    def _style_html(self, body_html):
        dark = current_theme() == "dark"
        accent = "#8c52dc" if dark else "#0078d4"
        code_bg = "#3a3a3a" if dark else "#f0f0f0"
        code_fg = "#e6e6e6" if dark else "#1a1a1a"
        return (
            "<!DOCTYPE html><html><head><meta charset='UTF-8'><style>"
            "body { font-family: 'Microsoft YaHei', 'SimSun', sans-serif; "
            "font-size: 14px; line-height: 1.8; margin: 4px 8px; }"
            "h3 { font-size: 15px; margin: 14px 0 6px; "
            "border-left: 4px solid %s; padding-left: 8px; }"
            "p { margin: 6px 0; }"
            "ul, ol { margin: 6px 0; padding-left: 26px; }"
            "li { margin-bottom: 4px; }"
            "code { background-color: %s; color: %s; padding: 1px 6px; "
            "border-radius: 3px; font-family: Consolas, 'Courier New', monospace; "
            "font-size: 13px; }"
            "</style></head><body>%s</body></html>"
        ) % (accent, code_bg, code_fg, body_html)

    # -------------------------------------------------------------- steps
    def _show_step(self, idx):
        self._idx = idx
        total = len(self._steps) + 1  # 含第 1 步设置页
        self.setWindowTitle(_guide_text({
            "zh": "初始化引导",
            "en": "Getting Started",
        }))

        if idx == 0:
            self._setup_page.show()
            self._body.hide()
            self._title.setText(_guide_text(_SETTINGS_STEP_TITLE))
            self._exercise_box.hide()
        else:
            self._setup_page.hide()
            self._body.show()
            step = self._steps[idx - 1]
            self._title.setText(_guide_text(step["title"]))
            self._body.setHtml(self._style_html(_guide_text(step["html"])))
            self._body.verticalScrollBar().setValue(0)
            self._render_exercise(idx - 1)

        # 进度条（%v = 当前值，%m = 最大值）
        self._progress.setRange(0, total)
        self._progress.setValue(idx + 1)
        self._progress.setFormat(_guide_text({
            "zh": "第 %v / %m 步",
            "en": "Step %v / %m",
        }))

        # 按钮文案随语言刷新（切换语言后即时更新）
        self._btn_skip.setText(_guide_text({"zh": "跳过引导", "en": "Skip"}))
        self._btn_back.setText(_guide_text({"zh": "上一步", "en": "Back"}))
        self._btn_next.setText(_guide_text({"zh": "下一步", "en": "Next"}))
        self._btn_finish.setText(_guide_text({"zh": "完成", "en": "Finish"}))

        self._btn_back.setEnabled(idx > 0)
        last = idx == total - 1
        self._btn_next.setVisible(not last)
        self._btn_finish.setVisible(last)
        self._btn_next.setEnabled(not last)

    # --------------------------------------------------------- exercise
    def _render_exercise(self, content_idx):
        """渲染当前内容步骤的“动手试试”练习，或隐藏练习区。"""
        ex = _GUIDE_EXERCISES.get(content_idx)
        if not ex:
            self._exercise_box.hide()
            return
        self._exercise_box.show()
        self._exercise_hint.setText(_guide_text(ex))
        self._exercise_input.clear()
        self._exercise_feedback.setText("")
        self._btn_ex_check.setText(_guide_text({"zh": "检查", "en": "Check"}))

    def _on_exercise_check(self):
        """检查“动手试试”中输入的 SymPy 表达式是否合法。"""
        text = self._exercise_input.text().strip()
        if not text:
            self._exercise_feedback.setText(_guide_text({
                "zh": "请先输入一个表达式。",
                "en": "Please type an expression first.",
            }))
            self._set_exercise_feedback("err")
            return
        try:
            sympify(text)
            self._exercise_feedback.setText(_guide_text({
                "zh": "✓ 表达式合法！",
                "en": "✓ Valid expression!",
            }))
            self._set_exercise_feedback("ok")
        except SympifyError:
            self._exercise_feedback.setText(_guide_text({
                "zh": "✗ 表达式无法解析，请检查语法（例如用 x**2 而非 x^2）。",
                "en": "✗ Could not parse. Check the syntax (e.g. x**2, not x^2).",
            }))
            self._set_exercise_feedback("err")

    def _set_exercise_feedback(self, kind):
        dark = current_theme() == "dark"
        if kind == "ok":
            self._exercise_feedback.setStyleSheet(
                "QLabel { color: %s; font-weight: bold; }"
                % ("#a0dda0" if dark else "#0a7d33"))
        elif kind == "err":
            self._exercise_feedback.setStyleSheet(
                "QLabel { color: %s; font-weight: bold; }"
                % ("#ff9d9d" if dark else "#c00000"))

    def _on_back(self):
        if self._idx > 0:
            self._show_step(self._idx - 1)

    def _on_next(self):
        if self._idx < len(self._steps):  # 最大索引 = len(steps)（设置页+内容页）
            self._show_step(self._idx + 1)

    def _finish(self):
        save_initialized(True)
        self.accept()

    def _on_finish(self):
        self._finish()

    def _on_skip(self):
        self._finish()

    def keyPressEvent(self, event):
        """方向键快速切换：← 上一步，→ 下一步（仅当对应按钮可用）。"""
        if event.key() == Qt.Key_Right and self._btn_next.isEnabled():
            self._on_next()
            event.accept()
            return
        if event.key() == Qt.Key_Left and self._btn_back.isEnabled():
            self._on_back()
            event.accept()
            return
        super(GuideDialog, self).keyPressEvent(event)

    def open_help(self):
        """由外部按钮触发打开帮助页（供菜单“关于 → 引导”复用）。"""
        if callable(self._open_help):
            self._open_help()
