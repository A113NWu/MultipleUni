#!/usr/bin/env bash
# 夜間休息排程（由 systemd 以 root 執行）
#   每天 22:00：掛起 S3；每三天一次改為完全關機 S5
#   隔天 08:00：RTC 鬧鐘自動喚醒／開機
# 使用：night-rest.sh [--dry-run]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="/var/log/homeserver"
STATE_DIR="/var/lib/homeserver"
WAKE_HOUR="08"
HARD_REST_EVERY_DAYS="3"

DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1

if [ "$DRY" -eq 0 ]; then
  mkdir -p "$LOG_DIR" "$STATE_DIR"
  exec >>"$LOG_DIR/night-rest.log" 2>&1
fi

echo "==== $(date '+%F %T') 夜間休息流程 ===="

now="$(date +%s)"
today8="$(date -d "$(date +%F) ${WAKE_HOUR}:00:00" +%s)"
tomorrow8="$(( today8 + 86400 ))"
if [ "$now" -lt "$today8" ]; then
  wake="$today8"
else
  wake="$tomorrow8"
fi

STATE="$STATE_DIR/last-hard-rest"
last="$now"
if [ -f "$STATE" ]; then
  last="$(cat "$STATE" 2>/dev/null || echo "$now")"
fi

mode="mem"
if [ $(( (now - last) / 86400 )) -ge "$HARD_REST_EVERY_DAYS" ]; then
  mode="off"
fi

last_desc="從未"
[ "$last" -gt 0 ] && last_desc="$(date -d "@$last" '+%F %T')"
echo "模式=$mode 喚醒=$(date -d "@$wake" '+%F %T') 上次關機休息=$last_desc"

if [ "$DRY" -eq 1 ]; then
  echo "[dry-run] 不執行實際動作"
  exit 0
fi

if [ "$mode" = "off" ]; then
  echo "$now" > "$STATE"
  rtcwake -m no -t "$wake"
  sync
  echo "執行完全關機，RTC 鬧鐘已設定"
  systemctl poweroff
else
  echo "執行掛起 (S3)，RTC 鬧鐘已設定"
  rtcwake -m mem -t "$wake"
fi
