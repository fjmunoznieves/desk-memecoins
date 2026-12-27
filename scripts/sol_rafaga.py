"""Ráfaga de buenos traders en SOLANA (pump.fun, grabador solana_min 4-27 dic). MISMA regla que RH/BSC, fijada antes de medir (27-dic 21:15 UTC):
billetera BUENA = >=3 tokens previos resueltos (resultado visible 24 h después de su 1.ª compra) y >=50 % llegaron a x2 antes de -50 % en 24 h.
GRANJA = billetera con >=30 tokens distintos (1.ª compra) en los 14 días previos: no cuenta como buena; token donde compró una granja: fuera (regla principal).
Señal: 2.ª billetera buena distinta comprando el mismo token dentro de 10 min. Entrada: precio de la 1.ª operación >=60 s después.
Salida TP x2 / piso -50 % / 24 h; si no hay más operaciones, último precio de la curva. Costo 2 % (y 4 % aparte: comisión pump.fun ~1,25 % por lado).
Control al azar: tokens sin granja, entrada a 60 s de su 2.º comprador; 1.000 sorteos del mismo tamaño.
Días: 8-21 dic y 22-27 dic (nunca vistos). Procesa día a día (sparse-checkout) en un solo recorrido cronológico."""
import gzip, os, subprocess, heapq, collections, random, datetime as dt
try:
    import orjson; loads = orjson.loads
except Exception:
    import json; loads = json.loads
RAMA = os.environ.get("RAMA", "/tmp/rama_solana"); SAL = "datos/estudios/fran23"
DIAS = [f"2026-12-{d:02d}" for d in range(4, 28)]
corte = dt.datetime(2026, 12, 22, tzinfo=dt.timezone.utc).timestamp()
inicio = dt.datetime(2026, 12, 8, tzinfo=dt.timezone.utc).timestamp()
UP = collections.defaultdict(list); DN = collections.defaultdict(list)   # pendientes por mint: (2p0, w, t0) / (-0.5p0, w, t0)
PEND = collections.deque()          # (t0, mint, w, p0) para cierre a 24 h
hecho_bt = set()                    # (w, mint) ya resuelto
hist = collections.defaultdict(list)  # w -> [(t0+86400, gano)]
GR = collections.defaultdict(collections.deque)  # w -> tiempos 1.ª compra en 14 d
visto = set()                       # (w, mint) 1.ª compra
ultimo = {}                         # mint -> (t, p)
TOKG = set(); vis = collections.defaultdict(list); hecho = set()
POS = collections.defaultdict(list)  # mint -> posiciones abiertas (señal o azar)
cerr = []; comp2 = collections.defaultdict(list)
def granja(w, t):
    q = GR[w]
    while q and q[0] < t - 14 * 86400: q.popleft()
    return len(q) >= 30
def buena(w, t):
    if granja(w, t): return False
    h = [g for tr, g in hist[w] if tr < t]; return len(h) >= 3 and sum(h) >= 0.5 * len(h)
def resolver(w, m, t0, gano):
    if (w, m) in hecho_bt: return
    hecho_bt.add((w, m)); hist[w].append((t0 + 86400, gano))
def cerrar(a, p, mot): a["mult"] = p / a["p0"]; a["motivo"] = mot; cerr.append(a)
def trade(t, m, w, buy, p):
    ultimo[m] = (t, p)
    u = UP.get(m)
    while u and u[0][0] <= p: x = heapq.heappop(u); resolver(x[1], m, x[2], True)
    d = DN.get(m)
    while d and -d[0][0] >= p: x = heapq.heappop(d); resolver(x[1], m, x[2], False)
    if m in POS:
        keep = []
        for a in POS[m]:
            if a.get("p0") is None:
                if t >= a["te"]: a["p0"] = p; a["t0"] = t
                keep.append(a); continue
            if t > a["t0"] + 86400: cerrar(a, p, "24h")
            elif p >= 2 * a["p0"]: cerrar(a, 2 * a["p0"], "tp")
            elif p <= 0.5 * a["p0"]: cerrar(a, p, "piso")
            else: keep.append(a)
        if keep: POS[m] = keep
        else: del POS[m]
    if not buy or (w, m) in visto: return
    visto.add((w, m)); GR[w].append(t)
    heapq.heappush(UP[m], (2 * p, w, t)); heapq.heappush(DN[m], (-0.5 * p, w, t)); PEND.append((t, m, w, p))
    if granja(w, t): TOKG.add(m)
    if len(comp2[m]) < 2:
        comp2[m].append(t)
        if len(comp2[m]) == 2 and t >= inicio: POS[m].append(dict(tipo="azar", m=m, t=t, te=t + 60, p0=None))
    if m in hecho or m in TOKG or not buena(w, t): return
    if any(w2 != w and t - t2 <= 600 for t2, w2 in vis[m]):
        hecho.add(m)
        if t >= inicio: POS[m].append(dict(tipo="senal", m=m, t=t, w=w, te=t + 60, p0=None))
    vis[m].append((t, w))
