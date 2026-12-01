# -*- coding: utf-8 -*-
"""主窗口：自绘背景（支持模糊）+ 侧边导航 + 页面栈，皮肤/主题热切换；
无边框窗口支持边缘拖拽缩放；使用 resources/app.ico 作为程序图标"""
import os
import sys

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QIcon, QImage, QLinearGradient,
                           QPainter, QPixmap)
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsBlurEffect,
                               QGraphicsScene, QHBoxLayout, QLineEdit,
                               QListWidget, QListWidgetItem, QMainWindow,
                               QPushButton, QScrollArea, QStackedWidget,
                               QVBoxLayout, QWidget)

from app.core import config
from app.core.app_manager import AppManager
from app.core.hotkey import HotkeyManager, parse_hotkey
from app.core.nav_manager import NavManager
from app.core.theme import DEFAULT_SKIN, SCHEMES, _mix, build_qss, palette
from app.ui import icons
from app.ui.about_page import AboutPage
from app.ui.check_page import CheckPage
from app.ui.nav_page import NavPage
from app.ui.settings_page import SettingsPage
from app.ui.title_bar import TitleBar
from app.ui.tools_page import ToolsPage

CATEGORY_ICON = {"系统工具": "system", "磁盘工具": "disk", "硬件检测": "chip",
                 "系统优化": "spark", "其他工具": "layers", "网络工具": "activity"}
# 注意：网络工具用 activity（波形），网站导航用 globe（地球），两者图标必须区分开

FAV_VIEW_NAME = "我的收藏"

NAV_PAGE_NAME = "网站导航"
SET_PAGE_NAME = "设置与皮肤"
CHECK_PAGE_NAME = "配置检测"
ABOUT_PAGE_NAME = "关于"

APP_ICON = os.path.join(config.ICON_DIR, "..", "app.ico")
_EDGE = 6  # 边缘拖拽缩放热区宽度

