"""Regla RH minuto 1 EN PAPEL (Fran 23-dic: detectar al minuto; regla medida en 161 días de cadena, ver
/mnt/project-files/desk/rh_regla_min1_23dic.md). Lee la cadena de Robinhood directo (PoolManager v4) cada ~2 s.
SOLO PAPEL: no compra, no firma, no usa llaves.

- Pool v4 nuevo (Initialize) -> se sigue desde su primer swap.
- A los 60 s del primer swap: honesto (contrato sin trampa, no actualizable, dueño renunciado o sin función,
  >=1 venta, sin retiro de liquidez) + 10..40 compras + precio >= 1,1 x el primer swap -> ENTRADA en papel al
  precio del siguiente swap.
- Salida TP x2 / piso -50 (precio del swap que lo cruza), rug (retiro de liquidez sin TP) = -20, a las 24 h al último precio.
- 24-dic (Fran OK 12:49 UTC): SOMBRA "salida por pool quieto": columnas q15_*; si pasan 15 min sin swaps en el pool de una
  posición abierta, se anota cierre al último precio (supuesto: se consigue ese precio). No cambia la regla ni sus columnas.
Estado entre turnos: datos/rh_min1_estado.json. Registro: datos/rh_min1_papel.tsv y resumen.
- 1-ene-2027 FILTRO ANTI-RUG (scripts/filtro_rug.py) antes de cada entrada: columnas filtro_rug (motivo o "pasa") y filtro_det.
  La regla entra SOLO si filtro_rug = pasa; las rechazadas se siguen en sombra para medir lo evitado. No cambia TP / piso / 24 h.
"""
import json, os, re, time, urllib.request, csv, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import filtro_rug as FR   # 1-ene: filtro anti-rug
U = "https://rpc.mainnet.chain.robinhood.com"
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
INIT = "0xdd466e674ea557f56295e2d0218a125ea4b4f0f6f3307b95f85e6110838d6438"
SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
MODL = "0xf208f4912782fd25c7f114ca3723a2d5dd6f3bcc3ac8db5af63baa85f711d5ec"
MIN = float(os.environ.get("MINUTOS", "58"))
EST = "datos/rh_min1_estado.json"; TSV = "datos/rh_min1_papel.tsv"; RES = "datos/rh_min1_resumen.txt"
QUOTES = {"0x0000000000000000000000000000000000000000", "0xc6911796042b15d7fa4f6cde69e245ddcd3d9c31"}   # ETH nativo y WETH
MARCAS = (b"Token is frozen", b"Blocked DEX", bytes.fromhex("6316503bfe"))
COLS = ["t_senal_utc", "contrato", "pool", "compras_60s", "ventas_60s", "subida_60s", "atraso_deteccion_s", "p_entrada",
        "estado", "mult", "usd20", "t_salida_utc", "motivo", "dexscreener", "hooks", "sim_venta", "sim_salida",
        "q15_mult", "q15_usd20", "q15_t_salida_utc", "q15_motivo", "bot_sim", "bot_ida_vuelta", "bot_seg", "bot_demora", "bot_detalle", "bot_sim2b",
        "filtro_rug", "filtro_det"]
SIN_HOOK = "0x" + "0" * 40


def bot_papel(pid, p):
    """27-dic, bot RH en papel: solo granja (señal min x9) y sin hook. Arma la orden real del Universal Router y la SIMULA
    (compra + venta en el mismo bloque, dirección falsa). No firma ni gasta. bot_seg = segundos desde el 1.er swap."""
    if time.gmtime().tm_min % 10 != 9 or p.get("hooks", "") != SIN_HOOK: return {}
    try:
        import sys; sys.path.insert(0, "scripts"); import rh_swap as RS
        k = RS.poolkey(pid, p.get("ini", 0))
        if not k or k[0] != RS.ETH: return {"bot_sim": "sin_key_eth"}
        r = RS.simular_ida_vuelta(k, 6 * 10 ** 15)
        if r.get("tokens"): p["bot_k"] = list(k); p["bot_tok"] = r["tokens"]; p["bot_dem"] = {}
        s2 = ""
        if r.get("estado") == "venta_falla" and r.get("tokens"):
            try:  # 30-dic: ¿falla también si la venta va en el bloque siguiente?
                r2 = RS.simular_venta_bloque_siguiente(k, 6 * 10 ** 15, r["tokens"])
                s2 = r2.get("estado", "") + (f" {r2['ida_vuelta']:.4f}" if r2.get("ida_vuelta") else "")
            except Exception as e2:
                s2 = "error " + str(e2)[:30]
        return {"bot_sim": r.get("estado"), "bot_ida_vuelta": round(r["ida_vuelta"], 4) if r.get("ida_vuelta") else "",
                "bot_seg": round(time.time() - p["t0"], 1), "bot_detalle": str(r.get("detalle", ""))[:120].replace("\t", " "), "bot_sim2b": s2}
    except Exception as e:
        return {"bot_sim": "error " + str(e)[:40]}


