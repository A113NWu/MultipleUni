# -*- coding: utf-8 -*-
"""邮件发送（纯标准库）：邮箱验证、通知。"""

import smtplib
import ssl
from email.header import Header
from email.mime.text import MIMEText
from email.utils import formataddr


def configured(cfg) -> bool:
    smtp = (cfg or {}).get("smtp") or {}
    return bool(str(smtp.get("host") or "").strip() and str(smtp.get("from") or "").strip())


def send(cfg, to_addr: str, subject: str, text: str, html: str = "") -> bool:
    """发送一封邮件；未配置或发送失败返回 False。"""
    smtp = (cfg or {}).get("smtp") or {}
    host = str(smtp.get("host") or "").strip()
    sender = str(smtp.get("from") or "").strip()
    if not host or not sender or not to_addr:
        return False
    try:
        port = int(smtp.get("port") or (465 if smtp.get("ssl", True) else 587))
    except (TypeError, ValueError):
        port = 465
    user = str(smtp.get("user") or "").strip()
    password = str(smtp.get("password") or "")
    message = MIMEText(text, "plain", "utf-8") if not html else MIMEText(html, "html", "utf-8")
    message["Subject"] = Header(subject, "utf-8")
    message["From"] = formataddr(("MultipleUni", sender))
    message["To"] = to_addr
    try:
        if smtp.get("ssl", True):
            context = ssl.create_default_context()
            server = smtplib.SMTP_SSL(host, port, timeout=20, context=context)
        else:
            server = smtplib.SMTP(host, port, timeout=20)
        try:
            server.ehlo()
            if smtp.get("starttls"):
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            if user:
                server.login(user, password)
            server.sendmail(sender, [to_addr], message.as_string())
        finally:
            try:
                server.quit()
            except Exception:
                pass
        return True
    except Exception:
        return False


def send_verification(cfg, to_addr: str, link: str, username: str = "") -> bool:
    name = username or "朋友"
    subject = "MultipleUni 邮箱验证"
    text = (
        f"{name}，你好：\n\n"
        f"请点击下面的链接完成 MultipleUni 的账号验证（24 小时内有效）：\n{link}\n\n"
        "如果这不是你本人的操作，请忽略本邮件。\n"
    )
    html = (
        f"<p>{name}，你好：</p>"
        f"<p>请点击下面的链接完成 MultipleUni 的账号验证（24 小时内有效）：</p>"
        f'<p><a href="{link}">{link}</a></p>'
        "<p>如果这不是你本人的操作，请忽略本邮件。</p>"
    )
    return send(cfg, to_addr, subject, text, html)
