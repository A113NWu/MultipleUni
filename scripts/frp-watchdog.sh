#!/usr/bin/env bash
# frpc 看門狗：若隧道服務停止，或進程存在但沒有有效 TCP 連線，自動重啟恢復
# 由 homeserver-frp-watchdog.timer 每 2 分鐘觸發
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STATE_DIR="$ROOT/data/frp"
LOG_DIR="$ROOT/logs"
LOG="$LOG_DIR/frp-watchdog.log"
UNITS=(homeserver-frp-1219723 homeserver-frp-1241580)
FAIL_LIMIT=2      # 連續 2 次（約 4 分鐘）無連線視為掉線
COOLDOWN=600      # 掉線時每 10 分鐘強制重啟一次，重置 frpc 退避並重連 OpenFrp

mkdir -p "$STATE_DIR" "$LOG_DIR"
if [ -f "$LOG" ] && [ "$(stat -c%s "$LOG" 2>/dev/null || echo 0)" -gt 262144 ]; then
  tail -n 300 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
fi

log() { echo "$(date '+%F %T') $*" >> "$LOG"; }

# 排除與 OpenFrp API 的長連線，只計算真正連到節點的連線
API_IPS="$(getent ahostsv4 api.openfrp.net 2>/dev/null | awk '{print $1}' | sort -u)"
count_node_conns() {
  local pid="$1" n=0 peer host
  while read -r peer; do
    [ -z "$peer" ] && continue
    host="${peer%:*}"
    host="${host#[}"; host="${host%]}"
    if printf '%s\n' "$API_IPS" | grep -qx "$host"; then
      continue
    fi
    n=$(( n + 1 ))
  done < <(ss -tnp 2>/dev/null | awk -v p="pid=$pid," 'index($0, p) { print $5 }')
  echo "$n"
}

for unit in "${UNITS[@]}"; do
  state="$STATE_DIR/watchdog-$unit"
  fails=0
  last=0
  if [ -f "$state" ]; then
    read -r fails last < "$state" || true
    fails="${fails:-0}"
    last="${last:-0}"
  fi

  # 服務本身沒在跑 → 直接拉起
  if ! systemctl --user is-active --quiet "$unit.service"; then
    log "$unit 服務未運行，重新啟動"
    systemctl --user restart "$unit.service" >/dev/null 2>&1 || true
    echo "0 $(date +%s)" > "$state"
    continue
  fi

  # 檢查進程是否有任何已建立的 TCP 連線
  pid="$(systemctl --user show -p MainPID --value "$unit.service" 2>/dev/null || echo 0)"
  conns=0
  if [ "${pid:-0}" != "0" ] && [ -d "/proc/$pid" ]; then
    conns="$(count_node_conns "$pid")"
  fi
  conns="${conns:-0}"

  if [ "$conns" -gt 0 ]; then
    if [ "$fails" -ne 0 ]; then
      log "$unit 連線已恢復"
    fi
    echo "0 $(date +%s)" > "$state"
    continue
  fi

  fails=$(( fails + 1 ))
  now=$(date +%s)
  log "$unit 無有效連線（連續 $fails 次）"
  if [ "$fails" -ge "$FAIL_LIMIT" ] && [ $(( now - last )) -ge "$COOLDOWN" ]; then
    log "$unit 判定失效，強制重啟"
    systemctl --user restart "$unit.service" >/dev/null 2>&1 || true
    echo "0 $now" > "$state"
  else
    echo "$fails $last" > "$state"
  fi
done
