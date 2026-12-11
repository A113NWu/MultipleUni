# -*- coding: utf-8 -*-
"""短信验证二维码：生成 sms: 链接并用 qrencode 渲染 SVG。"""

import re
import shutil
import subprocess
import urllib.parse


def sms_uri(number, body):
    """生成 sms: 链接，扫码后手机自动打开短信并填好号码与内容。"""
    num = re.sub(r"[^\d+]", "", str(number or ""))[:32]
    if not num:
        return ""
    return "sms:" + num + "?body=" + urllib.parse.quote(str(body or ""), safe="")


def svg(text, size=6):
    """用 qrencode 输出 SVG；不可用时返回 None。"""
    if not text:
        return None
    exe = shutil.which("qrencode")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "-t", "SVG", "-o", "-", "-s", str(int(size)), "-m", "2", text],
            capture_output=True, timeout=5,
        )
    except Exception:
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    return proc.stdout
