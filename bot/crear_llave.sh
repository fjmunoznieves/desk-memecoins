#!/usr/bin/env bash
# Crea la billetera del bot DENTRO de este servidor. La llave nunca sale de aquí: no se imprime, no va a GitHub ni a ningún chat.
# Uso: sudo bash /opt/bot-wr/crear_llave.sh        Muestra solo la dirección pública (a esa dirección se envía el BNB).
set -euo pipefail
DIR=/opt/bot-wr; F=$DIR/llave.env
[ "$(id -u)" = 0 ] || { echo "Ejecuta con sudo"; exit 1; }
if [ -f "$F" ]; then echo "Ya existe una llave. No se crea otra (se perdería el acceso a esos fondos)."
else
  umask 077
  "$DIR/venv/bin/python" -c "
from eth_account import Account; a = Account.create()
open('$F', 'w').write('LLAVE=' + a.key.hex() + '\nDIRECCION=' + a.address + '\n')"
  chown botwr:botwr "$F"; chmod 600 "$F"
  echo "Llave creada en $F (solo la puede leer el bot)."
fi
echo "Dirección del bot (BSC): $(grep '^DIRECCION=' "$F" | cut -d= -f2)"
echo "Copia de seguridad: si el servidor se borra, la llave se pierde con lo que tenga. Para anotarla en papel:"
echo "  sudo grep LLAVE $F     (no la pegues en ningún chat, correo ni página)"
