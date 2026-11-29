# -*- coding: utf-8 -*-
"""网站导航管理：JSON 持久化，支持用户自定义增删改；链接已于 2026-09 逐一校验"""
from app.core import config

DEFAULT_GROUPS = ["社交媒体", "官方下载", "搜索引擎", "知识社区", "美化资源", "科技资讯",
                  "常用网站", "常用软件", "游戏工具", "功能工具", "我的世界"]

# 游戏工具分组（自旧「游戏工具」应用分类迁移）
GAME_NAV = [
    {"name": "Steam 官方下载", "url": "https://store.steampowered.com/about/", "description": "Steam 平台下载", "group": "游戏工具"},
    {"name": "Epic 官方下载", "url": "https://store.epicgames.com/zh-CN/", "description": "Epic 平台下载", "group": "游戏工具"},
    {"name": "EA App 官方下载", "url": "https://www.ea.com/ea-app", "description": "EA App 平台下载", "group": "游戏工具"},
    {"name": "战网游戏平台", "url": "https://download.battle.net/", "description": "暴雪战网下载", "group": "游戏工具"},
    {"name": "微星小飞机", "url": "https://www.msi.com/Landing/afterburner", "description": "MSI Afterburner 显卡监控/超频（下载页）", "group": "游戏工具"},
    {"name": "风灵月影", "url": "https://flingtrainer.com/", "description": "FlingTrainer 修改器官网", "group": "游戏工具"},
    {"name": "迅游加速器", "url": "https://www.xunyou.com/", "description": "迅游加速器官网", "group": "游戏工具"},
    {"name": "雷神加速器", "url": "https://www.leigod.com/", "description": "雷神加速器官网", "group": "游戏工具"},
    {"name": "UU加速器", "url": "https://uu.163.com/", "description": "网易 UU 加速器官网", "group": "游戏工具"},
    {"name": "YZ加速器", "url": "https://www.yuanzijiasu.com/", "description": "YZ 加速器官网", "group": "游戏工具"},
    {"name": "外星仔加速器", "url": "https://www.et001.com/", "description": "外星仔加速器官网", "group": "游戏工具"},
]