SIDEBAR_W = 192          # 侧边栏展开宽度
SIDEBAR_W_MINI = 64      # 侧边栏折叠后宽度（只显示图标）


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SCTools2 v" + config.APP_VER)
        self.setWindowFlag(Qt.FramelessWindowHint)
        # 注意：不能启用 WA_TranslucentBackground —— 它会让窗口变为 LAYERED，
        # DWM 的 Mica/Acrylic backdrop 在 LAYERED 窗口上不渲染（探针已验证）。
        # 系统级背景改用 DwmExtendFrameIntoClientArea(-1) 路径，其接受窗口内 alpha 像素。
        if os.path.exists(APP_ICON):
            self.setWindowIcon(QIcon(APP_ICON))
        self.resize(1060, 680)
        self.setMinimumSize(920, 600)

        self.app_manager = AppManager()
        self.app_manager.builtin_handler = self._open_builtin  # 内置功能（坏点检测等）
        self.nav_manager = NavManager()
        self.skin = config.load_json("skin.json", dict(DEFAULT_SKIN))
        self._palette_data = palette(self.skin.get("scheme", "晴空蓝"), self.skin.get("mode", "day"))
        self._bg_pixmap = None
        self._scaled_bg_cache = None   # (key, pixmap)：按窗口尺寸缓存的缩放图
        self._blur_cache = None  # ((size, blur, path), pixmap)
        # 无边框窗口：全局事件过滤器实现边缘拖拽缩放
        QApplication.instance().installEventFilter(self)

        central = QWidget()
        central.setObjectName("Root")
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.title_bar = TitleBar(self)
        outer.addWidget(self.title_bar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        outer.addLayout(body, 1)

        # 侧边栏（支持折叠：折叠后仅显示图标）
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(SIDEBAR_W)
        self._sidebar = side
        self._sidebar_collapsed = bool(self.skin.get("sidebar_collapsed", False))
        side_lay = QVBoxLayout(side)
        side_lay.setContentsMargins(10, 12, 10, 12)
        side_lay.setSpacing(10)
        self._side_lay = side_lay

        # 顶部：搜索框与折叠后的小搜索按钮占据同一位置（互斥显示），
        # 折叠按钮固定在最底部、无背景
        self.search = QLineEdit()
        self.search.setObjectName("SearchBox")
        self.search.setPlaceholderText("搜索应用...")
        self.search.textChanged.connect(self._on_search)
        side_lay.addWidget(self.search)

        # 折叠态：与搜索框同位置的仅图标按钮（点击展开并聚焦搜索）
        self.mini_search_btn = QPushButton()
        self.mini_search_btn.setObjectName("MiniSearch")
        self.mini_search_btn.setFixedHeight(30)
        self.mini_search_btn.setCursor(Qt.PointingHandCursor)
        self.mini_search_btn.setToolTip("搜索应用")
        self.mini_search_btn.clicked.connect(self._focus_search)
        self.mini_search_btn.setVisible(False)
        side_lay.addWidget(self.mini_search_btn)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("NavList")
        self.nav_list.setFrameShape(QListWidget.NoFrame)
        self.nav_list.setSpacing(2)
        self.nav_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # 折叠时避免横向滚动条
        self.nav_list.setMouseTracking(True)  # 侧边项悬浮提示
        self.nav_list.itemEntered.connect(self._on_nav_hover)
        side_lay.addWidget(self.nav_list, 1)

        # 底部：折叠按钮（无背景，仅悬停时淡淡高亮）
        self.collapse_btn = QPushButton()
        self.collapse_btn.setObjectName("CollapseBtn")
        self.collapse_btn.setFixedSize(34, 34)
        self.collapse_btn.setCursor(Qt.PointingHandCursor)
        self.collapse_btn.setToolTip("收起侧边栏（只显示图标）")
        self.collapse_btn.clicked.connect(self.toggle_sidebar)
        side_lay.addWidget(self.collapse_btn, 0, Qt.AlignLeft)
        body.addWidget(side)

        # 页面栈
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.tools_page = ToolsPage(self)
        self.nav_page = NavPage(self)
        self.settings_page = SettingsPage(self)
        self.check_page = CheckPage(self)
        self.about_page = AboutPage(self)
        self.stack.addWidget(self.tools_page)
        self.stack.addWidget(self.nav_page)
        self.stack.addWidget(self.settings_page)
        self.stack.addWidget(self.check_page)
        self.stack.addWidget(self.about_page)

        self._fill_sidebar()
        self.nav_list.currentRowChanged.connect(self._on_nav)
        self.nav_list.setCurrentRow(0)
        self.apply_theme(initial=True)
        # 全局热键呼出主窗口
        self.hotkey = HotkeyManager(self._hotkey_raise)
        self.apply_hotkey()

    # -- 全局热键 -----------------------------------------------------------
    def apply_hotkey(self):
        if self.skin.get("global_hotkey", True):
            parsed = parse_hotkey(self.skin.get("hotkey_label", "Ctrl+Alt+S"))
            if parsed is None:  # 配置损坏时回退默认
                parsed = parse_hotkey("Ctrl+Alt+S")
            ok = self.hotkey.register(*parsed)
            self.skin["hotkey_ok"] = bool(ok)
        else:
            self.hotkey.unregister()
        config.save_json("skin.json", self.skin)

    def _hotkey_raise(self):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def _open_builtin(self, name):
        """内置功能入口（builtin://name）：插件位于 tools/builtin/<name>.py，
        每个插件提供 run(parent)；动态加载，便于把自研工具与界面代码分离"""
        path = os.path.join(config.APP_DIR, "tools", "builtin", name + ".py")
        if not os.path.isfile(path):
            return
        import importlib.util
        spec = importlib.util.spec_from_file_location("builtin_" + name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.run(self)

    def showEvent(self, event):
        """窗口显示后原生句柄才有效：此处应用 DWM 背景（Mica/Acrylic）。
        不使用 WA_TranslucentBackground（会变 LAYERED，backdrop 失效）。"""
        super().showEvent(event)
        if not event.spontaneous():
            self._apply_window_effect()

    def closeEvent(self, event):
        # 停掉后台线程，避免退出时 QThread 仍在运行
        self.tools_page._watcher.stop()
        self.tools_page._watcher.wait(3000)
        self.tools_page.stop_workers()
        self.nav_page.stop_workers()
        self.hotkey.unregister()
        super().closeEvent(event)

    # -- 边缘拖拽缩放 -------------------------------------------------------
    def eventFilter(self, obj, event):
        # 应用级过滤器：本窗口边缘 6px 内按下即开始系统级缩放
        et = event.type()
        # 落点在按钮上时跳过边缘判定：标题栏控制键贴齐右上角，避免点击被缩放热区吞掉
        if (et == event.Type.MouseButtonPress and not self.isMaximized()
                and self.isActiveWindow() and not isinstance(obj, QPushButton)):
            edges = self._edge_at(event.globalPosition().toPoint())
            if edges:
                self.windowHandle().startSystemResize(edges)
                return True
        return super().eventFilter(obj, event)

    def _edge_at(self, global_pos):
        """返回光标所在窗口边缘方向（Qt.Edges），不在热区返回空"""
        if self.isMaximized():
            return Qt.Edges()
        top_left = self.mapToGlobal(QPoint(0, 0))
        rect = QRect(top_left, self.size())
        if not rect.adjusted(-_EDGE, -_EDGE, _EDGE, _EDGE).contains(global_pos):
            return Qt.Edges()
        edges = Qt.Edges()
        if global_pos.x() <= top_left.x() + _EDGE:
            edges |= Qt.LeftEdge
        if global_pos.x() >= top_left.x() + self.width() - _EDGE:
            edges |= Qt.RightEdge
        if global_pos.y() <= top_left.y() + _EDGE:
            edges |= Qt.TopEdge
        if global_pos.y() >= top_left.y() + self.height() - _EDGE:
            edges |= Qt.BottomEdge
        return edges

    # -- 悬浮提示 ----------------------------------------------------------
    def set_hint(self, text):
        if not text:
            text = self._default_hint()
        self.title_bar.set_hint(text)

    def _default_hint(self):
        w = self.stack.currentWidget()
        if w is self.nav_page:
            return "网站导航：点击左侧分类切换到该分类整页，右键网址卡片可编辑/删除"
        if w is self.settings_page:
            return "设置：配色方案、日/夜模式、背景图与透明度"
        if w is self.check_page:
            return "配置检测：查看本机硬件与系统配置（CPU/内存/显卡/硬盘等）"
        if w is self.about_page:
            return "关于：版本信息、项目地址与配置/缓存维护"
        return "SCTools2 v" + config.APP_VER

    def _on_nav_hover(self, item):
        name = item.data(Qt.UserRole) or item.text()
        if name == NAV_PAGE_NAME:
            hint = "常用网站与推荐应用下载入口"
        elif name == SET_PAGE_NAME:
            hint = "主题、背景与日/夜模式设置"
        elif name == CHECK_PAGE_NAME:
            hint = "检测本机硬件与系统配置，附带配置文件扫描"
        elif name == ABOUT_PAGE_NAME:
            hint = "版本信息、项目地址、检查更新与配置/缓存维护"
        elif name == FAV_VIEW_NAME:
            hint = "我的收藏：收藏的应用集中显示，右键卡片可取消收藏"
        else:
            n = len(self.app_manager.by_category(name))
            hint = "{}：包含 {} 个应用".format(name, n)
        self.title_bar.set_hint(hint)

    # -- 侧边栏 ------------------------------------------------------------
    def _fill_sidebar(self):
        self.nav_list.blockSignals(True)
        self.nav_list.clear()
        # 每个入口的图标都要互不相同：配置检测=monitor（显示器）、网站导航=globe（地球）、
        # 网络工具=activity（波形）、关于=info（信息），避免图标重复
        entries = [(CHECK_PAGE_NAME, "monitor"), (FAV_VIEW_NAME, "star")] + \
                  [(c, CATEGORY_ICON.get(c, "all")) for c in self.app_manager.categories] + \
                  [(NAV_PAGE_NAME, "globe"), (SET_PAGE_NAME, "settings"), (ABOUT_PAGE_NAME, "info")]
        for name, icon_name in entries:
            item = QListWidgetItem(icons.icon(icon_name, self._palette_data["sidebar_sub"]), name)
            item.setData(Qt.UserRole, name)   # 名称恒定存 UserRole，折叠清空文本后仍可定位
            item.setToolTip(name)
            self.nav_list.addItem(item)
        self.nav_list.blockSignals(False)
        self._apply_sidebar_state()

    # -- 侧边栏折叠 -----------------------------------------------------------
    def toggle_sidebar(self):
        self._sidebar_collapsed = not self._sidebar_collapsed
        self.skin["sidebar_collapsed"] = self._sidebar_collapsed
        config.save_json("skin.json", self.skin)
        self._apply_sidebar_state()

    def _apply_sidebar_state(self):
        """折叠时窄栏只显示图标：搜索框换成同位置的小搜索按钮，
        列表文字清空、内边距收窄；底部折叠按钮图标随状态切换"""
        collapsed = getattr(self, "_sidebar_collapsed", False)
        self._sidebar.setFixedWidth(SIDEBAR_W_MINI if collapsed else SIDEBAR_W)
        self.search.setVisible(not collapsed)
        self.mini_search_btn.setVisible(collapsed)
        accent = self._palette_data.get("sidebar_sub", "#8A93A0")
        self.mini_search_btn.setIcon(icons.icon("search", accent))
        self.mini_search_btn.setIconSize(QSize(16, 16))
        m = 6 if collapsed else 10
        self._side_lay.setContentsMargins(m, 12, m, 12)
        self.collapse_btn.setIcon(icons.icon(
            "chevron_right" if collapsed else "chevron_left", accent))
        self.collapse_btn.setIconSize(QSize(18, 18))
        self.collapse_btn.setToolTip("展开侧边栏" if collapsed else "收起侧边栏（只显示图标）")
        self.nav_list.blockSignals(True)
        for row in range(self.nav_list.count()):
            item = self.nav_list.item(row)
            full = item.data(Qt.UserRole) or item.text()
            item.setData(Qt.UserRole, full)
            item.setText("" if collapsed else full)
        self.nav_list.blockSignals(False)
        # 折叠时图标居中（约在收缩后 52px 可用宽度里居中），展开时恢复左对齐
        self.nav_list.setStyleSheet(
            "QListWidget#NavList::item {{ padding-left: {}px; }}".format(14 if collapsed else 6))

    def _focus_search(self):
        """折叠状态下点小搜索按钮：先展开侧栏，再聚焦搜索框"""
        if getattr(self, "_sidebar_collapsed", False):
            self.toggle_sidebar()
        self.search.setFocus()
        self.search.selectAll()

    def _row_name(self, row):
        """读取侧栏项名称：优先 UserRole（折叠时 item.text() 为空）"""
        if row < 0:
            return ""
        item = self.nav_list.item(row)
        if item is None:
            return ""
        return item.data(Qt.UserRole) or item.text()

    def _on_nav(self, row):
        name = self._row_name(row)
        if name == NAV_PAGE_NAME:
            target = self.nav_page
        elif name == SET_PAGE_NAME:
            target = self.settings_page
        elif name == CHECK_PAGE_NAME:
            target = self.check_page
        elif name == ABOUT_PAGE_NAME:
            target = self.about_page
        else:
            self.tools_page.set_category(name or "全部应用")
            target = self.tools_page
        self.stack.setCurrentWidget(target)
        self._reset_scroll(target)
        self.repaint()          # 透明页面切换后强制整窗重绘，防止旧字节残留
        QTimer.singleShot(0, self.repaint)
        self.set_hint("")

    def _snapshot_scrolls(self):
        """记录所有页面内滚动区的当前滚动位置（换样式表前调用）"""
        state = []
        for page in (self.tools_page, self.nav_page, self.settings_page,
                     self.check_page, self.about_page):
            if page is None:
                continue
            for area in page.findChildren(QScrollArea):
                state.append((area, area.verticalScrollBar().value()))
        return state

    def _restore_scrolls(self, state):
        """恢复滚动位置：样式表重算后范围会短暂变化，延迟一拍再写回，
        避免页面在拖动滑条时跳到最底部"""
        if not state:
            return

        def _apply():
            for area, value in state:
                try:
                    vsb = area.verticalScrollBar()
                    vsb.setValue(min(value, vsb.maximum()))
                except RuntimeError:
                    pass   # 控件已被销毁（如设置页重建）

        QTimer.singleShot(0, _apply)

    @staticmethod
    def _reset_scroll(page):
        """切换页面后把内部滚动区回到顶部。

        设置页/关于页/导航页都套着滚动区，且设置页与关于页的滚动条是自动隐藏的——
        如果上次浏览时滚到了底部，切回来会直接停在第底部，看起来像"页面掉到底下"。
        这里对页面内所有 QScrollArea 统一归零。
        """
        if page is None:
            return
        for area in page.findChildren(QScrollArea):
            vsb = area.verticalScrollBar()
            if vsb is not None and vsb.value() != 0:
                vsb.setValue(0)
            hsb = area.horizontalScrollBar()
            if hsb is not None and hsb.value() != 0:
                hsb.setValue(0)

    def _on_search(self, text):
        if self.stack.currentWidget() is not self.tools_page:
            # 跳到第一个工具分类（行 0 是配置检测页）
            self.nav_list.setCurrentRow(1 if self.nav_list.count() > 1 else 0)
        self.tools_page.set_filter(text)

    # -- 皮肤 --------------------------------------------------------------
    def palette_data(self):
        return self._palette_data

    def apply_theme(self, initial=False):
        scheme = self.skin.get("scheme", "晴空蓝")
        custom = None
        if scheme == "自定义" or scheme not in SCHEMES:
            for t in self.skin.get("custom_themes", []):
                if t.get("name") == scheme:
                    custom = t
                    break
            if custom is None:
                custom = {"brand": self.skin.get("custom_brand", ""),
                          "bg": self.skin.get("custom_bg", "")}
        self._palette_data = palette(scheme, self.skin.get("mode", "day"), custom)
        eff = self.skin.get("window_effect", "mica")
        self._palette_data = self._effect_palette(self._palette_data, eff)
        self._eff = eff
        bg = self.skin.get("bg_image", "")
        if bg and os.path.exists(bg):
            self._bg_pixmap = QPixmap(bg)
        else:
            self._bg_pixmap = None
            # 仅当路径确实失效（非空但文件不存在）时才清空此项；
            # 路径为空属于用户主动未设背景图，不做无谓写入
            if bg:
                self.skin["bg_image"] = ""
        self._blur_cache = None
        self._scaled_bg_cache = None   # 换图/换主题时清空缩放缓存
        self._win_qss = build_qss(self._palette_data, self.skin.get("opacity", 92))
        # 重设全局样式表会让 Qt 重新 polish 所有控件，期间滚动区的范围会被重算，
        # 导致当前页（尤其设置页）的滚动位置被顶到底部。这里先记录、之后再恢复。
        saved = self._snapshot_scrolls()
        self.window().setStyleSheet(self._win_qss)
        self._restore_scrolls(saved)
        config.save_json("skin.json", self.skin)
        # 侧边栏图标随主题适配色（白天深灰、夜间浅灰）
        ic_color = self._palette_data["sidebar_sub"]
        for row in range(self.nav_list.count()):
            item = self.nav_list.item(row)
            name = item.data(Qt.UserRole) or item.text()
            if name == NAV_PAGE_NAME:
                ic = "globe"
            elif name == SET_PAGE_NAME:
                ic = "settings"
            elif name == CHECK_PAGE_NAME:
                ic = "monitor"
            elif name == ABOUT_PAGE_NAME:
                ic = "info"
            elif name == FAV_VIEW_NAME:
                ic = "star"
            elif name == "全部应用":
                ic = "all"
            else:
                ic = CATEGORY_ICON.get(name, "all")
            item.setIcon(icons.icon(ic, ic_color))
        self.title_bar.refresh_icons()
        self.title_bar.set_style(self.skin.get("titlebar_style", "mac"))
        # 设置页日夜按钮与标题栏切换联动
        self.settings_page.sync_mode(self.skin.get("mode", "day"))
        # 工具/导航卡片内图标随主题刷新
        self.tools_page.refresh_theme()
        self.nav_page.refresh_theme()
        self.about_page.ver_label.setText("v" + config.APP_VER)
        self._apply_window_effect()
        if not initial:
            self.update()

    def reload_config(self):
        """配置导入后整体重载：管理器重新读文件、重建设置页、全部页面刷新"""
        self.app_manager.reload()
        self.nav_manager.reload()
        self.skin = config.load_json("skin.json", dict(DEFAULT_SKIN))
        self.apply_theme(initial=True)
        self._fill_sidebar()
        row = max(0, self.nav_list.currentRow())
        self.nav_list.setCurrentRow(row)
        self.tools_page.rebuild()
        self.check_page.reset()
        self.nav_page.rebuild()
        idx = self.stack.indexOf(self.settings_page)
        self.settings_page.deleteLater()
        self.settings_page = SettingsPage(self)
        self.stack.insertWidget(idx, self.settings_page)
        self.stack.setCurrentWidget(self.settings_page)
        self._reset_scroll(self.settings_page)

    def reload_all_pages(self):
        self._fill_sidebar()
        row = max(0, self.nav_list.currentRow())
        self.nav_list.setCurrentRow(row)
        self.tools_page.rebuild()
        self.check_page.reset()

    # -- 背景绘制（含窗口效果） ---------------------------------------------
    def _set_dwm_backdrop(self, kind):
        """kind: 0=无 1=Mica 2=Acrylic；同步深色模式（标题栏深色时用沉浸式深色）。
        仅作尽力而为的系统级尝试（部分 Win11 上 DWM backdrop 不渲染，
        可见差异统一由 paintEvent 模拟层保证，因此失败也完全无碍）。"""
        try:
            if sys.platform != "win32":
                return
            import ctypes
            from ctypes import wintypes
            hwnd = wintypes.HWND(int(self.winId()))
            # 伸展帧：-1,-1,-1,-1 全部延伸至客户区（接收内部 alpha 像素）
            m = (ctypes.c_int * 4)(-1, -1, -1, -1) if kind else (ctypes.c_int * 4)(0, 0, 0, 0)
            ctypes.windll.dwmapi.DwmExtendFrameIntoClientArea(hwnd, m)
            attr = ctypes.c_int(int(kind))
            # DWMWA_SYSTEMBACKDROP_TYPE=38
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 38, ctypes.byref(attr), ctypes.sizeof(attr))
            # DWMWA_USE_IMMERSIVE_DARK_MODE=20（旧版为 19）
            dark = ctypes.c_int(1 if self._palette_data.get("mode") == "night" else 0)
            for attr_id in (20, 19):
                try:
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(
                        hwnd, attr_id, ctypes.byref(dark), ctypes.sizeof(dark))
                    break
                except Exception:
                    continue
        except Exception:
            pass

    def _effect_palette(self, p, eff):
        """Mica/Acrylic 对面板色板做色调偏移：不改变 brand/accent/text，
        仅把面板类颜色向白色（mica）/ 品牌色（acrylic）混合，让整体观感
        不在依赖 DWM 的情况下也能明显区分三种状态。"""
        if eff not in ("mica", "acrylic"):
            return p
        mix = 0.10 if eff == "mica" else 0.24
        to = "#FFFFFF" if eff == "mica" else p.get("brand", "#FFFFFF")
        out = dict(p)
        for k in ("panel", "panel2", "sidebar", "selected", "hover", "border"):
            if k in out:
                out[k] = _mix(out[k], to, mix)
        return out

    def _apply_window_effect(self):
        """根据 skin.window_effect 应用窗口背景效果：
        DWM backdrop 尽力而为；Mica/Acrylic 的可见差异由面板色调偏移 +
        paintEvent 模拟层共同保证，任何机器上都肉眼可辨。"""
        eff = self.skin.get("window_effect", "mica")
        if eff in ("mica", "acrylic"):
            self._set_dwm_backdrop(2 if eff == "acrylic" else 1)
        else:
            self._set_dwm_backdrop(0)

    def _draw_effect_wash(self, painter, eff):
        """窗口背景模拟层：Mica = 冷白霜 + 顶部天光渐变；
        Acrylic = 品牌色雾 + 更强渐变。画在底色之上、子控件之下。"""
        rect = self.rect()
        if eff == "mica":
            painter.fillRect(rect, QColor(255, 255, 255, 26))          # 白霜
            grad = QLinearGradient(0, 0, 0, self.height())
            grad.setColorAt(0.0, QColor(255, 255, 255, 52))
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillRect(rect, QBrush(grad))
        else:  # acrylic
            brand = QColor(self._palette_data["brand"])
            brand.setAlpha(66)                                          # 品牌色雾
            painter.fillRect(rect, brand)
            grad = QLinearGradient(0, 0, 0, self.height())
            a = QColor(self._palette_data["brand"])
            a.setAlpha(150)
            grad.setColorAt(0.0, a)
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillRect(rect, QBrush(grad))

    def _scaled_bg(self):
        """按窗口尺寸缓存缩放后的背景图：只在尺寸变化时重算一次，
        避免每帧 paintEvent 都做一次缩放（反复平滑缩放会累积发虚）。"""
        if self._bg_pixmap is None or self._bg_pixmap.isNull():
            return None
        key = (self._bg_pixmap.cacheKey(), self.width(), self.height())
        if getattr(self, "_scaled_bg_cache", None) and self._scaled_bg_cache[0] == key:
            return self._scaled_bg_cache[1]
        scaled = self._bg_pixmap.scaled(
            self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        self._scaled_bg_cache = (key, scaled)
        return scaled

    def _blurred_bg(self):
        """背景图模糊：沿用最初版本「降采样 → 升采样」近似高斯的做法。

        blur = 0 时直接返回原图（零处理，保证完全清晰）；
        非零时按与最初版本一致的非线性曲线换算降采样倍率，
        100% 时背景完全不可辨。
        """
        blur = int(self.skin.get("blur", 0))
        base = self._scaled_bg()
        if base is None or blur <= 0:
            return base                      # 0 = 完全清晰，零处理
        key = (base.cacheKey(), blur)
        if self._blur_cache and self._blur_cache[0] == key:
            return self._blur_cache[1]
        factor = 2 + 38 * (blur / 100.0) ** 1.5
        small = base.scaled(
            max(1, int(round(base.width() / factor))),
            max(1, int(round(base.height() / factor))),
            Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        out = small.scaled(base.width(), base.height(),
                           Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self._blur_cache = (key, out)
        return out

    def paintEvent(self, event):
        painter = QPainter(self)
        # 面板不透明度：始终作用于整个窗口（无论是否有背景图）。
        # Mica/Acrylic 的观感：机器不支持 DWM backdrop 时由本方法画模拟层，
        # 使三种状态切换在任何机器上都肉眼可辨。
        opacity = int(self.skin.get("opacity", 92))
        eff = self._eff if hasattr(self, "_eff") else self.skin.get("window_effect", "mica")
        bg = self._blurred_bg()
        has_bg = bg is not None and not bg.isNull()
        base = QColor(self._palette_data["bg"])
        if has_bg:
            x = (self.width() - bg.width()) // 2
            y = (self.height() - bg.height()) // 2
            # 1) 先垫主题底色：背景图的透明区域不会露出桌面
            base.setAlpha(int(255 * opacity / 100))
            painter.fillRect(self.rect(), base)
            # 2) 叠背景图（随面板不透明度整体淡化）
            if opacity < 100:
                painter.setOpacity(opacity / 100.0)
                painter.drawPixmap(x, y, bg)
                painter.setOpacity(1.0)
            else:
                painter.drawPixmap(x, y, bg)
            # 3) 背景遮罩：在图片之上盖一层与主题同色的轻膜（约 18% 不透明），
            #    把照片压淡，让上层卡片/图标/文字保持对比度；
            #    这层很轻，不会让清晰图片看起来发糊。
            scrim = QColor(self._palette_data["bg"])
            scrim.setAlpha(46)
            painter.fillRect(self.rect(), scrim)
            if opacity < 100:
                painter.fillRect(self.rect(), QColor(0, 0, 0, int(40 * (1 - opacity / 100.0))))
        elif eff in ("mica", "acrylic"):
            # 无背景图 + 效果开启：模拟层（Mica 冷白霜 / Acrylic 品牌雾）
            painter.fillRect(self.rect(), base)
            self._draw_effect_wash(painter, eff)
        else:
            painter.fillRect(self.rect(), base)
        super().paintEvent(event)
