# Bot W-R (modo papel)

Sigue las señales del frente W-R (`datos/frente_wr.tsv` de este repositorio) y simula compra y venta con las salidas del estudio:
- **BSC (W-3):** vende la mitad en x2 y el resto con trailing del 30 % desde el máximo; piso −35 %; cierre a las 24 h.
- **Robinhood (W-4):** TP x2 / piso −50 %; cierre a las 24 h.

Antes de cada entrada revisa: límite de posiciones abiertas, tope de pérdida diaria, pausa tras pérdidas seguidas, impacto de precio
(liquidez DexScreener), impuestos y honeypot (GoPlus, solo BSC) y que la señal no tenga más de `atraso_max_min` minutos.
**No tiene llave ni puede firmar: no mueve dinero.**

## Instalación en el servidor (Ubuntu 24.04)
1. Entrar al servidor desde Windows: abrir **PowerShell** y escribir `ssh root@IP_DEL_SERVIDOR` (la IP y la clave las da el proveedor).
2. Instalar el bot con un solo comando:
   `curl -fsSL https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main/bot/instalar.sh | sudo bash`
3. Avisos por Telegram: crear el bot con **@BotFather** (`/newbot`, copiar el token) y correr `sudo bash /opt/bot-wr/telegram.sh`, que pide el token y detecta tu chat solo. (Forma manual:)
   - En Telegram, hablar con **@BotFather** → `/newbot` → copiar el token.
   - Escribirle cualquier mensaje a tu bot nuevo y abrir `https://api.telegram.org/bot<TOKEN>/getUpdates` para ver tu `chat id`.
   - `sudo nano /opt/bot-wr/config.ini` → pegar `telegram_token` y `telegram_chat_id` → guardar (Ctrl+O, Enter, Ctrl+X).
   - `sudo systemctl restart bot-wr` → llega el mensaje "bot W-R iniciado".
4. Comandos en Telegram: `/estado`, `/pausar`, `/reanudar`.

## Uso diario
- Ver en vivo: `sudo journalctl -u bot-wr -f` (salir con Ctrl+C).
- Operaciones: `cat /opt/bot-wr/operaciones.tsv`.
- Actualizar a una versión nueva: repetir el comando del paso 2 (conserva config.ini y las posiciones abiertas).
- Apagar: `sudo systemctl stop bot-wr` · encender: `sudo systemctl start bot-wr`.

Si el servidor se reinicia, el bot arranca solo y retoma las posiciones abiertas desde `estado.json`.
