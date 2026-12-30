"""PyQt6 side-window UI for Word Lens."""

from __future__ import annotations

import re
import subprocess
import sys

from PyQt6.QtCore import QEvent, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QKeySequence, QShortcut, QWheelEvent
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from backend import LookupResult, is_ignorable_clipboard, lookup
from config import AppConfig, load_config, save_config
from mdx_engine import MdxHit, rebuild_all_indexes
from vocab import (
    add_entry,
    count_entries,
    export_markdown,
    is_saved,
    list_entries,
    remove_entry,
)

BASE_UI_SCALE = 1.0
UI_SCALE_MIN = 0.7
UI_SCALE_MAX = 2.0
UI_SCALE_STEP = 0.1


IS_WINDOWS = sys.platform.startswith("win")

if IS_WINDOWS:
    FONT_FAMILIES = ["Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", "SimHei"]
else:
    FONT_FAMILIES = ["Noto Sans CJK SC", "Microsoft YaHei UI", "Sans Serif"]
CSS_FONT_FAMILY = ", ".join(f'"{name}"' for name in FONT_FAMILIES)


def clamp_scale(scale: float) -> float:
    return round(max(UI_SCALE_MIN, min(UI_SCALE_MAX, scale)), 2)


LIGHT_PALETTE = {
    "bg": "#F6F5F0",
    "surface": "#FFFFFF",
    "surface_alt": "#EFEFE8",
    "surface_hover": "#E3EAE1",
    "border": "#C6CEC3",
    "border_soft": "#D4D8CE",
    "divider": "#ECECE5",
    "text": "#1F2421",
    "text_muted": "#5A635C",
    "accent": "#1B4332",
    "accent_hover": "#265A44",
    "accent_soft": "#E3EAE1",
    "accent_border": "#B7C9B4",
    "accent_text": "#F6F5F0",
    "secondary": "#52705A",
    "selection": "#749C75",
    "selection_text": "#FFFFFF",
}

DARK_PALETTE = {
    "bg": "#121210",
    "surface": "#1B1B18",
    "surface_alt": "#24231F",
    "surface_hover": "#2F2D27",
    "border": "#3A3832",
    "border_soft": "#2F2E29",
    "divider": "#262521",
    "text": "#E6E1D6",
    "text_muted": "#9E988B",
    "accent": "#E07A3F",
    "accent_hover": "#EC8F59",
    "accent_soft": "#2C2019",
    "accent_border": "#6F4329",
    "accent_text": "#121210",
    "secondary": "#C2B9A7",
    "selection": "#E07A3F",
    "selection_text": "#121210",
}


def detect_system_dark() -> bool:
    app = QApplication.instance()
    if app is not None and hasattr(app, "styleHints"):
        hints = app.styleHints()
        if hasattr(hints, "colorScheme") and hasattr(Qt, "ColorScheme"):
            scheme = hints.colorScheme()
            if scheme == Qt.ColorScheme.Dark:
                return True
            if scheme == Qt.ColorScheme.Light:
                return False
    if IS_WINDOWS:
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                return int(value) == 0
        except OSError:
            return False
    try:
        out = subprocess.check_output(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            stderr=subprocess.DEVNULL,
            timeout=1.5,
            text=True,
        ).strip()
        if "prefer-dark" in out:
            return True
        if "prefer-light" in out or "default" in out:
            return False
    except (OSError, subprocess.SubprocessError):
        pass
    return False


def resolve_is_dark(theme_mode: str) -> bool:
    if theme_mode == "dark":
        return True
    if theme_mode == "light":
        return False
    return detect_system_dark()


