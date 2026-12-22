# macOS 版

适用于 macOS 14 及以上。Apple Silicon 使用 arm64 构建。应用程序与文献库分开存放。

## 开始使用

解压匹配处理器架构的 ZIP，将 LiteratureKing.app 拖入“应用程序”。本地构建只有临时签名，未经 Apple 公证。仅在信任来源且核对内容后打开。首次启动默认创建空库，可用源码中的 Example/article.pdf 试读。⌘K 搜索文献，阅读时 ⌘F 在当前 PDF 内查找。通过“文件”菜单在 Finder 中显示数据目录。

默认库位于 `~/Library/Application Support/LiteratureKing`。退出后替换应用即可更新，勿删除数据目录。版本变化会在迁移前创建完整快照。请另外将快照保存在加密磁盘。数据库、备份和附件没有应用层加密。

## 迁移旧库

首次启动前，退出旧程序和文档编辑器，把旧安装目录完整复制到 Mac 的本地磁盘，确保包含 Database、Library 和 Attachments。Windows 上此前用过旧版全局钩子时，请先在 Windows 上按旧版说明撤销。运行下列命令时，将引号内的示例路径改为旧库所在位置。

```sh
"/Applications/LiteratureKing.app/Contents/MacOS/KingServer" --import "/Volumes/Data/Old Library"
```

目标目录必须不存在。若已启动过 Mac 版，请先退出，将整个已有库移至安全的备份位置。导入会创建完整快照，核对数据库与原件，重建项目硬链接，成功后才启用新库。旧库和旧授权不会被覆盖或合并。首次迁移需为两份库数据预留空间。

## 本机功能

- 使用系统 WebKit 非持久窗口和本机回环服务。关闭应用会停止服务。PDF 阅读、全文检索、批注、笔记、BibTeX、Word 和 Excel 附件索引均使用本机组件。扫描页 OCR 使用 Apple Vision。
- 演示文稿使用“导入单页 PPTX”，由系统默认应用编辑，保存后可刷新 Quick Look 预览。无法预览时可在 Finder 中定位。Windows Office 剪贴板自动化不适用于 Mac。
- 中文译名支持手动校订。此构建未包含 Windows 版的英中机译模型，版面解析使用本地双栏算法。
- Codex 默认关闭。需要时在终端运行 `"/Applications/LiteratureKing.app/Contents/MacOS/KingServer" --config`，按[授权范围](codex.md)选择项目。移走应用后请重新生成配置。应用不会安装用户级全局钩子。

## 从源码构建

需安装 Xcode Command Line Tools 和具备 SQLite FTS5 的 Python 3.12。构建会使用当前处理器架构。输出在 build/macos。不要把实际文献库放在 Git 仓库内。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r macos/requirements.txt
PYTHON="$PWD/.venv/bin/python" bash macos/build.sh
LK_TEST_APP="$PWD/build/macos/LiteratureKing.app" .venv/bin/python tests/test_macos.py
LK_TEST=1 PYTHON="$PWD/.venv/bin/python" bash macos/build.sh
```

最后一条命令用独立临时库运行窗口测试，导入示例、绘制 PDF 首页后自动退出。正常构建和测试构建分开保存。若工具链包含多套 SDK，可通过 SDKROOT 指定与 swiftc 兼容的 macOS SDK。
