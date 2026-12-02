# Estudio X por cuenta (Fran 2-dic 22:51 UTC): ¿desde qué momento los posts de varias cuentas con más seguidores impulsan
# el token?, ¿las cuentas que se repiten hacen subir?, ¿cuánto sube (x1, x2...) tras el post según quién publica?
# Velas 1 min (36 h desde el pool). Precio del post = cierre de la vela del minuto del post. Máximo posterior = máximo
# hasta el fin de la ventana. Incluye G (>=500k) y C (<500k) para contar también los fracasos de cada cuenta.
import gzip, json, glob, statistics as st, collections as co, datetime as dt, bisect
D = "datos/estudios/x"; PF = "/mnt/project-files/desk/estudios/x_2dic"
P = lambda s: dt.datetime.strptime(s, '%a %b %d %H:%M:%S %z %Y').timestamp()
norm = lambda t: t if t.endswith("pump") else t + "pump"
G = {norm(x["token"]) for x in json.load(open(f"{PF}/cola.json"))}
C = {norm(x["token"]) for x in json.load(open(f"{PF}/control.json"))}
V = {}
for f in glob.glob(f"{D}/velas/*.gz"):
    for l in gzip.open(f, "rt"):
        x = json.loads(l)
        if len(x["v"]) >= 5: V[x["token"]] = x["v"]
TW = {}
for f in sorted(glob.glob(f"{D}/apify*.jsonl") + glob.glob(f"{D}/twapi*.jsonl") + glob.glob(f"{D}/getx*.jsonl")):
    for l in open(f):
        x = json.loads(l)
        if x["n"] > len(TW.get(x["token"], [])): TW[x["token"]] = x["tweets"]

def precio(v, ts, s):
    j = bisect.bisect_right(ts, s) - 1
    return (v[j][4], j) if j >= 0 and s - ts[j] < 600 else (None, None)

POSTS = []   # una fila por (token, cuenta): primer post de esa cuenta en ese token
TOK = {}
for t, v in V.items():
    if t not in TW or (t not in G and t not in C): continue
    ts = [c[0] for c in v]; g = "G" if t in G else "C"
    vis = {}
    for w in sorted((w for w in TW[t] if w.get("t")), key=lambda w: P(w["t"])):
        s = P(w["t"])
        if w["h"] in vis or not (ts[0] <= s <= ts[-1]): continue
        p, j = precio(v, ts, s)
        if not p: continue
        mx = max(c[2] for c in v[j:]); 
        def ret(m):
            k = bisect.bisect_right(ts, s + m * 60) - 1
            return v[k][4] / p if k > j else None
        antes = precio(v, ts, s - 1800)[0]
        vis[w["h"]] = 1
        POSTS.append(dict(t=t, g=g, h=w["h"], seg=w.get("seg") or 0, s=s, k=len(vis), x=mx / p,
                          r30=ret(30), r60=ret(60), pre30=p / antes if antes else None))

def q(a, f=st.median): return f(a) if a else float("nan")
out = []
pr = lambda *a: out.append(" ".join(str(x) for x in a))
pr(f"Posts con precio (1 por cuenta y token): {len(POSTS)} en {len({p['t'] for p in POSTS})} tokens "
   f"(G {len({p['t'] for p in POSTS if p['g']=='G'})}, C {len({p['t'] for p in POSTS if p['g']=='C'})})")
pr("x = máximo posterior / precio al post (hasta 36 h del pool). r60 = precio 60 min después / precio al post.")

pr("\n== 1) ¿Desde qué momento? Según cuántas cuentas >=10k ya publicaron (k-ésima cuenta grande), G y C ==")
for g in "GC":
    for kk in (1, 2, 3, 5, 8, 12):
        a = []
        for t in {p["t"] for p in POSTS if p["g"] == g}:
            gr = [p for p in POSTS if p["t"] == t and p["seg"] >= 1e4]
            if len(gr) >= kk: a.append(gr[kk - 1])
        if not a: continue
        xs = [p["x"] for p in a]; r6 = [p["r60"] for p in a if p["r60"]]
        pr(f"  {g} cuenta grande n.º {kk:>2}: tokens {len(a):>3} | x mediana {q(xs):.2f} | x>=2 {100*sum(x>=2 for x in xs)/len(xs):.0f}% "
           f"| x>=5 {100*sum(x>=5 for x in xs)/len(xs):.0f}% | 60 min mediana {q(r6):.2f} | sube a 60 min {100*sum(r>1 for r in r6)/max(1,len(r6)):.0f}%")

pr("\n== 2) Por seguidores de quien publica (todas las posiciones) ==")
for g in "GC":
    for lo, hi in ((0, 1e3), (1e3, 1e4), (1e4, 1e5), (1e5, 1e6), (1e6, 1e12)):
        a = [p for p in POSTS if p["g"] == g and lo <= p["seg"] < hi]
        if len(a) < 5: continue
        xs = [p["x"] for p in a]; r6 = [p["r60"] for p in a if p["r60"]]
        pr(f"  {g} seguidores {int(lo):>8}-{int(hi) if hi<1e12 else 'más':<8}: posts {len(a):>4} | x mediana {q(xs):.2f} | x>=2 {100*sum(x>=2 for x in xs)/len(xs):.0f}% | 60 min mediana {q(r6):.2f}")

