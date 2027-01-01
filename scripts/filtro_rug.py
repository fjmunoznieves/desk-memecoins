"""FILTRO ANTI-RUG (1-ene-2027, tras la prueba real del 30/31-dic: 6/6 rugs, -60,02 USD).
Se aplica ANTES de cada entrada (papel o bot). Solo lectura de la cadena: no firma, no usa llaves.

NO ENTRA si (en este orden):
  (c1) retiro_liquidez: la liquidez del par (WBNB/ETH de la reserva, o liquidez DexScreener en W-R) bajó >50 % desde el
       máximo visto, o hubo retiro (Burn / ModifyLiquidity negativo) de >50 % de lo aportado.            [LIQ_CAIDA, criterio;
       es el mismo corte ">=50 % del aportado = rug durante" que usó bsc_lp_retiro.py el 30-dic]
  (c2) creador_vendio: la billetera que creó el par/pool vendió >50 % de lo que compró antes de la entrada. [CREADOR_VENTA, criterio]
  (a)  mayoria_grupo: >50 % de las compras previas a la entrada son del grupo del creador.               [MAX_FRAC_GRUPO, criterio
       ("mayoría", pedido de Fran)]. Compra de grupo = la hizo una billetera que compró en >=10 tokens distintos
       (definición usada el 31-dic en BSC y RH minuto 1: "externo = billetera en <10 tokens") o pasó por un contrato
       del grupo (BSC: fábrica 0x37dc44b6... y router 0xcc856ec1..., hallados el 30/31-dic en los 6 rugs reales).
  (b)  pocos_externos: menos de 5 billeteras externas distintas compraron antes de la entrada.           [MIN_EXTERNOS = 5: corte
       "5+ independientes" usado el 31-dic en rh180_cadena / wr_cadena; no fue optimizado]
  sin_dato: no se pudo leer la cadena (el filtro no puede decir que está limpio) -> tampoco entra.
Si pasa todo: "pasa".

Conteo de billeteras (para el >=10 tokens): datos/filtro_rug_conteo_<cadena>.json. Semilla = señales históricas
(BSC: compradores tempranos de 1.275 señales min1, anillo_bscmin1_tempranos.json; RH: compradores previos de 1.609 señales
min1, rh_quien_N.tsv.jsonl) y se actualiza con cada señal nueva evaluada.
"""
import json, os, time, urllib.request, concurrent.futures as CF

GRUPO_MIN_TOKENS = 10
MIN_EXTERNOS = 5
MAX_FRAC_GRUPO = 0.5
LIQ_CAIDA = 0.5
CREADOR_VENTA = 0.5
VIA_GRUPO = {"bsc": {"0x37dc44b63a0a31058a72ab0b5e53e20a1716395e",    # fábrica del grupo (crea tokens y retira la liquidez)
                     "0xcc856ec1175464e6ddb101a9d34099f596c16c73"},   # router del grupo (todas las compras previas de los 6 rugs reales)
             "robinhood": set()}
REPO_RAW = "https://raw.githubusercontent.com/fjmunoznieves/desk-memecoins/main/"
AQUI = os.path.dirname(os.path.abspath(__file__))


def ruta_conteo(cadena):
    return os.path.join(AQUI, "..", "datos", f"filtro_rug_conteo_{'rh' if cadena == 'robinhood' else cadena}.json")


class Conteo:
    """billetera -> cuántos tokens distintos compró (en señales evaluadas). 'toks' evita contar dos veces el mismo token."""
    def __init__(self, cadena, ruta=None, bajar=True):
        self.cadena = cadena; self.ruta = ruta or ruta_conteo(cadena); d = None
        if os.path.exists(self.ruta):
            try: d = json.load(open(self.ruta))
            except Exception: d = None
        if d is None and bajar:   # servidor sin repo: baja la semilla de GitHub (solo lectura)
            try:
                u = REPO_RAW + "datos/" + os.path.basename(ruta_conteo(cadena))
                d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-filtro"}), timeout=20).read())
            except Exception: d = None
        d = d or {}
        self.n = d.get("n", {}); self.toks = set(d.get("toks", [])); self.ok = bool(self.n)

    def veces(self, w): return self.n.get(w.lower(), 0)

    def sumar(self, token, billeteras):
        t = token.lower()
        if t in self.toks: return
        self.toks.add(t)
        for w in {b.lower() for b in billeteras if b}: self.n[w] = self.n.get(w, 0) + 1

    def guardar(self):
        os.makedirs(os.path.dirname(self.ruta), exist_ok=True)
        json.dump({"n": self.n, "toks": sorted(self.toks)}, open(self.ruta + ".tmp", "w"), separators=(",", ":"))
        os.replace(self.ruta + ".tmp", self.ruta)


