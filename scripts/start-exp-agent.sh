#!/usr/bin/env bash
# 經驗整理子代理使用的小模型服務（Qwen2.5-1.5B-Instruct Q4_K_M）
set -u
MODEL="${HUMANA_EXP_AGENT_MODEL:-/home/allenwu/Humanaize2-Project/model/qwen2.5-1.5b-instruct-q4_k_m.gguf}"
BIN="${HUMANA_LLAMA_SERVER:-/home/allenwu/Humanaize2-Project/llama/llama-server}"
exec "$BIN" -m "$MODEL" -c 4096 -np 1 --host 127.0.0.1 --port 9932 -n 512
