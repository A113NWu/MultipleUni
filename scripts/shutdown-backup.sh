#!/usr/bin/env bash
# 系統關機前自動保存：停止服務 → 同步磁碟 → 打包 data 快照（保留最近 7 份）
# 由 homeserver-shutdown-backup.service 在 shutdown.target 前以 root 執行
set -uo pipefail

ROOT="/home/allenwu/homeserver"
DATA="$ROOT/data"
BK="$ROOT/backups"
LOG_DIR="/var/log/homeserver"
KEEP=7

mkdir -p "$BK" "$LOG_DIR"
exec >>"$LOG_DIR/shutdown-backup.log" 2>&1
echo "==== $(date '+%F %T') 關機前保存開始 ===="

# 1) 優雅停止使用者服務，讓資料庫寫入落地
for svc in homeserver-files homeserver-chat homeserver-proxy; do
  timeout 120 runuser -u allenwu -- env XDG_RUNTIME_DIR=/run/user/1000 \
    systemctl --user stop "${svc}.service" >/dev/null 2>&1 || true
done
echo "服務已停止"

# 2) 沖刷已寫入的檔案
sync

# 3) 空間檢查：至少保留資料量 2 倍的空閒
DATA_BYTES="$(du -sb "$DATA" 2>/dev/null | awk '{print $1}')"
FREE_BYTES="$(df -B1 --output=avail "$BK" 2>/dev/null | tail -1 | tr -d ' ')"
if [ -z "${DATA_BYTES:-}" ] || [ -z "${FREE_BYTES:-}" ] || [ "$FREE_BYTES" -lt $(( DATA_BYTES * 2 )) ]; then
  echo "空間不足（資料 ${DATA_BYTES:-?} bytes / 可用 ${FREE_BYTES:-?} bytes），跳過打包，僅 sync"
  sync
  exit 0
fi

# 4) 打包整個 data 目錄
TS="$(date +%Y%m%d-%H%M%S)"
if command -v zstd >/dev/null 2>&1; then
  OUT="$BK/data-$TS.tar.zst"
  tar -C "$ROOT" -cf - data | zstd -q -3 -o "$OUT"
else
  OUT="$BK/data-$TS.tar.gz"
  tar -C "$ROOT" -czf "$OUT" data
fi
echo "快照完成：$OUT ($(du -h "$OUT" 2>/dev/null | awk '{print $1}'))"

# 5) 只保留最近 KEEP 份
ls -1t "$BK"/data-*.tar.* 2>/dev/null | tail -n +$((KEEP + 1)) | while read -r old; do
  echo "刪除舊快照：$old"
  rm -f "$old"
done

sync
echo "==== $(date '+%F %T') 關機前保存結束 ===="