def evaluar(compras, conteo, cadena, token="", creador=None, ventas=None, liq_max=None, liq_ahora=None,
            aportado=None, retirado=None):
    """compras: lista de (billetera, via) una por transacción de compra previa a la entrada (via = tx.to, contrato usado).
    ventas: lista de (billetera, cantidad_token) de ventas previas; las compras pueden traer cantidad como 3.er elemento.
    Devuelve (motivo, detalle). motivo 'pasa' = puede entrar."""
    if liq_max and liq_ahora is not None and liq_ahora < (1 - LIQ_CAIDA) * liq_max:
        return "retiro_liquidez", f"liq {liq_ahora:.4g} < 50 % del máx {liq_max:.4g}"
    if aportado and retirado and retirado > LIQ_CAIDA * aportado:
        return "retiro_liquidez", f"retirado {retirado / aportado:.0%} de lo aportado"
    if creador and ventas is not None:
        cr = creador.lower()
        cmp_ = sum((c[2] if len(c) > 2 else 0) for c in compras if c[0] and c[0].lower() == cr)
        ven = sum(v for w, v in ventas if w and w.lower() == cr)
        if cmp_ > 0 and ven > CREADOR_VENTA * cmp_:
            return "creador_vendio", f"creador vendió {ven / cmp_:.0%} de su compra"
    if compras is None: return "sin_dato", "sin compras leídas"
    via = VIA_GRUPO.get(cadena, set())
    grupo = 0; ext = set(); n = 0
    for c in compras:
        w, v = (c[0] or "").lower(), (c[1] or "").lower()
        if not w: continue
        n += 1
        if v in via or conteo.veces(w) + (0 if token.lower() in conteo.toks else 1) >= GRUPO_MIN_TOKENS or (creador and w == creador.lower()):
            grupo += 1
        else: ext.add(w)
    if n == 0: return "sin_dato", "0 compras con billetera"
    det = f"compras {n}, grupo {grupo} ({grupo / n:.0%}), externos distintos {len(ext)}"
    if grupo / n > MAX_FRAC_GRUPO: return "mayoria_grupo", det
    if len(ext) < MIN_EXTERNOS: return "pocos_externos", det
    return "pasa", det


# ---------- lectura de transacciones (from / to) ----------
def _post(url, m, p, to=20):
    q = urllib.request.Request(url, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                               headers={"Content-Type": "application/json", "User-Agent": "desk-filtro"})
    return json.load(urllib.request.urlopen(q, timeout=to))


def rpc_de(urls):
    def f(m, p):
        for i in range(6):
            try:
                r = _post(urls[i % len(urls)], m, p)
                if "result" in r: return r["result"]
            except Exception: pass
            time.sleep(0.4 * (i + 1))
        return None
    return f


def txs(rpc, hashes, hilos=6):
    """hash -> (from, to) en minúsculas; las que no se leen quedan fuera."""
    hs = list(dict.fromkeys(h for h in hashes if h))
    out = {}
    def uno(h):
        t = rpc("eth_getTransactionByHash", [h])
        return h, ((t.get("from") or "").lower(), (t.get("to") or "").lower()) if t else None
    with CF.ThreadPoolExecutor(hilos) as ex:
        for h, v in ex.map(uno, hs):
            if v: out[h] = v
    return out


def compras_de(rpc, compras_h, ventas_h=(), max_tx=60):
    """compras_h / ventas_h: listas de (hash, cantidad_token). Devuelve (compras, ventas) para evaluar(), o (None, None)
    si se leyeron menos del 80 % de las transacciones."""
    compras_h = list(compras_h)[-max_tx:]; ventas_h = list(ventas_h)[-max_tx:]
    T = txs(rpc, [h for h, _ in compras_h] + [h for h, _ in ventas_h])
    tot = len({h for h, _ in compras_h} | {h for h, _ in ventas_h})
    if tot and len(T) < 0.8 * tot: return None, None
    c = [(T[h][0], T[h][1], q) for h, q in compras_h if h in T]
    v = [(T[h][0], q) for h, q in ventas_h if h in T]
    return c, v


