# 书籍森林 · Windows 桌面版

把微信读书的书架、阅读进度、划线和想法种成一片植物森林。每本书随机获得一种植物；阅读让它生长，划线化为叶片，想法让它开花。

![Windows 实际运行截图：书架与植物森林](docs/forest-screenshot.webp)

上图是 Windows 桌面版的实际运行界面。想快速体验，可点击程序左侧的 **体验示例**；下图展示五本示例书种下后的效果。

> 实机截图包含个人书单与阅读进度，因此本仓库保持私有。若以后公开仓库，请先移除这张截图或换成示例数据截图。

![五本内置示例书的森林界面预览](docs/demo-preview.png)

> 示例预览使用程序的植物绘制函数生成，不包含真实阅读数据。

## 开始使用

1. 在 Windows 10/11 安装 Python 3.11 或更新版本，下载并解压本仓库，双击 `start.bat`。
2. 点击 **体验示例**，先看五本示例书如何随着进度形成不同形态；点击植物或书名查看详情。
3. 点击 **连接微信读书**，输入本人从[微信读书授权页面](https://weread.qq.com/r/weread-skills)获取的 API Key，再点 **同步书架**。程序只在点击时读取更新。
4. 点击 **植物图鉴** 了解树种和其他植物；通过 **导出备份** 保存本机记录。

也可以设置 `WEREAD_API_KEY` 环境变量，在启动时加载 Key。仓库不保存私人 Key；若自行使用 `book_forest/credentials.py`，该文件已被 `.gitignore` 排除。

## 打包为 EXE

在 Windows 双击 `build-windows.bat`，脚本使用 PyInstaller 生成 `dist/BookForest.exe`。程序使用标准库 Tkinter 与 SQLite，运行时不需要额外安装 Python 包。打包时请确认自己的私人 `credentials.py` 没有误传；要分享 EXE 时应使用未包含私人 Key 的源码构建。

阅读数据保存在 `%LOCALAPPDATA%\BookForest\forest.sqlite3`，独立于源码与 EXE。重新打包或更换 EXE 不会覆盖已有记录。可用程序内的 **导出备份** 和 **从备份恢复** 管理数据。

## 同步说明

- 调用腾讯官方 [WeChatReading Skill](https://github.com/Tencent/WeChatReading) 的 Agent Gateway 获取书架、进度、划线与想法。书架外但有笔记目录的书也会进入森林；有声书暂未导入。
- 每本书只在首次进入森林时随机匹配一种植物，之后匹配固定。植物库内置 48 种植物及简短介绍，并可通过学名跳转 Kew POWO 资料。
- 首次同步采用微信读书返回的当前进度；之后只在百分比变化时记录新的进度快照。程序不会补造此前逐章阅读历史。
- 阅读笔记以接口 ID 去重；同步失败不会清空已保存的本机记录。

## 开发与测试

```bash
python -m unittest discover -s tests -v
python -m book_forest
```

代码结构：`book_forest/ui.py` 负责窗口与植物绘制，`catalog.py` 是图鉴，`weread.py` 是微信读书客户端，`store.py` 管理 SQLite、备份与进度快照。
