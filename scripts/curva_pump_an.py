"""Estudio aprobado 'velocidad de la curva de pump.fun' (3-dic). Paper, solo lectura: nunca opera, no toca billeteras.
¿La VELOCIDAD de un token pump.fun en sus primeros minutos (antes de que el escáner lo vea, salta <10 min)
separa a los que luego hacen x2 / 250k / 1M de los que mueren?

Uso:
  python3 scripts/curva_pump_an.py muestra   # elige muestra (≤400 tokens pump vistos con edad_h<2: mitad x2 conocido, mitad azar)
  python3 scripts/curva_pump_an.py bajar     # GT: pools + velas 1 min de la curva (pump-fun) y de pumpswap; reanudable; tope SEGUNDOS
  python3 scripts/curva_pump_an.py           # análisis -> datos/estudios/integral/curva_pump_3dic.txt
Fuentes: datos/universo_escaneos.tsv, DexScreener (fdv actual, para estratificar), GeckoTerminal público (sin clave),
datos/ath_cache.json y velas15 del universo (extienden el horizonte a 72 h con velas 15 min). Sin Helius.
"""
import calendar, hashlib, csv, json, os, sys, time, gzip, glob, random, ast, urllib.request, urllib.error, statistics

DIR = "datos/estudios/integral"
MUESTRA = f"{DIR}/curva_pump_muestra.json"
VELAS = f"{DIR}/curva_pump_velas.jsonl.gz"
OUT = f"{DIR}/curva_pump_3dic.txt"
SUP = 1e9                      # supply fija de pump.fun -> MC = precio * 1e9
DECIS = [5, 10, 15, 30]        # minutos de edad del pool (desde creación de la curva)
H72 = 72 * 3600
COSTO = 0.06; MONTO = 20.0


def fnum(x):
    try: return float(x)
    except (TypeError, ValueError): return None


def primeros():
    first = {}
    for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
        if r["token"]: first.setdefault(r["token"], r)
    return first


def get(u, tries=6):
    for i in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(6 * (i + 1) if e.code == 429 else 4)
        except Exception:
            time.sleep(4)
    return None


def leer_gz(patron):
    out = {}
    for fn in sorted(glob.glob(patron)):
        try:
            for l in gzip.open(fn, "rt"):
                try: d = json.loads(l)
                except ValueError: continue
                out[d["tok"]] = d
        except (EOFError, OSError):
            pass
    return out


def v15_de(d):
    v = d.get("v")
    if isinstance(v, str):
        try: v = json.loads(v)
        except ValueError: v = []
    return sorted(v or [])


# ---------------------------------------------------------------- muestra
def muestra():
    first = primeros()
    young = [t for t, r in first.items() if r["cadena"] == "solana" and t.endswith("pump")
             and fnum(r["edad_h"]) is not None and fnum(r["edad_h"]) < 2 and (fnum(r["mc"]) or 0) > 0]
    x2 = set()
    v15 = leer_gz("datos/estudios/universo/velas15_*.jsonl.gz")
    for t in young:
        if t in v15:
            v = v15_de(v15[t])
            if v and max(c[4] for c in v) * SUP >= 2 * fnum(first[t]["mc"]): x2.add(t)
    try:
        ath = json.load(open("datos/ath_cache.json"))
        for t, a in ath.items():
            a = ast.literal_eval(a) if isinstance(a, str) else a
            if t in first and t in young and a.get("ath") and a["ath"] * SUP >= 2 * fnum(first[t]["mc"]): x2.add(t)
    except Exception:
        pass
    # DexScreener: fdv actual >= 2x MC al verlo => hizo x2 (cota inferior). 30 por llamada.
    for i in range(0, len(young), 30):
        lote = young[i:i + 30]
        d = get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(lote), tries=3) or []
        for p in d:
            a = (p.get("baseToken") or {}).get("address")
            if a in lote and (p.get("fdv") or 0) >= 2 * fnum(first[a]["mc"]): x2.add(a)
        time.sleep(0.25)
    rnd = random.Random(7)
    lx2 = sorted(x2); rnd.shuffle(lx2); lx2 = lx2[:200]
    resto = sorted(set(young) - set(lx2)); rnd.shuffle(resto); laz = resto[:400 - len(lx2)]
    orden = []
    for i in range(max(len(lx2), len(laz))):   # intercalado: si la bajada se corta, queda balanceada
        if i < len(lx2): orden.append((lx2[i], "x2"))
        if i < len(laz): orden.append((laz[i], "azar"))
    json.dump({"young": len(young), "x2_conocidos": len(x2), "orden": orden}, open(MUESTRA, "w"))
    print("jóvenes pump", len(young), "x2 conocidos", len(x2), "muestra", len(orden))


