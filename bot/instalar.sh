#!/usr/bin/env bash
# Instala o actualiza el bot W-R en Ubuntu (queda en el modo que diga config.ini; nuevo = papel). Uso: curl -fsSL <url de este archivo> | sudo bash
set -euo pipefail
DIR=/opt/bot-wr; URL=https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main/bot
apt-get update -qq && apt-get install -y -qq python3 python3-venv curl >/dev/null
id botwr >/dev/null 2>&1 || useradd --system --home "$DIR" --shell /usr/sbin/nologin botwr
mkdir -p "$DIR"
curl -fsSL "$URL/bot_wr.py" -o "$DIR/bot_wr.py"
curl -fsSL "$URL/config.ini.ejemplo" -o "$DIR/config.ini.ejemplo"
curl -fsSL "$URL/telegram.sh" -o "$DIR/telegram.sh"
curl -fsSL "$URL/real_bsc.py" -o "$DIR/real_bsc.py"
curl -fsSL "${URL%/bot}/scripts/filtro_rug.py" -o "$DIR/filtro_rug.py"   # 1-ene: filtro anti-rug (sin él el bot no entra)
curl -fsSL "$URL/crear_llave.sh" -o "$DIR/crear_llave.sh"
curl -fsSL "$URL/retirar.sh" -o "$DIR/retirar.sh"
# librería para firmar órdenes (solo se usa en modo real); ~80 MB en disco
[ -x "$DIR/venv/bin/python" ] || python3 -m venv "$DIR/venv"
"$DIR/venv/bin/pip" install -q --disable-pip-version-check "web3==8.0.0"
[ -f "$DIR/config.ini" ] || cp "$DIR/config.ini.ejemplo" "$DIR/config.ini"
chown -R botwr:botwr "$DIR"; chmod 600 "$DIR/config.ini"; [ -f "$DIR/llave.env" ] && chmod 600 "$DIR/llave.env" || true
cat > /etc/systemd/system/bot-wr.service <<UNIT
[Unit]
Description=Bot W-R
After=network-online.target
Wants=network-online.target
[Service]
User=botwr
WorkingDirectory=$DIR
ExecStart=$DIR/venv/bin/python $DIR/bot_wr.py
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now bot-wr
systemctl restart bot-wr
sleep 5; systemctl --no-pager status bot-wr | head -5; journalctl -u bot-wr -n 3 --no-pager | tail -3
echo "Listo. Para avisos en Telegram: sudo bash $DIR/telegram.sh"
echo "Ver lo que hace: sudo journalctl -u bot-wr -f   |   operaciones: $DIR/operaciones.tsv"
