#!/usr/bin/env bash
# 啟動 Humanaize 的本地 llama-server（優先 CUDA，否則 CPU）
exec "/home/allenwu/Humanaize2-Project/llama/llama-server" \
  -m "/home/allenwu/下载/Qwen2.5-14B-Instruct-Q4_K_M.gguf" \
  -c 16384 -np 1 --host 127.0.0.1 --port 9931 -n 512
