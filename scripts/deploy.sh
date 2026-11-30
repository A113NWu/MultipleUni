#!/usr/bin/env bash
# git 推送後自動部署：同步 systemd user unit、補依賴、重啟服務
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export HOME="${HOME:-/home/$USER}"

mkdir -p "$ROOT"/{bin,logs,certs,data/files,data/chat,data/proxy}
mkdir -p "$HOME/.config/systemd/user"

bash "$ROOT/scripts/install-deps.sh"
bash "$ROOT/scripts/bootstrap-files.sh"

# 同步 user unit 檔（新增服務／定時器時自動納入）
shopt -s nullglob
for unit in "$ROOT"/systemd/user/*.service "$ROOT"/systemd/user/*.timer; do
  ln -sfn "$unit" "$HOME/.config/systemd/user/$(basename "$unit")"
done
shopt -u nullglob

systemctl --user daemon-reload

shopt -s nullglob
for unit in "$ROOT"/systemd/user/*.service "$ROOT"/systemd/user/*.timer; do
  name="$(basename "$unit")"
  if systemctl --user is-enabled --quiet "$name"; then
    systemctl --user restart "$name"
  else
    systemctl --user enable --now "$name"
  fi
  echo "[deploy] $name -> $(systemctl --user is-active "$name")"
done
shopt -u nullglob

echo "[deploy] done at $(date '+%F %T')"
