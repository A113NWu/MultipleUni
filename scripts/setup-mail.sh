#!/usr/bin/env bash
# Arch Linux 自建郵件伺服器（maddy：SMTP + Submission + IMAP + DKIM 一體）
# 必須以 root 執行：sudo DOMAIN=example.com MAILBOX=a113n bash scripts/setup-mail.sh
#
# 前置條件（缺一不可，否則外網收不到信）：
#   1. 域名 A 記錄：mail.<域名> -> 本機公網 IP（Cloudflare 請設 DNS only）
#   2. 域名 MX 記錄：<域名> -> mail.<域名>
#   3. 路由器轉發公網 25/587/465/993 到本機
#   4. 公網 IP 最好有 PTR 反解，否則 Gmail/QQ 容易拒信
#   5. 家用寬帶常封 25 端口，需向 ISP 確認
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "[mail] 請用 sudo 執行"; exit 1; }
. /etc/os-release 2>/dev/null || true
if [ "${ID:-}" != "arch" ]; then
  echo "[mail] 此腳本針對 Arch Linux（當前 ID=${ID:-unknown}）"; exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CFG="$ROOT/data/portal.json"

read_cfg() {
  python3 - "$CFG" "$1" <<'PY' 2>/dev/null || true
import json,sys
try: cfg=json.load(open(sys.argv[1]))
except Exception: cfg={}
v=str(cfg.get(sys.argv[2], "") or "")
if sys.argv[2]=="contact_email" and "@" in v: v=v.split("@",1)[0]
print(v)
PY
}

DOMAIN="${DOMAIN:-$(read_cfg mail_domain)}"
MAILBOX="${MAILBOX:-$(read_cfg contact_email)}"
MAILBOX="${MAILBOX:-a113n}"
[ -n "$DOMAIN" ] || read -r -p "郵件域名（例如 example.com）: " DOMAIN
[ -n "$DOMAIN" ] || { echo "[mail] 缺少域名"; exit 1; }

MAILHOST="mail.$DOMAIN"
ADDR="$MAILBOX@$DOMAIN"
echo "[mail] 域名=$DOMAIN 郵箱=$ADDR 主機=$MAILHOST"

echo "[mail] 檢查端口佔用..."
for p in 25 587 465 993; do
  if ss -tln 2>/dev/null | grep -q ":$p "; then
    echo "[mail] 警告：端口 $p 已被佔用，maddy 可能啟動失敗"; fi
done

echo "[mail] 安裝 maddy / openssl..."
pacman -S --needed --noconfirm maddy openssl >/dev/null

install -d -m 755 /etc/maddy
CERTDIR="/etc/maddy/certs/$MAILHOST"
install -d -m 755 "$CERTDIR"

# ---- TLS ----
if [ -f "/etc/letsencrypt/live/$MAILHOST/fullchain.pem" ]; then
  ln -sf "/etc/letsencrypt/live/$MAILHOST/fullchain.pem" "$CERTDIR/fullchain.pem"
  ln -sf "/etc/letsencrypt/live/$MAILHOST/privkey.pem" "$CERTDIR/privkey.pem"
  echo "[mail] 使用 Let's Encrypt 憑證"
else
  openssl req -x509 -nodes -newkey rsa:2048 -days 825 \
    -keyout "$CERTDIR/privkey.pem" -out "$CERTDIR/fullchain.pem" \
    -subj "/CN=$MAILHOST" -addext "subjectAltName=DNS:$MAILHOST" >/dev/null 2>&1
  chmod 600 "$CERTDIR/privkey.pem"
  echo "[mail] 已生成自簽憑證（正式使用建議換 Let's Encrypt）"
fi
chown -R maddy:maddy "$CERTDIR" 2>/dev/null || true

# ---- 配置：只改主機名與主域名，其餘沿用官方預設 ----
[ -f /etc/maddy/maddy.conf.orig ] || cp /etc/maddy/maddy.conf /etc/maddy/maddy.conf.orig
python3 - "$MAILHOST" "$DOMAIN" <<'PY'
import re, sys
host, domain = sys.argv[1], sys.argv[2]
path = "/etc/maddy/maddy.conf"
lines = open(path, encoding="utf-8").read().splitlines()
out = []
for ln in lines:
    if ln.startswith("$(hostname)"):
        ln = f"$(hostname) = {host}"
    elif ln.startswith("$(primary_domain)"):
        ln = f"$(primary_domain) = {domain}"
    out.append(ln)
open(path, "w", encoding="utf-8").write("\n".join(out) + "\n")
PY
# maddy 服务以 maddy 用户运行，必须能读取配置
chown maddy:maddy /etc/maddy/maddy.conf
chmod 640 /etc/maddy/maddy.conf
touch /etc/maddy/aliases
install -d -o maddy -g maddy -m 750 /var/lib/maddy
install -d -o maddy -g maddy -m 755 /run/maddy