# ---------- revisión de un pool ya vivo (W-R: tokens de minutos/horas) ----------
BSC_LOGS = [("https://rpc-bsc.48.club", 40), ("https://bsc.blockrazor.xyz", 20)]
BSC_CALL = ["https://bsc-dataseed.bnbchain.org", "https://bsc-dataseed1.binance.org", "https://bsc-dataseed2.defibit.io"]
RH_URL = "https://rpc.mainnet.chain.robinhood.com"
RH_PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
RH_SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
V2_SWAP = "0xd78ad95fa46c994b6551d0da85fc275fe613ce37657fb8d5e3d130840159d822"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"


def _s(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v


def _bsc_logs(a, b, filt):
    out = []
    s = a
    while s <= b:
        ok = False
        for u, mx in BSC_LOGS:
            e = min(b, s + mx - 1)
            try:
                r = _post(u, "eth_getLogs", [dict(filt, fromBlock=hex(s), toBlock=hex(e))])
                if "result" in r: out += r["result"]; s = e + 1; ok = True; break
            except Exception: pass
        if not ok: return None
    return out


def revisar_pool(cadena, pool, token, conteo, liq_senal=None, liq_ahora=None, segundos=240):
    """Compras de los últimos `segundos` en el pool (BSC PancakeSwap V2 / RH PoolManager v4) + liquidez DexScreener
    al ver la señal vs ahora. Devuelve (motivo, detalle)."""
    if liq_senal and liq_ahora is not None and liq_ahora < (1 - LIQ_CAIDA) * liq_senal:
        return "retiro_liquidez", f"liq DexScreener {liq_ahora:.0f} < 50 % de {liq_senal:.0f} al ver la señal"
    try:
        if cadena == "bsc":
            rpc = rpc_de(BSC_CALL); lat = int(rpc("eth_blockNumber", []), 16)
            L = _bsc_logs(lat - int(segundos / 0.45), lat, {"address": pool, "topics": [V2_SWAP]})
            if L is None: return "sin_dato", "getLogs BSC falló"
            wb0 = WBNB < token.lower()
            ch = []
            for x in L:
                d = x["data"][2:]; a0i, a1i = int(d[0:64], 16), int(d[64:128], 16)
                if (a0i if wb0 else a1i) > 0: ch.append((x["transactionHash"], 0))
        else:
            rpc = rpc_de([RH_URL]); lat = int(rpc("eth_blockNumber", []), 16)
            pid = pool if pool.startswith("0x") and len(pool) == 66 else None
            if not pid: return "sin_dato", "pool RH no es v4"
            L = rpc("eth_getLogs", [{"address": RH_PM, "fromBlock": hex(max(0, lat - int(segundos / 0.1))), "toBlock": hex(lat), "topics": [RH_SWAP, pid]}])
            if L is None: return "sin_dato", "getLogs RH falló"
            # pools W-R RH contra ETH nativo (dirección 0x0 = currency0), el token es currency1: compra = amount0 < 0
            # (misma convención que rh_min1_papel.py: compra = a0 < 0 cuando el token no es currency0)
            ch = [(x["transactionHash"], 0) for x in L if _s(x["data"][2:66]) < 0]
        c, _ = compras_de(rpc, ch, (), max_tx=40)
        if c is None: return "sin_dato", "no se leyeron las transacciones"
        if not c: return "pocos_externos", f"0 compras en los últimos {segundos} s"
        return evaluar(c, conteo, cadena, token)
    except Exception as e:
        return "sin_dato", "error " + str(e)[:60]


def asegurar_columna(tsv, col, sep="\t"):
    """Si el TSV existe y su encabezado no tiene `col`, lo reescribe agregándola vacía al final (no toca los datos)."""
    if not os.path.exists(tsv): return
    L = open(tsv, encoding="utf-8").read().split("\n")
    if not L or col in L[0].split(sep): return
    L = [L[0] + sep + col] + [(l + sep) if l else l for l in L[1:]]
    open(tsv + ".tmp", "w", encoding="utf-8").write("\n".join(L)); os.replace(tsv + ".tmp", tsv)
