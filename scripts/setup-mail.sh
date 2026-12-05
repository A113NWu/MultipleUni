#!/usr/bin/env bash
# 自建郵件伺服器（Postfix + Dovecot + OpenDKIM）
# 必須以 root 執行：sudo bash scripts/setup-mail.sh
#
# 前置條件（缺一不可，否則外網收不到信）：
#   1. 已註冊域名，並把 mail.<域名> 的 A 記錄指向本機公網 IP（DNS only，勿開 CDN 代理）
#   2. 域名 MX 記錄指向 mail.<域名>
#   3. 路由器把公網 25/143/587/993 端口轉發到本機（家用寬帶常封 25，需向 ISP 確認）
#   4. 公網 IP 最好有 PTR（反解），否則 Gmail/QQ 容易拒信
#
# 腳本會讀取 data/portal.json 的 mail_domain / contact_email；
# 也可用環境變數覆蓋：DOMAIN=example.com MAILBOX=a113n sudo -E bash scripts/setup-mail.sh
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "[mail] 請用 sudo 執行"; exit 1; }

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CFG="$ROOT/data/portal.json"

read_cfg() {
  python3 - "$CFG" "$1" <<'PY' 2>/dev/null || true
import json,sys
try:
    cfg=json.load(open(sys.argv[1]))
except Exception:
    cfg={}
v=cfg.get(sys.argv[2], "")
if sys.argv[2]=="contact_email" and "@" in v:
    v=v.split("@",1)[0]
print(v)
PY
}

DOMAIN="${DOMAIN:-$(read_cfg mail_domain)}"
MAILBOX="${MAILBOX:-$(read_cfg contact_email)}"
MAILBOX="${MAILBOX:-a113n}"
if [ -z "$DOMAIN" ]; then
  read -r -p "郵件域名（例如 example.com）: " DOMAIN
fi
[ -n "$DOMAIN" ] || { echo "[mail] 缺少域名"; exit 1; }

MAILHOST="mail.$DOMAIN"
ADDR="$MAILBOX@$DOMAIN"
VMAIL_ROOT="/var/mail/vhosts"
MAILDIR="$VMAIL_ROOT/$DOMAIN/$MAILBOX/Maildir"

echo "[mail] 域名=$DOMAIN 郵箱=$ADDR 主機=$MAILHOST"

echo "[mail] 安裝套件..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq postfix dovecot-core dovecot-imapd dovecot-lmtpd \
  opendkim opendkim-tools openssl python3 >/dev/null

groupadd -g 5000 vmail 2>/dev/null || true
id -u vmail >/dev/null 2>&1 || useradd -g vmail -u 5000 -d "$VMAIL_ROOT" -m -s /usr/sbin/nologin vmail
mkdir -p "$MAILDIR"
chown -R vmail:vmail "$VMAIL_ROOT"
chmod -R 700 "$VMAIL_ROOT"

# ---- Dovecot ----
MAILPW="$(openssl rand -base64 12 | tr -d '/+=' | cut -c1-14)"
HASH="$(doveadm pw -s SHA512-CRYPT -p "$MAILPW")"
cat > /etc/dovecot/users <<EOF
$ADDR:$HASH
EOF
chmod 640 /etc/dovecot/users
chown root:dovecot /etc/dovecot/users

cat > /etc/dovecot/local.conf <<EOF
protocols = imap lmtp
mail_location = maildir:$VMAIL_ROOT/%d/%n/Maildir
mail_uid = vmail
mail_gid = vmail
first_valid_uid = 5000
disable_plaintext_auth = yes
auth_mechanisms = plain login
passdb {
  driver = passwd-file
  args = scheme=SHA512-CRYPT username_format=%u /etc/dovecot/users
}
userdb {
  driver = static
  args = uid=vmail gid=vmail home=$VMAIL_ROOT/%d/%n
}
service auth {
  unix_listener /var/spool/postfix/private/auth {
    mode = 0660
    user = postfix
    group = postfix
  }
}
service lmtp {
  unix_listener /var/spool/postfix/private/dovecot-lmtp {
    mode = 0600
    user = postfix
    group = postfix
  }
}
ssl = required
ssl_cert = </etc/ssl/mail/fullchain.pem
ssl_key = </etc/ssl/mail/privkey.pem
EOF

# 自簽憑證（有 Let's Encrypt 憑證時自動改用）
mkdir -p /etc/ssl/mail
if [ -f "/etc/letsencrypt/live/$MAILHOST/fullchain.pem" ]; then
  ln -sf "/etc/letsencrypt/live/$MAILHOST/fullchain.pem" /etc/ssl/mail/fullchain.pem
  ln -sf "/etc/letsencrypt/live/$MAILHOST/privkey.pem" /etc/ssl/mail/privkey.pem