# ---------------------------------------------------------------- bajar
def bajar_lento():
    fin = time.time() + int(os.environ.get("SEGUNDOS", 2050))
    m = json.load(open(MUESTRA)); hecho = set(leer_gz(VELAS))
    f = gzip.open(VELAS, "at"); n = 0
    for t, grupo in m["orden"]:
        if t in hecho: continue
        if time.time() > fin: break
        d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{t}/pools?page=1"); time.sleep(2.1)
        pools = {}
        for p in (d or {}).get("data", []):
            a = p.get("attributes") or {}; dex = ((p.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id")
            cr = a.get("pool_created_at")
            if not cr: continue
            cr = calendar.timegm(time.strptime(cr, "%Y-%m-%dT%H:%M:%SZ"))
            if dex in ("pump-fun", "pumpfun") and ("curva" not in pools or cr < pools["curva"][1]): pools["curva"] = (a["address"], cr)
            elif dex == "pumpswap" and ("swap" not in pools or cr < pools["swap"][1]): pools["swap"] = (a["address"], cr)
        rec = {"tok": t, "grupo": grupo, "pools": pools, "curva": [], "swap": []}
        for k in ("curva", "swap"):
            if k in pools:
                addr, cr = pools[k]
                dd = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{addr}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={cr + 1000 * 60}")
                time.sleep(2.1)
                if dd: rec[k] = sorted(dd["data"]["attributes"]["ohlcv_list"])
        f.write(json.dumps(rec) + "\n"); f.flush(); n += 1
    f.close(); print("nuevos", n, "total", len(hecho) + n, "de", len(m["orden"]))


# --- dirección de la curva pump.fun (PDA ["bonding-curve", mint]) sin llamar a la API: ahorra una llamada GT por token
A='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
def b58d(s):
    n=0
    for ch in s: n=n*58+A.index(ch)
    b=n.to_bytes(32,'big'); return b
def b58e(b):
    n=int.from_bytes(b,'big'); s=''
    while n: n,r=divmod(n,58); s=A[r]+s
    return '1'*(len(b)-len(b.lstrip(b'\0')))+s
P=2**255-19; D=(-121665*pow(121666,P-2,P))%P
def on_curve(b):
    y=int.from_bytes(b,'little')&((1<<255)-1)
    if y>=P: return False
    u=(y*y-1)%P; v=(D*y*y+1)%P
    x2=u*pow(v,P-2,P)%P
    return x2==0 or pow(x2,(P-1)//2,P)==1
PROG=b58d('6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P')
def pda_curva(mint):
    m=b58d(mint)
    for bump in range(255,-1,-1):
        h=hashlib.sha256(b'bonding-curve'+m+bytes([bump])+PROG+b'ProgramDerivedAddress').digest()
        if not on_curve(h): return b58e(h)


def bajar():
    """Versión rápida: curva = PDA (sin llamada), pumpswap por DexScreener (30 por llamada); GT solo para velas."""
    fin = time.time() + int(os.environ.get("SEGUNDOS", 2050))
    first = primeros(); m = json.load(open(MUESTRA)); hecho = set(leer_gz(VELAS))
    pend = [(t, g) for t, g in m["orden"] if t not in hecho]
    swap = {}
    for i in range(0, len(pend), 30):
        lote = [t for t, _ in pend[i:i + 30]]
        for p in get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(lote), tries=3) or []:
            a = (p.get("baseToken") or {}).get("address")
            if a in lote and p.get("dexId") == "pumpswap" and p.get("pairCreatedAt"):
                cr = int(p["pairCreatedAt"] / 1000)
                if a not in swap or cr < swap[a][1]: swap[a] = (p["pairAddress"], cr)
        time.sleep(0.5)
    f = gzip.open(VELAS, "at"); n = 0
    for t, grupo in pend:
        if time.time() > fin: break
        r = first[t]; est = int(int(r["ts"]) - float(r["edad_h"]) * 3600 - 600)
        pools = {"curva": (pda_curva(t), None)}
        if t in swap: pools["swap"] = swap[t]
        rec = {"tok": t, "grupo": grupo, "pools": pools, "curva": [], "swap": [], "t0_estimado": True}
        for k in ("curva", "swap"):
            if k in pools:
                addr, cr = pools[k]
                dd = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{addr}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={(cr or est) + 1000 * 60}")
                time.sleep(2.1)
                if dd: rec[k] = sorted(dd["data"]["attributes"]["ohlcv_list"])
        if rec["curva"]: pools["curva"] = (pools["curva"][0], rec["curva"][0][0])   # t0 = primera vela de la curva
        f.write(json.dumps(rec) + "\n"); f.flush(); n += 1
    f.close(); print("nuevos", n, "total", len(hecho) + n, "de", len(m["orden"]))


# ---------------------------------------------------------------- análisis
def serie(rec, v15):
    """Velas 1 min: curva hasta que nace pumpswap, luego pumpswap. Devuelve (t0, velas1m, velas15 extra)."""
    p = rec["pools"]
    if "curva" not in p or not rec["curva"]: return None
    t0 = p["curva"][1]
    ts_swap = p["swap"][1] if "swap" in p and rec["swap"] else None
    v = [c for c in rec["curva"] if ts_swap is None or c[0] < ts_swap - ts_swap % 60]
    if ts_swap: v += rec["swap"]
    v = sorted({c[0]: c for c in v if c[0] >= t0 - 60 and c[4] > 0}.values())
    ext = []
    if rec["tok"] in v15 and v:
        last = v[-1][0]
        ext = [c for c in v15_de(v15[rec["tok"]]) if c[0] > last and c[0] <= t0 + H72 and c[4] > 0]
    return t0, v, ext


def feats(t0, v, D):
    lim = t0 + D * 60
    pre = [c for c in v if c[0] + 60 <= lim]          # velas ya cerradas a la hora de decisión
    if not pre: return None
    cl = [c[4] * SUP for c in pre]
    conv = [c for c in pre if c[5] > 0]
    def t_a(nivel):
        for c in pre:
            if c[4] * SUP >= nivel: return (c[0] + 60 - t0) / 60
        return D + 999                               # no llegó todavía (lento)
    pk = 0; dd = 0
    for x in cl:
        pk = max(pk, x); dd = min(dd, x / pk - 1)
    return {"mc": cl[-1], "mcmax": max(cl), "vol": sum(c[5] for c in pre), "nvel": len(conv),
            "t30k": t_a(30000), "t50k": t_a(50000),
            "verdes": 100 * sum(c[4] > c[1] for c in conv) / len(conv) if conv else 0, "dd": 100 * dd}


def resultado(t0, v, ext, D):
    lim = t0 + D * 60
    pre = [c for c in v if c[0] + 60 <= lim]; post = [c for c in v if c[0] + 60 > lim and c[0] <= t0 + H72] + ext
    p = pre[-1][4]; x2 = False
    for c in post:
        if c[4] >= 2 * p: x2 = True; break
        if c[4] <= 0.5 * p: break
    mx = max([c[4] for c in post] or [p]) * SUP
    if mx / (p * SUP) > 200: return None             # dato absurdo: múltiplo máx >200 desde la decisión
    cob = ((post[-1][0] - t0) / 3600) if post else D / 60
    return {"x2": x2, "b250": mx >= 250000, "b1m": mx >= 1e6, "cob_h": cob}


def simular(t0, v, ext, D, modo):
    lim = t0 + D * 60
    post = [c for c in v if c[0] >= lim and c[0] <= t0 + H72]
    pre = [c for c in v if c[0] < lim]
    if post and post[0][0] == lim:
        ent = post[0][4]; resto = post[1:] + ext      # cierre del minuto decisión+1
    elif pre:
        ent = pre[-1][4]; resto = post + ext          # sin operaciones ese minuto: precio sin cambio
    else:
        return None
    if modo == "trail30":
        pk = ent
        for c in resto:
            nivel = 0.7 * pk
            if c[3] <= nivel: return min(c[1], c[4], nivel) / ent
            pk = max(pk, c[4])
        return (resto[-1][4] if resto else ent) / ent
    for i, c in enumerate(resto):                     # TP x2 / SL -50 % por cierre, vende a la apertura siguiente
        if c[4] >= 2 * ent or c[4] <= 0.5 * ent:
            return (resto[i + 1][1] if i + 1 < len(resto) else c[4]) / ent
    return (resto[-1][4] if resto else ent) / ent


def analizar():
    first = primeros(); v15 = leer_gz("datos/estudios/universo/velas15_*.jsonl.gz")
    recs = leer_gz(VELAS); m = json.load(open(MUESTRA)) if os.path.exists(MUESTRA) else {}
    toks = []; excl = []; sinc = 0
    for t, rec in recs.items():
        s = serie(rec, v15)
        if not s or len(s[1]) < 2: sinc += 1; continue
        t0, v, ext = s
        allc = v + ext
        if any(allc[i][4] > 10 * allc[i - 1][4] and allc[i + 1][4] < 0.2 * allc[i][4] for i in range(1, len(allc) - 1)):
            excl.append(first.get(t, {}).get("sym", t[:6])); continue
        toks.append(dict(tok=t, sym=first[t]["sym"], ts=int(first[t]["ts"]), grupo=rec["grupo"], t0=t0, v=v, ext=ext,
                         edad_vista=(int(first[t]["ts"]) - t0) / 60))
    toks.sort(key=lambda r: r["ts"]); mitad = len(toks) // 2
    for i, r in enumerate(toks): r["mitad"] = 1 if i < mitad else 2
    corte = toks[mitad]["ts"] if toks else 0
    L = []; P = lambda s="": L.append(s)
    P("ESTUDIO 'velocidad de la curva de pump.fun' (3-dic) — paper, solo lectura. Script: scripts/curva_pump_an.py")
    P(f"Muestra: tokens pump.fun vistos por el escáner con edad_h<2 (universo {m.get('young','?')} jóvenes; x2 conocidos {m.get('x2_conocidos','?')}).")
    P(f"  Elegidos {len(m.get('orden', []))} (mitad 'x2' conocido, mitad 'azar'); bajados {len(recs)}; sin velas de curva {sinc}; excluidos por dato absurdo {len(excl)} {excl[:8]}")
    P(f"  Usables {len(toks)}: x2 {sum(r['grupo']=='x2' for r in toks)} | azar {sum(r['grupo']=='azar' for r in toks)}. OJO: la muestra está ENRIQUECIDA en x2; las tasas absolutas no son las del universo,")
    P("  lo que vale es la diferencia entre terciles (y se repite solo con 'azar').")
    P(f"  Mitad 1 (umbrales) hasta {time.strftime('%d-%b %H:%M', time.gmtime(corte))} UTC; mitad 2 = fuera de muestra. Velas 1 min GT (curva pump-fun + pumpswap, ~16 h), extendidas con velas 15 min hasta 72 h si había.")
    ev = [r["edad_vista"] for r in toks]
    if ev: P(f"  Edad del token al verlo el escáner (min desde creación de la curva): mediana {statistics.median(ev):.1f}, p25 {sorted(ev)[len(ev)//4]:.1f}, p75 {sorted(ev)[3*len(ev)//4]:.1f}")
    cob = [x["cob_h"] for x in (resultado(r["t0"], r["v"], r["ext"], 30) for r in toks if feats(r["t0"], r["v"], 30)) if x]
    if cob: P(f"  Cobertura de datos tras la creación (h): mediana {statistics.median(cob):.1f}; ≥72 h: {sum(c >= 71 for c in cob)} de {len(cob)}")
    P("\nResultado (después de la hora de decisión, por CIERRE): x2 = toca 2x el cierre de decisión antes de −50 %; 250k/1M = MC máx (cierre) en 72 h o datos disponibles.")
    P("Features (solo velas ya cerradas a la edad D): mc = MC al cierre; vol = USD; nvel = velas con volumen; t30k/t50k = min hasta 1er cierre ≥30k/50k (no llegó = 'lento');")
    P("  verdes = % velas verdes; dd = peor caída desde máximo hasta ahora (%). Umbrales = terciles de la MITAD 1. Tabla = MITAD 2 (fuera de muestra). 'pista débil' si n<30.")
    nabs = {}
    feat_names = ["mc", "vol", "nvel", "t30k", "t50k", "verdes", "dd"]
    for r in toks:
        r["F"] = {D: feats(r["t0"], r["v"], D) for D in DECIS}
        r["R"] = {D: (resultado(r["t0"], r["v"], r["ext"], D) if r["F"][D] else None) for D in DECIS}
        for D in DECIS:
            if r["F"][D] and r["R"][D] is None: r["F"][D] = None; nabs[D] = nabs.get(D, 0) + 1
    def tasa(g, k):
        return f"{sum(r['R'][D][k] for r in g):3d} ({100*sum(r['R'][D][k] for r in g)/len(g):5.1f} %)" if g else "  -        "
    candidatos = []
    for D in DECIS:
        P(f"\n=== Decisión a los {D} min de edad del pool ===")
        h1 = [r for r in toks if r["mitad"] == 1 and r["F"][D]]; h2 = [r for r in toks if r["mitad"] == 2 and r["F"][D]]
        P(f"  con datos a {D} min: mitad1 {len(h1)} | mitad2 {len(h2)}")
        if nabs.get(D): P(f"  excluidos a {D} min por múltiplo >200 desde la decisión: {nabs[D]}")
        P("  BASE sin filtro mitad2:  n %3d | x2 %s | 250k %s | 1M %s" % (len(h2), tasa(h2, "x2"), tasa(h2, "b250"), tasa(h2, "b1m")))
        for fn in feat_names:
            vals = sorted(r["F"][D][fn] for r in h1)
            if len(vals) < 9: continue
            q1, q2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]
            noms = ["T1 bajo", "T2 medio", "T3 alto"]
            if fn in ("t30k", "t50k"):            # casi nadie llega en D min: llegó / no llegó
                q1 = q2 = D + 500; noms = ["llegó", None, "no llegó"]
            elif q1 == q2:                         # terciles degenerados: corte en dos
                if not any(x < q1 for x in vals):
                    mayores = [x for x in vals if x > q1]
                    if not mayores: P(f"  {fn:6s}: sin variación"); continue
                    q1 = mayores[0]
                q2 = q1; noms = [f"<{q1:.4g}", None, f"≥{q1:.4g}"]
            def ter(r): x = r["F"][D][fn]; return 0 if x < q1 else (1 if x < q2 else 2)
            P(f"  {fn:6s} umbrales mitad1: <{q1:.4g} | {q1:.4g}-{q2:.4g} | ≥{q2:.4g}")
            for k, nom in enumerate(noms):
                if nom is None: continue
                g2 = [r for r in h2 if ter(r) == k]; g1 = [r for r in h1 if ter(r) == k]; ga = [r for r in g2 if r["grupo"] == "azar"]
                deb = " pista débil" if len(g2) < 30 else ""
                P(f"     {nom:8s} OOS n {len(g2):3d} | x2 {tasa(g2,'x2')} | 250k {tasa(g2,'b250')} | 1M {tasa(g2,'b1m')} | solo azar n {len(ga):3d} x2 {tasa(ga,'x2')} 250k {tasa(ga,'b250')}{deb}  [mitad1 n {len(g1)} x2 {tasa(g1,'x2')}]")
                if len(g1) >= 30 and h1:
                    b1 = sum(r["R"][D]["x2"] for r in h1) / len(h1)
                    l1 = sum(r["R"][D]["x2"] for r in g1) / len(g1) - b1
                    candidatos.append((l1, D, fn, k, q1, q2))
    # mejores 1-2 condiciones elegidas por la MITAD 1 (no por la 2)
    candidatos.sort(reverse=True); elegidas = []
    for c in candidatos:
        if len(elegidas) == 2: break
        if all(c[2] != e[2] for e in elegidas): elegidas.append(c)
    P("\n=== CAPTURA (20 USD, 6 % costos; compra al cierre del minuto decisión+1; m1 = mitad 1, m2 = mitad 2 fuera de muestra) ===")
    P("  Condiciones elegidas por mayor mejora de x2 en la MITAD 1 (n≥30), no mirando la mitad 2.")
    P("  ¡OJO! El grupo 'x2' se eligió sabiendo que hizo x2 (sesgo de mirar atrás): 'total' está inflado. La cifra honesta es 'solo azar'.")
    P("  t0 = creación de la curva (GT) o, si no, primera vela de la curva (estimado).")
    def capt(g, modo, D):
        o = []
        for r in g:
            mlt = simular(r["t0"], r["v"], r["ext"], D, modo)
            if mlt is not None: o.append((MONTO * mlt * (1 - COSTO) - MONTO, r["mitad"], r["grupo"]))
        if not o: return "sin datos"
        us = sorted(x[0] for x in o); tot = sum(us)
        return (f"n {len(o):3d} | total {tot:+8.1f} | sin top3 {sum(us[:-3]):+8.1f} | m1 {sum(x[0] for x in o if x[1]==1):+8.1f} m2 {sum(x[0] for x in o if x[1]==2):+8.1f}"
                f" | gana {100*sum(x>0 for x in us)/len(us):3.0f} % | solo azar {sum(x[0] for x in o if x[2]=='azar'):+8.1f}")
    for l1, D, fn, k, q1, q2 in elegidas:
        cond = (lambda r, fn=fn, k=k, q1=q1, q2=q2, D=D: r["F"][D] and (0 if r["F"][D][fn] < q1 else 1 if r["F"][D][fn] < q2 else 2) == k)
        g = [r for r in toks if cond(r)]
        P(f"  Condición: {fn} grupo {['T1 bajo/llegó','T2 medio','T3 alto/no llegó'][k]} a {D} min (umbrales {q1:.4g}/{q2:.4g}; mejora x2 mitad1 {100*l1:+.1f} pp)")
        for modo in ("trail30", "tpsl"):
            P(f"     {modo:7s} {capt(g, modo, D)}")
        base = [r for r in toks if r["F"][D]]
        for modo in ("trail30", "tpsl"):
            P(f"     BASE sin filtro {D} min {modo:7s} {capt(base, modo, D)}")
    P("\n  trail30: sale cuando el mínimo toca 70 % del máximo cierre previo, al min(apertura, cierre, nivel) de esa vela. tpsl: x2 / −50 % por cierre, vende a la apertura siguiente.")
    P("  Ojo: comprar a los 5-30 min de edad exige ver el token ANTES que el escáner actual (que salta <10 min); es una pregunta de velocidad, no una regla lista.")
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "an"
    {"muestra": muestra, "bajar": bajar, "bajar_lento": bajar_lento}.get(a, analizar)()
