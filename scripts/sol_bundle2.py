"""v2b (31-dic 11:55 UTC): paginación profunda hasta 400 páginas (el ancla por tiempo no sirve: before= con firma ajena se ignora) para tokens con >25k firmas (v1 no llegaba a la creación).
Fran 31-dic: método rug-radar/trapwire en Solana con datos de cadena (RPC público, solo lectura, sin Helius, sin claves).
Por token (población W Solana 3-31 dic, sol_bundle_lista.tsv): tx de creación (firma más antigua del mint) -> creador y slot;
compradores en el slot de creación y el siguiente (bundle); billetera que fondeó a cada uno (1.a tx de la billetera si tiene <1000 firmas).
Todo es anterior a la entrada (sin mirar el futuro)."""
import json, os, time, urllib.request, collections
SH = int(os.environ.get("SHARD", 0)); NSH = int(os.environ.get("NSHARD", 1)); FIN = time.time() + int(os.environ.get("SEGUNDOS", 19000)); T_INI = time.time(); DURO = float(os.environ.get("DURO", 540 if os.environ.get("PREF") in ("sol_bundle_fran", "sol_bundle_obj") else 3200))   # v3b: el tramo del yml mata a los 600 s
RPCS = ["https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"]
SYS = "11111111111111111111111111111111"
def rpc(m, params, n=8):
    for i in range(n):
        u = RPCS[i % len(RPCS)]
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": params}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
        except Exception as e: pass
        time.sleep(2 * (i + 1))
    return None
def tx(s):
    for i in range(4):
        time.sleep(0.4 + i)
        r = rpc("getTransaction", [s, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}], 2)
        if r: return r
    return None
def t_nacimiento(tok, ts):
    lo, hi = ts - 25 * 86400, ts
    for it in range(19):
        mid = (lo + hi) / 2; a = ancla(mid)
        if not a: return None
        r = rpc("getSignaturesForAddress", [tok, {"limit": 1, "before": a}], 3)
        if r: hi = mid
        else: lo = mid
    return hi
def firmas_antiguas(cuenta, paginas, antes=None):
    ult = []
    for p in range(paginas):
        if time.time() - T_INI > DURO - 20: return (list(reversed(ult)) if ult else []), -1   # v3c: sin tiempo = como muchas_firmas
        prm = {"limit": 1000}
        if antes: prm["before"] = antes
        r = rpc("getSignaturesForAddress", [cuenta, prm]); time.sleep(0.5)
        if r is None: return None, p
        if not r: break
        ult = r; antes = r[-1]["signature"]
        if len(r) < 1000: return list(reversed(r)), p + 1
    return (list(reversed(ult)) if ult else []), -1   # -1 = no llegó al inicio