def build_style(scale: float, is_dark: bool = False, content_scale: float = 1.0) -> str:
    s = clamp_scale(scale) * BASE_UI_SCALE
    cs = clamp_scale(content_scale)
    p = DARK_PALETTE if is_dark else LIGHT_PALETTE

    def px(value: float) -> int:
        return max(1, round(value * s))

    content_font_px = max(9, round(13 * s * cs))

    return f"""
QWidget {{
    background-color: {p['bg']};
    color: {p['text']};
    font-family: {CSS_FONT_FAMILY};
    font-size: {px(13)}px;
}}
QLabel#BrandLabel {{
    color: {p['accent']};
    font-size: {px(14)}px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#Badge {{
    background-color: {p['accent_soft']};
    color: {p['accent']};
    border: 1px solid {p['accent_border']};
    padding: {px(2)}px {px(7)}px;
    font-size: {px(11)}px;
    font-weight: 600;
}}
QLabel#QueryTitle {{
    color: {p['accent']};
    font-size: {px(18)}px;
    font-weight: 700;
}}
QLabel#Phonetic {{
    color: {p['secondary']};
    font-size: {px(12)}px;
}}
QLabel#Status {{
    color: {p['text_muted']};
    font-size: {px(11)}px;
}}
QLineEdit {{
    background-color: {p['surface']};
    border: 1px solid {p['border']};
    padding: {px(7)}px {px(9)}px;
    color: {p['text']};
    selection-background-color: {p['selection']};
    selection-color: {p['selection_text']};
}}
QLineEdit:focus {{
    border: 1px solid {p['accent']};
}}
QTextEdit {{
    background-color: {p['surface']};
    border: 1px solid {p['border_soft']};
    padding: {px(10)}px;
    color: {p['text']};
    line-height: 1.5;
}}
QTextEdit#ResultView {{
    font-size: {content_font_px}px;
}}
QPushButton {{
    background-color: {p['surface_alt']};
    border: 1px solid {p['border']};
    color: {p['text']};
    padding: {px(5)}px {px(10)}px;
    font-weight: 500;
}}
QPushButton:hover {{
    background-color: {p['surface_hover']};
    border-color: {p['accent']};
}}
QPushButton:checked {{
    background-color: {p['accent']};
    color: {p['accent_text']};
    border-color: {p['accent']};
}}
QPushButton#PrimaryBtn {{
    background-color: {p['accent']};
    color: {p['accent_text']};
    border: 1px solid {p['accent']};
    padding: {px(7)}px {px(14)}px;
    font-weight: 600;
}}
QPushButton#PrimaryBtn:hover {{
    background-color: {p['accent_hover']};
    border-color: {p['accent_hover']};
}}
QPushButton#SaveBtn:checked {{
    background-color: {p['secondary']};
    color: {p['accent_text']};
    border-color: {p['secondary']};
}}
QPushButton#ScaleBtn {{
    background-color: transparent;
    border: 1px solid {p['border_soft']};
    color: {p['secondary']};
    padding: {px(2)}px {px(6)}px;
    font-size: {px(11)}px;
}}
QPushButton#ScaleBtn:hover {{
    background-color: {p['accent_soft']};
    border-color: {p['accent']};
    color: {p['accent']};
}}
QListWidget {{
    background-color: {p['surface']};
    border: 1px solid {p['border_soft']};
    color: {p['text']};
}}
QListWidget::item {{
    padding: {px(6)}px {px(8)}px;
    border-bottom: 1px solid {p['divider']};
}}
QListWidget::item:selected {{
    background-color: {p['accent_soft']};
    color: {p['accent']};
}}
QComboBox, QSpinBox {{
    background-color: {p['surface']};
    border: 1px solid {p['border']};
    color: {p['text']};
    padding: {px(5)}px {px(8)}px;
}}
QCheckBox::indicator {{
    width: {px(14)}px;
    height: {px(14)}px;
    border: 1px solid {p['border']};
    background-color: {p['surface']};
}}
QCheckBox::indicator:hover {{
    border-color: {p['accent']};
}}
QCheckBox::indicator:checked {{
    border-color: {p['accent']};
    background-color: {p['accent']};
}}
"""


INLINE_STYLE_STRIP_RE = re.compile(
    r"(?:background(?:-color)?|color|margin(?:-(?:top|bottom|left|right))?|"
    r"padding(?:-(?:top|bottom|left|right))?|line-height|(?:min-)?height)\s*:\s*[^;\"]+;?",
    re.IGNORECASE,
)
FONT_COLOR_ATTR_RE = re.compile(
    r"\s+color\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE
)
STYLE_ATTR_BG_RE = re.compile(
    r"\s+bgcolor\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE
)
MULTI_BR_RE = re.compile(r"(?:<br\s*/?>\s*){2,}", re.IGNORECASE)
EMPTY_BLOCK_RE = re.compile(
    r"<(p|div|h[1-6])\b[^>]*>(?:\s|&nbsp;|<br\s*/?>)*</\1>",
    re.IGNORECASE,
)
HEIGHT_ATTR_RE = re.compile(
    r"\s+height\s*=\s*(?:\"[^\"]*\"|'[^']*'|\d+)", re.IGNORECASE
)
BAD_CLOSE_TAG_RE = re.compile(r"</([A-Za-z][A-Za-z0-9]*)\s+[^>]*>", re.IGNORECASE)
SELF_CLOSE_TD_RE = re.compile(r"<td\b([^>]*)/>", re.IGNORECASE)
SELF_CLOSE_SPAN_RE = re.compile(r"<span\b[^>]*/>", re.IGNORECASE)
EMPTY_LINK_RE = re.compile(r"<a\b[^>]*>(?:\s|&nbsp;)*</a>", re.IGNORECASE)
EMPTY_TR_RE = re.compile(
    r"<tr\b[^>]*>(?:\s*<td\b[^>]*>(?:\s|&nbsp;|<br\s*/?>|<span\b[^>]*>\s*</span>)*</td>\s*)+</tr>",
    re.IGNORECASE,
)


def render_mdx_html(
    raw_html: str,
    is_dark: bool,
    ui_scale: float = 1.0,
    content_scale: float = 1.0,
) -> str:
    p = DARK_PALETTE if is_dark else LIGHT_PALETTE
    font_px = max(9, round(13 * clamp_scale(ui_scale) * BASE_UI_SCALE * clamp_scale(content_scale)))
    # Strip hardcoded colors/backgrounds and excessive spacing so MDX entries stay compact and theme-aware
    cleaned = INLINE_STYLE_STRIP_RE.sub("", raw_html)
    cleaned = FONT_COLOR_ATTR_RE.sub("", cleaned)
    cleaned = STYLE_ATTR_BG_RE.sub("", cleaned)
    cleaned = HEIGHT_ATTR_RE.sub("", cleaned)
    cleaned = BAD_CLOSE_TAG_RE.sub(r"</\1>", cleaned)
    cleaned = SELF_CLOSE_SPAN_RE.sub("", cleaned)
    cleaned = SELF_CLOSE_TD_RE.sub(r"<td\1></td>", cleaned)
    cleaned = EMPTY_LINK_RE.sub("", cleaned)
    for _ in range(2):
        cleaned = EMPTY_TR_RE.sub("", cleaned)
        cleaned = EMPTY_BLOCK_RE.sub("", cleaned)
    cleaned = MULTI_BR_RE.sub("<br/>", cleaned)
    return (
        "<html><head><style>"
        f"body {{ color: {p['text']}; background-color: {p['surface']}; font-size: {font_px}px; line-height: 1.25; margin: 0; padding: 0; }}"
        f"a {{ color: {p['accent']}; text-decoration: none; }}"
        f"a:hover {{ text-decoration: underline; }}"
        f"b, strong {{ color: {p['secondary']}; }}"
        "p, div, h1, h2, h3, h4, h5, h6, ul, ol, li, table, tr, td { margin: 0; padding: 0; }"
        f"hr {{ border: none; border-top: 1px solid {p['divider']}; margin: 4px 0; }}"
        "</style></head><body>"
        f"{cleaned}"
        "</body></html>"
    )