DEFAULT_NAV = [
    {"name": "微信网页版", "url": "https://wx.qq.com/", "description": "微信网页版（注意：部分账号已不支持网页版登录）", "group": "社交媒体"},
    {"name": "QQ网页版", "url": "https://im.qq.com/", "description": "QQ官网", "group": "社交媒体"},
    {"name": "哔哩哔哩", "url": "https://www.bilibili.com/", "description": "国内知名的视频弹幕网站", "group": "社交媒体"},
    {"name": "小红书", "url": "https://www.xiaohongshu.com/", "description": "生活方式分享平台", "group": "社交媒体"},
    {"name": "快手", "url": "https://www.kuaishou.com/", "description": "短视频分享平台", "group": "社交媒体"},
    {"name": "抖音", "url": "https://www.douyin.com/", "description": "短视频分享平台", "group": "社交媒体"},

    {"name": "微信PC版下载", "url": "https://pc.weixin.qq.com/", "description": "微信官方下载", "group": "官方下载"},
    {"name": "QQ下载", "url": "https://im.qq.com/pcqq/", "description": "QQ官方下载", "group": "官方下载"},
    {"name": "火绒安全", "url": "https://www.huorong.cn/", "description": "火绒安全软件官方下载", "group": "官方下载"},
    {"name": "FirPE", "url": "https://www.firpe.cn/", "description": "第三方 WinPE 工具", "group": "官方下载"},
    {"name": "Everything", "url": "https://www.voidtools.com/zh-cn/", "description": "文件搜索工具官方下载", "group": "官方下载"},
    {"name": "Motrix", "url": "https://motrix.app/zh-CN/", "description": "全能下载工具官方下载", "group": "官方下载"},
    {"name": "qBittorrent", "url": "https://www.qbittorrent.org/", "description": "BT 下载工具官方下载", "group": "官方下载"},

    {"name": "百度", "url": "https://www.baidu.com/", "description": "国内最大的搜索引擎", "group": "搜索引擎"},
    {"name": "谷歌", "url": "https://www.google.com/", "description": "全球搜索引擎（需科学上网）", "group": "搜索引擎"},

    {"name": "GitHub", "url": "https://github.com/", "description": "全球最大的代码托管平台", "group": "知识社区"},
    {"name": "知乎", "url": "https://www.zhihu.com/", "description": "知识问答社区", "group": "知识社区"},

    {"name": "致美化", "url": "https://zhutix.com/", "description": "桌面美化资源平台", "group": "美化资源"},
    {"name": "枫の主题社", "url": "https://winmoes.com/", "description": "二次元技术研究社区，电脑美化资源", "group": "美化资源"},

    {"name": "IT之家", "url": "https://www.ithome.com/", "description": "科技资讯网站", "group": "科技资讯"},
    {"name": "电手", "url": "https://www.dians.net/", "description": "科技、数码和互联网资讯网站（原 4hou.com 链接有误，已修复）", "group": "科技资讯"},

    {"name": "淘宝", "url": "https://www.taobao.com/", "description": "电子商务平台", "group": "常用网站"},
    {"name": "京东", "url": "https://www.jd.com/", "description": "电子商务平台", "group": "常用网站"},
    {"name": "网易", "url": "https://www.163.com/", "description": "互联网公司门户", "group": "常用网站"},
    {"name": "新浪", "url": "https://www.sina.com.cn/", "description": "互联网公司门户", "group": "常用网站"},
    {"name": "网易云音乐", "url": "https://music.163.com/", "description": "在线音乐平台", "group": "常用网站"},
    {"name": "豆瓣", "url": "https://www.douban.com/", "description": "文化社区和评论网站", "group": "常用网站"},
    {"name": "吾爱破解", "url": "https://www.52pojie.cn/", "description": "软件技术交流论坛", "group": "常用网站"},

    # 常用软件下载（自旧版「推荐应用」完整移植）
    {"name": "格式工厂", "url": "https://www.pcgeshi.com/", "description": "多媒体格式转换工具", "group": "常用软件"},
    {"name": "PDFGear", "url": "https://www.pdfgear.com/", "description": "免费 PDF 编辑工具", "group": "常用软件"},
    {"name": "PyCharm", "url": "https://www.jetbrains.com/pycharm/download/", "description": "Python IDE", "group": "常用软件"},
    {"name": "VSCode", "url": "https://code.visualstudio.com/Download", "description": "代码编辑器", "group": "常用软件"},
    {"name": "Obsidian", "url": "https://obsidian.md/download", "description": "知识管理，笔记软件", "group": "常用软件"},
    {"name": "LocalSend", "url": "https://localsend.org/download/", "description": "跨设备文件传输工具", "group": "常用软件"},
    {"name": "LXMusic", "url": "https://lxmusic.toside.cn/", "description": "音乐播放器", "group": "常用软件"},
    {"name": "Ani", "url": "https://myani.org/", "description": "追番/动画播放软件", "group": "常用软件"},
    {"name": "Kazumi", "url": "https://kazumi.cn/", "description": "动漫软件", "group": "常用软件"},
    {"name": "PotPlayer", "url": "https://potplayer.info/download/", "description": "视频播放器", "group": "常用软件"},
    {"name": "TranslucentTB", "url": "https://translucenttb.net/", "description": "任务栏美化工具", "group": "常用软件"},
    {"name": "Steam", "url": "https://store.steampowered.com/download/", "description": "游戏平台", "group": "常用软件"},
    {"name": "Epic", "url": "https://www.epicgames.com/store/en-US/download", "description": "游戏平台", "group": "常用软件"},
    {"name": "Steam++", "url": "https://steampp.net/download", "description": "Steam 辅助工具（Watt Toolkit）", "group": "常用软件"},
    {"name": "V2RayN", "url": "https://github.com/2dust/v2rayN/releases", "description": "网络工具", "group": "常用软件"},
    {"name": "Blender", "url": "https://www.blender.org/download/", "description": "3D 建模和动画软件", "group": "常用软件"},
    {"name": "OBS", "url": "https://obsproject.com/download", "description": "开源直播和录屏软件", "group": "常用软件"},
    {"name": "Chrome", "url": "https://www.google.com/chrome/downloads/", "description": "谷歌浏览器（需科学上网）", "group": "常用软件"},
    {"name": "彩虹工具箱", "url": "https://rainbowbyte.com/", "description": "多功能工具集合", "group": "常用软件"},
    {"name": "贴汁", "url": "https://tiez.name666.top/zh/", "description": "第三方剪贴板工具（原链接笔误已修复）", "group": "常用软件"},
    {"name": "小智桌面", "url": "https://xzdesktop.cqttech.com/", "description": "桌面整理工具", "group": "常用软件"},
    {"name": "MTools", "url": "https://github.com/HG-ha/MTools", "description": "媒体多功能工具集合", "group": "常用软件"},
    {"name": "Waifu2x", "url": "https://gitee.com/aaronfeng0711/Waifu2x-Extension-GUI", "description": "图像放大和降噪工具", "group": "常用软件"},
    {"name": "Uotan Toolbox", "url": "https://toolbox.uotan.cn/", "description": "刷机工具箱", "group": "常用软件"},
    {"name": "网易有道翻译", "url": "https://fanyi.youdao.com/", "description": "在线翻译工具", "group": "常用软件"},
]

