#!/usr/bin/env bash
# Lectores EN PAPEL en el servidor (Fran 23-dic: "sí, prepáralo"). Aparte del bot: otro usuario, otra carpeta,
# NO leen la llave del bot, NO compran, NO firman. Uso (consola del Droplet, como root):
#   curl -fsSL https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main/bot/lectores/instalar_lectores.sh | bash
set -euo pipefail
DIR=/opt/lectores; URL=https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main
apt-get install -y -qq git python3 curl >/dev/null
id lector >/dev/null 2>&1 || useradd --system --home "$DIR" --shell /usr/sbin/nologin lector
mkdir -p "$DIR/datos" "$DIR/.ssh"
curl -fsSL "$URL/scripts/rh_min1_papel.py" -o "$DIR/rh_min1_papel.py"
curl -fsSL "$URL/bot/lectores/subir.sh" -o "$DIR/subir.sh"
# llave SOLO para subir resultados al repo aparte desk-servidor-datos. No es la llave de la billetera.
[ -f "$DIR/.ssh/id_ed25519" ] || ssh-keygen -q -t ed25519 -N "" -C "lectores-servidor" -f "$DIR/.ssh/id_ed25519"
chown -R lector:lector "$DIR"; chmod 700 "$DIR/.ssh"
cat > /etc/systemd/system/lector-rh-min1.service <<UNIT
[Unit]
Description=Lector RH minuto 1 (papel)
After=network-online.target
Wants=network-online.target
[Service]
User=lector
WorkingDirectory=$DIR
Environment=MINUTOS=55
ExecStart=/usr/bin/python3 $DIR/rh_min1_papel.py
Restart=always
RestartSec=2
MemoryMax=200M
[Install]
WantedBy=multi-user.target
UNIT
cat > /etc/systemd/system/lectores-subir.service <<UNIT
[Unit]
Description=Subir resultados de los lectores al repo
[Service]
Type=oneshot
User=lector
WorkingDirectory=$DIR
ExecStart=/bin/bash $DIR/subir.sh
UNIT
cat > /etc/systemd/system/lectores-subir.timer <<UNIT
[Unit]
Description=Subir resultados cada hora
[Timer]
OnCalendar=*:05
Persistent=true
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now lector-rh-min1 lectores-subir.timer
sleep 5; systemctl --no-pager status lector-rh-min1 | head -4
echo
echo "=== Copia esta línea y pégala en el repo APARTE desk-servidor-datos (Settings > Deploy keys > Add deploy key, marca 'Allow write access'). NO en desk-memecoins:"
cat "$DIR/.ssh/id_ed25519.pub"
echo "=== Listo. El bot (bot-wr) no se tocó: $(systemctl is-active bot-wr 2>/dev/null || echo 'no instalado')"
