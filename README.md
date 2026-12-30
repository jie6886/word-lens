# Word Lens

基于 **PyQt6** 和纯 Python 标准库后端的跨平台轻量置顶查词侧边窗，支持系统 **Linux**（适配 Ubuntu GNOME Wayland）和 **Windows 10/11**。

支持**离线 `.mdx` 词典**（多语种、SQLite 持久化索引、单本切换）、**免 Key 兜底**以及 **Gemini / OpenAI 兼容 API（如 DeepSeek）**。

## 主要功能

- **剪贴板自动查词 + 手动输入**：常驻侧边置顶小窗，支持一键暂停/开启剪贴板监听（默认忽略链接、超长文本和纯数字）。
- **离线 MDX 词典**：扫描同一目录下的所有 `.mdx` 文件，在 `data/mdx_cache/` 下自动生成 SQLite 索引（校验文件大小与修改时间，避免重复构建）；自动解析 `@@@LINK=` 跳转、清理空表格行与硬编码颜色以适配主题；结果区支持单本下拉与 `‹ / ›` 快速切换。
- **多模式查词后端**：
  - **免 Key 模式**：Free Dictionary API + MyMemory 双向翻译（中英互查）。
  - **Gemini API**：支持 Google AI Studio Key、自定义模型与可选本地代理。
  - **OpenAI 兼容接口**：支持 DeepSeek、硅基流动或其他兼容端点，可单独控制是否走代理。
  - **自动兜底**：MDX 未收录或 AI 接口失败时，可自动回退到免 Key 模式。
- **自适应暗亮色主题**：跟随系统深色/浅色切换（优先读取 Qt `styleHints().colorScheme()`，Linux 回退读取 GNOME `gsettings`，Windows 回退读取注册表 `AppsUseLightTheme`），也可在设置里手动锁定：
  - 浅色：米白底 + 深绿 + 鼠尾草绿
  - 深色：炭黑底 + 焦橘 + 暖砂米灰
- **独立双缩放**：
  - 整体 UI 缩放（`A-` / `100%` / `A+` 或 `Ctrl + = / - / 0`）
  - 正文字体独立缩放（`字-` / `100%` / `字+` 或框内 `Ctrl + 滚轮`）
- **本地生词本**：支持收藏（自动标注来源词典）、关键词检索、删除及一键导出 Markdown（`data/vocab.md`）。

## Linux运行环境

- Linux（已在 Ubuntu GNOME Wayland 下测试；`run.sh` 自动设置 `QT_QPA_PLATFORM=xcb` 以保证稳定置顶与剪贴板同步）或 Windows 10/11
- Python 3.10+
- PyQt6

## Windows 环境快速开始

1. 安装 [Python 3.10+](https://www.python.org/downloads/)（安装时勾选 **Add python.exe to PATH**）。
2. 在项目目录打开终端安装依赖：
   ```bat
   pip install -r requirements.txt
   pip install readmdict python-lzo
   ```
   （后两个仅在使用本地 `.mdx` 词典时需要。）
3. 双击 `run.bat` 启动（使用 `pythonw`，不会弹出黑色控制台窗口）。
4. 可选：双击 `install-cli.bat`，之后在任意新开的 CMD / PowerShell 里敲 `WL` 即可启动。
5. 可选：双击 `build-windows.bat`，用 PyInstaller 打包成免 Python 环境的 `dist\WordLens\WordLens.exe`（配置和生词本保存在 exe 旁的 `data\` 目录）。

> 如果 `python-lzo` 在你的 Python 版本上没有现成 wheel 导致安装失败，可以换一个主流 Python 版本（如 3.11 / 3.12）重试；不使用 LZO 压缩的词典不受影响。

## Linux 安装依赖

```bash
sudo apt install python3-pyqt6
```

或使用 pip：

```bash
pip install PyQt6
```

### 可选：启用本地 `.mdx` 词典

```bash
pip install readmdict
# 麦克米伦、牛津、朗文等使用 LZO 压缩的词典需额外安装 python-lzo：
sudo apt install -y liblzo2-dev
pip install python-lzo
```

> Ubuntu 24.04+ 若在系统 Python 环境直接 `pip install`，请加上 `--break-system-packages` 参数，或使用虚拟环境。

## Linux 使用方法

```bash
git clone https://github.com/jie6886/word-lens.git
cd word-lens
chmod +x run.sh install-cli.sh
./run.sh
```

### 安装终端快捷指令 `WL` / `wl`

```bash
./install-cli.sh
WL
```

会在 `~/.local/bin/` 下创建后台启动脚本，敲 `WL` 或 `wl` 即可无阻塞唤起窗口。

## 本地数据说明

运行时产生的所有个人数据均存放在 `data/` 目录（已在 `.gitignore` 中排除）：

- `data/config.json`：设置、主题、缩放比例、MDX 目录与可选 API Key
- `data/vocab.json`：本地生词本
- `data/vocab.md`：导出的 Markdown 生词本
- `data/mdx_cache/`：根据本地 `.mdx` 生成的 SQLite 索引缓存

> 本仓库不包含任何 `.mdx` 词典文件，请自行准备合法获取的词典。

## License

MIT
