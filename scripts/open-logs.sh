#!/usr/bin/env bash
# 打开 Humanaize2 / 门户服务器 / llama.cpp 日志窗口，以及经验思维导图。
# 供桌面自启动与手动调用；服务未运行时先拉起对应 systemd 用户服务。
set -u

export DISPLAY="${DISPLAY:-:0}"
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ] && [ -S "/run/user/$(id -u)/bus" ]; then
    export DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus"
fi

LOGDIR="/home/allenwu/homeserver/logs"
mkdir -p "$LOGDIR"
touch "$LOGDIR/llama.log" "$LOGDIR/exp-agent.log" "$LOGDIR/humanaize.log" \
      "$LOGDIR/portal.log" "$LOGDIR/portal-err.log"

start_if_needed() {
    local unit="$1"
    if ! systemctl --user is-active --quiet "$unit"; then
        systemctl --user start "$unit" >/dev/null 2>&1 || true
    fi
}

open_log() {
    local title="$1"; shift
    local files=("$@")
    setsid -f kitty --title "$title" \
        bash -lc "tail -n 200 -F ${files[*]@Q}; exec bash" \
        >/dev/null 2>&1
}

start_mindmap() {
    local pidfile="/home/allenwu/Humanaize2-Project/data/mindmap_window.pid"
    if [ -f "$pidfile" ]; then
        local pid
        pid="$(cat "$pidfile" 2>/dev/null || true)"
        if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
            return
        fi
    fi
    setsid -f kitty --title "Aize 經驗思維導圖" bash -lc \
        "cd /home/allenwu/Humanaize2-Project/src/core && PYTHONPATH=/home/allenwu/Humanaize2-Project/src/core exec python3 ui/mindmap.py" \
        >/dev/null 2>&1
}

start_if_needed homeserver-llama
start_if_needed homeserver-exp-agent
start_if_needed homeserver-humanaize

open_log "llm.cpp 日志 · llama / exp-agent" "$LOGDIR/llama.log" "$LOGDIR/exp-agent.log"
open_log "Humanaize2 日志 · homeserver-humanaize" "$LOGDIR/humanaize.log"
open_log "服务器日志 · homeserver-portal" "$LOGDIR/portal.log" "$LOGDIR/portal-err.log"
start_mindmap
