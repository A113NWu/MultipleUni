#!/usr/bin/env python3
"""把 openutau-mcp（stdio 传输）桥接成 HTTP Streamable MCP，供 Humanaize 的
mcp-client 技能直接调用。

- 常驻一个 node 子进程（openutau-mcp），按 id 匹配请求与响应
- POST /mcp 收到 JSON-RPC 就转发，返回 application/json
- GET  /health 返回子进程状态
"""

import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("OPENUTAU_MCP_BRIDGE_PORT", "9935"))
HOME = os.environ.get("OPENUTAU_MCP_HOME", "/home/allenwu/openutau-mcp/home")
BIN = "/home/allenwu/openutau-mcp/node_modules/openutau-mcp/bin.js"


class Engine:
    """openutau-mcp 子进程 + 请求/响应配对。"""

    def __init__(self):
        self.proc = None
        self.pending = {}
        self.lock = threading.Lock()
        self.write_lock = threading.Lock()
        self.seq = 0

    def start(self):
        env = dict(os.environ)
        env["OPENUTAU_MCP_HOME"] = HOME
        env["NODE_NO_WARNINGS"] = "1"
        self.proc = subprocess.Popen(
            ["node", BIN], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=open("/home/allenwu/homeserver/logs/openutau-mcp.log", "ab"),
            env=env, bufsize=0)
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()
        print(f"[bridge] engine started pid={self.proc.pid}", flush=True)

    def _reader(self, proc):
        for raw in proc.stdout:
            try:
                msg = json.loads(raw.decode("utf-8", "ignore").strip() or "{}")
            except Exception:
                continue
            mid = msg.get("id")
            if mid is None:
                continue
            with self.lock:
                ev = self.pending.pop(mid, None)
            if ev:
                ev["resp"] = msg
                ev["event"].set()
        # 子進程退出：喚醒所有等待者
        with self.lock:
            for ev in self.pending.values():
                ev["resp"] = {"jsonrpc": "2.0", "id": ev["id"],
                              "error": {"code": -32000, "message": "engine exited"}}
                ev["event"].set()
            self.pending.clear()
        print("[bridge] engine exited", flush=True)

    def ensure(self):
        if self.proc is None or self.proc.poll() is not None:
            self.start()

    def send(self, msg, timeout=600):
        self.ensure()
        mid = msg.get("id")
        if mid is None:  # 通知，無回應
            with self.write_lock:
                self.proc.stdin.write((json.dumps(msg) + "\n").encode())
                self.proc.stdin.flush()
            return None
        ev = {"event": threading.Event(), "resp": None, "id": mid}
        with self.lock:
            self.pending[mid] = ev
        with self.write_lock:
            self.proc.stdin.write((json.dumps(msg) + "\n").encode())
            self.proc.stdin.flush()
        if not ev["event"].wait(timeout):
            with self.lock:
                self.pending.pop(mid, None)
            return {"jsonrpc": "2.0", "id": mid,
                    "error": {"code": -32001, "message": f"timeout {timeout}s"}}
        return ev["resp"]


ENGINE = Engine()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body: bytes, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.rstrip("/") in ("/health", ""):
            alive = ENGINE.proc is not None and ENGINE.proc.poll() is None
            self._send(200, json.dumps({"status": "ok" if alive else "starting"}).encode())
            return
        self._send(405, b'{"error":"use POST /mcp"}')

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            msg = json.loads(raw.decode("utf-8", "ignore") or "{}")
        except Exception:
            self._send(400, b'{"error":"invalid json"}')
            return
        if isinstance(msg, list):
            out = [ENGINE.send(m) for m in msg]
            out = [o for o in out if o]
            self._send(200, json.dumps(out, ensure_ascii=False).encode())
            return
        method = str(msg.get("method") or "")
        if method.startswith("notifications/"):
            ENGINE.send(msg)
            self._send(202, b"")
            return
        resp = ENGINE.send(msg)
        self._send(200, json.dumps(resp, ensure_ascii=False).encode())


def main():
    ENGINE.start()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"[bridge] listening on 127.0.0.1:{PORT}/mcp (home={HOME})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
