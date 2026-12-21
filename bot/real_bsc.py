"""EJECUCIÓN REAL BSC (PancakeSwap V2). Solo se usa si config.ini tiene modo = real Y confirmo_real = si Y existe llave.env.
La llave vive únicamente en el servidor (llave.env, permisos 600) y nunca se imprime ni se envía a ningún lado:
solo se usa para firmar compras y ventas contra el router de PancakeSwap V2. Este módulo NO tiene función de enviar
BNB ni tokens a otra dirección: los tokens comprados y el BNB de las ventas siempre vuelven a la misma billetera."""
import time
from web3 import Web3
from eth_account import Account

ROUTER = Web3.to_checksum_address("0x10ED43C718714eb63d5aA57B78B54704E256024E")   # PancakeSwap V2 router
FACTORY_V2 = "ca143ce32fe78f1f7019d7d551a6402fc5350c73"
WBNB = Web3.to_checksum_address("0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c")
USDT = Web3.to_checksum_address("0x55d398326f99059fF775485246999027B3197955")
BNB_USDT_PAR = Web3.to_checksum_address("0x16b9a82891338f9ba80e2d6970fdda79d1eb0dae")
MAX = 2 ** 256 - 1
ABI_ROUTER = [
 {"name": "getAmountsOut", "type": "function", "stateMutability": "view", "inputs": [{"name": "amountIn", "type": "uint256"}, {"name": "path", "type": "address[]"}], "outputs": [{"name": "", "type": "uint256[]"}]},
 {"name": "swapExactETHForTokensSupportingFeeOnTransferTokens", "type": "function", "stateMutability": "payable", "inputs": [{"name": "amountOutMin", "type": "uint256"}, {"name": "path", "type": "address[]"}, {"name": "to", "type": "address"}, {"name": "deadline", "type": "uint256"}], "outputs": []},
 {"name": "swapExactTokensForETHSupportingFeeOnTransferTokens", "type": "function", "stateMutability": "nonpayable", "inputs": [{"name": "amountIn", "type": "uint256"}, {"name": "amountOutMin", "type": "uint256"}, {"name": "path", "type": "address[]"}, {"name": "to", "type": "address"}, {"name": "deadline", "type": "uint256"}], "outputs": []}]
ABI_ERC20 = [
 {"name": "balanceOf", "type": "function", "stateMutability": "view", "inputs": [{"name": "a", "type": "address"}], "outputs": [{"name": "", "type": "uint256"}]},
 {"name": "allowance", "type": "function", "stateMutability": "view", "inputs": [{"name": "o", "type": "address"}, {"name": "s", "type": "address"}], "outputs": [{"name": "", "type": "uint256"}]},
 {"name": "approve", "type": "function", "stateMutability": "nonpayable", "inputs": [{"name": "s", "type": "address"}, {"name": "v", "type": "uint256"}], "outputs": [{"name": "", "type": "bool"}]},
 {"name": "transfer", "type": "function", "stateMutability": "nonpayable", "inputs": [{"name": "to", "type": "address"}, {"name": "v", "type": "uint256"}], "outputs": [{"name": "", "type": "bool"}]}]
ABI_PAR = [
 {"name": "factory", "type": "function", "stateMutability": "view", "inputs": [], "outputs": [{"name": "", "type": "address"}]},
 {"name": "token0", "type": "function", "stateMutability": "view", "inputs": [], "outputs": [{"name": "", "type": "address"}]},
 {"name": "token1", "type": "function", "stateMutability": "view", "inputs": [], "outputs": [{"name": "", "type": "address"}]},
 {"name": "getReserves", "type": "function", "stateMutability": "view", "inputs": [], "outputs": [{"name": "r0", "type": "uint112"}, {"name": "r1", "type": "uint112"}, {"name": "t", "type": "uint32"}]}]


