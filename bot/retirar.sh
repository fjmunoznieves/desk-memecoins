#!/usr/bin/env bash
# Retira BNB de la billetera del bot a la dirección que TÚ escribas (por ejemplo tu dirección de depósito de Binance,
# red BNB Smart Chain BEP20). No guarda ninguna dirección. Uso: sudo bash /opt/bot-wr/retirar.sh
set -euo pipefail
DIR=/opt/bot-wr
[ "$(id -u)" = 0 ] || { echo "Ejecuta con sudo"; exit 1; }
[ -f "$DIR/llave.env" ] || { echo "No hay llave en este servidor."; exit 1; }
exec "$DIR/venv/bin/python" /dev/fd/3 "$DIR/llave.env" 3<<'PY'
import sys, json, urllib.request
from web3 import Web3
from eth_account import Account
llave = [l.split("=", 1)[1].strip() for l in open(sys.argv[1]) if l.startswith("LLAVE=")][0]
yo = Account.from_key(llave)
w3 = None
for rpc in ("https://bsc-dataseed.bnbchain.org", "https://bsc-rpc.publicnode.com"):
    try:
        w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 20}))
        if w3.eth.chain_id == 56: break
    except Exception: w3 = None
if not w3: sys.exit("No se pudo conectar a la red BSC. Intenta de nuevo en un minuto.")
PAR = w3.eth.contract(address=Web3.to_checksum_address("0x16b9a82891338f9ba80e2d6970fdda79d1eb0dae"), abi=[{"name": "getReserves", "type": "function", "stateMutability": "view", "inputs": [], "outputs": [{"type": "uint112"}, {"type": "uint112"}, {"type": "uint32"}]}])
r0, r1, _ = PAR.functions.getReserves().call(); bnb_usd = r0 / r1  # par USDT/WBNB de PancakeSwap
saldo = w3.eth.get_balance(yo.address); gp = w3.eth.gas_price; costo = 21000 * gp
print(f"Billetera del bot: {yo.address}")
print(f"Saldo: {saldo / 1e18:.6f} BNB (~{saldo / 1e18 * bnb_usd:.2f} USD) | costo de la red por envío: ~{costo / 1e18 * bnb_usd:.4f} USD")
if saldo <= costo: sys.exit("No hay saldo para retirar.")
print("Si el bot tiene operaciones abiertas, esa parte está en tokens y no se retira con esto. Pausa el bot y espera que cierren.")
dest = input("Pega la dirección de destino (0x..., red BNB Smart Chain BEP20): ").strip()
if not Web3.is_address(dest): sys.exit("Dirección no válida. No se envió nada.")
dest = Web3.to_checksum_address(dest)
if dest == yo.address: sys.exit("Esa es la misma billetera del bot. No se envió nada.")
monto = input('Monto en BNB, o escribe "todo": ').strip().lower().replace(",", ".")
valor = saldo - costo if monto == "todo" else int(float(monto) * 1e18)
if valor <= 0 or valor + costo > saldo: sys.exit("Monto mayor que el saldo disponible. No se envió nada.")
print(f"\nVas a enviar {valor / 1e18:.6f} BNB (~{valor / 1e18 * bnb_usd:.2f} USD)\na {dest}\npor la red BNB Smart Chain.")
if input('Escribe SI para confirmar: ').strip() != "SI": sys.exit("Cancelado. No se envió nada.")
tx = {"to": dest, "value": valor, "gas": 21000, "gasPrice": gp, "nonce": w3.eth.get_transaction_count(yo.address), "chainId": 56}
h = w3.eth.send_raw_transaction(yo.sign_transaction(tx).raw_transaction).hex()
if not h.startswith("0x"): h = "0x" + h
print(f"Enviado. Míralo aquí: https://bscscan.com/tx/{h}")
rec = w3.eth.wait_for_transaction_receipt(h, timeout=180)
print("Confirmado en la red." if rec.status == 1 else "La red rechazó el envío; no se movió el saldo (solo el costo de red).")
PY