# 31-dic 16:15 UTC v3: tokens pump.fun -> firmas de la CURVA (PDA ["bonding-curve", mint]); la curva solo tiene las compras previas a la
# graduación, así que la firma más antigua (creación) aparece en pocas páginas aunque el mint tenga millones de firmas.
import hashlib
_A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58d(s):
    n = 0
    for c in s: n = n * 58 + _A.index(c)
    b = n.to_bytes((n.bit_length() + 7) // 8, "big"); return b"\0" * (len(s) - len(s.lstrip("1"))) + b
def b58e(b):
    n = int.from_bytes(b, "big"); s = ""
    while n: n, r = divmod(n, 58); s = _A[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s
_P = 2 ** 255 - 19; _D = (-121665 * pow(121666, _P - 2, _P)) % _P
def en_curva(b):
    y = int.from_bytes(b, "little") & ((1 << 255) - 1)
    if y >= _P: return False
    y2 = y * y % _P; u = (y2 - 1) % _P; v = (_D * y2 + 1) % _P
    x2 = u * pow(v, _P - 2, _P) % _P
    if x2 == 0: return True
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P: x = x * pow(2, (_P - 1) // 4, _P) % _P
    return (x * x - x2) % _P == 0
def pda(seeds, prog):
    pb = b58d(prog)
    for bump in range(255, -1, -1):
        h = hashlib.sha256(b"".join(seeds) + bytes([bump]) + pb + b"ProgramDerivedAddress").digest()
        if not en_curva(h): return b58e(h)
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
def curva(tok): return pda([b"bonding-curve", b58d(tok)], PUMP)
def firmante(t):
    ks = t["transaction"]["message"]["accountKeys"]; return ks[0]["pubkey"]
def fondeo(w):
    r, p = firmas_antiguas(w, 1)
    if r is None: return None, None
    if p == -1: return "antigua", None
    for x in r[:3]:
        t = tx(x["signature"])
        if not t: continue
        for ins in t["transaction"]["message"]["instructions"] + [i for g in (t["meta"].get("innerInstructions") or []) for i in g["instructions"]]:
            pr = ins.get("parsed")
            if isinstance(pr, dict) and pr.get("type") == "transfer" and ins.get("programId") == SYS and pr["info"].get("destination") == w:
                return pr["info"]["source"], len(r)
    return "sin_transfer", len(r)

def bloque_t(slot):
    for k in range(6):
        r = rpc("getBlockTime", [slot + k], 2)
        if r: return slot + k, r
    return None, None
CUR = None
def slot_de_tiempo(T):
    global CUR
    if CUR is None:
        s = rpc("getSlot", [{"commitment": "finalized"}]); CUR = bloque_t(s - 50)
    s, t = CUR
    for it in range(5):
        s = int(s - (t - T) / 0.4)
        s, t = bloque_t(s)
        if s is None: return None
        if abs(t - T) < 20: break
    return s
def ancla(T):
    s = slot_de_tiempo(T)
    if s is None: return None
    for k in range(10):
        b = rpc("getBlock", [s + k, {"transactionDetails": "signatures", "rewards": False, "maxSupportedTransactionVersion": 0}], 2)
        if b and b.get("signatures"): return b["signatures"][0]
    return None
def t_creacion(tok):
    try:
        q = urllib.request.Request("https://api.dexscreener.com/token-pairs/v1/solana/" + tok, headers={"User-Agent": "desk-estudio"})
        ps = json.load(urllib.request.urlopen(q, timeout=30)); time.sleep(0.4)
        ts = [p["pairCreatedAt"] / 1000 for p in ps if p.get("pairCreatedAt")]
        return min(ts) if ts else None
    except Exception: return None
L = [l.split("\t") for l in open(os.environ.get("LISTA", "datos/estudios/quien/sol_bundle_lista.tsv")).read().splitlines()[1:]]
L = [x for i, x in enumerate(L) if i % NSH == SH]
import hashlib; L.sort(key=lambda x: hashlib.md5(x[0].encode()).hexdigest())  # 31-dic 14:35: orden mezclado para cubrir aprende y prueba a la vez
OUT = f"datos/estudios/quien/{os.environ.get('PREF', 'sol_bundle2')}_{SH}.jsonl"
hechos = set()
import glob
for fv1 in glob.glob("datos/estudios/quien/sol_bundle_[0-9].jsonl") + glob.glob("datos/estudios/quien/sol_bundle2_*.jsonl") + glob.glob(f"datos/estudios/quien/{os.environ.get('PREF', 'sol_bundle2')}_*.jsonl"):
    for l in open(fv1):
        j = json.loads(l)
        if "err" not in j: hechos.add(j["token"])
        elif "t_bin" not in j and "t_ds" not in j and "ancla" not in j and "/sol_bundle2_" in fv1 and j["err"] in ("muchas_firmas", "sin_firmas") and not j["token"].endswith("pump"): hechos.add(j["token"])  # 31-dic 14:35: v2b ya probó 400 páginas, no repetir
for fv in glob.glob(f"datos/estudios/quien/{os.environ.get('PREF', 'sol_bundle2')}_*.jsonl"):   # v3: no repetir intentos ya hechos con curva (o no-pump)
    for l in open(fv):
        j = json.loads(l)
        if "curva" in j or not j["token"].endswith("pump"): hechos.add(j["token"])
if os.path.exists(OUT): hechos |= {j["token"] for j in map(json.loads, open(OUT)) if "err" not in j}
f = open(OUT, "a")
for tok, ts, real, *_ in L:
    if time.time() > FIN or time.time() - T_INI > DURO - 60: break
    if tok in hechos: continue
    d = {"token": tok, "ts": int(ts)}
    r = None; p = 0
    if tok.endswith("pump"):
        cv = curva(tok); d["curva"] = cv
        r, p = firmas_antiguas(cv, int(os.environ.get("PAGINAS_CURVA", 60)))
        if not r or p == -1: r = None; d["curva_falla"] = p
    if r is None: r, p = firmas_antiguas(tok, int(os.environ.get("PAGINAS", 400)))
    if r is None or not r: d["err"] = "sin_firmas"; f.write(json.dumps(d) + "\n"); f.flush(); continue
    d["paginas"] = p
    if p == -1: d["err"] = "muchas_firmas"; f.write(json.dumps(d) + "\n"); f.flush(); continue
    s0 = r[0]["slot"]; d["slot0"] = s0; d["t0"] = r[0].get("blockTime")
    t = None
    for x in r[:8]:
        if x["slot"] > s0 + 2: break
        t2 = tx(x["signature"]) or tx(x["signature"])
        if not t2: continue
        if t is None: t = t2; d["tx_creacion_idx"] = r.index(x)
        if PUMP in " ".join(t2["meta"].get("logMessages") or []) and "Create" in " ".join(t2["meta"].get("logMessages") or []):
            t = t2; d["tx_creacion_idx"] = r.index(x); break
    if not t: d["err"] = "sin_tx_creacion"; f.write(json.dumps(d) + "\n"); f.flush(); continue
    cre = firmante(t); d["creador"] = cre
    logs = " ".join(t["meta"].get("logMessages") or []); d["pump"] = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P" in logs
    temp = [x for x in r[1:60] if x["slot"] <= s0 + 1 and x.get("err") is None]
    d["tx_slot01"] = len(temp)
    comp = []
    for x in temp[:15]:
        if time.time() - T_INI > DURO: d["bundle_parcial"] = True; break
        tt = tx(x["signature"])
        if tt: comp.append(firmante(tt))
    if cre not in comp and any(True for _ in [0]): pass
    d["bundle"] = sorted(set(w for w in comp if w != cre)); d["dev_en_bundle"] = cre in comp
    # primeros 20 tx (cualquier slot) para tempranos
    d["tx_20_slots"] = (r[min(19, len(r) - 1)]["slot"] - s0)
    fond = {}
    for w in [cre] + d["bundle"][:7]:
        if time.time() - T_INI > DURO: d["fondeo_parcial"] = True; break   # guardar lo leído antes de que el tramo corte
        fond[w] = fondeo(w)
    d["fondeo"] = fond
    f.write(json.dumps(d) + "\n"); f.flush()
    print(len(hechos), tok[:8], "pag", p, "bundle", len(d["bundle"]), flush=True); hechos.add(tok)
f.close()
