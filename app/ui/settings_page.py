# -*- coding: utf-8 -*-
"""设置页面：配色方案（预设 + 自定义主题）、日/夜模式、标题栏、全局热键、
应用卡片图标开关、启动图（模式/尺寸/自添加图管理）、自定义背景图（含模糊度）、
面板不透明度、缓存清理、配置导入导出与检查更新"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from PySide6.QtCore import QSize, Qt, QUrl, QTimer, Signal
from PySide6.QtGui import (QColor, QDesktopServices, QKeySequence, QLinearGradient,
                           QPainter, QPixmap)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QProgressBar, QPushButton, QRadioButton, QScrollArea,
                               QSizePolicy, QSlider, QTextEdit, QVBoxLayout, QWidget)

from app.core import config, updater
from app.core.hotkey import parse_hotkey
from app.core.theme import (CUSTOM_SCHEME, DEFAULT_SKIN, FONT_STACK,
                            SCHEME_DESCS, scheme_names, palette)
from app.ui.dialogs import AppDialog, AppMessageBox, SquareMenu
from app.ui.flow_layout import FlowLayout
from app.ui import icons

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

OPACITY_MIN = 20   # 面板不透明度下限（%）：再低会让界面几乎不可见


class ElidedLabel(QLabel):
    """单行省略标签：文本过长时用 … 截断，并且不会撑宽父容器。

    启动图自定义文件名往往很长（如 xxx_4k_wallpaper_final.png），
    早期用普通 QLabel 直接把设置页整体撑宽，看起来像"页面被放大/字号不一致"。
    这里固定只占 1 行宽度、水平方向给 0 的最小尺寸，配合 resizeEvent 重新省略。
    """

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = text
        self.setWordWrap(False)
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(0)
        self.setText(text)

    def setText(self, text):          # noqa: N802 (Qt 命名)
        self._full = text or ""
        self.setToolTip(self._full if self._full else "")
        self._apply_elide()

    def fullText(self):               # noqa: N802
        return self._full

    def resizeEvent(self, e):         # noqa: N802
        super().resizeEvent(e)
        self._apply_elide()

    def _apply_elide(self):
        fm = self.fontMetrics()
        avail = max(0, self.width())
        if avail <= 0:
            super().setText(self._full)
            return
        super().setText(fm.elidedText(self._full, Qt.ElideMiddle, avail))

# 取色器预设色板（与主题友好的常用色）
PRESET_COLORS = [
    "#E74C3C", "#E15A6B", "#ED8B2D", "#D19C2F", "#8BC34A", "#3EB489",
    "#2FA8A0", "#78C7D2", "#89C2FF", "#3F5AA9", "#694D9F", "#9B7EDE",
    "#F8B5D0", "#E2725B", "#98B6C2", "#5E6A73", "#2A2F36", "#173247",
]

# 自定义主题可调项：key -> (显示名, 默认色)
THEME_KEYS = [
    ("brand", "主题色\n(标题栏)", "#89C2FF"),
    ("text", "字体颜色", "#2A2F36"),
    ("bg", "应用背景颜色", "#E6F7FF"),
    ("sidebar", "侧栏按钮颜色", "#D8ECF9"),
    ("panel", "内容区域背景颜色", "#FFFFFF"),
]


def _lum_of(hexc):
    c = QColor(hexc)
    return (0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()) / 255


class HueBar(QWidget):
    """色相条：水平 0-359 度渐变，点击/拖动选色相"""
    hueChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(14)
        self._hue = 210
        self.setCursor(Qt.PointingHandCursor)

    def set_hue(self, h):
        self._hue = h % 360
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        grad = QLinearGradient(0, 0, self.width(), 0)
        for i in range(7):
            grad.setColorAt(i / 6.0, QColor.fromHsv((i * 60) % 360, 255, 255))
        p.fillRect(self.rect(), grad)
        x = self._hue / 359.0 * self.width()
        p.setPen(QColor("#FFFFFF"))
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(Qt.NoBrush)
        p.drawRect(int(x) - 2, 0, 4, self.height())
        p.end()

    def _pick(self, e):
        h = int(e.position().x() / max(1, self.width()) * 359)
        self._hue = max(0, min(359, h))
        self.update()
        self.hueChanged.emit(self._hue)

    def mousePressEvent(self, e):
        self._pick(e)

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._pick(e)


class SVCanvas(QWidget):
    """饱和度-亮度二维取色板"""
    svChanged = Signal(float, float)   # s, v (0-1)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hue = 210
        self._s, self._v = 0.45, 1.0
        self.setMinimumSize(220, 140)
        self.setCursor(Qt.CrossCursor)

    def set_hue(self, h):
        self._hue = h % 360
        self.update()

    def set_sv(self, s, v):
        self._s, self._v = s, v
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        base = QColor.fromHsv(self._hue, 255, 255)
        w, h = self.width(), self.height()
        g1 = QLinearGradient(0, 0, w, 0)
        g1.setColorAt(0, QColor("#FFFFFF"))
        g1.setColorAt(1, base)
        p.fillRect(self.rect(), g1)
        g2 = QLinearGradient(0, 0, 0, h)
        g2.setColorAt(0, QColor(0, 0, 0, 0))
        g2.setColorAt(1, QColor(0, 0, 0, 255))
        p.fillRect(self.rect(), g2)
        # 指示圈
        cx, cy = self._s * w, (1 - self._v) * h
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor("#FFFFFF"))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(int(cx) - 5, int(cy) - 5, 10, 10)
        p.setPen(QColor("#333333"))
        p.drawEllipse(int(cx) - 6, int(cy) - 6, 12, 12)
        p.end()

    def _pick(self, e):
        s = e.position().x() / max(1, self.width())
        v = 1 - e.position().y() / max(1, self.height())
        self._s = max(0.0, min(1.0, s))
        self._v = max(0.0, min(1.0, v))
        self.update()
        self.svChanged.emit(self._s, self._v)

    def mousePressEvent(self, e):
        self._pick(e)

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._pick(e)


class ColorPickerDialog(AppDialog):
    """方形取色器：SV 色板 + 色相条自由取色，附 HEX 输入与预设色板"""

    def __init__(self, parent, title, current):
        super().__init__(parent, title)
        self.setFixedWidth(400)
        self._syncing = False
        self.color = current if _HEX_RE.match(current or "") else "#89C2FF"
        c = self.content_layout()

        # SV 色板 + 色相条
        pick_row = QHBoxLayout()
        pick_row.setSpacing(10)
        self._sv = SVCanvas()
        self._sv.svChanged.connect(self._on_sv)
        pick_row.addWidget(self._sv, 1)
        self._hue_bar = HueBar()
        self._hue_bar.setFixedWidth(16)
        self._hue_bar.hueChanged.connect(self._on_hue)
        pick_row.addWidget(self._hue_bar)
        c.addLayout(pick_row)

        # 预览 + HEX
        prev_row = QHBoxLayout()
        prev_row.setSpacing(8)
        self._preview = QLabel()
        self._preview.setFixedHeight(36)
        self._preview.setAlignment(Qt.AlignCenter)
        prev_row.addWidget(self._preview, 1)
        prev_row.addWidget(QLabel("HEX"))
        self._hex_edit = QLineEdit(self.color)
        self._hex_edit.setFixedWidth(90)
        self._hex_edit.textChanged.connect(self._on_hex)
        prev_row.addWidget(self._hex_edit)
        c.addLayout(prev_row)

        # 预设色板
        g = QGridLayout()
        g.setSpacing(6)
        for i, col in enumerate(PRESET_COLORS):
            b = QPushButton()
            b.setFixedSize(36, 36)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                "QPushButton {{ background:{}; border:1px solid #99A6AE; }}"
                "QPushButton:hover {{ border:2px solid {}; }}".format(col, "#2A2F36"))
            b.clicked.connect(lambda _=False, cc=col: self._hex_edit.setText(cc))
            g.addWidget(b, i // 6, i % 6)
        c.addLayout(g)

        # 确定/取消
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("确定")
        ok.setObjectName("Accent")
        ok.clicked.connect(self.accept)
        btn_row.addWidget(cancel)
        btn_row.addWidget(ok)
        c.addLayout(btn_row)

        self._load_color(self.color)

    # -- 颜色同步 -----------------------------------------------------------
    def _load_color(self, hexc):
        """从 HEX 反推 hue/s/v 并刷新全部控件"""
        qc = QColor(hexc)
        h, s, _v = qc.hsvHue(), qc.hsvSaturationF(), qc.valueF()
        h = 210 if h < 0 else h
        self._syncing = True
        self._sv.set_hue(h)
        self._sv.set_sv(s, _v)
        self._hue_bar.set_hue(h)
        self._hex_edit.setText(hexc.upper())
        self._syncing = False
        self._update_preview()

    def _on_sv(self, s, v):
        if self._syncing:
            return
        qc = QColor.fromHsv(self._hue_bar._hue, int(s * 255), int(v * 255))
        self.color = qc.name().upper()
        self._syncing = True
        self._hex_edit.setText(self.color)
        self._syncing = False
        self._update_preview()

    def _on_hue(self, h):
        if self._syncing:
            return
        self._sv.set_hue(h)
        self._on_sv(self._sv._s, self._sv._v)

    def _on_hex(self, text):
        if self._syncing:
            return
        t = text.strip()
        if t and not t.startswith("#"):
            t = "#" + t
        if _HEX_RE.match(t):
            self._load_color(t.upper())

    def _update_preview(self):
        fg = "#2A2F36" if _lum_of(self.color) > 0.6 else "#FFFFFF"
        self._preview.setStyleSheet(
            "background:{}; border:1px solid #99A6AE; color:{};"
            "font-size:13px; font-weight:bold;".format(self.color, fg))
        self._preview.setText(self.color)

    @staticmethod
    def get_color(parent, title, current):
        dlg = ColorPickerDialog(parent, title, current)
        if dlg.exec():
            return dlg.color
        return None


class UpdateDialog(AppDialog):
    """发现新版本：展示更新日志 → 选择安装版/绿色版 → 加速下载 → 完成后自动更新"""

    def __init__(self, parent, info):
        super().__init__(parent, "发现新版本")
        self._info = info
        self._assets = info.get("assets", [])
        self._dest = ""
        self._asset = None
        self._radios = []
        self._last_t = 0.0
        self._last_got = 0
        self.setFixedWidth(470)
        c = self.content_layout()

        head = QLabel("最新版本 {}，当前 v{}".format(info["version"], config.APP_VER))
        head.setWordWrap(True)
        c.addWidget(head)

        notes = QTextEdit()
        notes.setObjectName("Notes")
        notes.setReadOnly(True)
        notes.setPlainText(info["notes"] or "（无更新说明）")
        notes.setFixedHeight(140)
        c.addWidget(notes)

        pick = QLabel("选择要下载的版本：")
        pick.setObjectName("Sub")
        c.addWidget(pick)
        self._group = QButtonGroup(self)
        want = "installer" if updater.running_is_installed() else "portable"
        checked = False
        for a in self._assets:
            rb = QRadioButton("{}    {:.0f} MB".format(a["label"], a["size"] / 1048576.0))
            rb.setCursor(Qt.PointingHandCursor)
            self._group.addButton(rb)
            c.addWidget(rb)
            self._radios.append((rb, a))
            if a["kind"] == want and not checked:
                rb.setChecked(True)
                checked = True
        if self._radios and not checked:
            self._radios[0][0].setChecked(True)
        if not self._assets:
            hint = QLabel("该版本发布页未附带可下载的安装包，请到发布页手动下载。")
            hint.setObjectName("Sub")
            hint.setWordWrap(True)
            c.addWidget(hint)
        else:
            tip = QLabel("已按当前运行方式预选「{}」，可自行切换。".format(
                "安装版" if want == "installer" else "绿色版"))
            tip.setObjectName("Sub")
            tip.setWordWrap(True)
            c.addWidget(tip)

        self._prog = QProgressBar()
        self._prog.setValue(0)
        self._prog.hide()
        c.addWidget(self._prog)
        self._status = QLabel("")
        self._status.setObjectName("Sub")
        self._status.setWordWrap(True)
        self._status.hide()
        c.addWidget(self._status)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        page_btn = QPushButton("打开发布页")
        page_btn.setObjectName("Ghost")
        page_btn.setCursor(Qt.PointingHandCursor)
        page_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(info["page"])))
        btn_row.addWidget(page_btn)
        self._dl_btn = QPushButton("下载并更新")
        self._dl_btn.setObjectName("Accent")
        self._dl_btn.setCursor(Qt.PointingHandCursor)
        self._dl_btn.setEnabled(bool(self._assets))
        self._dl_btn.clicked.connect(self._download)
        btn_row.addWidget(self._dl_btn)
        c.addLayout(btn_row)

    # -- 下载 -----------------------------------------------------------------
    def _selected(self):
        for rb, a in self._radios:
            if rb.isChecked():
                return a
        return None

    def _download(self):
        a = self._selected()
        if a is None or not a["url"]:
            return
        self._asset = a
        self._dl_btn.setEnabled(False)
        for rb, _ in self._radios:
            rb.setEnabled(False)
        self._prog.show()
        self._prog.setValue(0)
        self._status.show()
        self._status.setText("正在连接…")
        self._dest = os.path.join(tempfile.gettempdir(), a["name"])
        self._last_t, self._last_got = time.monotonic(), 0
        self._thread = _DownloadThread(a["url"], self._dest, self)
        self._thread.progress.connect(self._on_progress)
        self._thread.done.connect(self._on_downloaded)
        self._thread.fail.connect(self._on_download_fail)
        self._thread.start()

    def _on_progress(self, got, total):
        self._prog.setValue(int(got * 100 / total) if total else 0)
        now = time.monotonic()
        dt = now - self._last_t
        if dt < 0.4:
            return
        speed = (got - self._last_got) / dt if dt > 0 else 0
        self._last_t, self._last_got = now, got
        if not total:
            self._status.setText("{:.1f} MB   {}".format(got / 1048576.0, _rate(speed)))
            return
        txt = "{:.1f} / {:.1f} MB   {}   {:.0f}%".format(
            got / 1048576.0, total / 1048576.0, _rate(speed), got * 100.0 / total)
        if speed > 0 and total > got:
            txt += "   剩余约 {}".format(_eta((total - got) / speed))
        self._status.setText(txt)

    def _on_download_fail(self, msg):
        self._status.show()
        self._status.setText("下载失败：{}\n可重试，或点「打开发布页」手动下载。".format(msg))
        self._dl_btn.setEnabled(True)
        self._dl_btn.setText("重试下载")
        for rb, _ in self._radios:
            rb.setEnabled(True)

    def _on_downloaded(self, dest):
        self._prog.setValue(100)
        kind = self._asset["kind"]
        if kind == "installer":
            self._status.setText("下载完成。")
            if AppMessageBox.question(
                    self, "更新已就绪",
                    "安装包已下载完成。\n\n是否立即安装并重启程序？"
                    "（程序目录会被覆盖，配置与自添加内容保留）"):
                self._run_installer(dest)
        elif kind == "portable":
            if AppMessageBox.question(
                    self, "更新已就绪",
                    "绿色版已下载完成。\n\n是否立即解压覆盖当前程序目录并重启？"
                    "（配置与自添加内容保留）"):
                self._apply_portable(dest)
            else:
                self._reveal(dest)
        else:
            AppMessageBox.info(
                self, "下载完成",
                "绿色版压缩包已保存到：\n{}\n\n解压后覆盖当前程序目录即可完成更新。".format(dest))
            self._reveal(dest)

    def _reveal(self, path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(path)))
        self._status.show()
        self._status.setText("文件位置：{}".format(path))

    # -- 自动更新落地 ---------------------------------------------------------
    def _run_installer(self, path):
        self._status.setText("正在启动安装程序，本程序将随之重启…")
        try:
            subprocess.Popen([path, "--silent"])
        except OSError as e:
            self._status.setText("无法自动运行安装包（{}）；文件位置：{}".format(e, path))

    def _apply_portable(self, archive):
        self._status.setText("正在解压到暂存目录…")
        self._stage = _StageThread(archive, self)
        self._stage.progress.connect(
            lambda i, n: self._status.setText("正在解压到暂存目录… {}/{}".format(i, n)))
        self._stage.done.connect(self._on_staged)
        self._stage.fail.connect(self._on_download_fail)
        self._stage.start()

    def _on_staged(self, stage):
        target = (os.path.dirname(os.path.abspath(sys.executable))
                  if getattr(sys, "frozen", False) else os.getcwd())
        inner = stage
        subs = [n for n in os.listdir(stage) if os.path.isdir(os.path.join(stage, n))]
        files = [n for n in os.listdir(stage) if os.path.isfile(os.path.join(stage, n))]
        if len(subs) == 1 and not files:      # 压缩包内层是单一目录时取其内容作为覆盖源
            inner = os.path.join(stage, subs[0])
        try:
            script = _write_apply_script(inner, target)
        except OSError as e:
            self._on_download_fail("无法创建更新脚本：{}".format(e))
            return
        self._status.setText("即将退出并覆盖更新，完成后自动重启…")
        subprocess.Popen(["cmd", "/c", script],
                         creationflags=0x00000008 | 0x00000200, close_fds=True)
        QTimer.singleShot(400, QApplication.quit)


def _rate(bps):
    if bps >= 1048576:
        return "{:.1f} MB/s".format(bps / 1048576.0)
    return "{:.0f} KB/s".format(bps / 1024.0)


def _eta(seconds):
    if seconds >= 60:
        return "{} 分 {} 秒".format(int(seconds // 60), int(seconds % 60))
    return "{:.0f} 秒".format(seconds)


def _write_apply_script(src, target):
    """写延迟覆盖脚本：等本程序退出后 robocopy 覆盖目标目录并重启（只用系统自带工具）"""
    exe = os.path.join(target, "SCTools2.exe")
    path = os.path.join(tempfile.gettempdir(), "sctools2_apply.cmd")
    lines = [
        "@echo off",
        "setlocal",
        "for /l %%i in (1,1,60) do (",
        '  tasklist /fi "imagename eq SCTools2.exe" 2>nul | find /i "SCTools2.exe" >nul || goto copy',
        "  ping -n 2 127.0.0.1 >nul",
        ")",
        ":copy",
        'robocopy "{}" "{}" /E /R:5 /W:1 /NFL /NDL /NJH /NJS /NP >nul'.format(src, target),
        'start "" "{}"'.format(exe),
        'del "%~f0"',
    ]
    with open(path, "w", encoding="gbk") as f:
        f.write("\r\n".join(lines) + "\r\n")
    return path


class _DownloadThread(updater.FnThread):
    progress = Signal(int, int)

    def __init__(self, url, dest, parent=None):
        super().__init__(None, parent)
        self._url, self._dest = url, dest

    def run(self):
        try:
            updater.download(self._url, self._dest,
                             lambda g, t: self.progress.emit(g, t))
            self.done.emit(self._dest)
        except Exception as e:
            self.fail.emit(str(e))


class _StageThread(updater.FnThread):
    """把绿色版 zip 解压到暂存目录（先落地再覆盖，避免边改边跑）"""
    progress = Signal(int, int)

    def __init__(self, archive, parent=None):
        super().__init__(None, parent)
        self._archive = archive

    def run(self):
        stage = os.path.join(tempfile.gettempdir(), "SCTools2_update")
        try:
            shutil.rmtree(stage, ignore_errors=True)
            os.makedirs(stage, exist_ok=True)
            with zipfile.ZipFile(self._archive) as z:
                names = z.namelist()
                total = len(names)
                for i, n in enumerate(names):
                    z.extract(n, stage)
                    if i % 20 == 0 or i == total - 1:
                        self.progress.emit(i + 1, total)
            self.done.emit(stage)
        except Exception as e:
            self.fail.emit(str(e))


class HotkeyLabel(QLabel):
    """行内热键录制：点击后直接在原位按键完成录制，Esc 取消，无需弹窗"""
    captured = Signal(str)

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self._idle = text
        self._capturing = False
        self.setObjectName("Sub")
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("点击后按下新的快捷键组合（需含 Ctrl/Alt/Shift/Win）")
        self.setFocusPolicy(Qt.StrongFocus)

    def mousePressEvent(self, e):
        self._capturing = True
        self.setText("请按下组合键…")
        self.setFocus()
        super().mousePressEvent(e)

    def keyPressEvent(self, e):
        if not self._capturing:
            super().keyPressEvent(e)
            return
        key = e.key()
        m = e.modifiers()
        if key in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta,
                   Qt.Key_AltGr, Qt.Key_unknown):
            self.setText("已按住修饰键，继续按主键…")
            return
        if key == Qt.Key_Escape:  # 取消
            self._capturing = False
            self.setText(self._idle)
            return
        names = []
        if m & Qt.ControlModifier:
            names.append("Ctrl")
        if m & Qt.AltModifier:
            names.append("Alt")
        if m & Qt.ShiftModifier:
            names.append("Shift")
        if m & Qt.MetaModifier:
            names.append("Win")
        main = QKeySequence(key).toString()
        if not names or not main:
            self.setText("需包含 Ctrl/Alt/Shift/Win + 主键")
            return
        combo = "+".join(names + [main])
        if parse_hotkey(combo) is None:
            self.setText("不支持该主键，请用字母 / 数字 / F1-F12 / 空格")
            return
        self._capturing = False
        self._idle = combo
        self.setText(combo)
        self.captured.emit(combo)

    def focusOutEvent(self, e):
        # 点别处即取消录制
        if self._capturing:
            self._capturing = False
            self.setText(self._idle)
        super().focusOutEvent(e)


class ThemeDialog(AppDialog):
    """添加/编辑自定义主题：命名 + 主题色/字体/背景/侧栏/内容区 五项颜色自由搭配"""

    def __init__(self, parent, win, theme=None):
        super().__init__(parent, "添加主题" if not theme else "编辑主题")
        self._win = win
        self._theme = dict(theme) if theme else {}
        self.setFixedWidth(440)
        c = self.content_layout()

        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("主题名称"))
        self._name_edit = QLineEdit((theme or {}).get("name", "我的主题"))
        name_row.addWidget(self._name_edit, 1)
        c.addLayout(name_row)

        # 五项颜色色块（横排，块下小字名称）
        color_row = QHBoxLayout()
        color_row.setSpacing(12)
        self._color_btns = {}
        for key, label, default in THEME_KEYS:
            cell = QVBoxLayout()
            cell.setSpacing(4)
            b = QPushButton()
            b.setFixedSize(64, 48)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
            self._color_btns[key] = b
            cell.addWidget(b, 0, Qt.AlignHCenter)
            lbl = QLabel(label)
            lbl.setAlignment(Qt.AlignHCenter)
            lbl.setStyleSheet("font-size:10px; color:#72797F;")
            cell.addWidget(lbl)
            color_row.addLayout(cell)
        c.addLayout(color_row)

        # 实时预览条
        self._preview = QLabel()
        self._preview.setFixedHeight(40)
        c.addWidget(self._preview)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("保存")
        ok.setObjectName("Accent")
        ok.clicked.connect(self._save)
        btn_row.addWidget(cancel)
        btn_row.addWidget(ok)
        c.addLayout(btn_row)

        for key, _label, default in THEME_KEYS:
            self._refresh_btn(key, self._theme.get(key) or default)
        self._name_edit.textChanged.connect(lambda _: self._refresh_preview())

    def _refresh_btn(self, key, col):
        b = self._color_btns[key]
        b.setStyleSheet(
            "QPushButton {{ background:{}; border:1px solid #99A6AE; }}"
            "QPushButton:hover {{ border:2px solid #2A2F36; }}".format(col))
        b.setToolTip(col)
        self._theme[key] = col
        self._refresh_preview()

    def _pick(self, key):
        defaults = {k: d for k, _l, d in THEME_KEYS}
        labels = {k: l for k, l, _d in THEME_KEYS}
        cur = self._theme.get(key) or defaults[key]
        c = ColorPickerDialog.get_color(self, labels[key].replace("\n", ""), cur)
        if c:
            self._refresh_btn(key, c)

    def _refresh_preview(self):
        t = self._theme
        self._preview.setStyleSheet(
            "background:{}; border:1px solid #99A6AE; color:{};"
            "font-size:12px; font-weight:bold;".format(t.get("bg") or "#E6F7FF",
                                                       t.get("text") or "#2A2F36"))
        self._preview.setText("  {}  —  预览（标题栏 {}）".format(
            self._name_edit.text() or "未命名", t.get("brand") or "#89C2FF"))

    def _save(self):
        name = self._name_edit.text().strip() or "我的主题"
        self._theme["name"] = name
        themes = self._win.skin.setdefault("custom_themes", [])
        for i, t in enumerate(themes):
            if t.get("name") == name:
                themes[i] = self._theme
                break
        else:
            themes.append(self._theme)
        self.accept()


class Swatch(QFrame):
    """主题色块预览卡：主色（标题栏）+ 侧栏条 + 内容区卡片"""

    def __init__(self, page, name, custom=None):
        super().__init__()
        self._page = page
        self._name = name
        self._custom = custom          # 自定义主题 dict（None=预设）
        self.setObjectName("Swatch")
        self.setFixedSize(104, 64)
        self.setCursor(Qt.PointingHandCursor)
        inner = QVBoxLayout(self)
        inner.setContentsMargins(8, 8, 8, 6)
        inner.setSpacing(4)
        self._bar = QLabel()
        self._bar.setFixedHeight(6)
        self._card = QLabel()
        self._card.setFixedHeight(18)
        inner.addWidget(self._bar)
        inner.addWidget(self._card)
        inner.addStretch()
        self._text = QLabel(name)
        self._text.setStyleSheet("border:none; font-size:11px; font-family:{};".format(FONT_STACK))
        inner.addWidget(self._text)
        self.refresh()

    def refresh(self):
        if self._custom:
            p = palette(CUSTOM_SCHEME, "day", self._custom)
        else:
            p = palette(self._name)
        self.setStyleSheet(
            "QFrame#Swatch {{ background:{}; border:2px solid #66808080; }}"
            "QFrame#Swatch[selected=\"true\"] {{ border:2px solid {}; }}".format(p["titlebar"], p["accent"]))
        self._bar.setStyleSheet("background:{}; border:none;".format(p["sidebar"]))
        self._card.setStyleSheet("background:{}; border:1px solid {};".format(p["panel"], p["border"]))
        self._text.setStyleSheet("color:{}; border:none; font-size:11px; font-family:{};".format(
            p["text"], FONT_STACK))

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton and self._custom:
            m = SquareMenu(self)
            act_del = m.addAction("删除主题")
            act_edit = m.addAction("编辑主题")
            chosen = m.exec(e.globalPosition().toPoint())
            if chosen is act_del:
                self._page.delete_custom_theme(self._name)
            elif chosen is act_edit:
                self._page.edit_custom_theme(self._name)
            return
        self._page.select_scheme(self._name)


class AutoHideScroll(QScrollArea):
    """隐藏滚动条的滚动区：滚动时显示，停 1.2 秒后自动隐藏"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sb = self.verticalScrollBar()
        sb.setStyleSheet(
            "QScrollBar:vertical { background:transparent; width:6px; margin:0; }"
            "QScrollBar::handle:vertical { background:#66808A93; min-height:30px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }"
            "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:transparent; }")
        sb.setVisible(False)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(lambda: sb.setVisible(False))
        sb.valueChanged.connect(self._flash)

    def _flash(self, _):
        sb = self.verticalScrollBar()
        sb.setVisible(True)
        self._timer.start(1200)