# ---- DKIM（selector=default，路徑 /var/lib/maddy/dkim_keys/<域名>_default.key）----
install -d -o maddy -g maddy -m 750 /var/lib/maddy/dkim_keys
KEY="/var/lib/maddy/dkim_keys/${DOMAIN}_default.key"
if [ ! -f "$KEY" ]; then
  openssl genrsa -out "$KEY" 2048 >/dev/null 2>&1
  chown maddy:maddy "$KEY"; chmod 600 "$KEY"
  echo "[mail] 已生成 DKIM 金鑰"
fi

# ---- 建立郵箱帳號 ----
MAILPW="${MAILPW:-$(openssl rand -base64 12 | tr -d '/+=' | cut -c1-14)}"
if runuser -u maddy -- maddy creds list 2>/dev/null | grep -qF "$ADDR"; then
  printf '%s\n' "$MAILPW" | runuser -u maddy -- maddy creds password "$ADDR"
else
  printf '%s\n%s\n' "$MAILPW" "$MAILPW" | runuser -u maddy -- maddy creds create "$ADDR"
fi
if ! runuser -u maddy -- maddy imap-acct list 2>/dev/null | grep -qF "$ADDR"; then
  runuser -u maddy -- maddy imap-acct create "$ADDR"
fi
printf '%s' "$MAILPW" > "$ROOT/data/.mail-password"
chmod 600 "$ROOT/data/.mail-password"
chown "$(stat -c %U "$ROOT"):$(stat -c %G "$ROOT")" "$ROOT/data/.mail-password" 2>/dev/null || true

# ---- 校驗並啟動 ----
echo "[mail] 校驗配置..."
runuser -u maddy -- maddy verify-config
systemctl daemon-reload
systemctl enable --now maddy.service
sleep 2
systemctl --no-pager --lines=0 status maddy.service | head -5 || true

# ---- 防火牆（按需）----
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q 'Status: active'; then
  ufw allow 25/tcp; ufw allow 587/tcp; ufw allow 465/tcp; ufw allow 993/tcp
elif command -v firewall-cmd >/dev/null 2>&1 && systemctl is-active --quiet firewalld; then
  for p in 25 587 465 993; do firewall-cmd --permanent --add-port=$p/tcp; done
  firewall-cmd --reload
else
  echo "[mail] 未启用 ufw/firewalld，跳过防火墙规则（如使用路由器防火墙请手动放行 25/587/465/993）"
fi

# ---- DKIM 公鑰 ----
PUB="$(openssl rsa -in "$KEY" -pubout 2>/dev/null | grep -v '^-----' | tr -d '\n')"
PUBIP="$(curl -sS -m 8 https://www.cloudflare.com/cdn-cgi/trace 2>/dev/null | sed -n 's/^ip=//p' | head -1)"
PUBIP="${PUBIP:-<本机公网IP>}"

# 供入口網站/管理員直接讀取 DNS 設定（不需 root）
DNSFILE="$ROOT/data/mail-dns.txt"
cat > "$DNSFILE" <<EOF
A    $MAILHOST            -> $PUBIP   (Cloudflare 必须关闭代理/DNS only)
MX   $DOMAIN              -> $MAILHOST (优先级 10)
TXT  $DOMAIN              -> "v=spf1 mx ~all"
TXT  default._domainkey.$DOMAIN -> "v=DKIM1; k=rsa; p=$PUB"
TXT  _dmarc.$DOMAIN       -> "v=DMARC1; p=quarantine; rua=mailto:$ADDR"
EOF
chmod 644 "$DNSFILE"
chown "$(stat -c %U "$ROOT"):$(stat -c %G "$ROOT")" "$DNSFILE" 2>/dev/null || true

cat <<EOF

[mail] 完成
  郵箱：$ADDR
  密碼：$MAILPW（已保存於 data/.mail-password，建議登入後更換）
  服務：systemctl status maddy ; journalctl -u maddy -f
  IMAP：imaps://$MAILHOST:993
  SMTP：submission $MAILHOST:587（STARTTLS）/ $MAILHOST:465（TLS）

DNS 記錄：
  A    $MAILHOST            -> <本機公網 IP>
  MX   $DOMAIN              -> $MAILHOST (優先級 10)
  TXT  $DOMAIN              -> "v=spf1 mx ~all"
  TXT  mail._domainkey.$DOMAIN -> "v=DKIM1; k=rsa; p=$PUB"
  TXT  _dmarc.$DOMAIN       -> "v=DMARC1; p=quarantine; rua=mailto:$ADDR"

別忘了：路由器轉發 25/587/465/993，並向寬帶運營商確認 25 端口未被封。
EOF
