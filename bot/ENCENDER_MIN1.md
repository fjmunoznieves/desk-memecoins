# Bot BSC minuto 1: prueba real de hasta 12 operaciones de 10 USD (decisión de Fran, 30-dic)

Todo se pega en la Web Console del droplet bot-wr (DigitalOcean → Droplets → bot-wr → Console). Lo enciende Fran.
Usa la misma billetera del bot W-R (0x814421E32Df6A8eDC8deA9c23746c887cC7DF6b1, hoy ~0,70 BNB). El bot W-R sigue sin comprar (max_abiertas = 0).

Reglas de la prueba (min1.ini): 10 USD por entrada, 12 operaciones con capital propio; después sigue con entradas de 10 USD solo si la ganancia ya cobrada las paga (cada extra abierta aparta 10 USD de esa ganancia); máximo 10 abiertas; freno a −50 USD.
Antes de cada compra: ida y vuelta ≥ 85 %, código sin trampa y venta simulada desde la billetera del bot.
Si una venta real falla, el bot NO compra más y sigue intentando vender lo que tenga abierto (parar_si_venta_falla = si).

## 1. Instalar y probar en simulación (unos 10 minutos, no gasta nada)
```
curl -fsSL https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main/bot/instalar_min1.sh | sudo bash
```
Debe decir "iniciado en modo simulacion ... dirección 0x8144...F6b1". Mira que aparezcan SEÑAL y COMPRA simulacion:
`sudo journalctl -u bot-min1 -f` (sal con Ctrl+C).

## 2. Encender en real (hasta 12 operaciones de 10 USD)
```
cd /opt/bot-wr && sudo sed -i -e 's/^modo = .*/modo = real/' -e 's/^confirmo_real = .*/confirmo_real = si/' -e 's/^monto_usd = .*/monto_usd = 10/' -e 's/^max_operaciones = .*/max_operaciones = 12/' -e 's/^seguir_con_utilidades = .*/seguir_con_utilidades = si/' min1.ini && sudo rm -f estado_min1.json operaciones_min1.tsv && sudo systemctl restart bot-min1 && sleep 8 && sudo journalctl -u bot-min1 -n 3 --no-pager
```
Debe decir "iniciado en modo real | 10.0 USD por entrada | ... tope 12 operaciones (llevadas 0) | parar si venta falla: True".
Cada compra y venta real trae su transacción en BscScan.

## Dejar de comprar pero vender lo que esté abierto (recomendado para cortar)
```
cd /opt/bot-wr && sudo sed -i -e 's/^max_operaciones = .*/max_operaciones = 1/' -e 's/^seguir_con_utilidades = .*/seguir_con_utilidades = no/' min1.ini && sudo systemctl restart bot-min1
```
El bot ya no compra (llegó al tope) y sigue vendiendo las abiertas en su salida normal (x2, −50 %, rug o 6 min).

## Apagar del todo
```
sudo systemctl stop bot-min1
```
Ojo: si hay operaciones abiertas, apagado ya no las vende. Primero usa el paso anterior y espera a que cierren.
