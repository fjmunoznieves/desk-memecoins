"""Estudio Solana (aparte, paper). Fran 4-dic 23:00 UTC: "analiza distintas hipótesis para Solana que generen más utilidad, no solo lo que te he dicho;
comportamiento óptimo cada 5 minutos, holders, retención, cuándo entrar y salir; debe haber un factor que estamos pasando por alto".
Datos: tokens Solana vistos por el escaneo con velas GT 1 min desde que se vieron hasta +24 h (estudios/noentramos + estudios/universo1m)
+ la foto del escaneo al verlos (universo_escaneos: holders, cambio de holders 5 min/1 h, compradores netos, orgánicos, top holders...).
Entrada = min(cierre de la 1.ª vela ≥ visto, apertura siguiente). Costos 6 %. 20 USD por entrada.
1) Rasgos al verlos (incluye los que no se habían mirado: hora del día, día, fuente, orgánicos, concentración): quintiles en mitades.
2) Salidas: rejilla TP / piso / trail / tiempo con llenado realista; se elige en mitad 1 y se prueba en mitad 2 (OOS).
3) Comportamiento cada 5 min después de entrar: qué distingue, bloque a bloque, a los que llegan a x2 de los que se caen (para salir a tiempo).
4) Combinaciones de 2 rasgos elegidas en mitad 1, probadas en mitad 2. Cartera 100 USD y reinvirtiendo. Sin top3 siempre."""
import csv, json, gzip, glob, statistics as st, collections, datetime as dt, itertools, sys
foto = {}
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if r["cadena"] == "solana" and r["token"]: foto.setdefault((r["token"], r["ts"]), r); foto.setdefault(r["token"], r)
V = {}
for fn in glob.glob("datos/estudios/noentramos/velas_*.jsonl.gz") + glob.glob("datos/estudios/universo1m/velas1m_*.jsonl.gz"):
    try:
        for l in gzip.open(fn, "rt"):
            try: r = json.loads(l)
            except ValueError: continue
            if r.get("cadena") == "solana" and len(r.get("v") or []) >= 30 and r["tok"] not in V: V[r["tok"]] = r
    except (EOFError, OSError): pass
