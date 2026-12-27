"""Ráfaga de buenos traders en Robinhood sobre el grabador en vivo (evm_min, 8-27 dic). Misma regla que la prueba 180 d (27-dic 21:00 UTC),
fijada antes: billetera BUENA = >=3 tokens previos resueltos (compra+24 h antes de ahora) y >=50 % llegaron a x2 antes de -50 % en 24 h.
Señal: 2.ª billetera buena distinta comprando el mismo token dentro de 10 min. Entrada: precio de la 1.ª operación >=60 s después.
Salida TP x2 / piso -50 % / 24 h sobre precios de las operaciones grabadas; costo 2 %. Si no hay operaciones grabadas después: 'sin datos' (aparte).
Días nunca vistos por el estudio 180 d: 22-27 dic (criterio: neto>0 y sin top3>0). 8-21 dic se informa aparte (solapa con 180 d).
Salida datos/estudios/fran23/rh_rafaga_evm*"""
import glob, gzip, json, os, bisect, collections, datetime as dt
RAMA = os.environ.get("RAMA", "/tmp/rama_evm"); SAL = "datos/estudios/fran23"
def tsf(s): return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
T = {}
for f in sorted(glob.glob(f"{RAMA}/evm_min/*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            if '"robinhood"' not in l or '"billetera"' not in l: continue
            try:
                d = json.loads(l); p = float(d.get("precio_usd") or 0)
                if p > 0: T[d["id"]] = (tsf(d["t"]), d["token"].lower(), d["billetera"].lower(), d["tipo"], p)
            except Exception: pass
    except Exception as e: print("err", f, e)
T = sorted(T.values()); print("trades RH", len(T))
PX = collections.defaultdict(list)
for t, tok, w, ty, p in T: PX[tok].append((t, p))
def res(tok, t0):
    L = PX[tok]; ks = [x[0] for x in L]; i = bisect.bisect_left(ks, t0)
    if i >= len(L): return None, "sin datos"
    p0 = L[i][1]; te = L[i][0]
    for t, p in L[i+1:]:
        if t > te + 86400: return 20 * p / p0 * 0.98 - 20, "24h"
        if p >= 2 * p0: return 20 * 2 * 0.98 - 20, "tp"
        if p <= 0.5 * p0: return 20 * 0.5 * 0.98 - 20, "piso"
    if L[-1][0] < te + 86400:
        return (None, "sin datos") if len(L) - i < 2 else (20 * L[-1][1] / p0 * 0.98 - 20, "ultimo")
    return 20 * L[-1][1] / p0 * 0.98 - 20, "24h"
primera = {}
for t, tok, w, ty, p in T:
    if ty == "buy" and (w, tok) not in primera: primera[(w, tok)] = t
hist = collections.defaultdict(list)
for (w, tok), t in primera.items():
    r, m = res(tok, t)
    if r is not None: hist[w].append((t + 86400, r > 0))
GRADO = collections.defaultdict(list)  # billetera -> tiempos de 1.ª compra por token
for (w, tok), t in primera.items(): GRADO[w].append(t)
for w in GRADO: GRADO[w].sort()
def granja(w, t):  # v2 (27-dic 21:40 UTC, fijado antes de medir v2): billetera en >=30 tokens distintos en los 14 días previos = granja (definición granja4)
    L = GRADO[w]; return bisect.bisect_left(L, t) - bisect.bisect_left(L, t - 14 * 86400) >= 30
TOKG = collections.defaultdict(set)
for (w, tok), t in primera.items():
    if granja(w, t): TOKG[tok].add(w)
def buena(w, t):
    if granja(w, t): return False
    h = [g for tr, g in hist[w] if tr < t]; return len(h) >= 3 and sum(h) >= 0.5 * len(h)
vis = collections.defaultdict(list); sen = []; hecho = set()
for (w, tok), t in sorted(primera.items(), key=lambda x: x[1]):
    if tok in hecho or not buena(w, t): continue
    if os.environ.get("SIN_TOK_GRANJA", "1") == "1" and TOKG.get(tok): continue   # token donde compró alguna billetera granja: fuera
    if any(w2 != w and t - t2 <= 600 for t2, w2 in vis[tok]):
        hecho.add(tok); r, m = res(tok, t + 60); sen.append(dict(t=t, tok=tok, w=w, usd=r, motivo=m))
    vis[tok].append((t, w))
L = []
def p(s): L.append(s); print(s)
def rep(nom, X):
    u = [x["usd"] for x in X if x["usd"] is not None]; sd = sum(1 for x in X if x["usd"] is None)
    D = collections.defaultdict(float)
    for x in X:
        if x["usd"] is not None: D[dt.datetime.utcfromtimestamp(x["t"]).strftime("%m-%d")] += x["usd"]
    p(f"{nom}: n {len(u)} (+{sd} sin datos) | ganan {sum(1 for x in u if x>0)} | ganancias {sum(x for x in u if x>0):+.1f} / pérdidas {sum(x for x in u if x<=0):+.1f} | neto {sum(u):+.1f} | sin top3 {sum(sorted(u)[:-3]):+.1f}")
    p("   por día: " + " | ".join(f"{k} {v:+.0f}" for k, v in sorted(D.items())))
    return sum(u), sum(sorted(u)[:-3]), len(u)
p("Ráfaga RH sobre grabador en vivo (evm_min) | v2 SIN GRANJA: fuera billeteras con >=30 tokens en 14 d y tokens donde compraron | 20 USD, costo 2 %")
p("v1 (con granja) dio 22-27 dic n1.567 89 % +22.106: era la granja (billetera 0x7ae8 en 2.578 señales)")
corte = dt.datetime(2026, 12, 22, tzinfo=dt.timezone.utc).timestamp()
rep("8-21 dic (solapa con 180 d)", [x for x in sen if x["t"] < corte])
n, s3, k = rep("22-27 dic (nunca vistos)", [x for x in sen if x["t"] >= corte])
p(f"CRITERIO 22-27 dic: neto>0 y sin top3>0 -> {'SÍ (seguir en vivo)' if k and n>0 and s3>0 else 'NO'}")
os.makedirs(SAL, exist_ok=True)
json.dump(sen, open(f"{SAL}/rh_rafaga_evm.json", "w")); open(f"{SAL}/rh_rafaga_evm_resumen.txt", "w").write("\n".join(L) + "\n")