else
  openssl req -x509 -nodes -newkey rsa:2048 -days 825 \
    -keyout /etc/ssl/mail/privkey.pem -out /etc/ssl/mail/fullchain.pem \
    -subj "/CN=$MAILHOST" >/dev/null 2>&1
  echo "[mail] 已生成自簽憑證（正式使用建議改用 Let's Encrypt）"
fi
chmod 600 /etc/ssl/mail/privkey.pem

# ---- Postfix ----
postconf -e "myhostname = $MAILHOST"
postconf -e "mydomain = $DOMAIN"
postconf -e "myorigin = \$mydomain"
postconf -e "inet_interfaces = all"
postconf -e "mydestination = localhost"
postconf -e "virtual_mailbox_domains = $DOMAIN"
postconf -e "virtual_mailbox_base = $VMAIL_ROOT"
postconf -e "virtual_mailbox_maps = hash:/etc/postfix/vmailbox"
postconf -e "virtual_uid_maps = static:5000"
postconf -e "virtual_gid_maps = static:5000"
postconf -e "virtual_transport = lmtp:unix:private/dovecot-lmtp"
postconf -e "smtpd_sasl_auth_enable = yes"
postconf -e "smtpd_sasl_type = dovecot"
postconf -e "smtpd_sasl_path = private/auth"
postconf -e "smtpd_tls_cert_file = /etc/ssl/mail/fullchain.pem"
postconf -e "smtpd_tls_key_file = /etc/ssl/mail/privkey.pem"
postconf -e "smtpd_tls_security_level = may"
postconf -e "smtpd_relay_restrictions = permit_mynetworks permit_sasl_authenticated defer_unauth_destination"

echo "$ADDR $DOMAIN/$MAILBOX/Maildir/" > /etc/postfix/vmailbox
postmap /etc/postfix/vmailbox

if ! grep -q '^submission' /etc/postfix/master.cf; then
  cat >> /etc/postfix/master.cf <<'EOF'

submission inet n       -       y       -       -       smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_client_restrictions=permit_sasl_authenticated,reject
EOF
fi

# ---- OpenDKIM ----
mkdir -p /etc/dkimkeys
[ -f /etc/dkimkeys/mail.private ] || opendkim-genkey -b 2048 -d "$DOMAIN" -s mail -D /etc/dkimkeys
chown -R opendkim:opendkim /etc/dkimkeys 2>/dev/null || true
cat > /etc/opendkim.conf <<EOF
Domain                  $DOMAIN
Selector                mail
KeyFile                 /etc/dkimkeys/mail.private
Socket                  inet:12301@localhost
PidFile                 /run/opendkim/opendkim.pid
UserID                  opendkim
Mode                    sv
Canonicalization        relaxed/simple
EOF
mkdir -p /run/opendkim && chown opendkim:opendkim /run/opendkim
postconf -e "milter_default_action = accept"
postconf -e "milter_protocol = 6"
postconf -e "smtpd_milters = inet:127.0.0.1:12301"
postconf -e "non_smtpd_milters = inet:127.0.0.1:12301"
grep -q '^SOCKET=' /etc/default/opendkim 2>/dev/null && sed -i 's|^SOCKET=.*|SOCKET="inet:12301@localhost"|' /etc/default/opendkim || echo 'SOCKET="inet:12301@localhost"' >> /etc/default/opendkim

# ---- 防火牆 ----
if command -v ufw >/dev/null 2>&1; then
  ufw allow 25/tcp; ufw allow 587/tcp; ufw allow 143/tcp; ufw allow 993/tcp
fi

systemctl enable --now dovecot postfix opendkim 2>/dev/null || true
systemctl restart dovecot postfix opendkim

printf '%s' "$MAILPW" > "$ROOT/data/.mail-password"
chmod 600 "$ROOT/data/.mail-password"

DKIM_TXT="$(grep -oP 'p=[A-Za-z0-9+/=]+' /etc/dkimkeys/mail.txt | tr -d '\n')"

cat <<EOF

[mail] 安裝完成
  郵箱：$ADDR
  密碼：$MAILPW （已保存於 data/.mail-password，建議登入後更換）
  IMAP：imaps://$MAILHOST:993
  SMTP：smtps://$MAILHOST:465 / submission $MAILHOST:587（STARTTLS）

請在 DNS 設定（Cloudflare 請設 DNS only）：
  A    $MAILHOST  -> <本機公網 IP>
  MX   $DOMAIN    -> $MAILHOST (優先級 10)
  TXT  $DOMAIN    -> "v=spf1 mx ~all"
  TXT  mail._domainkey.$DOMAIN -> "v=DKIM1; k=rsa; $DKIM_TXT"
  TXT  _dmarc.$DOMAIN -> "v=DMARC1; p=quarantine; rua=mailto:$ADDR"

還需：
  * 路由器轉發 25/143/587/993 到本機
  * 向寬帶運營商確認 25 端口未被封（家用寬帶多數封 25，若被封，外網無法投遞郵件；
    可改用中轉 SMTP 服務或 Cloudflare Email Routing 收信）
EOF
