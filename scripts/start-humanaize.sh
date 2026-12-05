#!/usr/bin/env bash
cd /home/allenwu/Humanaize2-Project/src
export HUMANIZE2_LLM_CONTEXT_TOKENS=16384
exec python3 core/main.py boot
