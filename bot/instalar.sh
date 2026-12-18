#!/usr/bin/env bash
# Instala o actualiza el bot W-R (modo papel) en Ubuntu. Uso: curl -fsSL <url de este archivo> | sudo bash
set -euo pipefail
DIR=/opt/bot-wr; URL=https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main/bot
apt-get update -qq && apt-get install -y -qq python3 curl >/dev/null
id botwr >/dev/null 2>&1 || useradd --system --home "$DIR" --shell /usr/sbin/nologin botwr
mkdir -p "$DIR"
curl -fsSL "$URL/bot_wr.py" -o "$DIR/bot_wr.py"
curl -fsSL "$URL/config.ini.ejemplo" -o "$DIR/config.ini.ejemplo"
curl -fsSL "$URL/telegram.sh" -o "$DIR/telegram.sh"
[ -f "$DIR/config.ini" ] || cp "$DIR/config.ini.ejemplo" "$DIR/config.ini"
chown -R botwr:botwr "$DIR"; chmod 600 "$DIR/config.ini"
cat > /etc/systemd/system/bot-wr.service <<UNIT
[Unit]
Description=Bot W-R (modo papel)
After=network-online.target
Wants=network-online.target
[Service]
User=botwr
WorkingDirectory=$DIR
ExecStart=/usr/bin/python3 $DIR/bot_wr.py
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now bot-wr
systemctl restart bot-wr
sleep 3; systemctl --no-pager status bot-wr | head -5
echo "Listo. Para avisos en Telegram: sudo bash $DIR/telegram.sh"
echo "Ver lo que hace: sudo journalctl -u bot-wr -f   |   operaciones: $DIR/operaciones.tsv"