def apply_global_scale(
    scale: float, theme_mode: str = "system", content_scale: float = 1.0
) -> tuple[float, bool]:
    s = clamp_scale(scale)
    eff = s * BASE_UI_SCALE
    is_dark = resolve_is_dark(theme_mode)
    app = QApplication.instance()
    if app is not None:
        app.setStyleSheet(build_style(s, is_dark=is_dark, content_scale=content_scale))
        font = QFont()
        font.setFamilies(FONT_FAMILIES)
        font.setPointSize(max(7, round(10 * eff)))
        app.setFont(font)
    return s, is_dark


class LookupWorker(QThread):
    lookup_done = pyqtSignal(object)

    def __init__(self, query: str, cfg: AppConfig, parent: QWidget | None = None):
        super().__init__(parent)
        self._query = query
        self._cfg = cfg

    def run(self) -> None:
        try:
            result = lookup(self._query, self._cfg)
        except Exception as exc:
            result = LookupResult(
                self._query,
                "AUTO",
                self._cfg.provider.upper(),
                "",
                "",
                0,
                error=str(exc),
            )
        self.lookup_done.emit(result)


class IndexWorker(QThread):
    index_done = pyqtSignal(int, int, str)

    def __init__(self, mdx_dir: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._mdx_dir = mdx_dir

    def run(self) -> None:
        try:
            file_count, total = rebuild_all_indexes(self._mdx_dir)
            self.index_done.emit(file_count, total, "")
        except Exception as exc:
            self.index_done.emit(0, 0, str(exc))


class SettingsDialog(QDialog):
    def __init__(self, cfg: AppConfig, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("设置 · Word Lens")
        self.setMinimumWidth(440)
        self.cfg = cfg
        self._index_worker: IndexWorker | None = None

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.provider_combo = QComboBox()
        self.provider_combo.addItem("免 Key（免费词典 + 翻译）", "free")
        self.provider_combo.addItem("MDX 本地词典（离线，多语种）", "mdx")
        self.provider_combo.addItem("Gemini API（AI Studio）", "gemini")
        self.provider_combo.addItem("OpenAI 兼容（DeepSeek 等）", "openai")
        idx = self.provider_combo.findData(cfg.provider)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)
        form.addRow("查词引擎", self.provider_combo)

        mdx_row = QHBoxLayout()
        self.mdx_dir_edit = QLineEdit(cfg.mdx_dir)
        self.mdx_dir_edit.setPlaceholderText("选择存放 .mdx 词典的文件夹")
        mdx_row.addWidget(self.mdx_dir_edit)
        browse_btn = QPushButton("浏览")
        browse_btn.clicked.connect(self._browse_mdx_dir)
        mdx_row.addWidget(browse_btn)
        self.rebuild_btn = QPushButton("重建索引")
        self.rebuild_btn.clicked.connect(self._rebuild_mdx_index)
        mdx_row.addWidget(self.rebuild_btn)
        form.addRow("MDX 目录", mdx_row)

        self.gemini_key = QLineEdit(cfg.gemini_api_key)
        self.gemini_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.gemini_key.setPlaceholderText("AIza...")
        form.addRow("Gemini Key", self.gemini_key)

        self.gemini_model = QLineEdit(cfg.gemini_model)
        form.addRow("Gemini 模型", self.gemini_model)

        self.openai_base = QLineEdit(cfg.openai_base_url)
        self.openai_base.setPlaceholderText("https://api.deepseek.com/v1")
        form.addRow("兼容 Base URL", self.openai_base)

        self.openai_key = QLineEdit(cfg.openai_api_key)
        self.openai_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.openai_key.setPlaceholderText("sk-...")
        form.addRow("兼容 API Key", self.openai_key)

        self.openai_model = QLineEdit(cfg.openai_model)
        form.addRow("兼容模型", self.openai_model)

        self.proxy_input = QLineEdit(cfg.proxy_url)
        self.proxy_input.setPlaceholderText("留空直连，例：http://127.0.0.1:7890")
        form.addRow("本地代理", self.proxy_input)

        proxy_flags = QHBoxLayout()
        self.chk_proxy_gemini = QCheckBox("Gemini 走代理")
        self.chk_proxy_gemini.setChecked(cfg.use_proxy_for_gemini)
        self.chk_proxy_openai = QCheckBox("兼容走代理")
        self.chk_proxy_openai.setChecked(cfg.use_proxy_for_openai)
        self.chk_proxy_free = QCheckBox("免 Key 走代理")
        self.chk_proxy_free.setChecked(cfg.use_proxy_for_free)
        proxy_flags.addWidget(self.chk_proxy_gemini)
        proxy_flags.addWidget(self.chk_proxy_openai)
        proxy_flags.addWidget(self.chk_proxy_free)
        form.addRow("代理范围", proxy_flags)

        self.chk_fallback = QCheckBox("MDX 未收录或 AI 失败时自动切免 Key 兜底")
        self.chk_fallback.setChecked(cfg.fallback_to_free)
        form.addRow("", self.chk_fallback)

        self.max_len_spin = QSpinBox()
        self.max_len_spin.setRange(20, 500)
        self.max_len_spin.setValue(cfg.clipboard_max_len)
        self.max_len_spin.setSuffix(" 字符")
        form.addRow("剪贴板上限", self.max_len_spin)

        self.ui_scale_spin = QSpinBox()
        self.ui_scale_spin.setRange(int(UI_SCALE_MIN * 100), int(UI_SCALE_MAX * 100))
        self.ui_scale_spin.setSingleStep(5)
        self.ui_scale_spin.setValue(round(clamp_scale(cfg.ui_scale) * 100))
        self.ui_scale_spin.setSuffix(" %")
        form.addRow("UI 缩放", self.ui_scale_spin)

        self.content_scale_spin = QSpinBox()
        self.content_scale_spin.setRange(int(UI_SCALE_MIN * 100), int(UI_SCALE_MAX * 100))
        self.content_scale_spin.setSingleStep(5)
        self.content_scale_spin.setValue(round(clamp_scale(cfg.content_scale) * 100))
        self.content_scale_spin.setSuffix(" %")
        form.addRow("正文字体", self.content_scale_spin)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("跟随系统（白天绿 / 夜间黑橙）", "system")
        self.theme_combo.addItem("浅色（米白 + 深绿）", "light")
        self.theme_combo.addItem("深色（黑 + 橘 + 暖砂灰）", "dark")
        tidx = self.theme_combo.findData(cfg.theme_mode)
        if tidx >= 0:
            self.theme_combo.setCurrentIndex(tidx)
        form.addRow("外观主题", self.theme_combo)

        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("保存")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _browse_mdx_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "选择 MDX 词典目录", self.mdx_dir_edit.text().strip() or ""
        )
        if folder:
            self.mdx_dir_edit.setText(folder)

    def _rebuild_mdx_index(self) -> None:
        folder = self.mdx_dir_edit.text().strip()
        if not folder:
            QMessageBox.warning(self, "提示", "请先选择 MDX 词典目录")
            return
        if self._index_worker and self._index_worker.isRunning():
            return
        self.rebuild_btn.setEnabled(False)
        self.rebuild_btn.setText("索引中...")
        self._index_worker = IndexWorker(folder, self)
        self._index_worker.index_done.connect(self._on_index_finished)
        self._index_worker.start()

    def _on_index_finished(self, file_count: int, total: int, err: str) -> None:
        self.rebuild_btn.setEnabled(True)
        self.rebuild_btn.setText("重建索引")
        if err:
            QMessageBox.warning(self, "索引失败", err)
        else:
            QMessageBox.information(
                self, "索引完成", f"已索引 {file_count} 本词典，共 {total} 条词条。"
            )

    def _save(self) -> None:
        self.cfg.provider = str(self.provider_combo.currentData())
        self.cfg.mdx_dir = self.mdx_dir_edit.text().strip()
        self.cfg.gemini_api_key = self.gemini_key.text().strip()
        self.cfg.gemini_model = self.gemini_model.text().strip() or "gemini-2.5-flash"
        self.cfg.openai_base_url = (
            self.openai_base.text().strip() or "https://api.deepseek.com/v1"
        )
        self.cfg.openai_api_key = self.openai_key.text().strip()
        self.cfg.openai_model = self.openai_model.text().strip() or "deepseek-chat"
        self.cfg.proxy_url = self.proxy_input.text().strip()
        self.cfg.use_proxy_for_gemini = self.chk_proxy_gemini.isChecked()
        self.cfg.use_proxy_for_openai = self.chk_proxy_openai.isChecked()
        self.cfg.use_proxy_for_free = self.chk_proxy_free.isChecked()
        self.cfg.fallback_to_free = self.chk_fallback.isChecked()
        self.cfg.clipboard_max_len = self.max_len_spin.value()
        self.cfg.ui_scale = clamp_scale(self.ui_scale_spin.value() / 100.0)
        self.cfg.content_scale = clamp_scale(self.content_scale_spin.value() / 100.0)
        self.cfg.theme_mode = str(self.theme_combo.currentData())
        save_config(self.cfg)
        self.accept()


class VocabDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("生词本 · Word Lens")
        self.resize(520, 440)
        self._entries = []

        layout = QVBoxLayout(self)

        top_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索生词或释义...")
        self.search_input.textChanged.connect(self._reload)
        top_row.addWidget(self.search_input)
        export_btn = QPushButton("导出 MD")
        export_btn.clicked.connect(self._export)
        top_row.addWidget(export_btn)
        layout.addLayout(top_row)

        self.list_widget = QListWidget()
        self.list_widget.currentRowChanged.connect(self._show_selected)
        layout.addWidget(self.list_widget, stretch=2)

        self.detail_view = QTextEdit()
        self.detail_view.setReadOnly(True)
        layout.addWidget(self.detail_view, stretch=2)

        bottom_row = QHBoxLayout()
        self.count_label = QLabel("")
        self.count_label.setObjectName("Status")
        bottom_row.addWidget(self.count_label)
        bottom_row.addStretch()
        del_btn = QPushButton("删除选中")
        del_btn.clicked.connect(self._delete_selected)
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        bottom_row.addWidget(del_btn)
        bottom_row.addWidget(close_btn)
        layout.addLayout(bottom_row)

        self._reload()

    def _reload(self) -> None:
        self._entries = list_entries(self.search_input.text())
        self.list_widget.clear()
        for e in self._entries:
            label = f"{e.query}"
            if e.phonetic:
                label += f"  {e.phonetic}"
            label += f"   [{e.direction}]"
            self.list_widget.addItem(QListWidgetItem(label))
        self.count_label.setText(f"共 {len(self._entries)} 条")
        if self._entries:
            self.list_widget.setCurrentRow(0)
        else:
            self.detail_view.clear()

    def _show_selected(self, row: int) -> None:
        if 0 <= row < len(self._entries):
            e = self._entries[row]
            meta = f"{e.query}"
            if e.phonetic:
                meta += f"  {e.phonetic}"
            meta += f"\n{e.direction} · {e.engine} · {e.saved_at}\n\n{e.meaning}"
            self.detail_view.setPlainText(meta)
        else:
            self.detail_view.clear()

    def _delete_selected(self) -> None:
        row = self.list_widget.currentRow()
        if 0 <= row < len(self._entries):
            remove_entry(self._entries[row].query)
            self._reload()

    def _export(self) -> None:
        out = export_markdown()
        QMessageBox.information(self, "导出成功", f"已导出到：\n{out}")


