"""Cruce integral (Fran 6-dic 10:03 UTC): las 3 reglas de rango congeladas en universos extra del escaneo con velas 1 min que NO estaban en V ni C:
universo1m (MC>=50k al verlos), noentramos (sombra) y seg_solana (consensos). Velas desde ~10 min antes de que el escaneo los viera:
SOLO cuentan cruces DESPUÉS de verlos (operable hoy). Mismo sesgo de origen que V (escaneo), pero sin el sesgo 'visto después'. Descriptivo."""
import os, io, contextlib, glob, gzip, json, re, ast
os.environ["SALIDA"] = "/dev/null"; os.environ["UNIV"] = "VM"
src = open("scripts/solana_rango.py").read()
g = {}
with contextlib.redirect_stdout(io.StringIO()): exec(src[src.index("import os"):src.index("CAND = []")], g)
np = g["np"]; serie = g["serie"]; sal = g["sal"]; s3f = g["s3"]; cartera = g["cartera"]
ya = {s["tok"] for s in g["T"]}
for f in glob.glob("datos/estudios/creadores_min/velas_*.jsonl.gz"):
    try:
        for l in gzip.open(f, "rt"): ya.add(json.loads(l)["tok"])
    except Exception: pass
def lv(x):
    if isinstance(x, list): return x
    try: return json.loads(x)
    except Exception:
        try: return ast.literal_eval(x)
        except Exception: return []
T = {}
for nom, pat, campo in (("universo1m", "datos/estudios/universo1m/*.gz", "v"), ("noentramos", "datos/estudios/noentramos/*.gz", "v"), ("seg", "datos/estudios/seg_solana/*.gz", "vm")):
    for f in glob.glob(pat):
        try:
            for l in gzip.open(f, "rt"):
                d = json.loads(l); t = d.get("tok")
                if not t or not re.search(r"(pump|bonk|moon)$", t) or t in ya or t in T: continue
                v = lv(d.get(campo)); vis = int(float(d["ts"]))
                if len(v) < 10: continue
                s = serie(t, "E", vis, v)
                if s: s["visto"] = vis; s["fuente"] = nom; T[t] = s
        except Exception as e: print("fallo", f, e)
S = []
for s in T.values():
    mc, ts, c = s["mc"], s["ts"], s["c"]
    for L in (0.1, 0.15, 0.5):
        m = mc >= L
        if not m.any(): continue
        k = int(np.argmax(m))
        if k == 0 or k + 1 >= len(c) or ts[k] < s["visto"]: continue
        mm = mc >= L / 2; k2 = int(np.argmax(mm))
        if k2 == 0 and mc[0] >= L / 2: continue
        hi = c[k2]; dd = 0
        for x in c[k2:k + 1]: hi = max(hi, x); dd = max(dd, 1 - x / hi)
        S.append(dict(s=s, k=k, L=L, vel=(ts[k] - ts[k2]) / 60, retro=dd))
g["S"][:] = S; g["CACHE"].clear()
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
p(f"UNIVERSOS EXTRA DEL ESCANEO (no en V ni C), solo cruces DESPUÉS de verlos: tokens {len(T)} | cruces 0,1/0,15/0,5M {len(S)}")
REG = [("R1 0,1M vel<=80, TP x2/-50", 0.1, 80, None, "TP x2 / piso -50 %"), ("R2 0,15M vel<=40, trailing 20 % x1,5/-35", 0.15, 40, None, "trailing 20 % desde x1.5 / piso -35 %"), ("R3 0,5M vel<=20 ret<=30 %, TP x3/-50", 0.5, 20, .3, "TP x3 / piso -50 %")]
import random; rng = random.Random(7)
for nom, L, v, rt, en in REG:
    I = [i for i, x in enumerate(S) if x["L"] == L and x["vel"] <= v and (rt is None or x["retro"] <= rt)]
    R = [g["res"](i, en) for i in I]; tot = sum(20 * r[0] for r in R)
    J = [i for i, x in enumerate(S) if x["L"] == L]; RB = [g["res"](i, en) for i in J]
    lin = f"   {nom}: n {len(I)} | acierto {100*sum(r[0] > 0 for r in R)/max(1, len(R)):.0f} % | {tot:+.0f}"
    if len(I) >= 10:
        ok = 0
        for _ in range(1000):
            idx = list(range(len(I))); rng.shuffle(idx); h = len(idx) // 2
            ok += sum(20 * R[j][0] for j in idx[:h]) > 0 and sum(20 * R[j][0] for j in idx[h:]) > 0
        lin += f" | sin top3 {s3f(I, R)[0]:+.0f} | mitades ambas + {ok/10:.0f} % | cartera 100 {cartera(R):+.0f}"
    by = {}
    for i, r in zip(I, R): by.setdefault(S[i]["s"]["fuente"], []).append(20 * r[0])
    p(lin + " | por fuente " + ", ".join(f"{k} n{len(x)} {sum(x):+.0f}" for k, x in by.items()) + f" || BASE sin filtro mismo nivel y salida: n {len(J)} {sum(20*r[0] for r in RB):+.0f}")
open("datos/estudios/integral/solana_rango_extra.txt", "w").write("\n".join(O) + "\n")
if os.environ.get("AUDITA"):
    for i, x in enumerate(S):
        if x["L"] == 0.1 and x["vel"] <= 80:
            s = x["s"]; k = x["k"]; r = sal(s, k, tp=2, fl=.5)
            print(s["tok"], s["fuente"], f"mc cruce {s['mc'][k]:.3f} max después {s['mc'][k+1:].max():.3f} min después {s['mc'][k+1:].min():.3f} velas después {len(s['c'])-k-1} res {r[0]:+.2f} sale en {(r[2]-s['ts'][k])/60:.0f} min")