def num(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d
COSTO = 0.06
T = []; CORTADAS = []
for t, r in V.items():
    f = foto.get((t, str(r["ts"]))) or foto.get(t)
    if not f: continue
    v = sorted({c[0]: c for c in r["v"] if c[4] and c[4] > 0}.values())
    i = next((k for k, c in enumerate(v) if c[0] >= r["ts"] - 60), None)
    if i is None or i + 2 >= len(v): continue
    # limpieza de velas absurdas (como integral 3-dic): saltos x50 en una vela que vuelven
    p_in = min(v[i][4], v[i + 1][1]); post = v[i + 1:]
    if max(c[4] for c in post) / p_in > 500: continue
    # serie cortada viva (auditoría 3-dic): termina antes de 6 h tras entrar y el último precio sigue ≥ 50 % de la entrada → no se sabe cómo salió
    if post[-1][0] - post[0][0] < 6 * 3600 and post[-1][4] >= 0.5 * p_in: CORTADAS.append(t); continue
    tr = num(f.get("traders1h")); hol = num(f.get("holders")); mc = num(f.get("mc"), 0); liq = num(f.get("liq"), 0)
    h = dt.datetime.fromtimestamp(int(r["ts"]), dt.UTC)
    T.append(dict(tok=t, sym=f.get("sym", "?"), ts=int(r["ts"]), p_in=p_in, post=post, mc=mc, liq_mc=liq / mc * 100 if mc else None,
                  edad_h=num(f.get("edad_h")), c5=num(f.get("c5")), c1=num(f.get("c1")), v5=num(f.get("v5")), bs=num(f.get("bs")),
                  holders=hol, hold_chg5m=num(f.get("hold_chg5m")), hold_chg1h=num(f.get("hold_chg1h")),
                  netos_x_trader=(num(f.get("netos1h"), 0) / tr) if tr else None, organicos_x_trader=(num(f.get("organicos1h"), 0) / tr) if tr else None,
                  organic_score=num(f.get("organic_score")), top_holders=num(f.get("top_holders")),
                  holders_x_mc=(hol / mc * 1000) if hol and mc else None, hora_utc=h.hour, dia_sem=h.weekday(),
                  fuente=("jupiter" if "jup" in (f.get("fuente") or "") else "gt_trending" if "trending" in (f.get("fuente") or "") else "otra")))
T.sort(key=lambda x: x["ts"]); corte = T[len(T) // 2]["ts"] if T else 0
def salir(x, tp=2.0, piso=0.65, trail=None, minutos=1440):
    """recorre cierres de 1 min; llenado realista: el nivel tocado por cierre, piso/trail en min(cierre, apertura siguiente)."""
    p = x["p_in"]; mx = p; post = x["post"]; t0 = post[0][0] - 60
    for j, c in enumerate(post):
        if c[0] - t0 > minutos * 60: return c[4] / p, j
        mx = max(mx, c[4])
        sig = post[j + 1][1] if j + 1 < len(post) else c[4]
        if tp and c[4] >= tp * p: return tp, j
        if c[4] <= piso * p: return min(c[4], sig) / p, j
        if trail and mx >= 1.3 * p and c[4] <= mx * (1 - trail): return min(c[4], sig) / p, j
    return post[-1][4] / p, len(post) - 1
usd = lambda m: 20 * (m * (1 - COSTO) - 1)
def res(X, **k):
    R = [usd(salir(x, **k)[0]) for x in X]; return sum(R), sum(sorted(R)[:-3]), sum(r > 0 for r in R) / len(R) * 100 if R else 0, sum(sorted(R)[:-10])
A = [x for x in T if x["ts"] <= corte]; B = [x for x in T if x["ts"] > corte]
out = []; o = out.append
o(f"SOLANA: HIPÓTESIS AMPLIAS (estudio aparte, paper) | tokens con foto + velas 24 h: {len(T)} | mitad 1 {len(A)} / mitad 2 {len(B)} | "
  f"con holders: {sum(x['holders'] is not None for x in T)} | fuera por serie cortada viva: {len(CORTADAS)}")
o(f"Universo: Solana vistos por el escaneo con MC ≥50k (no toda la red). Entrada realista, costos 6 %, 20 USD.")
b = res(T); o(f"BASE sin filtro, salida W (TP x2 / piso −35 % por cierre): {b[0]:+.0f} USD, sin top3 {b[1]:+.0f}, sin top10 {b[3]:+.0f}, ganan {b[2]:.0f} %")
# 2) rejilla de salidas
o("\n[Salidas] rejilla elegida en mitad 1 por SIN TOP10 → probada en mitad 2 (BASE sin filtro)")
G = []
for tp, piso, trail, mins in itertools.product((1.5, 2, 3, 5, None), (0.5, 0.65, 0.75, 0.85), (None, 0.2, 0.3, 0.4), (30, 120, 360, 1440)):
    if tp is None and trail is None: continue
    k = dict(tp=tp, piso=piso, trail=trail, minutos=mins); G.append((res(A, **k)[3], k))
G.sort(key=lambda g: -g[0])
for s1, k in G[:5]:
    r2 = res(B, **k); o(f"  TP {k['tp']} piso −{(1-k['piso'])*100:.0f} % trail {k['trail']} tiempo {k['minutos']} min → mitad 1 sin top10 {s1:+.0f} | mitad 2 {r2[0]:+.0f}, sin top3 {r2[1]:+.0f}, sin top10 {r2[3]:+.0f}")
MEJOR = G[0][1]
# 1) rasgos al verlos
RAS = ("mc", "liq_mc", "edad_h", "c5", "c1", "v5", "bs", "holders", "hold_chg5m", "hold_chg1h", "netos_x_trader", "organicos_x_trader",
       "organic_score", "top_holders", "holders_x_mc", "hora_utc")
o(f"\n[Rasgos al verlos] % que llega a x2 antes de −35 % (mitad 1/mitad 2) y USD con salida W | equilibrio ~33 %")
CORTES = {}
for k in RAS:
    X = [x for x in T if x[k] is not None]
    if len(X) < 100: continue
    xs = sorted(x[k] for x in X); q = [xs[int(len(xs) * i / 5)] for i in range(1, 5)]; fila = []
    for i in range(5):
        lo = q[i - 1] if i else -1e30; hi = q[i] if i < 4 else 1e30
        S = [x for x in X if lo < x[k] <= hi]
        if not S: continue
        CORTES[(k, i)] = (lo, hi)
        w = lambda Y: (sum(salir(x)[0] >= 2 for x in Y) / len(Y) * 100) if Y else 0
        fila.append(f"Q{i+1}≤{(hi if i < 4 else xs[-1]):.3g}: {w(S):.0f} % ({w([x for x in S if x['ts'] <= corte]):.0f}/{w([x for x in S if x['ts'] > corte]):.0f}) {res(S)[0]:+.0f}")
    o(f"  {k} (n {len(X)}): " + " | ".join(fila))
for k in ("dia_sem", "fuente"):
    fila = []
    for val in sorted({x[k] for x in T}):
        S = [x for x in T if x[k] == val]
        if len(S) >= 30: fila.append(f"{val}: n {len(S)} {res(S)[0]:+.0f} (sin top3 {res(S)[1]:+.0f})")
    o(f"  {k}: " + " | ".join(fila))
# 4) combinaciones de 2 quintiles elegidas en mitad 1 (≥ 25 casos, sin top3 > 0), probadas en mitad 2
o("\n[Combinaciones] 2 rasgos, elegidas en mitad 1 por sin top3, probadas en mitad 2 con la salida W y con la mejor salida de la rejilla")
ok = lambda x, k, i: x[k] is not None and CORTES[(k, i)][0] < x[k] <= CORTES[(k, i)][1]
C = []
for (k1, i1), (k2, i2) in itertools.combinations(CORTES, 2):
    if k1 == k2: continue
    S = [x for x in A if ok(x, k1, i1) and ok(x, k2, i2)]
    if len(S) >= 25:
        r = res(S)
        if r[1] > 0: C.append((r[1], k1, i1, k2, i2, len(S)))
C.sort(reverse=True)
pos = 0
for s1, k1, i1, k2, i2, n1 in C[:15]:
    S2 = [x for x in B if ok(x, k1, i1) and ok(x, k2, i2)]
    if not S2: continue
    r2 = res(S2); r2m = res(S2, **MEJOR); pos += r2[1] > 0
    o(f"  {k1} Q{i1+1} + {k2} Q{i2+1}: mitad 1 n {n1} sin top3 {s1:+.0f} | mitad 2 n {len(S2)} {r2[0]:+.0f} (sin top3 {r2[1]:+.0f}); mejor salida {r2m[0]:+.0f} (sin top3 {r2m[1]:+.0f})")
o(f"  combinaciones de mitad 1 que siguen positivas sin top3 en mitad 2: {pos} de {min(15, len(C))} (si la mayoría se cae, era ruido)")
# 3) comportamiento cada 5 minutos tras entrar: ganadores (x2 en 24 h) vs perdedores (−35 % primero)
o("\n[Cada 5 min después de entrar] mediana del cambio en el bloque y del volumen (vs el 1.er bloque): llegan a x2 vs caen −35 % primero")
gan = [x for x in T if salir(x, piso=0.0001)[0] >= 2]; per = [x for x in T if salir(x)[0] < 1 and salir(x)[0] <= 0.66]
def bloques(x, n=12):
    p = x["p_in"]; t0 = x["post"][0][0] - 60; R = []
    for b in range(n):
        S = [c for c in x["post"] if b * 300 <= c[0] - t0 < (b + 1) * 300]
        R.append((S[-1][4] / p if S else None, sum(c[5] for c in S), len(S)))
    return R
BG = [bloques(x) for x in gan]; BP = [bloques(x) for x in per]
for b in range(12):
    f = lambda BB, k: st.median([B_[b][k] for B_ in BB if B_[b][0] is not None]) if any(B_[b][0] is not None for B_ in BB) else 0
    o(f"  min {b*5:>2}-{b*5+5:<2}: x2 → precio x{f(BG,0):.2f}, vol {f(BG,1):,.0f}, min activos {f(BG,2):.0f} | caen → precio x{f(BP,0):.2f}, vol {f(BP,1):,.0f}, min activos {f(BP,2):.0f}")
o(f"  (x2 n {len(gan)}, caen n {len(per)})")
# cartera
def cartera(X, reinvertir=False, **k):
    caja = 100.0; ab = []; tom = salt = 0
    for x in sorted(X, key=lambda x: x["ts"]):
        for a in [a for a in ab if a[0] <= x["ts"]]: caja += a[1]; ab.remove(a)
        cupo = int((caja + 20 * len(ab)) // 20) if reinvertir else 5
        if caja >= 20 and len(ab) < cupo:
            m, j = salir(x, **k); caja -= 20; tom += 1; ab.append((x["post"][j][0], 20 + usd(m)))
        else: salt += 1
    return caja + sum(a[1] for a in ab), tom, salt
c1 = cartera(T); c2 = cartera(T, True)
o(f"\n[Cartera BASE sin filtro, salida W] 100 USD tope 5: final {c1[0]:.1f} (tomadas {c1[1]}, saltadas {c1[2]}) | reinvirtiendo: {c2[0]:.1f}")
o("Regla: una pista vale solo si supera 33 % (o positivo sin top3) en ambas mitades. Nada de esto activa reglas.")
open("datos/estudios/integral/solana_hipotesis.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
