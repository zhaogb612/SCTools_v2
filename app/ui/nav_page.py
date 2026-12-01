# -*- coding: utf-8 -*-
"""网站导航页面：左侧分类列表 + 右侧整页展示当前分类的全部网址卡片。
点击左侧分类即切换到该分类的独立页面；右键卡片可编辑/删除。"""
from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QComboBox, QFormLayout, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from app.core import favicon
from app.ui import icons
from app.ui.dialogs import AppDialog, AppMessageBox, SquareMenu
from app.ui.flow_layout import FlowLayout

CHIP_W, CHIP_H = 168, 34
FAV_SIZE = 16
CAT_W = 148   # 左侧分类列表宽度


class NavChip(QFrame):
    def __init__(self, page, item):
        super().__init__()
        self._page = page
        self._item = item
        self.setObjectName("Chip")
        self.setFixedHeight(CHIP_H)
        self.setMinimumWidth(140)  # 宽度由填满式布局按行均分
        self.setCursor(Qt.PointingHandCursor)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 10, 0)
        lay.setSpacing(8)
        self.fav_label = None  # favicon 标签，随图标显示设置动态创建/隐藏
        self.apply_icon_setting()
        self.name_label = QLabel(item["name"])
        self.name_label.setObjectName("CardName")
        self.name_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        lay.addWidget(self.name_label, 1)

    def apply_icon_setting(self):
        """同步应用卡片图标设置：开启时创建/显示 favicon，关闭时隐藏"""
        on = self._page.show_icons()
        if on and self.fav_label is None:
            self.fav_label = QLabel()
            self.fav_label.setFixedSize(FAV_SIZE, FAV_SIZE)
            self.fav_label.setAlignment(Qt.AlignCenter)
            self.layout().insertWidget(0, self.fav_label)  # 图标固定在名称左侧
            self.set_favicon()
        if self.fav_label is not None:
            self.fav_label.setVisible(on)

    def set_favicon(self):
        """缓存命中显示 favicon，否则用默认 globe 图标（随主题着色）"""
        if self.fav_label is None:
            return
        ic = favicon.load_cached(self._item["url"])
        if ic is None:
            ic = icons.icon("globe", self._page._win.palette_data()["sub"])
        self.fav_label.setPixmap(ic.pixmap(FAV_SIZE, FAV_SIZE))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            QDesktopServices.openUrl(QUrl(self._item["url"]))
        elif e.button() == Qt.RightButton:
            self._page.show_chip_menu(self._item, self.mapToGlobal(e.position().toPoint()))
        super().mousePressEvent(e)

    def enterEvent(self, e):
        it = self._item
        desc = it.get("description") or it["url"]
        self._page.set_hint("{} — {}（{}）".format(it["name"], desc, it["url"]))
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._page.set_hint("")
        super().leaveEvent(e)


class NavDialog(AppDialog):
    def __init__(self, parent, groups, item=None):
        super().__init__(parent, "编辑网址" if item else "添加网址")
        self.setFixedWidth(400)
        self.result_data = None
        c = self.content_layout()
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(10)

        self.ed_name = QLineEdit(item.get("name", "") if item else "")
        self.cb_group = QComboBox()
        self.cb_group.setEditable(True)
        self.cb_group.addItems(groups)
        if item:
            self.cb_group.setCurrentText(item.get("group", ""))
        self.ed_url = QLineEdit(item.get("url", "") if item else "")
        self.ed_url.setPlaceholderText("https://...")
        self.ed_desc = QLineEdit(item.get("description", "") if item else "")

        form.addRow("名称", self.ed_name)
        form.addRow("分组", self.cb_group)
        form.addRow("网址", self.ed_url)
        form.addRow("描述", self.ed_desc)
        c.addLayout(form)

        c.addSpacing(6)
        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("保存")
        ok.setObjectName("Accent")
        ok.clicked.connect(self._accept)
        row.addWidget(cancel)
        row.addWidget(ok)
        c.addLayout(row)

    def _accept(self):
        name = self.ed_name.text().strip()
        url = self.ed_url.text().strip()
        if not name or not url:
            AppMessageBox.warning(self, "提示", "名称与网址不能为空")
            return
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        self.result_data = {"name": name, "url": url,
                            "description": self.ed_desc.text().strip(),
                            "group": self.cb_group.currentText().strip() or "常用网站"}
        self.accept()

    @staticmethod
    def get_data(parent, groups, item=None):
        dlg = NavDialog(parent, groups, item)
        return dlg.result_data if dlg.exec_() == AppDialog.Accepted else None


