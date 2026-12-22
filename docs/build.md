# 运行测试与构建 Windows 版

macOS 使用[独立构建脚本](macos.md)，无需下载 Windows 发布包。

[主页](../README.md) · [接入说明](codex.md) · [隐私边界](../PRIVACY.md)

## 安全的开发目录

在单独工作区检出代码。不要在已安装的文献库目录中执行 Git 初始化。运行 `Sources/king.py` 会在上级目录创建数据库和运行数据，日常开发建议从临时副本运行。

### 无需联网的测试

使用带 SQLite FTS5 的 Python 3.12，在仓库根目录运行以下命令。测试将模块复制到临时目录，使用合成题录与临时配置，覆盖跨项目去重、收藏夹关系、中文题名检索、对话名归并、一次回答的多篇引用以及项目路径校验。

```powershell
python -B tests/test_library.py -v
python -B tests/test_privacy_upgrade.py -v
```

### 题录编辑器

公开版使用仓库内的 `metadata_fields.py` 定义字段、角色、类型与显示标签。更改后运行 `python metadata_fields.py` 生成 `Sources/schema.json`。现有条目键保持兼容，字段分组与第三方软件可能不同。

### 本地构建

准备 64 位 Windows、Python 3.12 和[上游 v2.4.2 发布附件](https://github.com/BioPeach/LiteratureKing/releases/tag/v2.4.2)作为运行时来源。以下命令在同一个 PowerShell 窗口执行，将示例路径替换为原始 ZIP 的实际位置。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Sources\requirements.txt PyInstaller==6.22.3 zstandard==0.26.0
.\.venv\Scripts\python.exe build_release.py "D:\Downloads\LiteratureKing-2.4.2-Windows-x64.zip"
```

构建脚本会校验原始 ZIP，运行测试，从当前源码生成桌面程序和 KingTools。它只从已校验的发布包中提取 `tools/` 下的独立运行环境、解析依赖和翻译模型，避免在仓库里重复存放大型第三方二进制资源。构建产物位于 `release/我是文献大王/`。请在新的目录运行 Install.cmd 试装。

上述流程依赖已发布的运行时资源，不能保证不同环境构建出的二进制逐字节相同。只编译主程序和命令行工具时，可进入 Sources 目录运行 `python -m PyInstaller release.spec`。省略 tools 时，独立版面解析、部分附件提取和本机译名功能会受影响。

### 源码导航

| 文件或目录 | 职责 |
| --- | --- |
| [king.py](../Sources/king.py) · [ui.html](../Sources/ui.html) | Windows 启动器、回环 HTTP 服务、界面、阅读器与笔记 |
| [library.py](../Sources/library.py) · [upgrade.py](../Sources/upgrade.py) | SQLite、项目链接、索引、迁移与附件 |
| [suite240.py](../Sources/suite240.py) · [engine240.py](../Sources/engine240.py) | 题名翻译、版面、表格与附件文字提取 |
| [hit242.py](../Sources/hit242.py) · [drop23.py](../Sources/drop23.py) | 逐处命中与拖放文件核验 |
| [private_mcp.py](../Sources/private_mcp.py) · [king_state.py](../Sources/king_state.py) | 项目授权、MCP 与手动核对 |
| [note_import.py](../Sources/note_import.py) · [richnotes.py](../Sources/richnotes.py) · [batchword.py](../Sources/batchword.py) | 笔记预览、追加、样式和 DOCX 分段 |
| [version_backup.py](../Sources/version_backup.py) | 版本检查、升级前快照、独立迁移 |
| [phase.py](../Sources/phase.py) · [activity23.py](../Sources/activity23.py) | 项目管理、校验、快照与统计 |
| [bundle.py](../Sources/bundle.py) · [release.spec](../Sources/release.spec) | 安装、示例初始化、可选 Codex 配置、PyInstaller 构建 |

## 第三方资源

发布版保留各组件原有许可。可查看 [依赖清单](../Sources/requirements.txt)、[许可文本](../Sources/Licenses)、[示例与模型署名](../NOTICE.txt)。独立解析环境使用 PyMuPDF 1.28.2、PyMuPDF4LLM 0.0.27、openpyxl 3.1.5 和 olefile 0.47。译名环境使用 Argos 英中 1.9 模型、CTranslate2 4.5.0、SentencePiece 0.2.3 和 NumPy 1.26.4。

上游项目包括 [PyMuPDF](https://github.com/pymupdf/PyMuPDF)、[MuPDF](https://mupdf.com/releases/)、[PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm)、[PDF.js](https://github.com/mozilla/pdf.js)、[RapidOCR](https://github.com/RapidAI/RapidOCR)、[Split Grid](https://github.com/nathancahill/split)、[Zotero Schema](https://github.com/zotero/zotero-schema) 及 [Argos 模型索引](https://github.com/argosopentech/argospm-index)。
