#!/usr/bin/env python3
"""调用 OpenUTAU MCP（经 9935 桥接）的小工具。

用法：
    ou_mcp.py <tool> '<json args>'
    ou_mcp.py list_voicebanks
"""
import json
import sys
import urllib.request

URL = "http://127.0.0.1:9935/mcp"


def call(tool, args=None, timeout=900):
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": tool, "arguments": args or {}}}
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8", "ignore"))
    if "error" in data:
        return data
    parts = []
    for item in (data.get("result", {}).get("content") or []):
        parts.append(item.get("text") or "")
    return "\n".join(parts)


if __name__ == "__main__":
    tool = sys.argv[1]
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    print(call(tool, args))
