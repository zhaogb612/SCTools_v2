# SCTools2 工具箱

<img src="docs/app-icon.png" width="96" align="right" alt="SCTools2">

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6%20\(Qt6\)-41CD52.svg)](https://doc.qt.io/qtforpython/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D4.svg)](#)

基于 **PySide6（Qt for Python）** 开发的 Windows 工具箱启动器，界面参考图吧工具箱。程序本身不包含第三方工具的功能实现，而是一个可扩展的管理与启动面板——第三方绿色软件放入 `tools/` 目录，由本程序统一分类、展示与一键启动。

> 仓库地址：<https://github.com/zhaogb612/SCTools_v2>
> 问题反馈：[Issues](https://github.com/zhaogb612/SCTools_v2/issues) · 版本历史：[Releases](https://github.com/zhaogb612/SCTools_v2/releases)

---

## 功能特性

### 工具箱

- **可视化管理**：界面内添加 / 编辑 / 删除应用卡片（可指向程序或目录），分类自定义（内置 6 类），配置存于 `resources/config/tools.json`
- **收藏与置顶**：常用工具一键收藏，收藏视图独立入口；收藏项自动排在最前
- **运行状态绿点**：正在运行的程序卡片显示绿点（2 秒轮询，启动后自动补扫）
- **真实图标**：自动提取程序图标（QFileIconProvider + ExtractIconExW 兜底 + 磁盘缓存），可在设置中开关
- **拖拽排序**、右键菜单（启动 / 打开所在目录 / 收藏 / 编辑 / 删除）

### 网站导航

- **分类整页浏览**：左侧分类列表，点击即切换到该分类的独立整页，不再把所有分组堆在一条长页里
- **10 个分类、170+ 精选站点**：社交媒体 / 官方下载 / 搜索引擎 / 知识社区 / 美化资源 / 科技资讯 / 常用网站 / 常用软件 / 游戏工具 / 功能工具
- favicon 自动抓取与缓存，右键可增删改；卡片填满式流式布局（末行自动拉伸占满整行）

### 系统检测

- **配置检测页**：系统 / 处理器 / 内存 / 显卡 / 主板 / BIOS / 分区 / 网卡一览，两区块等高对称展示
- **应用配置扫描**：检查 `tools.json` 应用路径是否失效、`nav.json` 网址是否缺失、应用是否重名
- **屏幕坏点漏光检测**：8 色全屏 + 自动轮播，纯自研无第三方依赖

### 全局能力

- **全局呼出热键**：预设 5 组组合键，也支持按下任意「修饰键+主键」自定义（行内录制，无弹窗）
- **自动检查更新**：对接 GitHub Releases，可设为启动后静默检查；发现新版本才提示，下载支持多镜像回退
- **启动图**：默认显示应用图标（10% 尺寸，SVG 矢量渲染，高分屏也不模糊）；支持自定义 GIF / 静图，尺寸滑条 5%–80%
- **配置导入导出**、一键恢复默认；误删配置文件可自动重置

### 界面

- **侧边栏可折叠**：左下角按钮收起后仅显示分类图标（192px → 64px），底部保留小搜索按钮；折叠状态自动记忆
- **双色主题体系**：15 套内置配色 + 自定义主题，日夜模式一键切换
- **面板不透明度可调**、自定义背景图（支持模糊）
- **窗口效果**：Mica 毛玻璃 / Acrylic 亚克力（Win11 22H2+ 系统合成，低版本或不支持时自动改为自绘模拟层，三种状态在任何机器上肉眼可辨）
- 仿 Mac 标题栏、直角卡片、统一自定义弹窗；全程无 emoji，图标为 feather 风格线性 SVG
- 中文字体回退链 `Microsoft YaHei UI → Microsoft YaHei → PingFang SC → Noto Sans CJK SC → SimHei`

---

## 界面预览

> 截图随版本更新，以下为当前界面。

|                工具箱（白天）                |                 工具箱（黑夜）                 |
| :-----------------------------------: | :-------------------------------------: |
| ![白天](docs/screenshots/theme-day.png) | ![黑夜](docs/screenshots/theme-night.png) |

|                  设置与皮肤                  |                    背景图设置                   |
| :-------------------------------------: | :----------------------------------------: |
| ![设置与皮肤](docs/screenshots/settings.png) | ![背景图设置](docs/screenshots/bg-settings.png) |

|                网站导航                |                    配置检测                    |
| :-------------------------------: | :----------------------------------------: |
| ![网站导航](docs/screenshots/nav.png) | ![配置检测](docs/screenshots/config-check.png) |

各分类工具箱页面：

|                    系统工具                    |                      系统优化                      |                   磁盘工具                   |                  硬件检测                  |                     网络工具                    |                    其他工具                   |
| :----------------------------------------: | :--------------------------------------------: | :--------------------------------------: | :------------------------------------: | :-----------------------------------------: | :---------------------------------------: |
| ![系统工具](docs/screenshots/system-tools.png) | ![系统优化](docs/screenshots/sys-optimization.png) | ![磁盘工具](docs/screenshots/disk-tools.png) | ![硬件检测](docs/screenshots/hardware.png) | ![网络工具](docs/screenshots/network-tools.png) | ![其他工具](docs/screenshots/other-tools.png) |

---

## 下载与安装

前往 [Releases](https://github.com/zhaogb612/SCTools_v2/releases) 页面获取安装包：

| 版本 | 说明 |
| --- | --- |
| **绿色版（`.7z`）** | 解压到任意目录，双击 `SCTools2.exe` 即可运行。可整体搬移到 U 盘，免安装、不写注册表 |
| **安装版（`.exe`）** | 双击运行安装程序，按向导选择安装位置。会创建桌面与开始菜单快捷方式，并写入注册表卸载信息（控制面板「应用」可见），卸载时自动清理文件与注册表项 |

> **说明**：源码仓库不含第三方绿色工具（体积大且版权归原作者）。绿色版会携带一份整理好的 `tools/`；从源码运行或自行打包时，请将自己的工具放入 `tools/` 对应分类目录。

安装版支持**覆盖更新**：检测到已安装时自动保留用户配置（工具清单 / 导航 / 主题设置）不动。

---

## 从源码运行

```bash
pip install -r requirements.txt
python main.py
```

需要 **Python 3.10+** 与 `PySide6 >= 6.5`。

---

## 打包与安装程序

```bash
build.bat                        # PyInstaller 打包主程序，产物在 dist/SCTools2/
installer\build_installer.bat    # 生成单文件安装程序，产物在 dist_installer/
```

- **主程序为平铺式 onedir**：exe 与运行库 / 资源 / tools 全部同层（无 `_internal`），可整体搬移；`SCTools.spec` 已剔除未使用的 Qt 模块与 ffmpeg / OpenGL 软渲染等大体积二进制
- **安装程序为 onefile 双职能**（安装 / 卸载合一）：构建脚本把 `dist/SCTools2` 打成载荷 `payload.zip` 后直接拼接到安装器 exe 尾部，输出单文件安装包

---

## 目录结构

```
SCTools2/
├── main.py                  # 入口（启动图 → 主窗口）
├── app/
│   ├── core/
│   │   ├── config.py        # 路径与 JSON 配置读写（含版本号 APP_VER）
│   │   ├── app_manager.py   # 应用管理（增删改查 / 启动 / 收藏 / 分类）
│   │   ├── nav_manager.py   # 导航管理（默认清单自动合并、废弃分组清理）
│   │   ├── file_icon.py     # 程序图标提取（三层兜底 + 磁盘缓存）
│   │   ├── favicon.py       # 网站 favicon 抓取与缓存
│   │   ├── hotkey.py        # Windows 全局热键（RegisterHotKey）
│   │   ├── updater.py       # GitHub Releases 自动更新（多镜像回退）
│   │   └── theme.py         # 双色主题调色板 + 全局 QSS
│   └── ui/
│       ├── icons.py         # SVG 图标定义与着色加载
│       ├── dialogs.py       # 统一弹窗基类 + 消息框
│       ├── flow_layout.py   # 流式布局（填满式模式）
│       ├── title_bar.py     # 仿 Mac 标题栏（应用图标 + 控制按钮）
│       ├── main_window.py   # 主窗口（自绘背景 / 可折叠侧边栏 / 页面栈）
│       ├── tools_page.py    # 工具箱页
│       ├── tool_dialog.py   # 添加 / 编辑应用对话框
│       ├── nav_page.py      # 网站导航页（分类整页）
│       ├── check_page.py    # 配置检测页
│       ├── splash.py        # 启动加载覆盖层
│       ├── about_page.py    # 关于页
│       └── settings_page.py # 设置页（主题 / 热键 / 启动图 / 维护）
├── tools/                   # 第三方绿色工具（自包含，不入库）
├── installer/               # 安装程序源码与构建脚本
├── docs/                    # 截图与文档
└── resources/
    ├── app.ico              # 应用图标（多尺寸 ICO）
    ├── app.svg              # 应用图标矢量源（启动图渲染用）
    ├── config/              # tools.json / nav.json / skin.json（运行时生成）
    ├── icons/               # 界面 SVG 图标（运行时释放）
    └── splash/              # 启动图目录
```

`tools/` 内含 6 个分类目录（`system_tools` / `system_optimization` / `disk_tools` / `hardware_detection` / `network_tools` / `other_tools`）与自研插件目录 `builtin/`（屏幕坏点检测等，动态加载）。

---

## 配置文件说明

| 文件 | 内容 |
| --- | --- |
| `tools.json` | 分类与应用清单（name / category / description / path / order / favorite） |
| `nav.json` | 导航项（name / url / description / group）；默认清单随版本更新自动合并，已移除站点与废弃分组会自动剔除，用户自建条目不受影响 |
| `skin.json` | 主题与外观（scheme / mode / bg_image / opacity / blur / show_tool_icons / sidebar_collapsed 等）及功能开关（splash_mode / splash_ratio / hotkey_label / auto_check_update 等） |

首次运行自动生成。用户运行期产生的图标缓存与自添加启动图位于 `%LOCALAPPDATA%\SCTools\`。直接备份整个 `resources/` 即可迁移配置。

---

## 常见问题

**Q：卡片图标显示不出来？**
程序图标需要从 exe 内提取，个别加壳或非标准程序可能提取失败，此时显示默认图标。可到「设置与皮肤 → 配置与维护 → 清除缓存」后重启重试。

**Q：网站 favicon 有的显示地球图标？**
部分站点未提供 favicon 或抓取失败，会回退为地球图标。不影响点击跳转。

**Q：窗口效果切换看不出区别？**
部分环境（如 Win11 24H2）下系统不真正合成 Mica / Acrylic 背景。此时程序会自动改为自绘模拟层，三种状态仍有肉眼可辨的差异。

**Q：启动图很模糊？**
启动图默认使用应用图标的 SVG 矢量源按目标尺寸渲染，不会模糊。若使用自定义图片，建议选用不小于目标显示尺寸的图片（4K 屏建议 400px 以上）。

**Q：更新下载失败？**
程序会自动依次尝试多个国内加速镜像。全部失败时可点「打开发布页」手动下载。

---

## 第三方工具与免责声明

- 第三方工具版权归原作者所有，本项目仅提供启动入口与整理，未修改其程序本体；各工具条款以其官方协议为准
- `tools/` 不参与开源分发；发布安装包 / 绿色版时请自行确认各工具的再分发许可
- 本软件按「现状」提供，作者不对使用本软件造成的任何损失负责。详见安装包内「许可协议与免责声明」

---

## 开源协议

本项目源码以 [MIT License](LICENSE) 开源发布，可自由使用、修改与分发（保留版权与许可声明即可）。随包携带的第三方工具不适用 MIT 协议。

---

## 更新日志

各版本完整更新日志见 [CHANGELOG.md](CHANGELOG.md)，同步发布在 [GitHub Releases](https://github.com/zhaogb612/SCTools_v2/releases)。

***

作者：沙尘612 · 2026
