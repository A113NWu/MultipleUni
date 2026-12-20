#!/usr/bin/env bash
# 审美训练时段切换：09:00 换上视觉模型并开训；15:00 收工换回 14B 聊天模型
# 用法：/home/allenwu/homeserver/scripts/aesthetic-window.sh on|off|status
set -u
LOG=/home/allenwu/homeserver/logs/aesthetic-window.log
say() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }

wait_vision() {
  for i in $(seq 1 120); do
    if curl -sf -m 3 http://127.0.0.1:9931/health >/dev/null 2>&1; then
      say "视觉模型就绪（等待 ${i}0 秒）"
      return 0
    fi
    sleep 10
  done
  say "视觉模型 20 分钟内未就绪"
  return 1
}

case "${1:-status}" in
  on)
    say "开启审美训练时段"
    systemctl --user stop homeserver-aesthetic.service 2>/dev/null
    systemctl --user stop homeserver-llama.service
    systemctl --user start homeserver-vision.service
    if wait_vision; then
      systemctl --user start homeserver-aesthetic.service
      say "审美训练已启动"
    fi
    ;;
  off)
    say "结束审美训练时段，切回聊天模型"
    systemctl --user stop homeserver-aesthetic.service
    systemctl --user stop homeserver-vision.service
    systemctl --user start homeserver-llama.service
    say "已恢复 14B 聊天服务"
    ;;
  status)
    systemctl --user is-active homeserver-vision.service homeserver-aesthetic.service homeserver-llama.service
    ;;
  *)
    echo "用法：$0 on|off|status" >&2
    exit 2
    ;;
esac