class SplashPoolDialog(AppDialog):
    """管理自添加的启动图：列出用户目录内的图片并逐张删除（随包默认图不可删）"""

    def __init__(self, parent, on_change=None):
        super().__init__(parent, "管理启动图")
        self._on_change = on_change
        lay = self.content_layout()
        tip = QLabel("自添加的启动图保存在 %LOCALAPPDATA%\\SCTools\\splash，"
                     "删除后不再参与随机与自定义启动。")
        tip.setObjectName("Sub")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        self._host = QWidget()
        self._host_lay = QVBoxLayout(self._host)
        self._host_lay.setContentsMargins(0, 0, 0, 0)
        self._host_lay.setSpacing(6)
        lay.addWidget(self._host)
        self._rebuild()

    def _rebuild(self):
        while self._host_lay.count():
            item = self._host_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        from app.ui.splash import user_images
        files = user_images()
        if not files:
            empty = QLabel("暂无自添加的启动图。")
            empty.setObjectName("Sub")
            self._host_lay.addWidget(empty)
        for p in files:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)
            thumb = QLabel()
            thumb.setFixedSize(76, 46)
            pm = QPixmap(p)
            if not pm.isNull():
                thumb.setPixmap(pm.scaled(thumb.size(), Qt.KeepAspectRatio,
                                          Qt.SmoothTransformation))
            h.addWidget(thumb)
            name = QLabel(os.path.basename(p))
            h.addWidget(name, 1)
            btn = QPushButton("删除")
            btn.setObjectName("Ghost")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, f=p: self._delete(f))
            h.addWidget(btn)
            self._host_lay.addWidget(row)

    def _delete(self, path):
        if not AppMessageBox.question(self, "删除启动图",
                                      "确定删除「{}」？".format(os.path.basename(path))):
            return
        try:
            os.remove(path)
        except OSError as e:
            AppMessageBox.warning(self, "删除失败", str(e))
            return
        self._rebuild()
        if self._on_change:
            self._on_change()


