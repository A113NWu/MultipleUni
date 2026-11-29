#!/usr/bin/env bash
# 首次初始化網盤資料庫與管理員帳號（冪等：已存在則跳過）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DB="$ROOT/data/filebrowser.db"

mkdir -p "$ROOT/data/files"

if [ ! -f "$DB" ]; then
  "$ROOT/bin/filebrowser" -d "$DB" config init
  PW="$(openssl rand -hex 8)"
  "$ROOT/bin/filebrowser" -d "$DB" users add admin "$PW" --perm.admin
  printf '%s' "$PW" > "$ROOT/data/.admin-password"
  chmod 600 "$ROOT/data/.admin-password"
  echo "[files] 已建立管理員 admin，密碼存於 data/.admin-password"
else
  echo "[files] 資料庫已存在，跳過初始化"
fi
