#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
TARGET_BIN="${HOME}/.local/bin"

mkdir -p "${TARGET_BIN}"
chmod +x "${PROJECT_DIR}/run.sh"

cat > "${TARGET_BIN}/WL" <<EOF
#!/usr/bin/env bash
nohup "${PROJECT_DIR}/run.sh" >/dev/null 2>&1 &
EOF
chmod +x "${TARGET_BIN}/WL"

# Also link lowercase 'wl' for convenience
ln -sf "${TARGET_BIN}/WL" "${TARGET_BIN}/wl"

echo "已安装快捷指令：WL / wl -> ${PROJECT_DIR}/run.sh"
if [[ ":${PATH}:" != *":${TARGET_BIN}:"* ]]; then
  echo "提示：${TARGET_BIN} 当前不在 PATH 中，可在 ~/.bashrc 末尾加上："
  echo '  export PATH="$HOME/.local/bin:$PATH"'
  echo "然后执行：source ~/.bashrc"
fi