class SettingsPage(QWidget):
    def __init__(self, parent_window):
        super().__init__()
        self._win = parent_window
        skin = self._win.skin

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = AutoHideScroll()
        outer.addWidget(scroll)

        body = QWidget()
        root = QVBoxLayout(body)
        root.setContentsMargins(24, 18, 24, 16)
        root.setSpacing(14)
        scroll.setWidget(body)

        title = QLabel("设置")
        title.setObjectName("PageTitle")
        root.addWidget(title)

        # 配色方案 + 日/夜模式
        sec1 = QFrame()
        sec1.setObjectName("Section")
        v1 = QVBoxLayout(sec1)
        v1.setContentsMargins(16, 14, 16, 14)
        v1.setSpacing(12)
        l1 = QLabel("配色方案（主色 = 标题栏，辅色 = 侧边栏与背景）")
        l1.setObjectName("GroupTitle")
        v1.addWidget(l1)
        sw_host = QWidget()
        self._sw_flow = FlowLayout(sw_host, spacing=10, fill_min=104)
        self._swatches = []
        for name in scheme_names():
            self._sw_flow.addWidget(Swatch(self, name))
        self._rebuild_custom_swatches()
        v1.addWidget(sw_host)
        # 当前方案描述
        self._desc_label = QLabel("")
        self._desc_label.setObjectName("Sub")
        self._desc_label.setWordWrap(True)
        v1.addWidget(self._desc_label)
        # 日/夜模式 + 标题栏按钮 + 应用卡片图标（同一行三组互斥选项）
        opt_row = QHBoxLayout()
        opt_row.setSpacing(8)
        l_mode = QLabel("日/夜模式")
        l_mode.setObjectName("GroupTitle")
        opt_row.addWidget(l_mode)
        self.btn_day = QPushButton("白天")
        self.btn_night = QPushButton("夜间")
        for b in (self.btn_day, self.btn_night):
            b.setObjectName("Ghost")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
        self._mode_group = QButtonGroup(self)
        self._mode_group.addButton(self.btn_day)
        self._mode_group.addButton(self.btn_night)
        self._mode_group.setExclusive(True)
        self.btn_day.clicked.connect(lambda: self.select_mode("day"))
        self.btn_night.clicked.connect(lambda: self.select_mode("night"))
        opt_row.addWidget(self.btn_day)
        opt_row.addWidget(self.btn_night)
        opt_row.addSpacing(24)
        l_tb = QLabel("标题栏按钮")
        l_tb.setObjectName("GroupTitle")
        opt_row.addWidget(l_tb)
        self.btn_tb_mac = QPushButton("Mac")
        self.btn_tb_sys = QPushButton("系统")
        for b in (self.btn_tb_mac, self.btn_tb_sys):
            b.setObjectName("Ghost")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
        self._tb_group = QButtonGroup(self)
        self._tb_group.addButton(self.btn_tb_mac)
        self._tb_group.addButton(self.btn_tb_sys)
        self._tb_group.setExclusive(True)
        self.btn_tb_mac.clicked.connect(lambda: self.select_titlebar_style("mac"))
        self.btn_tb_sys.clicked.connect(lambda: self.select_titlebar_style("system"))
        opt_row.addWidget(self.btn_tb_mac)
        opt_row.addWidget(self.btn_tb_sys)
        opt_row.addSpacing(24)
        l_icon = QLabel("应用卡片图标")
        l_icon.setObjectName("GroupTitle")
        opt_row.addWidget(l_icon)
        self.btn_icon_on = QPushButton("显示")
        self.btn_icon_off = QPushButton("隐藏")
        for b in (self.btn_icon_on, self.btn_icon_off):
            b.setObjectName("Ghost")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
        self._icon_group = QButtonGroup(self)
        self._icon_group.addButton(self.btn_icon_on)
        self._icon_group.addButton(self.btn_icon_off)
        self._icon_group.setExclusive(True)
        self.btn_icon_on.clicked.connect(lambda: self.select_tool_icons(True))
        self.btn_icon_off.clicked.connect(lambda: self.select_tool_icons(False))
        (self.btn_icon_on if skin.get("show_tool_icons", True) else self.btn_icon_off).setChecked(True)
        opt_row.addWidget(self.btn_icon_on)
        opt_row.addWidget(self.btn_icon_off)
        opt_row.addStretch()
        v1.addLayout(opt_row)
        # 全局热键开关 + 行内自定义（点击热键文字直接按键录制，无弹窗）
        hk_row = QHBoxLayout()
        hk_row.setSpacing(8)
        l_hk = QLabel("全局热键")
        l_hk.setObjectName("GroupTitle")
        hk_row.addWidget(l_hk)
        self.lbl_hotkey = HotkeyLabel(self._win.skin.get("hotkey_label", "Ctrl+Alt+S"))
        self.lbl_hotkey.captured.connect(self._on_hotkey_captured)
        hk_row.addWidget(self.lbl_hotkey)
        hk_row.addStretch()
        self.btn_hk_on = QPushButton("开启")
        self.btn_hk_off = QPushButton("关闭")
        for b in (self.btn_hk_on, self.btn_hk_off):
            b.setObjectName("Ghost")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
        self._hk_group = QButtonGroup(self)
        self._hk_group.addButton(self.btn_hk_on)
        self._hk_group.addButton(self.btn_hk_off)
        self._hk_group.setExclusive(True)
        self.btn_hk_on.clicked.connect(lambda: self.select_hotkey(True))
        self.btn_hk_off.clicked.connect(lambda: self.select_hotkey(False))
        (self.btn_hk_on if skin.get("global_hotkey", True) else self.btn_hk_off).setChecked(True)
        hk_row.addWidget(self.btn_hk_on)
        hk_row.addWidget(self.btn_hk_off)
        v1.addLayout(hk_row)
        # 自动检查更新：启动后静默检查新版本（不打扰；发现新版本才提示）
        au_row = QHBoxLayout()
        au_row.setSpacing(8)
        l_au = QLabel("自动检查更新")
        l_au.setObjectName("GroupTitle")
        au_row.addWidget(l_au)
        au_row.addStretch()
        self.btn_au_on = QPushButton("开启")
        self.btn_au_off = QPushButton("关闭")
        for b in (self.btn_au_on, self.btn_au_off):
            b.setObjectName("Ghost")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
        self._au_group = QButtonGroup(self)
        self._au_group.addButton(self.btn_au_on)
        self._au_group.addButton(self.btn_au_off)
        self._au_group.setExclusive(True)
        self.btn_au_on.clicked.connect(lambda: self.select_auto_update(True))
        self.btn_au_off.clicked.connect(lambda: self.select_auto_update(False))
        (self.btn_au_on if skin.get("auto_check_update", False) else self.btn_au_off).setChecked(True)
        au_row.addWidget(self.btn_au_on)
        au_row.addWidget(self.btn_au_off)
        v1.addLayout(au_row)
        # 启动图：随机（默认图+自添加图池）/自定义/关闭，自添加图复制进用户启动图目录
        sp_row = QHBoxLayout()
        sp_row.setSpacing(8)
        l_sp = QLabel("启动图")
        l_sp.setObjectName("GroupTitle")
        l_sp.setFixedWidth(64)
        sp_row.addWidget(l_sp)
        self.btn_sp_random = QPushButton("随机")
        self.btn_sp_custom = QPushButton("自定义")
        self.btn_sp_off = QPushButton("关闭")
        for b in (self.btn_sp_random, self.btn_sp_custom, self.btn_sp_off):
            b.setObjectName("Ghost")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedWidth(72)   # 固定宽度：避免被同行长文本挤压导致字号观感不一
        self._sp_group = QButtonGroup(self)
        for b in (self.btn_sp_random, self.btn_sp_custom, self.btn_sp_off):
            self._sp_group.addButton(b)
        self._sp_group.setExclusive(True)
        self.btn_sp_random.clicked.connect(lambda: self.select_splash("random"))
        self.btn_sp_custom.clicked.connect(lambda: self.select_splash("custom"))
        self.btn_sp_off.clicked.connect(lambda: self.select_splash("off"))
        sp_row.addWidget(self.btn_sp_random)
        sp_row.addWidget(self.btn_sp_custom)
        sp_row.addWidget(self.btn_sp_off)
        sp_row.addSpacing(12)
        # 尺寸滑条：图片短边占屏幕短边的百分比，实时拖拽调节
        l_sp_size = QLabel("尺寸")
        l_sp_size.setObjectName("GroupTitle")
        sp_row.addWidget(l_sp_size)
        self.sl_splash = QSlider(Qt.Horizontal)
        self.sl_splash.setRange(5, 80)
        self.sl_splash.setValue(int(skin.get("splash_ratio", 10)))
        self.sl_splash.setFixedWidth(140)
        self.sl_splash.setCursor(Qt.PointingHandCursor)
        self.lbl_sp_ratio = QLabel("{}%".format(self.sl_splash.value()))
        self.lbl_sp_ratio.setObjectName("Sub")
        self.lbl_sp_ratio.setFixedWidth(38)   # 固定宽度，避免百分比变化引起整行抖动
        self.sl_splash.valueChanged.connect(self._on_splash_ratio)
        sp_row.addWidget(self.sl_splash)
        sp_row.addWidget(self.lbl_sp_ratio)
        self.btn_sp_ratio_reset = self._reset_btn(
            "恢复启动图尺寸的默认值", self._restore_splash_ratio)
        sp_row.addWidget(self.btn_sp_ratio_reset)
        sp_row.addStretch()
        self.btn_sp_add = QPushButton("添加图片")
        self.btn_sp_add.setObjectName("Ghost")
        self.btn_sp_add.setCursor(Qt.PointingHandCursor)
        self.btn_sp_add.clicked.connect(self._pick_splash)
        sp_row.addWidget(self.btn_sp_add)
        self.btn_sp_manage = QPushButton("管理图片")
        self.btn_sp_manage.setObjectName("Ghost")
        self.btn_sp_manage.setCursor(Qt.PointingHandCursor)
        self.btn_sp_manage.setToolTip("查看并删除自添加的启动图")
        self.btn_sp_manage.clicked.connect(self._manage_splash)
        sp_row.addWidget(self.btn_sp_manage)
        v1.addLayout(sp_row)

        # 当前启动图状态独占一行：自定义文件名可能很长（几十个字符），
        # 用 ElidedLabel 超长省略，绝不撑宽设置页
        self.lbl_splash = ElidedLabel("")
        self.lbl_splash.setObjectName("Sub")
        self.lbl_splash.setContentsMargins(72, 0, 0, 0)
        sp_status_row = QHBoxLayout()
        sp_status_row.setContentsMargins(0, 0, 0, 0)
        sp_status_row.addWidget(self.lbl_splash, 1)
        v1.addLayout(sp_status_row)
        self._refresh_splash_row()
        root.addWidget(sec1)

        # 背景图
        sec2 = QFrame()
        sec2.setObjectName("Section")
        v2 = QVBoxLayout(sec2)
        v2.setContentsMargins(16, 14, 16, 14)
        v2.setSpacing(10)
        l2 = QLabel("自定义背景（支持将图片放入 resources/skins 后选择）")
        l2.setObjectName("GroupTitle")
        v2.addWidget(l2)
        bg_row = QHBoxLayout()
        bg_row.setSpacing(8)
        self.ed_bg = QLineEdit(skin.get("bg_image", ""))
        self.ed_bg.setReadOnly(True)
        bg_row.addWidget(self.ed_bg, 1)
        btn_pick = QPushButton("选择图片")
        btn_clear = QPushButton("清除")
        for b in (btn_pick, btn_clear):
            b.setObjectName("Ghost")
        btn_pick.clicked.connect(self._pick_bg)
        btn_clear.clicked.connect(self._clear_bg)
        bg_row.addWidget(btn_pick)
        bg_row.addWidget(btn_clear)
        v2.addLayout(bg_row)

        blur_row = QHBoxLayout()
        blur_row.setSpacing(8)
        l_blur = QLabel("背景模糊程度（需设置背景图）")
        l_blur.setObjectName("GroupTitle")
        blur_row.addWidget(l_blur)
        self.blur_label = QLabel("{}%".format(skin.get("blur", 30)))
        self.blur_label.setObjectName("Sub")
        self.blur_label.setFixedWidth(38)
        self.blur_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        blur_row.addStretch()
        blur_row.addWidget(self.blur_label)
        # 每项设置自带独立的「恢复默认」按钮，只重置这一项，不动其它设置
        self.btn_blur_reset = self._reset_btn(
            "恢复背景模糊的默认值", self._restore_blur)
        blur_row.addWidget(self.btn_blur_reset)
        v2.addLayout(blur_row)
        self.blur_slider = QSlider(Qt.Horizontal)
        self.blur_slider.setRange(0, 100)
        self.blur_slider.setPageStep(5)
        self.blur_slider.setSingleStep(1)
        self.blur_slider.setValue(int(skin.get("blur", 30)))
        self.blur_slider.valueChanged.connect(self._on_blur)
        v2.addWidget(self.blur_slider)
        root.addWidget(sec2)

        # 不透明度
        sec3 = QFrame()
        sec3.setObjectName("Section")
        v3 = QVBoxLayout(sec3)
        v3.setContentsMargins(16, 14, 16, 14)
        v3.setSpacing(10)
        l3 = QLabel("面板不透明度（直接作用于整个窗口，无需背景图；与背景图相互独立）")
        l3.setObjectName("GroupTitle")
        v3.addWidget(l3)
        op_row = QHBoxLayout()
        op_row.setSpacing(8)
        self.slider = QSlider(Qt.Horizontal)
        # 范围 20-100：位置与显示百分比一一对应；下限 20% 避免拖到全透明看不见界面
        self.slider.setRange(OPACITY_MIN, 100)
        self.slider.setPageStep(5)
        self.slider.setSingleStep(1)
        self.slider.setValue(int(skin.get("opacity", 100)))
        self.slider.valueChanged.connect(self._on_opacity)
        self.op_label = QLabel("{}%".format(self.slider.value()))
        self.op_label.setObjectName("Sub")
        self.op_label.setFixedWidth(38)
        self.op_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        op_row.addWidget(self.slider, 1)
        op_row.addWidget(self.op_label)
        self.btn_op_reset = self._reset_btn(
            "恢复面板不透明度的默认值", self._restore_opacity)
        op_row.addWidget(self.btn_op_reset)
        v3.addLayout(op_row)
        root.addWidget(sec3)

        # 窗口毛玻璃（Mica/Acrylic）：Win11 22H2+ 的系统级背景，Win10 自动忽略
        sec_w = QFrame()
        sec_w.setObjectName("Section")
        vw = QVBoxLayout(sec_w)
        vw.setContentsMargins(16, 14, 16, 14)
        vw.setSpacing(10)
        lw = QLabel("窗口效果（Mica 毛玻璃 / Acrylic 亚克力，仅 Win11 22H2 及以上生效，"
                    "低版本 Windows 自动忽略）")
        lw.setObjectName("GroupTitle")
        lw.setWordWrap(True)
        vw.addWidget(lw)
        we_row = QHBoxLayout()
        we_row.setSpacing(8)
        self.btn_we_none = QPushButton("无")
        self.btn_we_mica = QPushButton("Mica 毛玻璃")
        self.btn_we_acrylic = QPushButton("Acrylic 亚克力")
        for b in (self.btn_we_none, self.btn_we_mica, self.btn_we_acrylic):
            b.setObjectName("Ghost")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
        self._we_group = QButtonGroup(self)
        for b in (self.btn_we_none, self.btn_we_mica, self.btn_we_acrylic):
            self._we_group.addButton(b)
        self._we_group.setExclusive(True)
        self.btn_we_none.clicked.connect(lambda: self.select_window_effect("none"))
        self.btn_we_mica.clicked.connect(lambda: self.select_window_effect("mica"))
        self.btn_we_acrylic.clicked.connect(lambda: self.select_window_effect("acrylic"))
        we_row.addWidget(self.btn_we_none)
        we_row.addWidget(self.btn_we_mica)
        we_row.addWidget(self.btn_we_acrylic)
        we_row.addStretch()
        vw.addLayout(we_row)
        root.addWidget(sec_w)

        # 配置与维护：导出/导入配置、恢复默认配置、清除/打开缓存
        sec_m = QFrame()
        sec_m.setObjectName("Section")
        vm = QVBoxLayout(sec_m)
        vm.setContentsMargins(16, 14, 16, 14)
        vm.setSpacing(10)
        lm = QLabel("配置与维护")
        lm.setObjectName("GroupTitle")
        vm.addWidget(lm)
        m_row1 = QHBoxLayout()
        m_row1.setSpacing(8)
        self.btn_export = QPushButton("导出配置")
        self.btn_import = QPushButton("导入配置")
        self.btn_reset_cfg = QPushButton("恢复默认配置")
        for b in (self.btn_export, self.btn_import, self.btn_reset_cfg):
            b.setObjectName("Ghost")
            b.setCursor(Qt.PointingHandCursor)
        self.btn_export.clicked.connect(self._export_config)
        self.btn_import.clicked.connect(self._import_config)
        self.btn_reset_cfg.clicked.connect(self._reset_config)
        m_row1.addWidget(self.btn_export)
        m_row1.addWidget(self.btn_import)
        m_row1.addWidget(self.btn_reset_cfg)
        m_row1.addStretch()
        vm.addLayout(m_row1)
        m_row2 = QHBoxLayout()
        m_row2.setSpacing(8)
        self.btn_clear_cache = QPushButton("清除缓存")
        self.btn_open_cache = QPushButton("打开缓存文件夹")
        for b in (self.btn_clear_cache, self.btn_open_cache):
            b.setObjectName("Ghost")
            b.setCursor(Qt.PointingHandCursor)
        self.btn_clear_cache.setToolTip(
            "清理程序/网站图标缓存（%LOCALAPPDATA%\\SCTools），下次启动重新生成")
        self.btn_open_cache.setToolTip(
            "在资源管理器中打开图标缓存目录（%LOCALAPPDATA%\\SCTools）")
        self.btn_clear_cache.clicked.connect(self._clear_cache)
        self.btn_open_cache.clicked.connect(self._open_cache_dir)
        m_row2.addWidget(self.btn_clear_cache)
        m_row2.addWidget(self.btn_open_cache)
        m_row2.addStretch()
        vm.addLayout(m_row2)
        cache_tip = QLabel("图标缓存目录：%LOCALAPPDATA%\\SCTools（配置与自添加启动图不受影响）")
        cache_tip.setObjectName("Sub")
        cache_tip.setWordWrap(True)
        vm.addWidget(cache_tip)
        root.addWidget(sec_m)

        root.addStretch()
        self.select_scheme(skin.get("scheme", "晴空蓝"), apply=False)
        mode = skin.get("mode", "day")
        (self.btn_day if mode == "day" else self.btn_night).setChecked(True)
        (self.btn_tb_mac if skin.get("titlebar_style", "mac") != "system" else self.btn_tb_sys).setChecked(True)
        effect = skin.get("window_effect", "mica")
        (self.btn_we_none if effect == "none" else
         self.btn_we_mica if effect == "mica" else self.btn_we_acrylic).setChecked(True)
        self._sync_bg_widgets()

    # -- 色块行管理 ---------------------------------------------------------
    def _custom_theme(self, name):
        for t in self._win.skin.get("custom_themes", []):
            if t.get("name") == name:
                return t
        return None

    def _custom_palette_data(self, name):
        """main_window.apply_theme 用：scheme 名对应自定义主题 dict（无则 None）"""
        return self._custom_theme(name)

    def _rebuild_custom_swatches(self):
        # 移除旧的自定义色块与添加按钮（保留 15 个预设在前）
        while self._sw_flow.count() > len(scheme_names()):
            item = self._sw_flow.takeAt(self._sw_flow.count() - 1)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._swatches = [self._sw_flow.itemAt(i).widget() for i in range(self._sw_flow.count())]
        # 兼容旧版单套自定义配色：一次性迁移进 custom_themes（迁移后删除旧字段，不再复活）
        if self._win.skin.get("custom_brand"):
            cb = self._win.skin.pop("custom_brand")
            cbg = self._win.skin.pop("custom_bg", "") or "#E6F7FF"
            themes = self._win.skin.setdefault("custom_themes", [])
            if not any(t.get("name") == "自定义" for t in themes):
                themes.insert(0, {"name": "自定义", "brand": cb, "bg": cbg,
                                  "text": "", "sidebar": "", "panel": ""})
        for t in self._win.skin.get("custom_themes", []):
            sw = Swatch(self, t.get("name", "未命名"), custom=t)
            self._sw_flow.addWidget(sw)
        # ＋ 添加主题按钮
        add = QPushButton("＋")
        add.setFixedSize(104, 64)
        add.setCursor(Qt.PointingHandCursor)
        add.setToolTip("添加自定义主题")
        add.setStyleSheet(
            "QPushButton { background:transparent; border:2px dashed #66808080;"
            " font-size:22px; color:#72797F; }"
            "QPushButton:hover { border-color:#2A2F36; color:#2A2F36; }")
        add.clicked.connect(self._add_theme)
        self._sw_flow.addWidget(add)
        self._add_btn = add
        self._sync_selected_property()

    def _sync_selected_property(self):
        cur = self._win.skin.get("scheme", "晴空蓝")
        for sw in self._swatches:
            sw.setProperty("selected", "true" if sw._name == cur else "false")
            sw.style().unpolish(sw)
            sw.style().polish(sw)

    def _add_theme(self):
        dlg = ThemeDialog(self, self._win)
        if dlg.exec():
            self._win.skin["scheme"] = dlg._theme["name"]
            self._rebuild_custom_swatches()
            self.select_scheme(dlg._theme["name"])

    def edit_custom_theme(self, name):
        t = self._custom_theme(name)
        if not t:
            return
        dlg = ThemeDialog(self, self._win, theme=t)
        if dlg.exec():
            self._rebuild_custom_swatches()
            self.select_scheme(t["name"])

    def delete_custom_theme(self, name):
        themes = self._win.skin.get("custom_themes", [])
        self._win.skin["custom_themes"] = [t for t in themes if t.get("name") != name]
        if name == "自定义":
            # 删除旧版迁移主题时同步清掉遗留字段，避免再次出现
            self._win.skin.pop("custom_brand", None)
            self._win.skin.pop("custom_bg", None)
        if self._win.skin.get("scheme") == name:
            self._win.skin["scheme"] = "晴空蓝"
        self._rebuild_custom_swatches()
        self.select_scheme(self._win.skin.get("scheme", "晴空蓝"))

    # -- 动作 -------------------------------------------------------------
    def select_scheme(self, name, apply=True):
        self._sync_selected_property()
        for sw in self._swatches:
            if sw._name == name:
                self._desc_label.setText(SCHEME_DESCS.get(name, ""))
                break
        else:
            self._desc_label.setText("自定义主题：颜色由用户自由搭配" if name else "")
        if apply:
            self._win.skin["scheme"] = name
            self._win.apply_theme()

    def select_mode(self, mode):
        self._win.skin["mode"] = mode
        self._win.apply_theme()

    def select_titlebar_style(self, style):
        self._win.skin["titlebar_style"] = style
        self._win.apply_theme()

    def select_tool_icons(self, on):
        self._win.skin["show_tool_icons"] = bool(on)
        self._win.tools_page.rebuild()
        self._win.nav_page.refresh_icons()  # 网站导航 favicon 同步显隐
        self._win.apply_theme()

    def select_hotkey(self, on):
        self._win.skin["global_hotkey"] = bool(on)
        self._win.apply_hotkey()

    def select_auto_update(self, on):
        self._win.skin["auto_check_update"] = bool(on)
        config.save_json("skin.json", self._win.skin)

    # -- 启动图 ---------------------------------------------------------------
    def select_splash(self, mode):
        self._win.skin["splash_mode"] = mode
        self._win.apply_theme()
        self._refresh_splash_row()

    def select_splash_size(self, size_mode):
        self._win.skin["splash_size_mode"] = size_mode
        self._win.apply_theme()

    def select_window_effect(self, mode):
        self._win.skin["window_effect"] = mode
        self._win.apply_theme()

    # -- 通用小控件 ---------------------------------------------------------
    def _reset_btn(self, tooltip, slot):
        """统一的「恢复默认」图标按钮：只占一个方形图标位，节约空间、排布整齐"""
        b = QPushButton()
        b.setObjectName("IconBtn")
        b.setFixedSize(22, 22)
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(tooltip)
        b.setIcon(icons.icon("revert", self._win.palette_data().get("sub", "#6E757E")))
        b.setIconSize(QSize(13, 13))
        b.clicked.connect(slot)
        return b

    # -- 单项恢复默认 -------------------------------------------------------
    def _restore_opacity(self):
        """只把面板不透明度恢复为默认值，不动背景图/模糊/窗口效果"""
        v = int(DEFAULT_SKIN.get("opacity", 100))
        self.slider.blockSignals(True)
        self.slider.setValue(v)
        self.slider.blockSignals(False)
        self.op_label.setText("{}%".format(v))
        self._win.skin["opacity"] = v
        self._win.apply_theme()

    def _restore_blur(self):
        """只把背景模糊恢复为默认值，不动背景图本身"""
        v = int(DEFAULT_SKIN.get("blur", 30))
        self.blur_slider.blockSignals(True)
        self.blur_slider.setValue(v)
        self.blur_slider.blockSignals(False)
        self.blur_label.setText("{}%".format(v))
        self._win.skin["blur"] = v
        self._win.apply_theme()

    def _restore_splash_ratio(self):
        """只把启动图尺寸恢复为默认百分比"""
        v = int(DEFAULT_SKIN.get("splash_ratio", 10))
        self.sl_splash.blockSignals(True)
        self.sl_splash.setValue(v)
        self.sl_splash.blockSignals(False)
        self.lbl_sp_ratio.setText("{}%".format(v))
        self._win.skin["splash_ratio"] = v
        self._win.apply_theme()

    def _sync_bg_widgets(self):
        """背景图相关控件联动：无背景图时仅「模糊」滑条置灰（模糊只对背景图有意义）；
        「面板不透明度」始终可调——它作用于整个窗口，与是否设置背景图无关"""
        has_bg = bool(self._win.skin.get("bg_image", ""))
        self.blur_slider.setEnabled(has_bg)
        self.blur_slider.setToolTip("" if has_bg else "请先设置背景图")
        self.blur_label.setEnabled(has_bg)
        # 不透明度滑条常开
        self.slider.setEnabled(True)
        self.slider.setToolTip("")
        self.op_label.setEnabled(True)

    def _on_splash_ratio(self, v):
        """启动图尺寸滑条：百分比写入配置并刷新显示"""
        self.lbl_sp_ratio.setText("{}%".format(v))
        self._win.skin["splash_ratio"] = int(v)
        self._win.apply_theme()

    def _pick_splash(self):
        from app.ui.splash import user_dir
        path, _ = QFileDialog.getOpenFileName(
            self, "添加启动图", "", "图片 (*.gif *.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        import shutil
        dst = os.path.join(user_dir(), os.path.basename(path))
        try:
            if os.path.abspath(path) != os.path.abspath(dst):
                shutil.copyfile(path, dst)
        except Exception:
            AppMessageBox.warning(self, "添加失败", "无法复制文件到用户启动图目录。")
            return
        self._win.skin["splash_mode"] = "custom"
        self._win.skin["splash_custom"] = dst
        self._win.apply_theme()
        self._refresh_splash_row()

    def _refresh_splash_row(self):
        mode = self._win.skin.get("splash_mode", "random")
        (self.btn_sp_random if mode == "random" else
         self.btn_sp_custom if mode == "custom" else self.btn_sp_off).setChecked(True)
        self.sl_splash.blockSignals(True)
        self.sl_splash.setValue(int(self._win.skin.get("splash_ratio", 10)))
        self.sl_splash.blockSignals(False)
        self.lbl_sp_ratio.setText("{}%".format(self.sl_splash.value()))
        from app.ui.splash import user_images
        custom = self._win.skin.get("splash_custom", "")
        if mode == "custom" and custom:
            self.lbl_splash.setText("当前：" + os.path.basename(custom))
        elif mode == "off":
            self.lbl_splash.setText("已关闭启动图")
        else:
            self.lbl_splash.setText("使用软件图标（默认）；自添加图 {} 张".format(
                len(user_images())))

    def _on_hotkey_captured(self, combo):
        self._win.skin["hotkey_label"] = combo
        self._win.apply_hotkey()
        if not self._win.skin.get("hotkey_ok", False):
            AppMessageBox.warning(self, "热键注册失败",
                                  "「{}」可能已被其他程序占用，请点击热键文字换一个组合键。".format(combo))

    # -- 启动图管理 ---------------------------------------------------------
    def _manage_splash(self):
        SplashPoolDialog(self, on_change=self._after_splash_delete).exec()

    def _after_splash_delete(self):
        """删除自添加启动图后刷新：当前自定义图已被删则回退随机模式"""
        cur = self._win.skin.get("splash_custom", "")
        if cur and not os.path.isfile(cur):
            self._win.skin["splash_mode"] = "random"
            self._win.skin["splash_custom"] = ""
            self._win.apply_theme()
        self._refresh_splash_row()

    def sync_titlebar_style(self, style):
        """外部切换后同步按钮选中态"""
        (self.btn_tb_mac if style != "system" else self.btn_tb_sys).setChecked(True)

    def sync_mode(self, mode):
        """标题栏切换日夜模式后同步按钮选中态（不触发点击信号）"""
        (self.btn_day if mode == "day" else self.btn_night).setChecked(True)

    def _pick_bg(self):
        p, _ = QFileDialog.getOpenFileName(self, "选择背景图片", config.SKIN_DIR,
                                           "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
        if p:
            self._win.skin["bg_image"] = p
            self.ed_bg.setText(p)
            self._sync_bg_widgets()
            self._win.apply_theme()

    def _clear_bg(self):
        self._win.skin["bg_image"] = ""
        self.ed_bg.setText("")
        self._sync_bg_widgets()
        self._win.apply_theme()

    def _on_blur(self, v):
        self.blur_label.setText("{}%".format(v))
        self._win.skin["blur"] = v
        self._win.apply_theme()

    def _on_opacity(self, v):
        self.op_label.setText("{}%".format(v))
        self._win.skin["opacity"] = v
        self._win.apply_theme()

    # -- 配置与维护 ---------------------------------------------------------
    def _export_config(self):
        import zipfile
        path, _ = QFileDialog.getSaveFileName(
            self, "导出配置", os.path.join(os.path.expanduser("~"), "Desktop", "sctools_config.zip"),
            "配置包 (*.zip)")
        if not path:
            return
        try:
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
                for name in ("tools.json", "skin.json", "nav.json"):
                    p = config.config_path(name)
                    if os.path.exists(p):
                        z.write(p, name)
            AppMessageBox.info(self, "导出成功", "配置已导出到：\n" + path)
        except OSError as e:
            AppMessageBox.warning(self, "导出失败", str(e))

    def _import_config(self):
        import zipfile
        path, _ = QFileDialog.getOpenFileName(self, "导入配置", "", "配置包 (*.zip)")
        if not path:
            return
        if not AppMessageBox.question(self, "导入配置",
                                      "导入将覆盖当前应用清单、皮肤与导航配置，确定继续？"):
            return
        try:
            with zipfile.ZipFile(path) as z:
                for name in ("tools.json", "skin.json", "nav.json"):
                    if name in z.namelist():
                        z.extract(name, config.config_dir())
        except (OSError, zipfile.BadZipFile) as e:
            AppMessageBox.warning(self, "导入失败", str(e))
            return
        self._win.reload_config()
        AppMessageBox.info(self, "导入成功", "配置已应用。")

    def _reset_config(self):
        """配置恢复出厂默认（重写默认配置文件并整体重载界面）"""
        if not AppMessageBox.question(self, "恢复默认配置",
                                      "将重置应用清单、皮肤与导航为出厂默认，\n"
                                      "自定义主题与收藏也会清空，确定继续？"):
            return
        from app.core.app_manager import DEFAULT_CATEGORIES, DEFAULT_TOOLS
        from app.core.nav_manager import DEFAULT_NAV
        from app.core.theme import DEFAULT_SKIN
        try:
            config.save_json("tools.json", {"categories": list(DEFAULT_CATEGORIES),
                                            "tools": [dict(t) for t in DEFAULT_TOOLS]})
            config.save_json("nav.json", {"items": [dict(it) for it in DEFAULT_NAV]})
            config.save_json("skin.json", dict(DEFAULT_SKIN))
        except OSError as e:
            AppMessageBox.warning(self, "重置失败", str(e))
            return
        # reload_config 会重建本页，延后一拍避免在当前槽内销毁自身
        QTimer.singleShot(0, self._win.reload_config)

    def _clear_cache(self):
        """清空本机图标缓存目录（程序图标 + 网站 favicon 提取结果，均为可再生缓存）"""
        from app.core import favicon, file_icon
        removed = 0
        for d in {file_icon.CACHE_DIR, favicon.CACHE_DIR}:
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                p = os.path.join(d, f)
                try:
                    if os.path.isfile(p):
                        os.remove(p)
                        removed += 1
                except OSError:
                    pass
        AppMessageBox.info(self, "清除缓存",
                           "已清理 {} 个缓存文件，图标会在下次启动时重新生成。".format(removed))

    def _open_cache_dir(self):
        """在资源管理器中打开图标缓存目录"""
        try:
            from app.core import favicon
            d = favicon.CACHE_DIR
        except Exception:
            d = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                             "SCTools", "cache")
        if os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))
        else:
            AppMessageBox.info(self, "打开缓存文件夹",
                               "缓存目录尚未创建：\n" + d + "\n\n首次抓取图标后会自动生成。")
