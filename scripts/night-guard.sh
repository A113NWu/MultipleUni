#!/usr/bin/env bash
# 夜間守護：若在 22:00–07:45 之間被意外喚醒，自動再次掛起直到 08:00
# 由 homeserver-nightguard.timer 每 15 分鐘觸發（系統層、root）
set -uo pipefail

LOG_DIR="/var/log/homeserver"
mkdir -p "$LOG_DIR"
exec >>"$LOG_DIR/night-guard.log" 2>&1

hm="$(date +%H%M)"
DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1

# 不在夜間時段就不做事
if ! { [ "$hm" -ge 2200 ] || [ "$hm" -le 0745 ]; }; then
  [ "$DRY" -eq 1 ] && echo "$(date '+%F %T') 非夜間時段（$hm），不動作"
  exit 0
fi

now="$(date +%s)"
today8="$(date -d "$(date +%F) 08:00:00" +%s)"
if [ "$now" -lt "$today8" ]; then
  wake="$today8"
else
  wake="$(( today8 + 86400 ))"
fi

echo "$(date '+%F %T') 夜間守護：重新掛起，預計 $(date -d "@$wake" '+%F %T') 喚醒"
if [ "$DRY" -eq 1 ]; then
  exit 0
fi

rtcwake -m mem -t "$wake"
