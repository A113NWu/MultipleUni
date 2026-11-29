#!/usr/bin/env bash
# 安裝/補齊執行期二進位依賴（可重複執行）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FB_VERSION="v2.63.23"
FB_URL="https://github.com/filebrowser/filebrowser/releases/download/${FB_VERSION}/linux-amd64-filebrowser.tar.gz"

mkdir -p "$ROOT/bin"

if [ ! -x "$ROOT/bin/filebrowser" ]; then
  echo "[deps] downloading FileBrowser ${FB_VERSION} ..."
  tmp="$(mktemp -d)"
  curl -L --fail --retry 5 --retry-all-errors -o "$tmp/fb.tar.gz" "$FB_URL"
  tar -xzf "$tmp/fb.tar.gz" -C "$tmp"
  mv "$tmp/filebrowser" "$ROOT/bin/filebrowser"
  chmod +x "$ROOT/bin/filebrowser"
  rm -rf "$tmp"
  echo "[deps] FileBrowser installed: $("$ROOT/bin/filebrowser" version)"
else
  echo "[deps] FileBrowser already present"
fi
