#!/usr/bin/env bash
# 啟動 Humanaize 視覺模型（Qwen3.5-27B + mmproj），監聽 9931 供聊天與審美訓練共用
MODEL="/home/allenwu/Humanaize2-Project/model/Qwen3.5-27B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf"
MMPROJ="/home/allenwu/下载/mmproj-Qwen3.5-27B-Uncensored-HauhauCS-Aggressive-f16.gguf"

if [ ! -s "$MODEL" ]; then
  echo "[vision] model missing: $MODEL" >&2
  exit 1
fi
if [ ! -s "$MMPROJ" ]; then
  echo "[vision] mmproj missing: $MMPROJ" >&2
  exit 1
fi

exec "/home/allenwu/Humanaize2-Project/llama/llama-server" \
  -m "$MODEL" \
  --mmproj "$MMPROJ" \
  -c 8192 -np 1 --host 127.0.0.1 --port 9931 -n 1024 \
  --mmproj-offload
