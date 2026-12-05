#!/usr/bin/env bash
# 定时休眠：12:00 睡到 14:00，18:00 睡到次日 08:00
# 由 root systemd timer 调用；用 rtcwake 设置 RTC 闹钟后进入 S3。
set -euo pipefail

slot="${1:-}"
now="$(date +%s)"
dow="$(date +%u)"

# 周六、周日不按工作日时段休眠（周五 18:00 睡到周六 08:00 后连续运行）
if [ "$dow" -ge 6 ]; then
  logger -t homeserver-sleep "weekend (dow=$dow), skip $slot sleep"
  exit 0
fi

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
