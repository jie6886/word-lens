#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Use XWayland for reliable programmatic always-on-top & clipboard sync on Ubuntu Wayland
export QT_QPA_PLATFORM=xcb
exec python3 app.py
