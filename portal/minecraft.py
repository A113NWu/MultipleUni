# -*- coding: utf-8 -*-
"""Minecraft 服务器状态：Server List Ping 查询与本地模组统计（纯标准库）。"""

import json
import os
import socket
import struct
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MC_DIR = os.path.join(ROOT, "Minecraft")
PROPS = os.path.join(MC_DIR, "server.properties")
MODS = os.path.join(MC_DIR, "mods")

_cache = {"at": 0, "data": None}
_lock = threading.Lock()
CACHE_TTL = 10


def _props():
    cfg = {}
    try:
        with open(PROPS, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                cfg[k.strip()] = v.strip()
    except OSError:
        pass
    return cfg


def _varint(value):
    out = b""
    value &= 0xFFFFFFFF
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out += bytes([byte | 0x80])
        else:
            out += bytes([byte])
            return out


def _read_varint(sock):
    num = 0
    for i in range(5):
        raw = sock.recv(1)
        if not raw:
            raise OSError("连接已关闭")
        byte = raw[0]
        num |= (byte & 0x7F) << (7 * i)
        if not byte & 0x80:
            return num
    raise OSError("VarInt 过长")


def _recv_exact(sock, size):
    buf = b""
    while len(buf) < size:
        chunk = sock.recv(size - len(buf))
        if not chunk:
            raise OSError("连接已关闭")
        buf += chunk
    return buf


def ping(host="127.0.0.1", port=25565, timeout=2.5):
    """执行 Server List Ping，返回状态字典或 None。"""
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            handshake = (_varint(0x00) + _varint(763) + _varint(len(host.encode()))
                         + host.encode() + struct.pack(">H", port) + _varint(1))
            sock.sendall(_varint(len(handshake)) + handshake)
            sock.sendall(_varint(1) + _varint(0x00))
            _read_varint(sock)
            _read_varint(sock)
            length = _read_varint(sock)
            raw = _recv_exact(sock, length)
            return json.loads(raw.decode("utf-8", "replace"))
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def _clean_motd(desc):
    if isinstance(desc, str):
        return desc
    if isinstance(desc, dict):
        return str(desc.get("text", "")) + "".join(
            _clean_motd(x) for x in desc.get("extra") or [])
    if isinstance(desc, list):
        return "".join(_clean_motd(x) for x in desc)
    return ""


def mods_list():
    try:
        names = sorted(n for n in os.listdir(MODS)
                       if n.endswith(".jar"))
    except OSError:
        return []
    return [n[:-4] for n in names]


def lan_ip():
    """取本机局域网 IP（用于同一网络内直连）。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("223.5.5.5", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def status():
    """聚合状态；10 秒内复用缓存。"""
    now = time.time()
    with _lock:
        if _cache["data"] and now - _cache["at"] < CACHE_TTL:
            return _cache["data"]
    props = _props()
    port = 25565
    try:
        port = int(props.get("server-port") or 25565)
    except ValueError:
        pass
    raw = ping(port=port)
    mods = mods_list()
    if raw:
        players = raw.get("players") or {}
        sample = [{"name": p.get("name", ""), "id": p.get("id", "")}
                  for p in players.get("sample") or [] if isinstance(p, dict)]
        data = {
            "online": True,
            "address": f"{port}",
            "lan": f"{lan_ip()}:{port}",
            "version": ((raw.get("version") or {}).get("name") or ""),
            "protocol": ((raw.get("version") or {}).get("protocol") or 0),
            "motd": _clean_motd(raw.get("description")),
            "players_online": int(players.get("online") or 0),
            "players_max": int(players.get("max") or 0),
            "sample": sample[:24],
            "favicon": raw.get("favicon") or "",
            "mods": len(mods),
            "mod_names": mods,
        }
    else:
        data = {
            "online": False,
            "address": f"{port}",
            "lan": f"{lan_ip()}:{port}",
            "version": "",
            "protocol": 0,
            "motd": props.get("motd", ""),
            "players_online": 0,
            "players_max": 0,
            "sample": [],
            "favicon": "",
            "mods": len(mods),
            "mod_names": mods,
        }
    try:
        with open(os.path.join(MC_DIR, "public-address.txt"), "r", encoding="utf-8") as f:
            data["public"] = f.read(200).strip()
    except OSError:
        data["public"] = ""
    with _lock:
        _cache["at"] = now
        _cache["data"] = data
    return data