class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.cfg = load_config()
        self.last_clipboard = ""
        self.current_result: LookupResult | None = None
        self._worker: LookupWorker | None = None

        self.setWindowTitle("Word Lens")
        self.resize(390, 580)
        self._apply_window_flags(initial=True)

        self._build_ui()
        self.result_view.viewport().installEventFilter(self)
        self._apply_layout_scale(self.cfg.ui_scale)
        self._bind_shortcuts()
        self._refresh_status()

        # Seed current clipboard so launching doesn't unexpectedly fire on stale content
        cb = QApplication.clipboard()
        self.last_clipboard = (cb.text() or "").strip()

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(650)
        self._poll_timer.timeout.connect(self._check_clipboard)
        if self.cfg.clipboard_enabled:
            self._poll_timer.start()

        self._current_is_dark = resolve_is_dark(self.cfg.theme_mode)
        self._theme_timer = QTimer(self)
        self._theme_timer.setInterval(5000)
        self._theme_timer.timeout.connect(self._sync_system_theme)
        self._theme_timer.start()

        app = QApplication.instance()
        if app is not None and hasattr(app, "styleHints"):
            hints = app.styleHints()
            if hasattr(hints, "colorSchemeChanged"):
                hints.colorSchemeChanged.connect(lambda *_: self._sync_system_theme())

    def _apply_window_flags(self, initial: bool = False) -> None:
        flags = self.windowFlags()
        if self.cfg.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if not initial:
            self.show()

    def _build_ui(self) -> None:
        self._root_layout = QVBoxLayout(self)
        root = self._root_layout
        root.setContentsMargins(14, 12, 14, 10)
        root.setSpacing(10)

        # Header bar
        self._header_layout = QHBoxLayout()
        header = self._header_layout
        header.setSpacing(6)
        brand = QLabel("WORD LENS")
        brand.setObjectName("BrandLabel")
        header.addWidget(brand)
        header.addStretch()

        self.pin_btn = QPushButton("置顶")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setChecked(self.cfg.always_on_top)
        self.pin_btn.clicked.connect(self._toggle_pin)
        header.addWidget(self.pin_btn)

        self.clip_btn = QPushButton("监听")
        self.clip_btn.setCheckable(True)
        self.clip_btn.setChecked(self.cfg.clipboard_enabled)
        self.clip_btn.clicked.connect(self._toggle_clipboard)
        header.addWidget(self.clip_btn)

        vocab_btn = QPushButton("生词")
        vocab_btn.clicked.connect(self._open_vocab)
        header.addWidget(vocab_btn)

        settings_btn = QPushButton("设置")
        settings_btn.clicked.connect(self._open_settings)
        header.addWidget(settings_btn)
        root.addLayout(header)

        # Input bar
        input_row = QHBoxLayout()
        input_row.setSpacing(6)
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("输入或直接复制单词、词组、短句...")
        self.input_edit.returnPressed.connect(self._on_manual_lookup)
        input_row.addWidget(self.input_edit)

        self.search_btn = QPushButton("查")
        self.search_btn.setObjectName("PrimaryBtn")
        self.search_btn.clicked.connect(self._on_manual_lookup)
        input_row.addWidget(self.search_btn)
        root.addLayout(input_row)

        # Result header
        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        self.query_label = QLabel("准备就绪")
        self.query_label.setObjectName("QueryTitle")
        self.query_label.setWordWrap(True)
        meta_row.addWidget(self.query_label, stretch=1)

        self.dir_badge = QLabel("AUTO")
        self.dir_badge.setObjectName("Badge")
        meta_row.addWidget(self.dir_badge)

        self.engine_badge = QLabel(self.cfg.provider.upper())
        self.engine_badge.setObjectName("Badge")
        meta_row.addWidget(self.engine_badge)
        root.addLayout(meta_row)

        self.phonetic_label = QLabel("")
        self.phonetic_label.setObjectName("Phonetic")
        self.phonetic_label.hide()
        root.addWidget(self.phonetic_label)

        # Single-dictionary switcher bar (shown only for MDX hits)
        self._dict_bar_widget = QWidget()
        self._dict_bar_layout = QHBoxLayout(self._dict_bar_widget)
        self._dict_bar_layout.setContentsMargins(0, 0, 0, 0)
        self._dict_bar_layout.setSpacing(4)
        self._dict_prev_btn = QPushButton("‹")
        self._dict_prev_btn.setObjectName("ScaleBtn")
        self._dict_prev_btn.clicked.connect(lambda: self._step_mdx_hit(-1))
        self._dict_bar_layout.addWidget(self._dict_prev_btn)
        self._dict_combo = QComboBox()
        self._dict_combo.currentIndexChanged.connect(self._select_mdx_hit)
        self._dict_bar_layout.addWidget(self._dict_combo, stretch=1)
        self._dict_next_btn = QPushButton("›")
        self._dict_next_btn.setObjectName("ScaleBtn")
        self._dict_next_btn.clicked.connect(lambda: self._step_mdx_hit(1))
        self._dict_bar_layout.addWidget(self._dict_next_btn)
        self._dict_bar_widget.hide()
        root.addWidget(self._dict_bar_widget)
        self._active_mdx_hit: MdxHit | None = None

        # Result content
        self.result_view = QTextEdit()
        self.result_view.setObjectName("ResultView")
        self.result_view.setReadOnly(True)
        self.result_view.document().setDocumentMargin(2)
        self.result_view.setPlaceholderText("复制外文或中文词句，这里会自动给出释义。")
        root.addWidget(self.result_view, stretch=1)

        # Action bar + independent content font scale controls
        action_row = QHBoxLayout()
        action_row.setSpacing(6)
        self.copy_btn = QPushButton("复制结果")
        self.copy_btn.clicked.connect(self._copy_result)
        self.copy_btn.setEnabled(False)
        action_row.addWidget(self.copy_btn)

        self.save_btn = QPushButton("★ 收藏生词")
        self.save_btn.setObjectName("SaveBtn")
        self.save_btn.setCheckable(True)
        self.save_btn.clicked.connect(self._toggle_save_vocab)
        self.save_btn.setEnabled(False)
        action_row.addWidget(self.save_btn)
        action_row.addStretch()

        self.font_out_btn = QPushButton("字-")
        self.font_out_btn.setObjectName("ScaleBtn")
        self.font_out_btn.setToolTip("缩小正文字体（也可在框内 Ctrl+滚轮）")
        self.font_out_btn.clicked.connect(lambda: self._step_content_scale(-UI_SCALE_STEP))
        action_row.addWidget(self.font_out_btn)

        self.font_reset_btn = QPushButton("100%")
        self.font_reset_btn.setObjectName("ScaleBtn")
        self.font_reset_btn.setToolTip("重置正文字体大小")
        self.font_reset_btn.clicked.connect(lambda: self._set_content_scale(1.0))
        action_row.addWidget(self.font_reset_btn)

        self.font_in_btn = QPushButton("字+")
        self.font_in_btn.setObjectName("ScaleBtn")
        self.font_in_btn.setToolTip("放大正文字体（也可在框内 Ctrl+滚轮）")
        self.font_in_btn.clicked.connect(lambda: self._step_content_scale(UI_SCALE_STEP))
        action_row.addWidget(self.font_in_btn)

        root.addLayout(action_row)

        # Status bar + compact UI scale controls
        status_row = QHBoxLayout()
        status_row.setSpacing(4)
        self.status_label = QLabel("")
        self.status_label.setObjectName("Status")
        status_row.addWidget(self.status_label, stretch=1)

        self.zoom_out_btn = QPushButton("A-")
        self.zoom_out_btn.setObjectName("ScaleBtn")
        self.zoom_out_btn.setToolTip("缩小 UI (Ctrl+-)")
        self.zoom_out_btn.clicked.connect(lambda: self._step_ui_scale(-UI_SCALE_STEP))
        status_row.addWidget(self.zoom_out_btn)

        self.zoom_reset_btn = QPushButton("100%")
        self.zoom_reset_btn.setObjectName("ScaleBtn")
        self.zoom_reset_btn.setToolTip("重置 UI 缩放 (Ctrl+0)")
        self.zoom_reset_btn.clicked.connect(lambda: self._set_ui_scale(1.0))
        status_row.addWidget(self.zoom_reset_btn)

        self.zoom_in_btn = QPushButton("A+")
        self.zoom_in_btn.setObjectName("ScaleBtn")
        self.zoom_in_btn.setToolTip("放大 UI (Ctrl++)")
        self.zoom_in_btn.clicked.connect(lambda: self._step_ui_scale(UI_SCALE_STEP))
        status_row.addWidget(self.zoom_in_btn)

        root.addLayout(status_row)

    def _bind_shortcuts(self) -> None:
        for key in ("Ctrl++", "Ctrl+="):
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(lambda: self._step_ui_scale(UI_SCALE_STEP))
        sc_out = QShortcut(QKeySequence("Ctrl+-"), self)
        sc_out.activated.connect(lambda: self._step_ui_scale(-UI_SCALE_STEP))
        sc_reset = QShortcut(QKeySequence("Ctrl+0"), self)
        sc_reset.activated.connect(lambda: self._set_ui_scale(1.0))

    def _apply_layout_scale(self, scale: float) -> None:
        s = clamp_scale(scale)
        eff = s * BASE_UI_SCALE
        self._root_layout.setContentsMargins(
            max(6, round(14 * eff)),
            max(6, round(12 * eff)),
            max(6, round(14 * eff)),
            max(5, round(10 * eff)),
        )
        self._root_layout.setSpacing(max(4, round(10 * eff)))
        self._header_layout.setSpacing(max(3, round(6 * eff)))
        self.zoom_reset_btn.setText(f"{round(s * 100)}%")
        self.font_reset_btn.setText(f"{round(clamp_scale(self.cfg.content_scale) * 100)}%")

    def _rerender_active_mdx(self) -> None:
        if self._active_mdx_hit is not None:
            self.result_view.setHtml(
                render_mdx_html(
                    self._active_mdx_hit.html,
                    self._current_is_dark,
                    self.cfg.ui_scale,
                    self.cfg.content_scale,
                )
            )

    def _set_ui_scale(self, scale: float) -> None:
        new_scale, is_dark = apply_global_scale(
            scale, self.cfg.theme_mode, self.cfg.content_scale
        )
        self.cfg.ui_scale = new_scale
        self._current_is_dark = is_dark
        self._apply_layout_scale(new_scale)
        self._rerender_active_mdx()
        save_config(self.cfg)

    def _set_content_scale(self, scale: float) -> None:
        new_cs = clamp_scale(scale)
        self.cfg.content_scale = new_cs
        apply_global_scale(self.cfg.ui_scale, self.cfg.theme_mode, new_cs)
        self.font_reset_btn.setText(f"{round(new_cs * 100)}%")
        self._rerender_active_mdx()
        save_config(self.cfg)

    def _step_content_scale(self, delta: float) -> None:
        self._set_content_scale(self.cfg.content_scale + delta)

    def _sync_system_theme(self) -> None:
        if self.cfg.theme_mode != "system":
            return
        is_dark = detect_system_dark()
        if is_dark != self._current_is_dark:
            self._current_is_dark = is_dark
            apply_global_scale(
                self.cfg.ui_scale, self.cfg.theme_mode, self.cfg.content_scale
            )
            self._rerender_active_mdx()

    def _step_ui_scale(self, delta: float) -> None:
        self._set_ui_scale(self.cfg.ui_scale + delta)

    def eventFilter(self, obj, event: QEvent) -> bool:
        if (
            obj is self.result_view.viewport()
            and event.type() == QEvent.Type.Wheel
            and isinstance(event, QWheelEvent)
            and (event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        ):
            delta_y = event.angleDelta().y()
            if delta_y > 0:
                self._step_content_scale(0.05)
            elif delta_y < 0:
                self._step_content_scale(-0.05)
            return True
        return super().eventFilter(obj, event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta_y = event.angleDelta().y()
            if delta_y > 0:
                self._step_ui_scale(0.05)
            elif delta_y < 0:
                self._step_ui_scale(-0.05)
            event.accept()
            return
        super().wheelEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        if (
            event.type() == QEvent.Type.ActivationChange
            and self.isActiveWindow()
            and self.cfg.clipboard_enabled
        ):
            self._check_clipboard()
        super().changeEvent(event)

    def _toggle_pin(self) -> None:
        self.cfg.always_on_top = self.pin_btn.isChecked()
        save_config(self.cfg)
        self._apply_window_flags()

    def _toggle_clipboard(self) -> None:
        self.cfg.clipboard_enabled = self.clip_btn.isChecked()
        save_config(self.cfg)
        if self.cfg.clipboard_enabled:
            self.last_clipboard = (QApplication.clipboard().text() or "").strip()
            self._poll_timer.start()
        else:
            self._poll_timer.stop()
        self._refresh_status()

    def _check_clipboard(self) -> None:
        text = (QApplication.clipboard().text() or "").strip()
        if not text or text == self.last_clipboard:
            return
        self.last_clipboard = text
        if is_ignorable_clipboard(text, self.cfg.clipboard_max_len):
            return
        self.input_edit.setText(text)
        self._start_lookup(text)

    def _on_manual_lookup(self) -> None:
        text = self.input_edit.text().strip()
        if not text:
            return
        self.last_clipboard = text
        self._start_lookup(text)

    def _start_lookup(self, query: str) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.search_btn.setEnabled(False)
        self.query_label.setText(query)
        self.phonetic_label.hide()
        self._clear_dict_bar()
        self._active_mdx_hit = None
        self.result_view.setPlainText("查询中...")
        self.copy_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.status_label.setText(f"正在通过 {self.cfg.provider.upper()} 查询...")

        self._worker = LookupWorker(query, self.cfg, self)
        self._worker.lookup_done.connect(self._on_lookup_finished)
        self._worker.start()

    def _on_lookup_finished(self, result: LookupResult) -> None:
        self.search_btn.setEnabled(True)
        self.current_result = result
        self.query_label.setText(result.query)
        self.dir_badge.setText(result.direction)
        self.engine_badge.setText(result.engine)

        if result.phonetic:
            self.phonetic_label.setText(result.phonetic)
            self.phonetic_label.show()
        else:
            self.phonetic_label.hide()

        if result.error:
            self._clear_dict_bar()
            self._active_mdx_hit = None
            self.result_view.setPlainText(f"查询失败：\n{result.error}")
            self.copy_btn.setEnabled(False)
            self.save_btn.setEnabled(False)
            self._refresh_status(f"失败 · {result.elapsed_ms} ms")
            return

        if result.mdx_hits:
            self._populate_dict_bar(result.mdx_hits)
            self._select_mdx_hit(0)
        else:
            self._clear_dict_bar()
            self._active_mdx_hit = None
            self.result_view.setPlainText(result.content)
        self.copy_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        saved = is_saved(result.query)
        self.save_btn.setChecked(saved)
        self.save_btn.setText("★ 已收藏" if saved else "☆ 收藏生词")
        self._refresh_status(f"完成 · {result.elapsed_ms} ms")

    def _clear_dict_bar(self) -> None:
        self._dict_combo.blockSignals(True)
        self._dict_combo.clear()
        self._dict_combo.blockSignals(False)
        self._dict_bar_widget.hide()

    def _populate_dict_bar(self, hits: list[MdxHit]) -> None:
        self._dict_combo.blockSignals(True)
        self._dict_combo.clear()
        total = len(hits)
        for idx, hit in enumerate(hits):
            self._dict_combo.addItem(f"{hit.name}  ({idx + 1}/{total})")
        self._dict_combo.setCurrentIndex(0)
        self._dict_combo.blockSignals(False)
        can_cycle = total > 1
        self._dict_prev_btn.setEnabled(can_cycle)
        self._dict_next_btn.setEnabled(can_cycle)
        self._dict_bar_widget.show()

    def _step_mdx_hit(self, delta: int) -> None:
        if not self.current_result or not self.current_result.mdx_hits:
            return
        total = len(self.current_result.mdx_hits)
        if total <= 1:
            return
        next_idx = (self._dict_combo.currentIndex() + delta) % total
        self._dict_combo.setCurrentIndex(next_idx)

    def _select_mdx_hit(self, idx: int) -> None:
        if not self.current_result or not self.current_result.mdx_hits:
            return
        hits = self.current_result.mdx_hits
        if not (0 <= idx < len(hits)):
            return
        hit = hits[idx]
        self._active_mdx_hit = hit
        self.current_result.content = hit.text
        self.current_result.html = hit.html
        self.result_view.setHtml(
            render_mdx_html(
                hit.html,
                self._current_is_dark,
                self.cfg.ui_scale,
                self.cfg.content_scale,
            )
        )

    def _copy_result(self) -> None:
        if not self.current_result or self.current_result.error:
            return
        text = self.current_result.content
        self.last_clipboard = text.strip()
        QApplication.clipboard().setText(text)
        self._refresh_status("已复制结果")

    def _toggle_save_vocab(self) -> None:
        if not self.current_result or self.current_result.error:
            return
        r = self.current_result
        if self.save_btn.isChecked():
            engine_tag = (
                f"MDX · {self._active_mdx_hit.name}"
                if self._active_mdx_hit is not None
                else r.engine
            )
            total = add_entry(r.query, r.direction, r.phonetic, r.content, engine_tag)
            self.save_btn.setText("★ 已收藏")
            self._refresh_status(f"已存入生词本（共 {total} 条）")
        else:
            total = remove_entry(r.query)
            self.save_btn.setText("☆ 收藏生词")
            self._refresh_status(f"已移出生词本（共 {total} 条）")

    def _open_vocab(self) -> None:
        dlg = VocabDialog(self)
        dlg.exec()
        if self.current_result and not self.current_result.error:
            saved = is_saved(self.current_result.query)
            self.save_btn.setChecked(saved)
            self.save_btn.setText("★ 已收藏" if saved else "☆ 收藏生词")
        self._refresh_status()

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.engine_badge.setText(self.cfg.provider.upper())
            self._set_ui_scale(self.cfg.ui_scale)
            self._refresh_status("设置已保存")

    def _refresh_status(self, extra: str = "") -> None:
        state = "监听中" if self.cfg.clipboard_enabled else "已暂停监听"
        total = count_entries()
        parts = [state, f"生词 {total}"]
        if extra:
            parts.append(extra)
        self.status_label.setText("  ·  ".join(parts))


def main() -> None:
    import traceback
    from config import DATA_DIR

    def _excepthook(exc_type, exc_val, exc_tb) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        (DATA_DIR / "error.log").write_text(
            "".join(traceback.format_exception(exc_type, exc_val, exc_tb)),
            encoding="utf-8",
        )
        try:
            sys.__excepthook__(exc_type, exc_val, exc_tb)
        except Exception:
            pass  # pythonw on Windows has no stderr

    sys.excepthook = _excepthook
    if IS_WINDOWS:
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("WordLens.App")
        except Exception:
            pass
    app = QApplication(sys.argv)
    cfg = load_config()
    apply_global_scale(cfg.ui_scale, cfg.theme_mode, cfg.content_scale)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