class Ejecutor:
    def __init__(self, llave=None, rpcs=("https://bsc-dataseed.bnbchain.org", "https://bsc-rpc.publicnode.com"),
                 desliz=0.12, reserva_gas_bnb=0.005, simular_desde=None, log=print):
        self.rpcs = list(rpcs); self.w3 = self._conectar(); self.log = log
        self.cuenta = Account.from_key(llave) if llave else None
        self.yo = self.cuenta.address if self.cuenta else Web3.to_checksum_address(simular_desde)  # simular_desde: solo pruebas sin llave
        self.desliz = desliz; self.reserva = Web3.to_wei(reserva_gas_bnb, "ether")
        self.router = self.w3.eth.contract(address=ROUTER, abi=ABI_ROUTER)

    def _conectar(self):
        for u in self.rpcs:
            w = Web3(Web3.HTTPProvider(u, request_kwargs={"timeout": 15}))
            try:
                if w.eth.chain_id == 56: return w
            except Exception: pass
        raise RuntimeError("ningún RPC de BSC responde")

    def bnb_usd(self):
        p = self.w3.eth.contract(address=BNB_USDT_PAR, abi=ABI_PAR); r0, r1, _ = p.functions.getReserves().call()
        t0 = p.functions.token0().call()
        return r1 / r0 if t0 == WBNB else r0 / r1

    def ruta(self, pool, token):
        """Ruta de compra BNB -> token por el par V2 de la señal. None si el pool no es PancakeSwap V2 con WBNB o USDT."""
        p = self.w3.eth.contract(address=Web3.to_checksum_address(pool), abi=ABI_PAR)
        try:
            if p.functions.factory().call()[-40:].lower() != FACTORY_V2: return None, "pool no es PancakeSwap V2"
            qs = {p.functions.token0().call(), p.functions.token1().call()}
        except Exception: return None, "pool no es PancakeSwap V2"
        tok = Web3.to_checksum_address(token)
        if tok not in qs: return None, "el token no está en ese pool"
        q = (qs - {tok}).pop()
        if q == WBNB: return [WBNB, tok], None
        if q == USDT: return [WBNB, USDT, tok], None
        return None, f"pool contra {q} (solo WBNB o USDT)"

    # --- antitrampa (21-dic): el 20-dic el bot compró 6 tokens que congelan al comprador 1 año (función del dueño
    # 0x16503bfe, texto "Token is frozen") y 8 que bloquean la venta por el router ("Blocked DEX"). GoPlus y getAmountsOut
    # no los detectan. Dos pruebas antes de comprar; si alguna no se puede hacer, NO se compra.
    MARCAS_TRAMPA = (b"Token is frozen", b"Blocked DEX", bytes.fromhex("6316503bfe"))

    def codigo_trampa(self, token):
        """Busca en el código del token (o de su implementación si es un proxy mínimo) funciones de congelar compradores."""
        c = bytes(self.w3.eth.get_code(Web3.to_checksum_address(token)))
        if c[:10] == bytes.fromhex("363d3d373d3d3d363d73") and len(c) >= 30:
            c = bytes(self.w3.eth.get_code(Web3.to_checksum_address("0x" + c[10:30].hex())))
        for m in self.MARCAS_TRAMPA:
            if m in c: return f"código trampa ({m.decode(errors='replace') if m[:1] != b'c' else '0x16503bfe'})"
        return None

    def prueba_venta(self, ruta, wei):
        """Simula en la red (eth_simulateV1, gratis, no envía nada): compra con esta billetera, aprueba y vende la mitad
        en el bloque siguiente (+3 min). Devuelve None si la venta pasa, o el motivo si falla."""
        P = lambda a: a.lower().replace("0x", "").rjust(64, "0"); U = lambda n: hex(n)[2:].rjust(64, "0")
        yo = self.yo.lower(); tok = ruta[-1].lower(); dl = int(time.time()) + 3600
        ruta_c = "".join(P(a) for a in ruta); ruta_v = "".join(P(a) for a in reversed(ruta))
        esperado = self.router.functions.getAmountsOut(wei, ruta).call()[-1]
        compra = "0xb6f9de95" + U(0) + U(0x80) + P(yo) + U(dl) + U(len(ruta)) + ruta_c
        aprueba = "0x095ea7b3" + P(ROUTER) + "f" * 64
        venta = "0x791ac947" + U(esperado // 2) + U(0) + U(0xa0) + P(yo) + U(dl) + U(len(ruta)) + ruta_v
        b1 = {"stateOverrides": {yo: {"balance": hex(wei * 2 + 10 ** 18)}},
              "calls": [{"from": yo, "to": ROUTER.lower(), "value": hex(wei), "data": compra}, {"from": yo, "to": tok, "data": aprueba}]}
        b2 = {"blockOverrides": {"time": hex(int(time.time()) + 180)}, "calls": [{"from": yo, "to": ROUTER.lower(), "data": venta}]}
        r = self.w3.provider.make_request("eth_simulateV1", [{"blockStateCalls": [b1, b2], "validation": False}, "latest"])
        if "result" not in r: return f"no se pudo simular la venta ({str(r.get('error'))[:60]})"
        c1, c2 = r["result"][0]["calls"], r["result"][1]["calls"][0]
        if c1[0]["status"] != "0x1": return f"compra simulada falla ({str(c1[0].get('error', {}).get('message', ''))[:60]})"
        if c2["status"] != "0x1": return f"VENTA SIMULADA FALLA ({str(c2.get('error', {}).get('message', ''))[:60]})"
        return None

    def saldo_bnb(self): return self.w3.eth.get_balance(self.yo)
    def saldo_token(self, token): return self.w3.eth.contract(address=Web3.to_checksum_address(token), abi=ABI_ERC20).functions.balanceOf(self.yo).call()

    def _enviar(self, tx):
        tx.update({"from": self.yo, "nonce": self.w3.eth.get_transaction_count(self.yo, "pending"), "chainId": 56,
                   "gasPrice": self.w3.eth.gas_price})
        tx["gas"] = int(self.w3.eth.estimate_gas(tx) * 1.3)   # si la operación fallaría, estimate_gas lanza error y NO se envía nada
        if not self.cuenta: return None, tx                    # modo prueba: solo simulado, nunca se envía
        firmada = self.cuenta.sign_transaction(tx)
        h = self.w3.eth.send_raw_transaction(firmada.raw_transaction)
        rec = self.w3.eth.wait_for_transaction_receipt(h, timeout=90)
        if rec.status != 1: raise RuntimeError(f"transacción revertida {h.hex()}")
        return h.hex(), rec

    def comprar(self, pool, token, usd, imp_compra=0.0, imp_venta=0.0, ida_vuelta_min=0.85):
        ruta, err = self.ruta(pool, token)
        if not ruta: return {"error": err}
        bnb_usd = self.bnb_usd(); wei = Web3.to_wei(usd / bnb_usd, "ether")
        if self.cuenta and self.saldo_bnb() < wei + self.reserva:
            return {"error": f"saldo BNB insuficiente ({Web3.from_wei(self.saldo_bnb(), 'ether'):.4f} BNB)"}
        esperado = self.router.functions.getAmountsOut(wei, ruta).call()[-1]
        minimo = int(esperado * (1 - imp_compra) * (1 - self.desliz))
        # ida y vuelta: si vender de inmediato lo comprado devuelve menos del mínimo, no se compra (pool drenado o trampa)
        try: vuelta = self.router.functions.getAmountsOut(max(1, int(esperado * (1 - imp_compra))), list(reversed(ruta))).call()[-1] * (1 - imp_venta)
        except Exception as e: return {"error": f"no se puede cotizar la venta ({str(e)[:80]})"}
        if vuelta < wei * ida_vuelta_min:
            return {"error": f"ida y vuelta {vuelta / wei:.0%} < {ida_vuelta_min:.0%}: pool sin liquidez real"}
        try: trampa = self.codigo_trampa(ruta[-1]) or self.prueba_venta(ruta, wei)
        except Exception as e: trampa = f"antitrampa no se pudo hacer ({str(e)[:60]})"
        if trampa: return {"error": trampa}
        antes = self.saldo_token(token)
        tx = self.router.functions.swapExactETHForTokensSupportingFeeOnTransferTokens(
            minimo, ruta, self.yo, int(time.time()) + 120).build_transaction({"from": self.yo, "value": wei, "gas": 0, "gasPrice": 0, "nonce": 0})
        tx.pop("gas"); tx.pop("gasPrice"); tx.pop("nonce")
        h, rec = self._enviar(tx)
        if h is None: return {"simulado": True, "esperado": esperado, "minimo": minimo, "gas": rec["gas"], "bnb": usd / bnb_usd, "ruta": ruta}
        recibido = self.saldo_token(token) - antes
        gas_usd = rec.gasUsed * rec.effectiveGasPrice / 1e18 * bnb_usd
        return {"tx": h, "tokens": recibido, "bnb": usd / bnb_usd, "gas_usd": gas_usd, "ruta": ruta}

    def aprobar(self, token):
        t = self.w3.eth.contract(address=Web3.to_checksum_address(token), abi=ABI_ERC20)
        if t.functions.allowance(self.yo, ROUTER).call() >= 2 ** 200: return None
        tx = t.functions.approve(ROUTER, MAX).build_transaction({"from": self.yo, "gas": 0, "gasPrice": 0, "nonce": 0})
        tx.pop("gas"); tx.pop("gasPrice"); tx.pop("nonce")
        return self._enviar(tx)

    def vender(self, pool, token, frac, imp_venta=0.0):
        ruta, err = self.ruta(pool, token)
        if not ruta: return {"error": err}
        ruta = list(reversed(ruta)); saldo = self.saldo_token(token)
        cant = saldo if frac >= 0.999 else int(saldo * frac)
        if cant <= 0: return {"error": "sin tokens en la billetera"}
        self.aprobar(token)
        esperado = self.router.functions.getAmountsOut(cant, ruta).call()[-1]
        minimo = int(esperado * (1 - imp_venta) * (1 - self.desliz))
        antes = self.saldo_bnb(); bnb_usd = self.bnb_usd()
        tx = self.router.functions.swapExactTokensForETHSupportingFeeOnTransferTokens(
            cant, minimo, ruta, self.yo, int(time.time()) + 120).build_transaction({"from": self.yo, "gas": 0, "gasPrice": 0, "nonce": 0})
        tx.pop("gas"); tx.pop("gasPrice"); tx.pop("nonce")
        h, rec = self._enviar(tx)
        if h is None: return {"simulado": True, "esperado_bnb": esperado / 1e18, "usd": esperado / 1e18 * bnb_usd}
        neto = (self.saldo_bnb() - antes) / 1e18   # ya descuenta el gas de la venta
        return {"tx": h, "usd": neto * bnb_usd, "bnb": neto}
