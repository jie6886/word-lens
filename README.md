# Word Lens

A lightweight side-window dictionary app for Linux (Ubuntu / Wayland friendly) built with **PyQt6** and a **Python stdlib backend**.

Supports local offline `.mdx` dictionaries (multi-language, SQLite-indexed, single-dictionary switcher), a zero-key free fallback mode, and optional AI providers (Gemini API / OpenAI-compatible APIs like DeepSeek).

## Features

- **Clipboard auto-lookup & manual input**: Always-on-top compact side window with a one-click pause toggle for clipboard monitoring.
- **Offline MDX dictionaries**: Load all `.mdx` files from a single folder, build persistent SQLite indexes (`data/mdx_cache/`), resolve `@@@LINK=` redirects, clean bloated/hardcoded HTML spacing and colors, and cycle between matched dictionaries cleanly.
- **Zero-key & AI backends**:
  - **Free mode**: Free Dictionary API + MyMemory bidirectional translation (`EN ↔ ZH`).
  - **Gemini API**: Google AI Studio key, configurable model and optional proxy.
  - **OpenAI-compatible API**: DeepSeek, SiliconFlow, or custom endpoints, configurable base URL and optional proxy.
  - Optional automatic fallback to free mode when MDX misses or an AI request fails.
- **Adaptive light/dark theme**: Follows system color scheme (GNOME `color-scheme` + Qt `styleHints()`).
  - Light: warm off-white + deep green + sage green.
  - Dark: matte black + burnt orange + warm sand.
- **Independent scaling**: Separate live zoom for overall UI (`A-` / `A+` / `Ctrl+±/0`) and result body text (`字-` / `字+` / `Ctrl+Scroll` inside result box).
- **Local vocabulary notebook**: Save, search, delete, and export entries to Markdown (`data/vocab.md`).

## Requirements

- Linux (tested on Ubuntu GNOME Wayland; `run.sh` sets `QT_QPA_PLATFORM=xcb` for reliable always-on-top and clipboard sync)
- Python 3.10+
- PyQt6

### Install dependencies

```bash
sudo apt install python3-pyqt6
```

Or via pip:

```bash
pip install PyQt6
```

### Optional: local `.mdx` dictionary support

```bash
pip install readmdict
# Needed for LZO-compressed MDX files (common on Oxford/Longman/Macmillan dicts)
sudo apt install -y liblzo2-dev
pip install python-lzo
```

*(On Ubuntu 24.04+, add `--break-system-packages` if installing outside a virtualenv.)*

## Usage

```bash
git clone <your-repo-url>
cd word-lens
chmod +x run.sh install-cli.sh
./run.sh
```

To install the global `WL` / `wl` terminal shortcut (detaches in the background via `nohup`):

```bash
./install-cli.sh
WL
```

## Local Data

All runtime files live inside `data/` (gitignored):

- `data/config.json`: settings, theme, scales, MDX directory, and optional API keys
- `data/vocab.json`: local vocabulary notebook
- `data/vocab.md`: exported Markdown vocabulary list
- `data/mdx_cache/`: SQLite index cache generated from your local `.mdx` files

> Note: This repository does not include or distribute any `.mdx` dictionary files. Bring your own legally obtained dictionaries.

## License

MIT
