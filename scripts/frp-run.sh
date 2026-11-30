#!/usr/bin/env bash
# 由 systemd 託管：以無 GUI 方式啟動單一 OpenFrp 隧道
# 用法：frp-run.sh <tunnel-id>
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ID="${1:?usage: frp-run.sh <tunnel-id>}"
TOKEN_FILE="$ROOT/data/frp/user-token"

[ -r "$TOKEN_FILE" ] || { echo "缺少 $TOKEN_FILE" >&2; exit 1; }
TOKEN="$(cat "$TOKEN_FILE")"

exec "$ROOT/bin/frpc" -n -u "$TOKEN" -p "$ID"
