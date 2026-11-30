#!/usr/bin/env bash
# 需要 root 的一次性設定：SSH、GDM 自動登入、夜間休息排程
# 使用方式：sudo bash scripts/setup-root.sh
set -euo pipefail

TARGET_USER="allenwu"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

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

echo "==> 安裝夜間休息排程（每天 22:00 掛起，每 3 天一次完全關機，隔天 08:00 RTC 喚醒）"
mkdir -p /var/lib/homeserver /var/log/homeserver
if [ ! -f /var/lib/homeserver/last-hard-rest ]; then
  date +%s > /var/lib/homeserver/last-hard-rest
  echo "    已初始化關機休息計數（首次完全關機在 3 個夜晚後）"
fi
for unit in homeserver-nightrest.service homeserver-nightrest.timer \
            homeserver-nightguard.service homeserver-nightguard.timer \
            homeserver-shutdown-backup.service; do
  ln -sfn "$ROOT/systemd/system/$unit" "/etc/systemd/system/$unit"
done
systemctl daemon-reload
systemctl enable --now homeserver-nightrest.timer
systemctl enable --now homeserver-nightguard.timer
systemctl enable --now homeserver-shutdown-backup.service

echo "==> 建立關機前快照目錄"
mkdir -p "$ROOT/backups"
chown "$TARGET_USER":"$TARGET_USER" "$ROOT/backups"

echo "==> 驗證 RTC 鬧鐘可寫入（設定 60 秒後測試鬧鐘再取消）"
if rtcwake -m no -t "$(( $(date +%s) + 60 ))" >/dev/null 2>&1; then
  echo "    RTC 鬧鐘可設定，目前值：$(cat /sys/class/rtc/rtc0/wakealarm 2>/dev/null)"
  rtcwake -m disable >/dev/null 2>&1 || true
  echo "    測試鬧鐘已取消"
else
  echo "    !! 無法設定 RTC 鬧鐘，夜間喚醒可能失敗，請檢查 BIOS 的 RTC/Resume by Alarm"
fi

echo "==> 排程狀態"
systemctl list-timers homeserver-nightrest.timer --no-pager || true

echo "==> 目前監聽的服務端口"
ss -tlnp | grep -E ':(22|3389|8081)\b' || true

echo
echo "完成。SSH 已可使用：ssh ${TARGET_USER}@$(hostname -I | awk '{print $1}')"