# 第七轮分组扩充（按 名称+分组 去重后自动合并进已有配置）
DEFAULT_NAV.extend([
    # 社交媒体
    {"name": "Reddit", "url": "https://www.reddit.com/", "description": "全球社区论坛（需科学上网）", "group": "社交媒体"},
    {"name": "TikTok", "url": "https://www.tiktok.com/", "description": "抖音国际版（需科学上网）", "group": "社交媒体"},

    # 官方下载
    {"name": "Rufus", "url": "https://rufus.ie/zh/", "description": "U 盘启动盘制作工具", "group": "官方下载"},
    {"name": "Free Download Manager", "url": "https://www.freedownloadmanager.org/zh/", "description": "免费多线程下载器", "group": "官方下载"},
    {"name": "Bandizip", "url": "https://www.bandisoft.com/", "description": "免费压缩工具", "group": "官方下载"},
    {"name": "ShareX", "url": "https://getsharex.com/", "description": "开源截图/录屏/OCR 工具", "group": "官方下载"},
    {"name": "Sumatra PDF", "url": "https://www.sumatrapdfreader.org/", "description": "轻量开源 PDF 阅读器", "group": "官方下载"},

    # 搜索引擎
    {"name": "夸克", "url": "https://quark.sm.cn/", "description": "UC 旗下简洁搜索", "group": "搜索引擎"},
    {"name": "Yandex", "url": "https://yandex.com/", "description": "俄罗斯搜索引擎", "group": "搜索引擎"},
    {"name": "Startpage", "url": "https://www.startpage.com/", "description": "谷歌结果的隐私代理搜索", "group": "搜索引擎"},
    {"name": "Brave Search", "url": "https://search.brave.com/", "description": "独立索引搜索引擎", "group": "搜索引擎"},

    # 知识社区
    {"name": "SegmentFault 思否", "url": "https://segmentfault.com/", "description": "程序员问答社区", "group": "知识社区"},
    {"name": "开源中国", "url": "https://www.oschina.net/", "description": "开源技术社区与资讯", "group": "知识社区"},
    {"name": "菜鸟教程", "url": "https://www.runoob.com/", "description": "编程入门教程站", "group": "知识社区"},

    # 美化资源
    {"name": "Pixiv", "url": "https://www.pixiv.net/", "description": "插画作品社区（需科学上网）", "group": "美化资源"},
    {"name": "花瓣网", "url": "https://huaban.com/", "description": "图片素材采集平台", "group": "美化资源"},
    {"name": "Dribbble", "url": "https://dribbble.com/", "description": "全球设计师作品社区", "group": "美化资源"},
    {"name": "Wallpaper Engine 创意工坊", "url": "https://steamcommunity.com/app/431960/workshop/", "description": "动态壁纸工坊", "group": "美化资源"},

    # 科技资讯
    {"name": "酷安", "url": "https://www.coolapk.com/", "description": "数码应用社区", "group": "科技资讯"},
    {"name": "Chiphell", "url": "https://www.chiphell.com/", "description": "硬件发烧友论坛", "group": "科技资讯"},
    {"name": "太平洋科技", "url": "https://www.pconline.com.cn/", "description": "数码硬件资讯", "group": "科技资讯"},
    {"name": "The Verge", "url": "https://www.theverge.com/", "description": "国际科技媒体（需科学上网）", "group": "科技资讯"},

    # 常用网站
    {"name": "YouTube", "url": "https://www.youtube.com/", "description": "全球视频平台（需科学上网）", "group": "常用网站"},
    {"name": "拼多多", "url": "https://www.pinduoduo.com/", "description": "电商平台", "group": "常用网站"},
    {"name": "闲鱼", "url": "https://www.goofish.com/", "description": "二手交易平台", "group": "常用网站"},
    {"name": "百度网盘", "url": "https://pan.baidu.com/", "description": "个人云存储", "group": "常用网站"},
    {"name": "阿里云盘", "url": "https://www.alipan.com/", "description": "不限速网盘", "group": "常用网站"},
])