def rpc(m, p):
    for i in range(5):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                                       headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=30))
            return r.get("result")
        except Exception: time.sleep(1 + 2 * i)
    return None


# --- 24-dic (Fran OK 03:26 UTC): simulación de venta SOLO LECTURA (eth_call con saldo simulado, no firma ni gasta) ---
RC=[0x1,0x8082,0x800000000000808a,0x8000000080008000,0x808b,0x80000001,0x8000000080008081,0x8000000000008009,0x8a,0x88,0x80008009,0x8000000a,0x8000808b,0x800000000000008b,0x8000000000008089,0x8000000000008003,0x8000000000008002,0x8000000000000080,0x800a,0x800000008000000a,0x8000000080008081,0x8000000000008080,0x80000001,0x8000000080008008]
ROT=[[0,36,3,41,18],[1,44,10,45,2],[62,6,43,15,61],[28,55,25,21,56],[27,20,39,8,14]]
M=(1<<64)-1
def _f(A):
    for rc in RC:
        C=[A[x][0]^A[x][1]^A[x][2]^A[x][3]^A[x][4] for x in range(5)]
        D=[C[(x-1)%5]^(((C[(x+1)%5]<<1)|(C[(x+1)%5]>>63))&M) for x in range(5)]
        A=[[A[x][y]^D[x] for y in range(5)] for x in range(5)]
        B=[[0]*5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                r=ROT[x][y]; B[y][(2*x+3*y)%5]=((A[x][y]<<r)|(A[x][y]>>(64-r)))&M if r else A[x][y]
        A=[[B[x][y]^((~B[(x+1)%5][y])&B[(x+2)%5][y]) for y in range(5)] for x in range(5)]
        A[0][0]^=rc
    return A
def keccak256(b):
    r=136; b=bytearray(b)+b"\x01"; b+=b"\x00"*((-len(b))%r); b[-1]|=0x80
    A=[[0]*5 for _ in range(5)]
    for i in range(0,len(b),r):
        for j in range(r//8):
            A[j%5][j//5]^=int.from_bytes(b[i+8*j:i+8*j+8],"little")
        A=_f(A)
    return b"".join(A[j%5][j//5].to_bytes(8,"little") for j in range(4))

FALSO = "0x000000000000000000000000000000000d35c0de"
def _rpc_err(m, p):
    try:
        q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                                   headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
        r = json.load(urllib.request.urlopen(q, timeout=30)); return r.get("result"), r.get("error")
    except Exception as e: return None, {"red": str(e)[:80]}
def sim_venta(tok):
    """ok = un tenedor (simulado) puede transferir el 0,1 % del supply al PoolManager; falla = el token lo bloquea."""
    try:
        ts = rpc("eth_call", [{"to": tok, "data": "0x18160ddd"}, "latest"])
        amt = max(int(ts, 16) // 1000, 1) if ts and len(ts) > 2 else 10 ** 21
        fal = FALSO[2:].rjust(64, "0")
        slots = list(range(12)) + [0x52c63247e1f47db19d5ce0460030c497f067ca4cebf71ba98eeadabe20bace00]
        for sl in slots:
            k = "0x" + keccak256(bytes.fromhex(fal + hex(sl)[2:].rjust(64, "0"))).hex()
            ov = {tok: {"stateDiff": {k: "0x" + hex(amt)[2:].rjust(64, "0")}}}
            b, e = _rpc_err("eth_call", [{"to": tok, "data": "0x70a08231" + fal}, "latest", ov])
            if e and "red" not in e: return "sin_override"
            if b and len(b) > 2 and int(b, 16) == amt:
                d = "0xa9059cbb" + PM[2:].rjust(64, "0") + hex(amt)[2:].rjust(64, "0")
                r, e = _rpc_err("eth_call", [{"from": FALSO, "to": tok, "data": d}, "latest", ov])
                if e: return "falla:" + str(e.get("message", e))[:40].replace("\t", " ")
                return "ok" if (not r or r == "0x" or int(r, 16) == 1) else "falla:devuelve_false"
        return "sin_slot"
    except Exception as e: return "error:" + str(e)[:30]


def s(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v


def contrato_ok(t):
    c = rpc("eth_getCode", [t, "latest"])
    if not c or len(c) <= 2: return False, "sin_codigo"
    m = re.match(r"0x363d3d373d3d3d363d73([0-9a-fA-F]{40})5af4", c)
    if m: c = rpc("eth_getCode", ["0x" + m.group(1), "latest"]) or "0x"
    b = bytes.fromhex(c[2:])
    if any(x in b for x in MARCAS): return False, "trampa"
    for slot in ("0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc", "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50"):
        if int(rpc("eth_getStorageAt", [t, slot, "latest"]) or "0x0", 16): return False, "actualizable"
    o = rpc("eth_call", [{"to": t, "data": "0x8da5cb5b"}, "latest"])
    if isinstance(o, str) and len(o) >= 66 and int(o[-40:], 16) not in (0, 0xdead): return False, "dueno_activo"
    return True, "limpio"


est = json.load(open(EST)) if os.path.exists(EST) else {"pools": {}, "pos": {}}
pools, pos = est["pools"], est["pos"]
filas = list(csv.DictReader(open(TSV), delimiter="\t")) if os.path.exists(TSV) else []
lat = int(rpc("eth_blockNumber", []), 16); ult = int(est.get("ult", lat - 5)); ult = max(ult, lat - 3000)
FIN = time.time() + MIN * 60; n_sw = 0; n_new = 0; n_logs = 0; n_err = 0
hhmm = lambda t: time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t))


CONTEO = FR.Conteo("robinhood")


def filtro(p):
    """Filtro anti-rug con las compras/ventas del 1.er minuto (tx.from / tx.to), creador del pool y liquidez v4."""
    try:
        cre = FR.txs(rpc, [p.get("ctx")], hilos=2).get(p.get("ctx"), (None,))[0] if p.get("ctx") else None
        comp, ven = FR.compras_de(rpc, [tuple(b) for b in p.get("bh", [])], [tuple(v) for v in p.get("sh", [])])
        if comp is None: return "sin_dato", "no se leyeron las transacciones del minuto 1"
        m, d = FR.evaluar(comp, CONTEO, "robinhood", p["tok"], creador=cre, ventas=ven, aportado=p.get("lq_add"), retirado=p.get("lq_rem"))
        CONTEO.sumar(p["tok"], [c[0] for c in comp])
        return m, d
    except Exception as e: return "sin_dato", "error " + str(e)[:60]
    finally: p["bh"] = []; p["sh"] = []


def cerrar_q(pid, mult, motivo, t):
    u = round(-20.0 if motivo == "rug" else mult * 20 * 0.94 - 20, 2)
    for f in filas:
        if f["pool"] == pid and f["estado"] == "abierta" and not f.get("q15_motivo"):
            f.update(q15_mult=round(mult, 3), q15_usd20=u, q15_t_salida_utc=hhmm(t), q15_motivo=motivo)


def cerrar(pid, p, mult, motivo, t):
    u = round(-20.0 if motivo == "rug" else mult * 20 * 0.94 - 20, 2)
    cerrar_q(pid, mult, motivo, t)
    for f in filas:
        if f["pool"] == pid and f["estado"] == "abierta":
            f.update(estado="cerrada", mult=round(mult, 3), usd20=u, t_salida_utc=hhmm(t), motivo=motivo,
                     sim_salida=sim_venta(f["contrato"]) if motivo in ("tp", "piso", "24h") else "")
    pos.pop(pid, None)


while time.time() < FIN:
    t0 = time.time()
    lat = int(rpc("eth_blockNumber", []) or hex(ult), 16)
    if lat > ult:
        a, b = ult + 1, min(lat, ult + 2000)
        L = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(a), "toBlock": hex(b), "topics": [[INIT, SWAP, MODL]]}])
        if L is None: n_err += 1; time.sleep(2); continue
        n_logs += len(L)
        ahora = time.time()
        for x in L:
            tp, pid = x["topics"][0], x["topics"][1]
            if tp == INIT:
                c0 = "0x" + x["topics"][2][-40:]; c1 = "0x" + x["topics"][3][-40:]
                if c0.lower() in QUOTES: tok = c1
                elif c1.lower() in QUOTES: tok = c0
                else: continue
                pools[pid] = dict(tok=tok, es0=(tok == c0), hooks="0x" + x["data"][2 + 128 + 24:2 + 192], visto=ahora, ini=int(x["blockNumber"], 16), sw=[], nb=0, ns=0, rem=False, dec=False,
                                  ctx=x.get("transactionHash"), bh=[], sh=[], lq_add=0, lq_rem=0)
                n_new += 1; continue
            p = pools.get(pid)
            if tp == MODL:
                if p:   # filtro anti-rug: liquidez aportada / retirada (liquidityDelta)
                    _ld = s(x["data"][2 + 128:2 + 192])
                    if _ld > 0: p["lq_add"] = p.get("lq_add", 0) + _ld
                    else: p["lq_rem"] = p.get("lq_rem", 0) - _ld
                if p and s(x["data"][2 + 128:2 + 192]) < 0:
                    p["rem"] = True
                    if pid in pos and pos[pid].get("abierta"):
                        cerrar(pid, p, 0, "rug", ahora)
                continue
            if not p: continue
            d = x["data"][2:]; a0 = s(d[0:64]); sp = int(d[128:192], 16)
            q = (sp / 2 ** 96) ** 2
            pr = q if p["es0"] else (1 / q if q else 0)
            if not pr: continue
            compra = (a0 > 0) if p["es0"] else (a0 < 0)   # delta del que hace el swap (verificado en 161 días)
            n_sw += 1
            if not p["sw"]: p["t0"] = ahora; p["p0"] = pr
            p["sw"].append(pr); p["sw"] = p["sw"][-3:]
            if ahora - p["t0"] <= 60:
                p["nb"] += compra; p["ns"] += (not compra); p["ult"] = pr
                _q = abs(a0 if p["es0"] else s(d[64:128]))   # cantidad de token del swap (filtro anti-rug)
                p.setdefault("bh" if compra else "sh", []).append((x.get("transactionHash"), _q))
            elif p.get("pend"):     # entrada en el siguiente swap tras decidir
                pos[pid] = dict(pe=pr, te=ahora, abierta=True); p["pend"] = False
                for f in filas:
                    if f["pool"] == pid and f["estado"] == "decidida": f.update(estado="abierta", p_entrada=pr)
            if pid in pos and pos[pid].get("abierta") and ahora > pos[pid]["te"]:
                if ahora - pos[pid].get("tl", pos[pid]["te"]) > 900: cerrar_q(pid, pos[pid].get("ultimo", 1.0), "quieto", ahora)
                pos[pid]["tl"] = ahora
                r = pr / pos[pid]["pe"]
                if r >= 2: cerrar(pid, p, 2.0, "tp", ahora)
                elif r <= 0.5: cerrar(pid, p, r, "piso", ahora)
                else: pos[pid]["ultimo"] = r
        ult = b
    # decisiones a los 60 s del primer swap
    ahora = time.time()
    for pid, p in list(pools.items()):
        if p.get("t0") and not p["dec"] and ahora - p["t0"] >= 60:
            p["dec"] = True
            ret = p.get("ult", p["p0"]) / p["p0"]
            if 10 <= p["nb"] <= 40 and ret >= 1.1 and p["ns"] >= 1 and not p["rem"]:
                ok, por = contrato_ok(p["tok"])
                if ok:
                    p["pend"] = True
                    fr_m, fr_d = filtro(p)
                    filas.append(dict(filtro_rug=fr_m, filtro_det=fr_d, t_senal_utc=hhmm(ahora), contrato=p["tok"], pool=pid, compras_60s=p["nb"], ventas_60s=p["ns"],
                                      subida_60s=round(ret, 3), atraso_deteccion_s=round(p["t0"] - p["visto"], 1), p_entrada="",
                                      estado="decidida", mult="", usd20="", t_salida_utc="", motivo="",
                                      dexscreener="https://dexscreener.com/robinhood/" + p["tok"],
                                      hooks=p.get("hooks", ""), sim_venta=sim_venta(p["tok"]), **bot_papel(pid, p)))
                    print(hhmm(ahora), "SEÑAL", p["tok"], p["nb"], p["ns"], round(ret, 2), flush=True)
        if ahora - p["visto"] > 86400 and pid not in pos: pools.pop(pid, None)
    # 27-dic bot papel: demora. Re-simula la compra a 65/70/80/90 s del 1.er swap; bot_demora = tokens recibidos / tokens a los ~60 s
    for pid, p in pools.items():
        if not p.get("bot_k") or len(p.get("bot_dem", {})) >= 4: continue
        for off in (65, 70, 80, 90):
            if str(off) in p["bot_dem"] or ahora - p["t0"] < off: continue
            try:
                import rh_swap as RS
                r = RS.simular_ida_vuelta(tuple(p["bot_k"]), 6 * 10 ** 15)
                p["bot_dem"][str(off)] = round(r["tokens"] / p["bot_tok"], 4) if r.get("tokens") else r.get("estado", "?")
            except Exception as e:
                p["bot_dem"][str(off)] = "err"
            for f in filas:
                if f["pool"] == pid: f["bot_demora"] = ";".join(f"{a}:{b}" for a, b in sorted(p["bot_dem"].items()))
            break
    # sombra: pool quieto 15 min
    for pid, q in list(pos.items()):
        if q.get("abierta") and ahora - q.get("tl", q["te"]) > 900: cerrar_q(pid, q.get("ultimo", 1.0), "quieto", ahora)
    # cierre a 24 h
    for pid, q in list(pos.items()):
        if q.get("abierta") and ahora - q["te"] > 86400: cerrar(pid, pools.get(pid, {}), q.get("ultimo", 1.0), "24h", ahora)
    time.sleep(max(0, 2 - (time.time() - t0)))

# no guardar pools ya decididos sin señal
pools = {k: v for k, v in pools.items() if not v["dec"] or k in pos or v.get("pend")}
json.dump({"pools": pools, "pos": pos, "ult": ult}, open(EST, "w"))
CONTEO.guardar()
with open(TSV, "w") as f:
    w = csv.DictWriter(f, COLS, delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(filas)
cer = [f for f in filas if f["estado"] == "cerrada"]; u = [float(f["usd20"]) for f in cer]
g = sum(x for x in u if x > 0); pe = sum(x for x in u if x < 0)
txt = (f"actualizado {hhmm(time.time())} UTC | regla RH minuto 1 en papel (desde 23-dic)\n"
       f"señales {len(filas)} | abiertas {sum(f['estado'] in ('abierta','decidida') for f in filas)} | cerradas {len(cer)}"
       f" | ganan {sum(x > 0 for x in u)} | ganancias +{g:.2f} / pérdidas {pe:.2f} | neto {g + pe:+.2f} USD (20 por entrada, 6 %)\n"
       f"este turno: eventos v4 leídos {n_logs}, swaps de pools nuevos {n_sw}, pools nuevos {n_new}, errores RPC {n_err}, último bloque {ult}\n")
# 1-ene (lista 144 #4): la misma cifra con rugs, sin top3 y mitades por fecha en la misma línea de lectura.
_c = sorted(cer, key=lambda f: f.get("t_senal_utc", "")); _h = len(_c) // 2
txt += (f"  misma regla: rugs {sum(f.get('motivo') == 'rug' for f in cer)} (cuentan -20) | sin top3 {sum(sorted(u)[:-3]) if len(u) > 3 else 0:+.2f}"
        f" | mitad 1 {sum(float(f['usd20']) for f in _c[:_h]):+.2f} / mitad 2 {sum(float(f['usd20']) for f in _c[_h:]):+.2f}"
        f" | NO COBRABLE: la ganancia viene de tokens de granja (filtro_rug_hist 1-ene: las que pasan el filtro -625,6)\n")
q = [float(f["q15_usd20"]) for f in filas if f.get("q15_motivo")]
gq = sum(x for x in q if x > 0); pq = sum(x for x in q if x < 0)
txt += (f"sombra pool quieto 15 min (desde 24-dic): cerradas {len(q)} | quieto {sum(1 for f in filas if f.get('q15_motivo') == 'quieto')}"
        f" | ganancias +{gq:.2f} / pérdidas {pq:.2f} | neto {gq + pq:+.2f} USD\n")
# SOMBRA temperatura (24-dic, solo registro): neto de las cerradas del día UTC anterior > +14,5 = día previo caliente.
# Corte fijado en la 1.ª mitad del historial 8-jul→21-dic (sin granja: caliente m1 +393 / m2 +861; frío +19 / −137).
import datetime as _dt
_dia = {}
for f in cer: _dia[f["t_senal_utc"][:10]] = _dia.get(f["t_senal_utc"][:10], 0) + float(f["usd20"])
def _caliente(d):
    p = (_dt.date.fromisoformat(d) - _dt.timedelta(1)).isoformat()
    return None if p not in _dia else _dia[p] > 14.5
for nom, cond in (("granja min x9", lambda f: f["t_senal_utc"][15] == "9"), ("sin granja", lambda f: f["t_senal_utc"][15] != "9")):
    for lado in (True, False):
        v = [float(f["usd20"]) for f in cer if cond(f) and _caliente(f["t_senal_utc"][:10]) is lado]
        gg = sum(x for x in v if x > 0); pp = sum(x for x in v if x < 0)
        txt += (f"sombra temperatura | {nom} | día previo {'caliente' if lado else 'frío'}: cerradas {len(v)}"
                f" | ganancias +{gg:.2f} / pérdidas {pp:.2f} | neto {gg + pp:+.2f}\n")
_b = [f for f in cer if f.get("bot_sim")]
_bo = [f for f in _b if f["bot_sim"] == "ok"]; _v = [float(f["usd20"]) for f in _bo]
_s = sorted(float(f["bot_seg"]) for f in _bo if f.get("bot_seg"))
txt += (f"bot papel (granja sin hook, desde 27-dic) | simuladas {len(_b)} | compra+venta OK {len(_bo)}"
        f" | ida y vuelta mediana {sorted(float(f['bot_ida_vuelta']) for f in _bo)[len(_bo)//2] if _bo else '-'}"
        f" | seg desde 1.er swap mediana {_s[len(_s)//2] if _s else '-'} | neto OK {sum(_v):+.2f}\n")
_f2 = [f for f in _b if f.get("bot_sim2b")]
txt += (f"bot venta en bloque siguiente (solo cuando falla la venta en el mismo bloque, desde 30-dic) | casos {len(_f2)}"
        f" | ok {sum(f['bot_sim2b'].startswith('ok') for f in _f2)} | sigue fallando {sum(f['bot_sim2b'].startswith('venta_falla') for f in _f2)}\n")
_fr = [f for f in cer if f.get("filtro_rug")]
if _fr:
    def _l(nom, xs):
        v = [float(f["usd20"]) for f in xs]; gg = sum(x for x in v if x > 0); pp = sum(x for x in v if x < 0)
        return f"{nom}: cerradas {len(v)} | rugs {sum(f['motivo'] == 'rug' for f in xs)} | +{gg:.2f} / {pp:.2f} | neto {gg + pp:+.2f} | sin top3 {sum(sorted(v)[:-3]) if len(v) > 3 else 0:+.2f}\n"
    txt += "FILTRO ANTI-RUG (desde 1-ene; la regla solo entra si pasa; las rechazadas se siguen en sombra para medir lo evitado):\n"
    txt += _l(" pasa (regla con filtro)", [f for f in _fr if f["filtro_rug"] == "pasa"])
    for m in sorted({f["filtro_rug"] for f in _fr} - {"pasa"}): txt += _l(f" rechazada {m}", [f for f in _fr if f["filtro_rug"] == m])
open(RES, "w").write(txt); print(txt)
if n_logs == 0: raise SystemExit("rh_min1: 0 eventos leídos de la cadena")