pr("\n== 3) Cuentas que se repiten (>=4 tokens con velas). Incluye G y C: cuenta sus fracasos ==")
pr("  cuenta | seguidores | tokens (G/C) | x medio | x mediana | % x>=2 | % x>=5 | x máx | 60 min mediana | posición mediana")
por = co.defaultdict(list)
for p in POSTS: por[p["h"]].append(p)
filas = []
for h, a in por.items():
    if len(a) < 4: continue
    xs = [p["x"] for p in a]; r6 = [p["r60"] for p in a if p["r60"]]
    filas.append((q(xs), h, max(p["seg"] for p in a), sum(p["g"]=="G" for p in a), sum(p["g"]=="C" for p in a), st.mean(xs),
                  100*sum(x>=2 for x in xs)/len(xs), 100*sum(x>=5 for x in xs)/len(xs), max(xs), q(r6), q([p["k"] for p in a])))
filas.sort(reverse=True)
for f in filas:
    pr(f"  @{f[1]} | {f[2]:,} | {f[3]+f[4]} ({f[3]}/{f[4]}) | {f[5]:.1f} | {f[0]:.2f} | {f[6]:.0f}% | {f[7]:.0f}% | {f[8]:.1f} | {f[9]:.2f} | {f[10]:.0f}")
pr(f"  Base (todos los posts): x mediana {q([p['x'] for p in POSTS]):.2f}, % x>=2 {100*sum(p['x']>=2 for p in POSTS)/len(POSTS):.0f}%")

pr("\n== 4) ¿Impulsa o llega tarde? Precio 30 min antes del post vs 60 min después (cuentas >=10k) ==")
for g in "GC":
    a = [p for p in POSTS if p["g"] == g and p["seg"] >= 1e4 and p["pre30"] and p["r60"]]
    if a: pr(f"  {g}: n {len(a)} | ya había subido 30 min antes (mediana) x{q([p['pre30'] for p in a]):.2f} | 60 min después x{q([p['r60'] for p in a]):.2f}")

pr("\n== 5) Mitades (por fecha del pool) para las cuentas repetidas con x mediana >= 2 ==")
med = sorted(p["s"] for p in POSTS)[len(POSTS)//2]
for f in filas:
    if f[0] < 2: continue
    a = por[f[1]]; m1 = [p["x"] for p in a if p["s"] < med]; m2 = [p["x"] for p in a if p["s"] >= med]
    pr(f"  @{f[1]}: mitad1 n {len(m1)} x mediana {q(m1):.2f} | mitad2 n {len(m2)} x mediana {q(m2):.2f}")
print("\n".join(out)); open(f"{D}/cuentas_resultado_2dic.txt", "w").write("\n".join(out) + "\n")

# == 6) Corrección por muestra: la muestra tiene casi todos los grandes (G) y solo ~1 de cada 9,4 chicos (C).
# Para que una cuenta no parezca mejor de lo que es, cada post en un C pesa 9,4 (peso de x_sim.py, misma ventana).
W_C = 9.39
out2 = ["\n== 6) Cuentas con >=10 tokens, ponderado a la población (cada post en C pesa 9,4) =="]
out2.append("  cuenta | seguidores | tokens G/C | % x>=2 ponderado | % x>=5 ponderado | x mediana en G | x mediana en C | posición mediana")
f6 = []
for h, a in por.items():
    if len(a) < 10: continue
    w = [W_C if p["g"] == "C" else 1 for p in a]
    x2 = sum(wi for wi, p in zip(w, a) if p["x"] >= 2) / sum(w); x5 = sum(wi for wi, p in zip(w, a) if p["x"] >= 5) / sum(w)
    g_ = [p["x"] for p in a if p["g"] == "G"]; c_ = [p["x"] for p in a if p["g"] == "C"]
    f6.append((x2, h, max(p["seg"] for p in a), len(g_), len(c_), x5, q(g_), q(c_), q([p["k"] for p in a])))
for f in sorted(f6, reverse=True):
    out2.append(f"  @{f[1]} | {f[2]:,} | {f[3]}/{f[4]} | {100*f[0]:.0f}% | {100*f[5]:.0f}% | {f[6]:.2f} | {f[7]:.2f} | {f[8]:.0f}")
wall = [W_C if p["g"] == "C" else 1 for p in POSTS]
out2.append(f"  Base ponderada (todos los posts): % x>=2 {100*sum(w for w,p in zip(wall,POSTS) if p['x']>=2)/sum(wall):.0f}%")
print("\n".join(out2)); open(f"{D}/cuentas_resultado_2dic.txt", "a").write("\n".join(out2) + "\n")