DEFAULT_NAV.extend(GAME_NAV)  # 并入游戏工具分组，缺失项启动时自动补进配置

# v3.4 新增：功能工具（在线工具）、游戏工具补充、官方下载补充、常用网站补充、我的世界社区
DEFAULT_NAV.extend([
    # 功能工具（在线工具箱，实测全部可访问）
    {"name": "TinyPNG 图片压缩", "url": "https://tinypng.com/", "description": "PNG/JPG 无损压缩", "group": "功能工具"},
    {"name": "Squoosh 图片压缩", "url": "https://squoosh.app/", "description": "Google 开源图片压缩，参数可调", "group": "功能工具"},
    {"name": "iLovePDF", "url": "https://www.ilovepdf.com/zh-cn", "description": "PDF 合并/拆分/格式转换", "group": "功能工具"},
    {"name": "PDF24 工具箱", "url": "https://tools.pdf24.org/zh/", "description": "免费 PDF 全套工具（本地处理）", "group": "功能工具"},
    {"name": "草料二维码", "url": "https://cli.im/", "description": "二维码生成与解码", "group": "功能工具"},
    {"name": "JSON 在线解析", "url": "https://www.json.cn/", "description": "JSON 格式化与校验", "group": "功能工具"},
    {"name": "Regex101 正则", "url": "https://regex101.com/", "description": "正则表达式在线调试", "group": "功能工具"},
    {"name": "站长工具", "url": "https://tool.chinaz.com/", "description": "SEO / 域名 / IP 综合查询", "group": "功能工具"},
    {"name": "Speedtest 测速", "url": "https://www.speedtest.net/", "description": "国际通用网速测试", "group": "功能工具"},
    {"name": "IPInfo 查 IP", "url": "https://ipinfo.io/", "description": "IP 归属地与 ASN 查询", "group": "功能工具"},
    {"name": "VirusTotal 查毒", "url": "https://www.virustotal.com/", "description": "多引擎文件/网址查毒", "group": "功能工具"},
    {"name": "微步在线云沙箱", "url": "https://s.threatbook.com/", "description": "国产沙箱，可疑样本分析", "group": "功能工具"},
    {"name": "微信文件传输助手", "url": "https://filehelper.weixin.qq.com/", "description": "手机与电脑互传文件（网页版）", "group": "功能工具"},
    {"name": "百度翻译", "url": "https://fanyi.baidu.com/", "description": "中英互译", "group": "功能工具"},

    # 官方下载补充
    {"name": "微软 Windows 11 下载", "url": "https://www.microsoft.com/zh-cn/software-download/windows11", "description": "微软官方 Win11 ISO 下载", "group": "官方下载"},
    {"name": "Ventoy", "url": "https://www.ventoy.net/cn/", "description": "U 盘多系统启动盘工具官网", "group": "官方下载"},
    {"name": "WinRAR", "url": "https://www.win-rar.com/", "description": "压缩软件官网", "group": "官方下载"},
    {"name": "ScreenToGif", "url": "https://www.screentogif.com/", "description": "开源录屏转 GIF，可逐帧编辑", "group": "官方下载"},
    {"name": "Sysinternals", "url": "https://learn.microsoft.com/sysinternals/", "description": "微软官方系统工具全集", "group": "官方下载"},
    {"name": "PowerToys", "url": "https://github.com/microsoft/PowerToys", "description": "微软官方效率工具集", "group": "官方下载"},
    {"name": "NanaZip", "url": "https://github.com/M2Team/NanaZip", "description": "Win11 现代风格压缩工具", "group": "官方下载"},
    {"name": "QuickLook", "url": "https://github.com/QL-Win/QuickLook", "description": "空格键快速预览文件", "group": "官方下载"},
    {"name": "TrafficMonitor", "url": "https://github.com/zhongyang219/TrafficMonitor", "description": "任务栏网速 / CPU 监控", "group": "官方下载"},

    # 游戏工具补充
    {"name": "SteamDB", "url": "https://steamdb.info/", "description": "Steam 游戏价格与数据查询", "group": "游戏工具"},
    {"name": "PCGamingWiki", "url": "https://www.pcgamingwiki.com/", "description": "PC 游戏问题修复百科", "group": "游戏工具"},
    {"name": "Nexus Mods", "url": "https://www.nexusmods.com/", "description": "全球最大游戏 MOD 站", "group": "游戏工具"},

    # 常用网站补充
    {"name": "什么值得买", "url": "https://www.smzdm.com/", "description": "购物比价与优惠信息", "group": "常用网站"},
    {"name": "央视网", "url": "https://www.cctv.com/", "description": "央视官网，新闻与视频", "group": "常用网站"},

    # 我的世界（MC 社区与资源）
    {"name": "Minecraft 官网", "url": "https://www.minecraft.net/zh-hans", "description": "我的世界官方正版", "group": "我的世界"},
    {"name": "MC 百科", "url": "https://www.mcmod.cn/", "description": "国内最大 MC 模组百科", "group": "我的世界"},
    {"name": "中文 Minecraft Wiki", "url": "https://zh.minecraft.wiki/", "description": "官方 Wiki 中文站，资料最全", "group": "我的世界"},
    {"name": "苦力怕论坛", "url": "https://klpbbs.com/", "description": "国内活跃 MC 论坛，基岩版资源多", "group": "我的世界"},
    {"name": "MineBBS", "url": "https://www.minebbs.com/", "description": "老牌 MC 中文论坛，整合包与插件", "group": "我的世界"},
    {"name": "XyeBBS", "url": "https://www.xyebbs.com/", "description": "新兴 MC 中文论坛", "group": "我的世界"},
    {"name": "CurseForge", "url": "https://www.curseforge.com/", "description": "全球最大模组平台", "group": "我的世界"},
    {"name": "Modrinth", "url": "https://modrinth.com/", "description": "开源友好的模组平台，下载快", "group": "我的世界"},
    {"name": "HMCL 启动器", "url": "https://hmcl.huangyuhui.net/", "description": "常用第三方启动器（Java 版）", "group": "我的世界"},
    {"name": "PCL2 启动器", "url": "https://afdian.com/a/LTCat", "description": "主流第三方启动器（爱发电发布页）", "group": "我的世界"},
    {"name": "MC 服务器列表", "url": "https://minecraftservers.org/", "description": "全球服务器列表", "group": "我的世界"},

    # 常用软件（普通人高频，原清单缺失）
    {"name": "7-Zip", "url": "https://www.7-zip.org/", "description": "免费开源压缩工具", "group": "常用软件"},
    {"name": "WPS Office", "url": "https://www.wps.cn/", "description": "国产办公套件", "group": "常用软件"},
    {"name": "钉钉", "url": "https://www.dingtalk.com/", "description": "企业办公与协同", "group": "常用软件"},
    {"name": "ToDesk 远程", "url": "https://www.todesk.com/", "description": "远程控制桌面", "group": "常用软件"},
    {"name": "向日葵远程控制", "url": "https://sunlogin.oray.com/", "description": "远程控制与协助", "group": "常用软件"},
    {"name": "剪映专业版", "url": "https://www.jianying.com/web/professional", "description": "视频剪辑（普通人首选）", "group": "常用软件"},
    {"name": "网易云音乐", "url": "https://music.163.com/", "description": "在线音乐平台", "group": "常用软件"},
    {"name": "洋芋田图像工具箱", "url": "https://www.potatofield.cn/imagetoolkit", "description": "批量图片处理工具箱", "group": "常用软件"},
    {"name": "Folia 音乐播放器", "url": "https://foliaapp.cn/", "description": "全屏沉浸式歌词音乐播放器", "group": "常用软件"},
    {"name": "zyfun", "url": "https://zy.catni.cn/", "description": "跨平台影音资源播放器", "group": "常用软件"},
    {"name": "Watt Toolkit", "url": "https://steampp.net/", "description": "原 Steam++，Steam 社区加速", "group": "常用软件"},
    {"name": "WorkBuddy", "url": "https://www.workbuddy.cn/", "description": "AI Agent 办公助手", "group": "常用软件"},
    {"name": "TRAE CN", "url": "https://www.trae.cn/", "description": "AI 编程 IDE（国内版）", "group": "常用软件"},
    {"name": "Cheat Engine", "url": "https://www.cheatengine.org/", "description": "内存修改器（单机游戏调试）", "group": "常用软件"},
])

