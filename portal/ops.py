# -*- coding: utf-8 -*-
"""Aize 后台运维：健康检查、需求响应、敏感操作审批。"""

import json
import os
import shutil
import subprocess
import threading
import time
import urllib.request

import chatroom as R
import power

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "ops")
STORE = os.path.join(DATA, "state.json")
LOG_DIR = os.path.join(ROOT, "logs")

_lock = threading.Lock()
_started = False
_last_report = {"ts": 0, "key": ""}

SAFE_ACTIONS = {
    "health": "健康检查",
    "disk": "查看磁盘",
    "memory": "查看内存",
    "cleanup_logs": "清理过期日志",
    "wake": "唤醒服务",
    "sync_federation": "同步联邦",
}
SENSITIVE_ACTIONS = {
    "restart_portal": "重启门户",
    "restart_humanaize": "重启 Humanaize",
    "restart_llama": "重启 llama",
}


def _load():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(STORE):
        return {"next_approval": 1, "next_request": 1,
                "approvals": [], "requests": [], "log": []}
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {"next_approval": 1, "next_request": 1,
                "approvals": [], "requests": [], "log": []}
    for k, v in (("approvals", []), ("requests", []), ("log", [])):
        d.setdefault(k, v)
    d.setdefault("next_approval", 1)
    d.setdefault("next_request", 1)
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)


def _log(msg, kind="info"):
    line = {"ts": int(time.time()), "kind": kind, "text": str(msg)[:600]}
    with _lock:
        d = _load()
        d["log"].append(line)
        d["log"] = d["log"][-300:]
        _save(d)
    return line


