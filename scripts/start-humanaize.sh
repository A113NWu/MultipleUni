#!/usr/bin/env bash
cd /home/allenwu/Humanaize2-Project/src
export HUMANIZE2_LLM_CONTEXT_TOKENS=8192
exec python3 core/main.py boot