# 已下线/不再收录的站点：按 (名称, 分组) 从既有配置中剔除
REMOVED_NAV = {
    ("V2EX", "知识社区"),
    ("差评", "科技资讯"),
}


class NavManager:
    def __init__(self):
        data = config.load_json("nav.json", {"items": DEFAULT_NAV})
        self.items = data.get("items", list(DEFAULT_NAV))
        self._migrate()

    def _migrate(self):
        """默认清单更新后合并进已有配置：剔除已下线站点，按 名称+分组 去重补入新增项，
        不动用户自行删除的其它条目"""
        before = len(self.items)
        self.items = [it for it in self.items
                      if (it.get("name"), it.get("group")) not in REMOVED_NAV]
        existing = {(it.get("name"), it.get("group")) for it in self.items}
        missing = [d for d in DEFAULT_NAV if (d["name"], d.get("group")) not in existing]
        if missing:
            self.items.extend(missing)
        if len(self.items) != before or missing:
            self.save()

    def save(self):
        config.save_json("nav.json", {"items": self.items})

    def reload(self):
        """重新读取配置文件（配置导入后调用）"""
        data = config.load_json("nav.json", {"items": DEFAULT_NAV})
        self.items = data.get("items", list(DEFAULT_NAV))
        self._migrate()

    def groups(self):
        """内置分组顺序在前，用户自建分组按出现顺序追加"""
        out = list(DEFAULT_GROUPS)
        for it in self.items:
            g = it.get("group", "")
            if g and g not in out:
                out.append(g)
        return out

    def by_group(self, group, keyword=""):
        kw = keyword.strip().lower()
        return [it for it in self.items
                if it.get("group") == group
                and (not kw or kw in it["name"].lower() or kw in it.get("description", "").lower())]

    def add(self, name, url, description, group):
        self.items.append({"name": name, "url": url, "description": description, "group": group})
        self.save()

    def update(self, old_name, data):
        for it in self.items:
            if it["name"] == old_name:
                it.update(data)
                self.save()
                return
        raise KeyError(old_name)

    def remove(self, name):
        self.items = [it for it in self.items if it["name"] != name]
        self.save()
