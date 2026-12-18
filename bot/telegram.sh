#!/usr/bin/env bash
# Conecta el bot W-R a tu Telegram. Uso: sudo bash /opt/bot-wr/telegram.sh
set -euo pipefail
CFG=/opt/bot-wr/config.ini
read -rp "Pega el token que te dio @BotFather: " TOKEN
echo "Ahora abre tu bot en Telegram y mándale cualquier mensaje (por ejemplo: hola). Esperando..."
for i in $(seq 1 60); do
  CHAT=$(curl -fsS "https://api.telegram.org/bot$TOKEN/getUpdates" | python3 -c "import sys,json;r=json.load(sys.stdin).get('result',[]);print(r[-1]['message']['chat']['id'] if r else '')" || true)
  [ -n "$CHAT" ] && break; sleep 5
done
[ -z "${CHAT:-}" ] && { echo "No llegó tu mensaje en 5 minutos. Vuelve a correr este comando."; exit 1; }
sed -i "s|^telegram_token *=.*|telegram_token = $TOKEN|; s|^telegram_chat_id *=.*|telegram_chat_id = $CHAT|" "$CFG"
systemctl restart bot-wr
echo "Listo: en unos segundos te llega 'bot W-R iniciado' a Telegram."