def barrer(now):
    while PEND and PEND[0][0] < now - 86400:
        t0, m, w, p0 = PEND.popleft(); lp = ultimo.get(m, (0, p0))[1]
        resolver(w, m, t0, lp / p0 * 0.98 > 1)
    for m in list(POS):
        keep = []
        for a in POS[m]:
            tl, lp = ultimo[m]
            if a.get("p0") is not None and now > a["t0"] + 86400: cerrar(a, lp, "24h_ultimo")
            elif a.get("p0") is None and now > a["te"] + 86400: a["motivo"] = "sin datos"; a["mult"] = None; cerr.append(a)
            else: keep.append(a)
        if keep: POS[m] = keep
        else: del POS[m]
    for m in [m for m, (tl, _) in ultimo.items() if tl < now - 2 * 86400]:   # memoria: mints quietos 2 días
        UP.pop(m, None); DN.pop(m, None); vis.pop(m, None)
n = 0
for dia in DIAS:
    if not os.environ.get("LOCAL"):
        subprocess.run(["git", "-C", RAMA, "sparse-checkout", "set", f"solana_min/{dia}"], check=False)
    fs = sorted(os.listdir(f"{RAMA}/solana_min/{dia}")) if os.path.isdir(f"{RAMA}/solana_min/{dia}") else []
    print(dia, len(fs), "archivos", n, flush=True)
    for f in fs:
        if not f.endswith(".jsonl.gz"): continue
        filas = []
        try:
            for l in gzip.open(f"{RAMA}/solana_min/{dia}/{f}", "rb"):
                if b'"txType":"buy"' in l: b = True
                elif b'"txType":"sell"' in l: b = False
                else: continue
                try: x = loads(l)
                except Exception: continue
                if x.get("precio") and x.get("t") and x.get("trader"): filas.append((float(x["t"]), x["mint"], x["trader"], b, float(x["precio"])))
        except Exception as e: print("error", f, e)
        filas.sort()
        for r in filas: trade(*r); n += 1
        if filas: barrer(filas[-1][0])
for m in list(POS):
    for a in POS[m]:
        if a.get("p0") is not None: cerrar(a, ultimo[m][1], "fin_ultimo")
print("operaciones", n, flush=True)
L = []
def p(s): L.append(s); print(s)
def usd(a, c): return 20 * a["mult"] * (1 - c) - 20
def rep(nom, X, c):
    u = [usd(a, c) for a in X if a["mult"] is not None]; sd = sum(1 for a in X if a["mult"] is None)
    D = collections.defaultdict(float)
    for a in X:
        if a["mult"] is not None: D[dt.datetime.utcfromtimestamp(a["t"]).strftime("%m-%d")] += usd(a, c)
    p(f"{nom}: n {len(u)} (+{sd} sin datos) | ganan {sum(1 for x in u if x>0)} | ganancias {sum(x for x in u if x>0):+.1f} / pérdidas {sum(x for x in u if x<=0):+.1f} | neto {sum(u):+.1f} | sin top3 {sum(sorted(u)[:-3]):+.1f}")
    p("   por día: " + " | ".join(f"{k} {v:+.0f}" for k, v in sorted(D.items())))
    p("   motivos: " + str(collections.Counter(a["motivo"] for a in X)))
    return u
S = [a for a in cerr if a["tipo"] == "senal"]; A = [a for a in cerr if a["tipo"] == "azar" and a["mult"] is not None]
p("Ráfaga SOLANA (pump.fun, grabador) | misma regla que RH | sin granja (>=30 tokens en 14 d) | 20 USD | entrada +60 s")
random.seed(7)
for c in (0.02, 0.04):
    p(f"--- costo {c*100:.0f} %")
    for nom, f in (("8-21 dic", lambda t: t < corte), ("22-27 dic (nunca vistos)", lambda t: t >= corte)):
        u = rep(nom, [a for a in S if f(a["t"])], c)
        B = [usd(a, c) for a in A if f(a["t"])]
        if u and len(B) >= len(u):
            sims = [sum(random.sample(B, len(u))) for _ in range(1000)]
            p(f"   AZAR: universo {len(B)} | azar mismo tamaño mediana {sorted(sims)[500]:+.0f} | sorteos >= ráfaga {sum(1 for x in sims if x >= sum(u))/10:.1f} %")
os.makedirs(SAL, exist_ok=True)
import json as js
js.dump([{k: v for k, v in a.items()} for a in S], open(f"{SAL}/sol_rafaga.json", "w"))
open(f"{SAL}/sol_rafaga_resumen.txt", "w").write("\n".join(L) + "\n")
