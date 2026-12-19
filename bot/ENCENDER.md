# Encender el modo real (solo BSC) — NO ejecutar sin confirmación explícita de Fran en el chat del proyecto

Todo se pega en la Web Console del droplet bot-wr (DigitalOcean → Droplets → bot-wr → Console).
Hoy el bot está en papel. Estos pasos quedan preparados, no hechos.

## 0. Antes de empezar
- La llave del bot está anotada en papel (hecho el 19-dic).
- Recomendado: Telegram conectado (`sudo bash /opt/bot-wr/telegram.sh`) para poder usar /pausar desde el celular.
- Actualiza el bot: `curl -fsSL https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main/bot/instalar.sh | sudo bash`

## 1. Prueba con poca plata (~8 USD)
1. Desde Binance: Retirar → BNB → red **BNB Smart Chain (BEP20)** → dirección del bot
   `0x814421E32Df6A8eDC8deA9c23746c887cC7DF6b1` → unos 8 USD (5 para operar + 3 de reserva para la red).
2. Confirma que llegó: https://bscscan.com/address/0x814421E32Df6A8eDC8deA9c23746c887cC7DF6b1
3. Configura una sola operación de 5 USD y enciende:
   ```
   cd /opt/bot-wr && sudo sed -i -e 's/^modo = .*/modo = real/' -e 's/^confirmo_real = .*/confirmo_real = si/' -e 's/^monto_usd = .*/monto_usd = 5/' -e 's/^capital_bsc = .*/capital_bsc = 5/' config.ini && sudo systemctl restart bot-wr && sleep 5 && sudo journalctl -u bot-wr -n 3 --no-pager
   ```
   Debe decir "iniciado en modo real".
4. Espera la primera señal BSC: debe llegar una COMPRA (REAL) con enlace de transacción y luego su VENTA (REAL).
   Mírala en BscScan. Robinhood sigue en papel.

## 2. Pasar a tamaño normal (100 USD, 20 por señal)
1. Carga desde Binance unos 100 USD + 15 USD para costos de red.
2. ```
   cd /opt/bot-wr && sudo sed -i -e 's/^monto_usd = .*/monto_usd = 20/' -e 's/^capital_bsc = .*/capital_bsc = 100/' config.ini && sudo systemctl restart bot-wr
   ```

## Apagar el modo real (vuelve a papel al instante)
```
cd /opt/bot-wr && sudo sed -i -e 's/^modo = .*/modo = papel/' -e 's/^confirmo_real = .*/confirmo_real = no/' config.ini && sudo systemctl restart bot-wr
```
Ojo: si había operaciones reales abiertas, al pasar a papel el bot deja de venderlas. Primero /pausar y espera que cierren.

## Retirar a Binance
`sudo bash /opt/bot-wr/retirar.sh` → pide tu dirección de depósito de Binance (BNB, red BEP20), el monto o "todo", y confirmar con SI.
