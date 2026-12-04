#!/usr/bin/env bash
# 啟動 Humanaize 的本地 llama-server（優先 CUDA，否則 CPU）
exec "/home/allenwu/Humanaize2-Project/llama/llama-server" \
  -m "/home/allenwu/下载/Muse-Glimmer-30B-KQuant-Dynamic-Q4_K_XL.gguf" \
  -c 2048 --host 127.0.0.1 --port 9931 -n 256
