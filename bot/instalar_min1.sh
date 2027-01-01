#!/usr/bin/env bash
# Instala o actualiza el bot BSC minuto 1 en el mismo servidor del bot W-R (/opt/bot-wr, mismo usuario y misma billetera).
# Queda en el modo que diga min1.ini; si no existe, se crea en SIMULACIÓN (no firma ni envía nada).
# Uso: curl -fsSL https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main/bot/instalar_min1.sh | sudo bash
set -euo pipefail
DIR=/opt/bot-wr; URL=https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main
[ -x "$DIR/venv/bin/python" ] || { echo "Primero instala el bot W-R (instalar.sh): falta $DIR/venv"; exit 1; }
curl -fsSL "$URL/bot/bot_min1.py" -o "$DIR/bot_min1.py"
curl -fsSL "$URL/bot/real_bsc.py" -o "$DIR/real_bsc.py"
curl -fsSL "$URL/scripts/bsc_cotiza.py" -o "$DIR/bsc_cotiza.py"
curl -fsSL "$URL/scripts/filtro_rug.py" -o "$DIR/filtro_rug.py"   # 1-ene: filtro anti-rug (sin él el bot no compra)
curl -fsSL "$URL/bot/min1.ini.ejemplo" -o "$DIR/min1.ini.ejemplo"
[ -f "$DIR/min1.ini" ] || cp "$DIR/min1.ini.ejemplo" "$DIR/min1.ini"
chown -R botwr:botwr "$DIR"; chmod 600 "$DIR/min1.ini"
cat > /etc/systemd/system/bot-min1.service <<UNIT
[Unit]
Description=Bot BSC minuto 1
After=network-online.target
Wants=network-online.target
[Service]
User=botwr
WorkingDirectory=$DIR
ExecStart=$DIR/venv/bin/python $DIR/bot_min1.py
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now bot-min1
systemctl restart bot-min1
sleep 8; journalctl -u bot-min1 -n 3 --no-pager | tail -3
echo "Ver lo que hace: sudo journalctl -u bot-min1 -f   |   operaciones: $DIR/operaciones_min1.tsv"
