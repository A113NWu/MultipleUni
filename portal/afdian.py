# -*- coding: utf-8 -*-
"""爱发电赞助自动发放。

配置（data/portal.json 或后台「赞助」页）：
  afdian_user_id / afdian_token
赞助者在订单备注里填写门户用户名，轮询到已支付订单后按金额发放 30 天权益：
  >= ￥10 → 星夜赞助者（2GB 云盘）
  <  ￥10 → 咖啡赞助者（1GB 云盘）
未配置凭据时线程空转，不影响门户启动。
"""

import hashlib
import json
import os
import re
import threading
import time
import urllib.request

import config as C
import users as U

API = "https://afdian.com/api/open/query-order"
STORE = os.path.join(C.ROOT, "data", "afdian_orders.json")
INTERVAL = int(os.environ.get("AFDIAN_POLL_SECONDS", "600"))


def configured(cfg=None):
    cfg = cfg or C.load_config()
    return bool(str(cfg.get("afdian_user_id") or "").strip()
                and str(cfg.get("afdian_token") or "").strip())


def _load_seen():
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            return set(json.load(f).get("orders", []))
    except Exception:
        return set()


def _save_seen(seen):
    try:
        os.makedirs(os.path.dirname(STORE), exist_ok=True)
        tmp = STORE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"orders": sorted(seen)}, f)
        os.replace(tmp, STORE)
    except Exception:
        pass


def _sign(token, params, ts, user_id):
    raw = f"{token}params{params}ts{ts}user_id{user_id}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _query(cfg, page=1):
    user_id = str(cfg.get("afdian_user_id") or "").strip()
    token = str(cfg.get("afdian_token") or "").strip()
    if not user_id or not token:
        return None
    params = json.dumps({"page": page}, separators=(",", ":"))
    ts = int(time.time())
    body = json.dumps({
        "user_id": user_id,
        "params": params,
        "ts": ts,
        "sign": _sign(token, params, ts, user_id),
    }).encode("utf-8")
    req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _match_user(remark):
    text = str(remark or "")
    if not text.strip():
        return None
    normalized = re.sub(r"[^\w\u4e00-\u9fff@]+", " ", text.lower())
    tokens = {t.lstrip("@") for t in normalized.split() if t}
    if not tokens:
        return None
    for u in U.all_users():
        name = str(u.get("username") or "").strip().lower()
        if name and name in tokens:
            return u
    return None


def poll_once():
    cfg = C.load_config()
    if not configured(cfg):
        return 0
    seen = _load_seen()
    granted = 0
    changed = False
    try:
        page = 1
        while page <= 20:
            data = _query(cfg, page)
            if not data or data.get("ec") != 200:
                break
            payload = data.get("data") or {}
            for order in payload.get("list") or []:
                oid = str(order.get("out_trade_no") or "")
                if not oid or oid in seen:
                    continue
                seen.add(oid)
                changed = True
                if int(order.get("status") or 0) != 2:   # 2 = 已支付
                    continue
                user = _match_user(order.get("remark"))
                if not user:
                    continue
                try:
                    amount = float(order.get("total_amount") or 0)
                except (TypeError, ValueError):
                    amount = 0
                U.set_sponsor(user["id"], 10 if amount >= 10 else 5,
                              days=30, source="afdian", extend=True)
                granted += 1
            total_page = int(payload.get("total_page") or 1)
            if page >= total_page:
                break
            page += 1
    except Exception:
        return granted
    finally:
        if changed:
            _save_seen(seen)
    return granted


def start():
    def loop():
        time.sleep(15)
        while True:
            try:
                poll_once()
            except Exception:
                pass
            time.sleep(max(60, INTERVAL))

    threading.Thread(target=loop, daemon=True).start()