def _http_ok(url, timeout=2.5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return 200 <= int(resp.status) < 500
    except Exception:
        return False


def health():
    """返回服务器当前健康快照。"""
    out = {
        "ts": int(time.time()),
        "portal": _http_ok("http://127.0.0.1:8081/health"),
        "cloud": _http_ok("http://127.0.0.1:8090/"),
        "llama": _http_ok("http://127.0.0.1:9931/health"),
        "humanaize": False,
        "humanaize_url": "",
        "disk": {},
        "memory": {},
    }
    try:
        out["humanaize_url"] = power.humanaize_url(timeout=1.2) or ""
        out["humanaize"] = bool(out["humanaize_url"])
    except Exception:
        pass
    try:
        usage = shutil.disk_usage(ROOT)
        out["disk"] = {"total": usage.total, "used": usage.used, "free": usage.free,
                       "percent": round(usage.used * 100.0 / max(1, usage.total), 1)}
    except Exception:
        pass
    try:
        mem = {}
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                key, _, rest = line.partition(":")
                val = rest.strip().split()[0] if rest.strip() else "0"
                mem[key] = int(val) * 1024
        total = mem.get("MemTotal", 0)
        avail = mem.get("MemAvailable", 0)
        out["memory"] = {"total": total, "available": avail,
                         "percent": round((total - avail) * 100.0 / max(1, total), 1)}
    except Exception:
        pass
    with _lock:
        d = _load()
        out["pending_approvals"] = sum(1 for a in d["approvals"] if a.get("status") == "pending")
        out["open_requests"] = sum(1 for r in d["requests"] if r.get("status") == "open")
    return out


def _run(cmd, timeout=20):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return 1, str(exc)


def _run_shell(command, timeout=60):
    try:
        proc = subprocess.run(command, shell=True, capture_output=True, text=True,
                              timeout=timeout, cwd=ROOT)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return 1, str(exc)


def _safe_shell(command):
    """只允许只读或明确安全的命令；其余返回 False。"""
    try:
        parts = command.strip().split()
    except Exception:
        return False
    if not parts:
        return False
    head = parts[0]
    allowed = {"uptime", "date", "who", "free", "df", "ps", "ss", "systemctl", "du", "ls", "tail", "cat"}
    if head not in allowed:
        return False
    if head == "systemctl":
        return len(parts) >= 3 and parts[1] == "--user" and parts[2] in ("status", "is-active")
    if head in ("du", "ls", "tail", "cat"):
        target = parts[-1]
        if not (target.startswith(ROOT) or target.startswith("/home/allenwu/homeserver")):
            return False
    return True


def _execute(action=None, command=None, approved=False):
    """执行安全动作或命令，返回 (ok, output)。approved=True 表示管理员已批准。"""
    if action in ("health", "disk", "memory", "wake", "sync_federation", "cleanup_logs"):
        if action == "health":
            return True, json.dumps(health(), ensure_ascii=False, indent=2)
        if action == "disk":
            code, out = _run(["df", "-h", ROOT])
            return code == 0, out
        if action == "memory":
            code, out = _run(["free", "-h"])
            return code == 0, out
        if action == "wake":
            return bool(power.ensure_ready()), "服务唤醒完成"
        if action == "sync_federation":
            try:
                import federation as FED
                import config as C
                added = FED.sync_all(C.load_config())
                return True, f"联邦同步完成，新增 {added} 条消息"
            except Exception as exc:
                return False, str(exc)
        if action == "cleanup_logs":
            removed = 0
            cutoff = time.time() - 14 * 86400
            try:
                for name in os.listdir(LOG_DIR):
                    path = os.path.join(LOG_DIR, name)
                    if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
                        os.remove(path)
                        removed += 1
            except Exception as exc:
                return False, str(exc)
            return True, f"已清理 {removed} 个过期日志文件"
    if action in SENSITIVE_ACTIONS:
        svc = {"restart_portal": "homeserver-portal",
               "restart_humanaize": "homeserver-humanaize",
               "restart_llama": "homeserver-llama"}[action]
        code, out = _run(["systemctl", "--user", "restart", svc], timeout=60)
        return code == 0, out
    if command:
        if approved:
            code, out = _run_shell(command, timeout=120)
            return code == 0, out
        if not _safe_shell(command):
            return False, "该命令不在安全白名单内"
        code, out = _run(command.split(), timeout=20)
        return code == 0, out
    return False, "没有可执行的动作"


def _is_safe_request(action, command):
    if action in SAFE_ACTIONS:
        return True
    if action in SENSITIVE_ACTIONS:
        return False
    if command:
        return _safe_shell(command)
    return False


def create_approval(action="", command="", requester="Aize", reason=""):
    with _lock:
        d = _load()
        aid = int(d.get("next_approval", 1))
        d["next_approval"] = aid + 1
        rec = {
            "id": aid, "action": action, "command": command,
            "requester": requester, "reason": str(reason)[:300],
            "status": "pending", "created": int(time.time()),
            "result": "",
        }
        d["approvals"].append(rec)
        _save(d)
    _log(f"待审批 #{aid}：{SAFE_ACTIONS.get(action) or SENSITIVE_ACTIONS.get(action) or command}",
         "approval")
    return rec


def request_action(action="", command="", requester="Aize", reason=""):
    """安全动作立即执行；敏感动作进入审批队列。"""
    if _is_safe_request(action, command):
        ok, out = _execute(action=action, command=command)
        _log(f"[自动] {action or command} -> {'成功' if ok else '失败'}：{out[:200]}",
             "ok" if ok else "err")
        return {"status": "done", "ok": ok, "output": out}
    rec = create_approval(action, command, requester, reason)
    return {"status": "pending", "id": rec["id"],
            "message": "这是敏感操作，已提交给管理员审批。"}


def approve(aid, admin_name="管理员"):
    with _lock:
        d = _load()
        rec = next((a for a in d["approvals"] if a.get("id") == int(aid)), None)
        if not rec or rec.get("status") != "pending":
            return False, "审批不存在或已处理"
        rec["status"] = "approved"
        rec["approved_by"] = admin_name
        rec["approved_at"] = int(time.time())
        _save(d)
    ok, out = _execute(action=rec.get("action"), command=rec.get("command"), approved=True)
    with _lock:
        d = _load()
        rec = next((a for a in d["approvals"] if a.get("id") == int(aid)), None)
        if rec:
            rec["result"] = out[:1000]
            rec["ok"] = bool(ok)
            rec["status"] = "done" if ok else "failed"
            _save(d)
    _log(f"审批 #{aid} 已通过并执行：{'成功' if ok else '失败'}：{out[:200]}",
         "ok" if ok else "err")
    return True, out


def reject(aid, admin_name="管理员"):
    with _lock:
        d = _load()
        rec = next((a for a in d["approvals"] if a.get("id") == int(aid)), None)
        if not rec or rec.get("status") != "pending":
            return False
        rec["status"] = "rejected"
        rec["approved_by"] = admin_name
        rec["approved_at"] = int(time.time())
        _save(d)
    _log(f"审批 #{aid} 已被拒绝", "approval")
    return True


def _reply_chat(text):
    try:
        R.add_message("Aize", "ai", text, uid=None)
    except Exception:
        pass


def submit_request(uid, name, text, is_admin=False):
    text = str(text or "").strip()[:1000]
    if not text:
        return {"ok": False, "error": "请描述你的需求"}
    with _lock:
        d = _load()
        rid = int(d.get("next_request", 1))
        d["next_request"] = rid + 1
        rec = {"id": rid, "uid": uid, "name": name, "text": text,
               "status": "open", "created": int(time.time()), "reply": ""}
        d["requests"].append(rec)
        _save(d)
    low = text.lower()
    reply = ""
    if any(k in text for k in ("状态", "健康", "卡", "挂", "打不开", "连不上")):
        h = health()
        reply = _health_text(h)
    elif any(k in text for k in ("磁盘", "空间", "存储")):
        ok, out = _execute(action="disk")
        reply = "磁盘情况：\n" + out[:500] if ok else "磁盘检查失败：" + out[:200]
    elif any(k in text for k in ("重启", "restart")):
        rec2 = create_approval("restart_portal", "", name, text)
        reply = f"重启属于敏感操作，已提交管理员审批（#{rec2['id']}）。"
    elif any(k in text for k in ("清理", "日志")):
        ok, out = _execute(action="cleanup_logs")
        reply = ("日志清理完成：" + out) if ok else ("清理失败：" + out[:200])
    else:
        reply = "收到，我已经记下这条需求，会转告管理员。"
    with _lock:
        d = _load()
        for r in d["requests"]:
            if r.get("id") == rid:
                r["reply"] = reply
                r["status"] = "replied"
                _save(d)
                break
    _reply_chat(reply)
    return {"ok": True, "id": rid, "reply": reply}


def _health_text(h):
    def flag(v):
        return "正常" if v else "未运行"
    lines = [
        "服务器体检：",
        f"· 门户：{flag(h.get('portal'))}",
        f"· 云盘：{flag(h.get('cloud'))}",
        f"· Humanaize：{flag(h.get('humanaize'))}",
        f"· llama：{flag(h.get('llama'))}",
    ]
    disk = h.get("disk") or {}
    if disk:
        lines.append(f"· 磁盘：{disk.get('percent')}% 已用（剩余 {round(disk.get('free', 0) / 1024 ** 3, 1)} GB）")
    mem = h.get("memory") or {}
    if mem:
        lines.append(f"· 内存：{mem.get('percent')}% 已用")
    return "\n".join(lines)


def list_state():
    with _lock:
        d = _load()
    return {
        "approvals": sorted((a for a in d["approvals"] if a.get("status") == "pending"),
                            key=lambda a: -int(a.get("created") or 0)),
        "requests": sorted(d["requests"], key=lambda r: -int(r.get("created") or 0))[:40],
        "log": list(reversed(d["log"][-40:])),
    }


def tick():
    import config as C
    cfg = C.load_config()
    if not cfg.get("aize_ops_enabled", True):
        return
    try:
        interval = max(120, int(cfg.get("aize_ops_interval") or 900))
    except (TypeError, ValueError):
        interval = 900
    now = time.time()
    if now - _last_report["ts"] < interval:
        return
    _last_report["ts"] = now
    h = health()
    suspended = bool(power.status().get("suspended"))
    problems = []
    if not h.get("portal"):
        problems.append("门户")
    if not h.get("cloud"):
        problems.append("云盘")
    if not suspended:
        if not h.get("llama"):
            problems.append("llama")
        if not h.get("humanaize"):
            problems.append("Humanaize")
    disk = h.get("disk") or {}
    if disk.get("percent", 0) >= 90:
        problems.append(f"磁盘 {disk.get('percent')}%")
    mem = h.get("memory") or {}
    if mem.get("percent", 0) >= 92:
        problems.append(f"内存 {mem.get('percent')}%")
    key = ",".join(problems)
    if key and key != _last_report["key"]:
        _last_report["key"] = key
        _reply_chat("巡检发现异常：" + "、".join(problems) + "。我会继续盯着。")
        _log("巡检异常：" + key, "err")
    elif not key:
        _last_report["key"] = ""


def _loop():
    time.sleep(60)
    while True:
        try:
            tick()
        except Exception as exc:
            _log(f"ops tick error: {exc}", "err")
        time.sleep(60)


def start():
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_loop, daemon=True, name="AizeOps").start()