class NavPage(QWidget):
    """网站导航：左侧分类列表，右侧整页展示该分类下的全部网址

    交互：点击左侧分类 → 右侧切换为该分类的独立整页（不再是一页堆叠全部组）
    """

    def __init__(self, parent_window):
        super().__init__()
        self._win = parent_window
        self._chips = []            # 当前页所有卡片
        self._current_group = ""
        self._fav_workers = set()

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.title_label = QLabel("网站导航")
        self.title_label.setObjectName("PageTitle")
        self.count_label = QLabel("")
        self.count_label.setObjectName("Sub")
        title_box.addWidget(self.title_label)
        title_box.addWidget(self.count_label)
        header.addLayout(title_box)
        header.addStretch()
        add_btn = QPushButton("添加网址")
        add_btn.setObjectName("Accent")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._add)
        header.addWidget(add_btn)
        root.addLayout(header)

        # 主体：左侧分类列表 + 右侧该分类整页
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(14)

        self.cat_list = QListWidget()
        self.cat_list.setObjectName("CatList")
        self.cat_list.setFrameShape(QListWidget.NoFrame)
        self.cat_list.setSpacing(2)
        self.cat_list.setFixedWidth(CAT_W)
        self.cat_list.setMouseTracking(True)
        self.cat_list.currentRowChanged.connect(self._on_category)
        body.addWidget(self.cat_list)

        # 右侧网址区：套一层浅底容器，自定义背景图/半透明面板下文字依然清晰
        self._scroll = QScrollArea()
        self._scroll.setObjectName("NavHost")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.NoFrame)
        self._host = QWidget()
        self._host.setObjectName("NavHostBody")
        self._host_lay = QVBoxLayout(self._host)
        self._host_lay.setContentsMargins(14, 12, 14, 12)
        self._host_lay.setSpacing(10)
        self._scroll.setWidget(self._host)
        self._apply_panel_bg()
        body.addWidget(self._scroll, 1)
        root.addLayout(body, 1)

        self.rebuild()

    # -- 对外接口 -------------------------------------------------------------
    def set_hint(self, text):
        self._win.set_hint(text)

    def show_icons(self):
        return bool(self._win.skin.get("show_tool_icons", True))

    def refresh_icons(self):
        """应用卡片图标设置变化时，同步导航卡片的 favicon 显隐"""
        self._walk_chips(lambda chip: chip.apply_icon_setting())

    def refresh_theme(self):
        # favicon 为彩色位图无需换色，仅默认 globe 图标随主题着色
        self._walk_chips(lambda chip: chip.set_favicon())
        self._apply_panel_bg()

    def _apply_panel_bg(self):
        """右侧网址区的底色跟随「面板不透明度」。

        QScrollArea 的通用规则会把内部视口也设成 transparent，
        只写 QSS 时滚动区实际画不出底色，导致它看起来不随透明度变化。
        这里直接按当前不透明度算 rgba 并写到内部容器上，与左侧分类列表保持一致。
        """
        try:
            alpha = int(self._win.skin.get("opacity", 100))
        except (TypeError, ValueError):
            alpha = 100
        a = max(20, min(100, alpha))
        panel = self._win.palette_data().get("panel", "#FFFFFF")
        r, g, b = int(panel[1:3], 16), int(panel[3:5], 16), int(panel[5:7], 16)
        rgba = "rgba({},{},{},{})".format(r, g, b, int(255 * a / 100))
        for w in (self._host, self._scroll.viewport(), self._scroll):
            w.setStyleSheet("background: {};".format(rgba))
        # 边框单独保留（不参与透明度），视觉上仍有清晰边界
        self._scroll.setStyleSheet(
            "QScrollArea#NavHost {{ background: {0}; border: 1px solid {1}; }}"
            "QScrollArea#NavHost > QWidget > QWidget {{ background: {0}; }}".format(
                rgba, self._win.palette_data().get("border", "#C9D6DE")))

    def stop_workers(self):
        """退出前停掉全部抓取线程（主窗口 closeEvent 调用）"""
        if self._fav_workers:
            for w in list(self._fav_workers):
                w.stop()
            for w in list(self._fav_workers):
                w.wait(6000)
            self._fav_workers.clear()

    # -- 内部 -----------------------------------------------------------------
    def _walk_chips(self, fn):
        for chip in list(self._chips):
            fn(chip)

    def _clear_host(self):
        while self._host_lay.count():
            it = self._host_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._chips = []

    def _groups(self):
        nm = self._win.nav_manager
        return [g for g in nm.groups() if nm.by_group(g)]

    def rebuild(self):
        """重建左侧分类列表，并保持当前选中分类（不存在则回退第一个）

        分类列表只显示文字、不显示图标：分组名本身就是最好的标识，
        加图标反而杂乱，且与会话文字抢视觉重心。
        """
        groups = self._groups()
        keep = self._current_group
        self.cat_list.blockSignals(True)
        self.cat_list.clear()
        for g in groups:
            item = QListWidgetItem(g)
            item.setToolTip(g)
            n = len(self._win.nav_manager.by_group(g))
            item.setData(Qt.UserRole, n)
            self.cat_list.addItem(item)
        self.cat_list.blockSignals(False)
        if not groups:
            self.title_label.setText("网站导航")
            self.count_label.setText("暂无网址，点击右上角「添加网址」开始添加")
            self._clear_host()
            self._current_group = ""
            return
        row = groups.index(keep) if keep in groups else 0
        self.cat_list.setCurrentRow(row)   # 触发 _on_category
        self._on_category(row)

    def _on_category(self, row):
        groups = self._groups()
        if row < 0 or row >= len(groups):
            return
        name = groups[row]
        self._current_group = name
        nm = self._win.nav_manager
        items = nm.by_group(name)
        self.title_label.setText(name)
        self.count_label.setText("共 {} 个网址（点击打开 · 右键卡片编辑/删除）".format(len(items)))
        self._clear_host()
        flow_host = QWidget()
        flow = FlowLayout(flow_host, spacing=8, fill_min=CHIP_W, stretch_last=True)
        for item in items:
            chip = NavChip(self, item)
            flow.addWidget(chip)
            self._chips.append(chip)
        self._host_lay.addWidget(flow_host)
        self._host_lay.addStretch()
        self._scroll.verticalScrollBar().setValue(0)
        self._fetch_favicons(items)

    def _fetch_favicons(self, items):
        """后台批量抓取当前分类缺缓存的 favicon，完成后刷新对应卡片"""
        if not items:
            return
        worker = favicon.FaviconWorker([it["url"] for it in items], self)
        worker.one_done.connect(self._on_favicon)
        worker.finished.connect(lambda: self._fav_workers.discard(worker))
        self._fav_workers.add(worker)
        worker.start()

    def _on_favicon(self, url):
        self._walk_chips(lambda chip: chip.set_favicon()
                         if chip._item["url"] == url else None)

    def show_chip_menu(self, item, global_pos):
        menu = SquareMenu(self)
        act_open = menu.addAction(icons.icon("external"), "打开")
        menu.addSeparator()
        act_edit = menu.addAction(icons.icon("edit"), "编辑")
        act_del = menu.addAction(icons.icon("trash"), "删除")
        act = menu.exec_(global_pos)
        nm = self._win.nav_manager
        if act == act_open:
            QDesktopServices.openUrl(QUrl(item["url"]))
        elif act == act_edit:
            data = NavDialog.get_data(self, nm.groups(), item)
            if data:
                nm.update(item["name"], data)
                self._current_group = data.get("group", self._current_group)
                self.rebuild()
        elif act == act_del:
            if AppMessageBox.question(self, "删除网址", "确定删除「{}」吗？".format(item["name"])):
                nm.remove(item["name"])
                self.rebuild()

    def _add(self):
        nm = self._win.nav_manager
        data = NavDialog.get_data(self, nm.groups())
        if data:
            nm.add(data["name"], data["url"], data["description"], data["group"])
            self._current_group = data["group"]
            self.rebuild()
