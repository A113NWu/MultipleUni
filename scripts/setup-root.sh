#!/usr/bin/env bash
# 需要 root 的一次性設定：啟用 SSH（供 git push / 遠端維護）
# 使用方式：sudo bash scripts/setup-root.sh
set -euo pipefail

TARGET_USER="allenwu"

if [ "$(id -u)" -ne 0 ]; then
  echo "請用 sudo 執行：sudo bash $0" >&2
  exit 1
fi

echo "==> 啟用 sshd（port 22）"
systemctl enable --now sshd
systemctl --no-pager --lines=0 status sshd || true

echo "==> 確保 linger 開啟（登出後使用者的服務仍常駐）"
if id "$TARGET_USER" >/dev/null 2>&1; then
  loginctl enable-linger "$TARGET_USER"
fi

echo "==> 修正 GDM 自動登入（目前指向不存在的 live 帳號，重開機後遠程桌面無工作階段）"
GDM_CONF=/etc/gdm/custom.conf
if [ -f "$GDM_CONF" ]; then
  cp -n "$GDM_CONF" "${GDM_CONF}.bak"
  sed -i 's/^AutomaticLoginEnable=.*/AutomaticLoginEnable=True/' "$GDM_CONF"
  sed -i "s/^AutomaticLogin=.*/AutomaticLogin=${TARGET_USER}/" "$GDM_CONF"
  grep -E '^AutomaticLogin' "$GDM_CONF" || true
fi

echo "==> 目前監聽的服務端口"
ss -tlnp | grep -E ':(22|3389|8081)\b' || true

echo
echo "完成。SSH 已可使用：ssh ${TARGET_USER}@$(hostname -I | awk '{print $1}')"
