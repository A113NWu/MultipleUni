#!/usr/bin/env bash
# 定时休眠：12:00 睡到 14:00，18:00 睡到次日 08:00
# 由 root systemd timer 调用；用 rtcwake 设置 RTC 闹钟后进入 S3。
set -euo pipefail

slot="${1:-}"
now="$(date +%s)"

case "$slot" in
  noon)
    target="$(date -d 'today 14:00' +%s)"
    if [ "$target" -le "$now" ]; then
      target="$(date -d 'tomorrow 14:00' +%s)"
    fi
    ;;
  evening)
    target="$(date -d 'tomorrow 08:00' +%s)"
    ;;
  *)
    echo "usage: $0 noon|evening" >&2
    exit 2
    ;;
esac

logger -t homeserver-sleep "suspend until $(date -d "@$target" '+%F %T')"
exec /usr/bin/rtcwake -m mem -t "$target"
