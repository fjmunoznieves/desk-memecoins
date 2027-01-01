"""1-ene-2027 (Fran 12:12 UTC: usar los 180 días + observación, no esperar al grabador). Primeros minutos en la curva de pump.fun, leídos
de la cadena (RPC público, solo lectura, sin Helius, sin claves), para los tokens de sol_bundle_obj (150 llegaron a 300k vs 150 <100k).
Por token: todas las operaciones de la curva hasta 10 min desde la creación (máx. MAXTX tx). Salida por operación en
datos/estudios/quien/sol_pm_<shard>.jsonl: {token, t0, creador, ops:[[t_rel_s, billetera, compra(1/0), sol, tokens, mc_sol]]}.
Las variables (snipers, creador, compradores, concentración) se calculan después con scripts/sol_primeros_min_an.py. Prerregistro:
/mnt/project-files/desk/prerregistro_primeros_minutos_1ene.md"""
import json, os, time, glob, base64, struct, hashlib
src = open("scripts/sol_bundle2.py").read()
ns = {}
exec(src[:src.index("L = [l.split")], ns)
rpc, firmas_antiguas, curva = ns["rpc"], ns["firmas_antiguas"], ns["curva"]
SH = int(os.environ.get("SHARD", 0)); NSH = int(os.environ.get("NSHARD", 1))
T_INI = time.time(); DURO = float(os.environ.get("DURO", 540)); MAXTX = int(os.environ.get("MAXTX", 400)); VENT = 600
ns["T_INI"] = T_INI; ns["DURO"] = DURO
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
D_TRADE = hashlib.sha256(b"event:TradeEvent").digest()[:8]
_A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(b):
    n = int.from_bytes(b, "big"); s = ""
    while n: n, r = divmod(n, 58); s = _A[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s
def trades(logs, mint):
    out = []; pila = []
    for l in logs or []:
        if l.startswith("Program ") and " invoke [" in l: pila.append(l.split()[1]); continue
        if l.startswith("Program ") and (l.endswith(" success") or " failed" in l):
            if pila: pila.pop()
            continue
        if not l.startswith("Program data: ") or (pila and pila[-1] != PUMP): continue
        try: d = base64.b64decode(l[14:])
        except Exception: continue
        if d[:8] != D_TRADE or len(d) < 8 + 32 + 16 + 1 + 32 + 8 + 16: continue
        p = 8; m = b58(d[p:p + 32]); p += 32
        if m != mint: continue
        sol, tok = struct.unpack_from("<QQ", d, p); p += 16
        compra = d[p] == 1; p += 1
        user = b58(d[p:p + 32]); p += 32; p += 8
        vsol, vtok = struct.unpack_from("<QQ", d, p)
        mc = (vsol / 1e9) / (vtok / 1e6) * 1e9 if vtok else 0
        out.append((user, 1 if compra else 0, round(sol / 1e9, 6), round(tok / 1e6, 2), round(mc, 3)))
    return out
def tx(s):
    return rpc("getTransaction", [s, {"encoding": "json", "maxSupportedTransactionVersion": 0}], 4)
B = {}
for fn in glob.glob("datos/estudios/quien/sol_bundle_obj_*.jsonl"):
    for l in open(fn):
        j = json.loads(l)
        if "err" not in j and j.get("curva") and j.get("t0"): B[j["token"]] = j
G = {x[0]: x[3] for x in (l.split("\t") for l in open("datos/estudios/quien/obj_sol_lista.tsv").read().splitlines()[1:])}
L = sorted(B, key=lambda t: hashlib.md5(t.encode()).hexdigest())
L = [t for i, t in enumerate(L) if i % NSH == SH]
OUT = f"datos/estudios/quien/sol_pm_{SH}.jsonl"
hechos = {json.loads(l)["token"] for l in open(OUT)} if os.path.exists(OUT) else set()
f = open(OUT, "a"); n = 0
for tok in L:
    if tok in hechos: continue
    if time.time() - T_INI > DURO - 90: break
    b = B[tok]; t0 = b["t0"]
    r, p = firmas_antiguas(b["curva"], int(os.environ.get("PAGINAS_CURVA", 60)))
    if not r: f.write(json.dumps({"token": tok, "grupo": G.get(tok), "err": "sin_firmas"}) + "\n"); f.flush(); continue
    sig = [x for x in r if x.get("err") is None and (x.get("blockTime") or 0) <= t0 + VENT][:MAXTX]
    ops = []; parcial = False
    for x in sig:
        if time.time() - T_INI > DURO - 30: parcial = True; break
        t = tx(x["signature"]); time.sleep(0.15)
        if not t: continue
        for u, c, s, k, mc in trades((t.get("meta") or {}).get("logMessages"), tok):
            ops.append([(t.get("blockTime") or x.get("blockTime") or t0) - t0, u, c, s, k, mc])
    if parcial and len(ops) < 20: break   # sin tiempo: se reintenta el próximo tramo
    d = {"token": tok, "grupo": G.get(tok), "t0": t0, "creador": b.get("creador"), "bundle": b.get("bundle"), "n_sig_10min": len(sig),
         "tope_tx": len(sig) >= MAXTX, "parcial": parcial, "ops": ops}
    f.write(json.dumps(d, separators=(",", ":")) + "\n"); f.flush(); n += 1; hechos.add(tok)
    print(n, tok[:8], G.get(tok), "ops", len(ops), "sig", len(sig), flush=True)
f.close()
