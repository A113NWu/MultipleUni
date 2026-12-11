#!/usr/bin/env bash
# MultipleUni 终端监控：服务状态 + systemd 日志 + Portal HTTP 请求日志
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
LINES="${LOG_LINES:-30}"
SERVICES=(
  "portal:homeserver-portal.service"
  "files:homeserver-files.service"
  "humanaize:homeserver-humanaize.service"
  "llama:homeserver-llama.service"
)

printf '\nMultipleUni Terminal Monitor · %s\n' "$(date '+%F %T')"
printf '%-14s %-12s %s\n' "SERVICE" "STATE" "PID"
for entry in "${SERVICES[@]}"; do
  label="${entry%%:*}"
  unit="${entry#*:}"
  state="$(systemctl --user is-active "$unit" 2>/dev/null || true)"
  pid="$(systemctl --user show "$unit" -p MainPID --value 2>/dev/null || true)"
  printf '%-14s %-12s %s\n' "$label" "${state:-unknown}" "${pid:-0}"
done
printf '\n正在跟随服务日志（最近 %s 行）；Ctrl+C 退出。\n' "$LINES"
printf '%s\n' '---------------------------------------------------------------'

pids=()
cleanup() {
  trap - EXIT INT TERM
  for pid in "${pids[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

unit_args=()
for entry in "${SERVICES[@]}"; do
  unit_args+=("--user-unit=${entry#*:}")
done

journalctl "${unit_args[@]}" -n "$LINES" --no-pager -o with-unit -f &
pids+=("$!")

if [[ -f "$ROOT/logs/portal.log" ]]; then
  tail -n "$LINES" -F "$ROOT/logs/portal.log" 2>&1 |
    while IFS= read -r line; do printf '[portal.http] %s\n' "$line"; done &
  pids+=("$!")
else
  printf '[portal.http] 日志文件尚未创建：%s/logs/portal.log\n' "$ROOT"
fi

wait
