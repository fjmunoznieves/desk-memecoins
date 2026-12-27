"""Anillo de rug (idea sherwood-labs/robinhood-sniper-bot, GitHub ronda 8), fijado ANTES de medir (27-dic 22:40 UTC), sobre grabador evm_min.
t0 = 1.ª operación grabada del token; tempranos = billeteras que compran en [t0, t0+30 s]; MUERTO = precio <= 0,2 x precio inicial dentro de la 1.ª hora.
MARCA: algún temprano ya fue temprano en >=2 tokens anteriores cuyo resultado ya se conocía (t0 + 1 h < t0 actual) y >=30 % de esos murieron.
Mide: % muertos marcados vs no marcados; ganancia entrando a t0+60 s (TP x2 / piso -50 % / 24 h, costo 2 %), marcados vs no; y como FILTRO de la ráfaga
(datos/estudios/fran23/rh_rafaga_evm{SUF}.json): neto con y sin los tokens marcados. Periodos 8-21 y 22-27 dic. Cadena por CADENA (robinhood / bsc)."""
import glob, gzip, json, os, bisect, collections, datetime as dt
CADENA = os.environ.get("CADENA", "robinhood"); SUF = "" if CADENA == "robinhood" else "_" + CADENA
RAMA = os.environ.get("RAMA", "/tmp/rama_evm"); SAL = "datos/estudios/fran23"
def tsf(s): return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
T = {}
for f in sorted(glob.glob(f"{RAMA}/evm_min/*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            if f'"{CADENA}"' not in l or '"billetera"' not in l: continue
            try:
                d = json.loads(l); p = float(d.get("precio_usd") or 0)
                if p > 0: T[d["id"]] = (tsf(d["t"]), d["token"].lower(), d["billetera"].lower(), d["tipo"], p)
            except Exception: pass
    except Exception as e: print("err", f, e)
T = sorted(T.values()); print("trades", CADENA, len(T))
PX = collections.defaultdict(list); E = collections.defaultdict(set)
for t, tok, w, ty, p in T: PX[tok].append((t, p))
t0 = {tok: L[0][0] for tok, L in PX.items()}
for t, tok, w, ty, p in T:
    if ty == "buy" and t <= t0[tok] + 30: E[tok].add(w)
muerto = {tok: any(p <= 0.2 * L[0][1] for t, p in L if t <= L[0][0] + 3600) for tok, L in PX.items()}
def res(tok, te):
    L = PX[tok]; ks = [x[0] for x in L]; i = bisect.bisect_left(ks, te)
    if i >= len(L): return None
    p0 = L[i][1]; tt = L[i][0]
    for t, p in L[i+1:]:
        if t > tt + 86400: return 20 * p / p0 * 0.98 - 20
        if p >= 2 * p0: return 20 * 2 * 0.98 - 20
        if p <= 0.5 * p0: return 20 * 0.5 * 0.98 - 20
    return 20 * L[-1][1] / p0 * 0.98 - 20
hist = collections.defaultdict(list)   # billetera -> [(t0 token, muerto)]
marca = {}
for tok in sorted(t0, key=t0.get):
    tt = t0[tok]; m = False
    for w in E[tok]:
        h = [d for t, d in hist[w] if t + 3600 < tt]
        if len(h) >= 2 and sum(h) >= 0.3 * len(h): m = True; break
    marca[tok] = m
    for w in E[tok]: hist[w].append((tt, muerto[tok]))
L = []
def p(s): L.append(s); print(s)
corte = dt.datetime(2026, 12, 22, tzinfo=dt.timezone.utc).timestamp(); ini = dt.datetime(2026, 12, 8, tzinfo=dt.timezone.utc).timestamp()
p(f"Anillo de rug {CADENA} (grabador evm_min) | regla fijada antes: temprano<=30 s con >=2 tokens previos y >=30 % muertos en 1 h")
for nom, f in (("8-21 dic", lambda t: ini <= t < corte), ("22-27 dic", lambda t: t >= corte)):
    for lab, mm in (("MARCADOS", True), ("no marcados", False)):
        X = [tok for tok in t0 if f(t0[tok]) and marca[tok] == mm]
        u = [r for r in (res(tok, t0[tok] + 60) for tok in X) if r is not None]
        p(f"{nom} {lab}: tokens {len(X)} | muertos en 1 h {100*sum(muerto[x] for x in X)/max(1,len(X)):.1f} % | entrada 60 s: n{len(u)} ganan {sum(1 for x in u if x>0)} | ganancias {sum(x for x in u if x>0):+.0f} / pérdidas {sum(x for x in u if x<=0):+.0f} | neto {sum(u):+.0f} | sin top3 {sum(sorted(u)[:-3]):+.0f}")
try:
    S = json.load(open(f"{SAL}/rh_rafaga_evm{SUF}.json"))
    for nom, f in (("8-21 dic", lambda t: t < corte), ("22-27 dic", lambda t: t >= corte)):
        X = [x for x in S if f(x["t"]) and x["usd"] is not None]
        fx = [x for x in X if not marca.get(x["tok"], False)]
        s = lambda Y: f"n{len(Y)} neto {sum(x['usd'] for x in Y):+.0f} sin top3 {sum(sorted(x['usd'] for x in Y)[:-3]):+.0f}"
        p(f"RÁFAGA {nom}: sin filtro {s(X)} | con filtro anillo {s(fx)} | quitadas {len(X)-len(fx)} (neto de las quitadas {sum(x['usd'] for x in X if marca.get(x['tok'], False)):+.0f})")
except Exception as e: p(f"ráfaga: {e}")
os.makedirs(SAL, exist_ok=True)
open(f"{SAL}/anillo_evm{SUF}_resumen.txt", "w").write("\n".join(L) + "\n")
