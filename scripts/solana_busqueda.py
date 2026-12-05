"""Fran 5-dic 12:26 UTC: 'encontrar varias variables para Solana que determinen utilidades; parámetros de entrada y de salida, donde está la plata'.
Búsqueda amplia, honesta: familias de ENTRADA x filtros x SALIDAS, sobre velas 1 h de toda la vida (memes de la ventana, sin falsos).
- Solo entradas DESPUÉS de que el escaneo ya vio el token (sin sesgo de supervivencia). 1 entrada por token por combinación (la primera señal).
- Señal al cierre de la vela i; entrada a la apertura de i+1; salidas en cierre horario; piso con llenado min(cierre, próxima apertura); costos 6 %.
- Se elige en la MITAD 1 (por fecha de entrada) y se mira qué pasa en la MITAD 2 (fuera de muestra). Se cuenta cuántas combinaciones se probaron.
Paper, solo lectura."""
import numpy as np, statistics as st, collections, itertools, json
src = open("scripts/solana_grupos_mc.py").read(); exec(src[:src.index("out = []")])
CON_FALSOS = False
U = [t for t in T if (CON_FALSOS or not t["falso"]) and t["edad"] is not None and t["edad"] <= 400]
COST = .06
EXITS = [(tp, fl, th) for tp in (1.2, 1.3, 1.5, 2, 3) for fl in (.85, .75, .65, .5) for th in (6, 24, 72, 240)]
EXITS += [("trail", tr, th) for tr in (.2, .3, .4) for th in (24, 72, 240)]  # trailing desde el máximo de cierre
def limpia(v):
    """quita velas absurdas: cierre o apertura > 5x (o < 1/5) de los cierres vecinos a ambos lados (criterio; picos de una sola compra / datos rotos)"""
    out = []
    for i, x in enumerate(v):
        a = v[i - 1][4] if i > 0 else None; b = v[i + 1][4] if i + 1 < len(v) else None
        vec = [y for y in (a, b) if y]
        if vec and (max(x[4], x[1]) > 5 * max(vec) or x[4] < min(vec) / 5): continue
        out.append(x)
    return out
def señales(t):
    v = limpia(t["v"]); sup = t["sup"]; n = len(v)
    c = np.array([x[4] for x in v]); o = np.array([x[1] for x in v]); vo = np.array([x[5] for x in v]); ts = np.array([x[0] for x in v])
    mc = c * sup / 1e6; s0 = int(np.searchsorted(ts, t["vt"]))
    S = {}
    def primera(nm, cond):
        for i in range(max(s0, 1), n - 1):
            if cond(i): S[nm] = i; return
    primera("al verlo", lambda i: True)
    for M in (0.05, 0.1, 0.2, 0.3, 0.5, 1, 2):
        primera(f"escalón {M:g}M", lambda i, M=M: mc[i] >= M and mc[i - 1] >= M and vo[i - 1] + vo[i] >= 0.005 * M * 1e6 and (i < 2 or mc[i - 2] < M))
    for X in (.3, .5, .7, .85):
        primera(f"rebote tras caer {int(X*100)} % del máx 24 h", lambda i, X=X: c[i] <= (1 - X) * c[max(0, i - 24):i + 1].max() and c[i] > c[i - 1] * 1.05)
        primera(f"pozo {int(X*100)} % bajo su máximo + chispa (vela +5..+30 %, vol x2)", lambda i, X=X: c[i] <= (1 - X) * c[:i + 1].max() and 1.05 <= c[i] / c[i - 1] <= 1.3 and vo[i] >= 2 * np.median(vo[max(0, i - 12):i] if i > 0 else vo[:1]))
    for N in (6, 12, 24):
        for k in (1, 3):
            primera(f"ruptura máx {N} h con vol x{k}", lambda i, N=N, k=k: i >= N and c[i] > c[i - N:i].max() and vo[i] >= k * np.median(vo[i - N:i]))
    for k in (3, 10):
        primera(f"pico de volumen x{k} y vela verde", lambda i, k=k: i >= 12 and vo[i] >= k * max(np.median(vo[i - 12:i]), 1) and c[i] > o[i])
    for A in (24, 72, 168):
        primera(f"sigue vivo a las {A} h (vol > 1k)", lambda i, A=A: (ts[i] - ts[0]) / 3600 >= A and vo[i] > 1000)
    primera("3 velas verdes seguidas", lambda i: i >= 3 and all(c[j] > o[j] for j in range(i - 2, i + 1)))
    primera("consolidación 12 h (rango < 30 %) y ruptura", lambda i: i >= 13 and c[i - 12:i].max() / max(c[i - 12:i].min(), 1e-18) < 1.3 and c[i] > c[i - 12:i].max())
    return S, (c, o, ts, mc, vo)
def salida(ser, i, ex):
    c, o, ts, mc, vo = ser
    if i + 1 >= len(c): return None
    ent = o[i + 1]
    if not ent or ent <= 0: return None
    tp, fl, th = ex; fin = int(np.searchsorted(ts, ts[i + 1] + th * 3600))
    p = c[i + 1:max(fin, i + 2)] / ent
    if tp == "trail":
        mx = np.maximum.accumulate(p); hit = np.nonzero(p <= mx * (1 - fl))[0]
        if len(hit): j = hit[0]; k = i + 1 + j; nx = o[k + 1] / ent if k + 1 < len(o) else p[j]; return min(p[j], nx) - 1 - COST, ts[k]
        return p[-1] - 1 - COST, ts[i + len(p)]
    up = np.nonzero(p >= tp)[0]; dn = np.nonzero(p <= fl)[0]
    a = up[0] if len(up) else 10**9; b = dn[0] if len(dn) else 10**9
    if a == b == 10**9: return p[-1] - 1 - COST, ts[i + len(p)]
    if a < b: return tp - 1 - COST, ts[i + 1 + a]
    k = i + 1 + b; nx = o[k + 1] / ent if k + 1 < len(o) else p[b]
    return min(p[b], nx) - 1 - COST, ts[k]
# filtros (info al momento de entrar)
def filtros(t, ser, i):
    c, o, ts, mc, vo = ser; edad = (ts[i] - ts[0]) / 3600; dd = 1 - c[i] / c[:i + 1].max()
    f = {"todos": True}
    f["edad <6 h"] = edad < 6; f["edad 6-48 h"] = 6 <= edad < 48; f["edad >48 h"] = edad >= 48
    f["MC <0,1M"] = mc[i] < .1; f["MC 0,1-1M"] = .1 <= mc[i] < 1; f["MC >1M"] = mc[i] >= 1
    f["cerca del máximo (<25 % abajo)"] = dd < .25; f["lejos del máximo (>60 % abajo)"] = dd > .6
    f["con web y twitter"] = t["web"] and t["tw"]
    return f
R = collections.defaultdict(list)  # (familia, filtro, salida) -> [(ts entrada, ret, ts salida)]
for t in U:
    S, ser = señales(t)
    for fam, i in S.items():
        F = filtros(t, ser, i)
        for ex in EXITS:
            r = salida(ser, i, ex)
            if r is None: continue
            for fn, ok in F.items():
                if ok: R[(fam, fn, ex)].append((ser[2][i], r[0], r[1], t["tok"]))
def cartera(ops, reinv=False):
    ops = sorted(ops); caja = 100.0; abiertas = []; pnl = 0; tom = 0
    for t0, r, t1, _ in ops:
        abiertas = [a for a in abiertas if a > t0]
        cupos = int(caja // 20) if reinv else 5
        if len(abiertas) >= cupos: continue
        caja += 20 * r; pnl += 20 * r; abiertas.append(t1); tom += 1
    return pnl, caja, tom
corte = np.median([o[0] for ops in R.values() for o in ops])
filas = []
for k, ops in R.items():
    a = [o for o in ops if o[0] < corte]; b = [o for o in ops if o[0] >= corte]
    if len(a) < 15 or len(b) < 15: continue
    sa = sum(20 * o[1] for o in a); sb = sum(20 * o[1] for o in b)
    filas.append(dict(k=k, na=len(a), nb=len(b), sa=sa, sb=sb, pa=100 * sum(o[1] > 0 for o in a) / len(a), pb=100 * sum(o[1] > 0 for o in b) / len(b),
                      s3=sum(sorted(20 * o[1] for o in ops)[:-3]), ops=ops))
out = []; pr = lambda *x: out.append(" ".join(str(y) for y in x))
fmtx = lambda ex: (f"trailing {int(ex[1]*100)} % desde el máximo, máx {ex[2]} h" if ex[0] == "trail" else f"TP x{ex[0]:g} / piso {int((ex[1]-1)*100)} % / máx {ex[2]} h")
pr(f"SOLANA BÚSQUEDA DE ENTRADAS Y SALIDAS (velas 1 h, toda la vida, solo después de que el escaneo lo vio). Tokens {len(U)} | combinaciones con n>=15 por mitad: {len(filas)}")
pr(f"Corte de mitades: {dt.datetime.fromtimestamp(corte, dt.timezone.utc):%d-%b %H:%M} UTC. Costos 6 %. Una entrada por token por combinación.")
pos_a = [f for f in filas if f["sa"] > 0]; pos_ab = [f for f in pos_a if f["sb"] > 0]
pr(f"Positivas en mitad 1: {len(pos_a)} | de esas, positivas también en mitad 2: {len(pos_ab)} ({100*len(pos_ab)/max(1,len(pos_a)):.0f} %) | positivas en mitad 2 entre TODAS: {100*sum(f['sb']>0 for f in filas)/max(1,len(filas)):.0f} %")
pr("\nA) LAS QUE GANAN EN LAS DOS MITADES Y SIN TOP3 (ordenadas por la peor mitad):")
rob = sorted([f for f in pos_ab if f["s3"] > 0], key=lambda f: -min(f["sa"], f["sb"]))
for f in rob[:40]:
    fam, fn, ex = f["k"]; c1 = cartera(f["ops"]); c2 = cartera(f["ops"], True)
    pr(f"   [{fam}] + [{fn}] + [{fmtx(ex)}]: mitad1 n {f['na']} acierta {f['pa']:.0f} % {f['sa']:+.0f} USD | mitad2 n {f['nb']} acierta {f['pb']:.0f} % {f['sb']:+.0f} USD | sin top3 {f['s3']:+.0f} | cartera 100 {c1[0]:+.0f} ({c1[2]} tomadas) | reinvirtiendo caja {c2[1]:.0f}")
pr("\nB) POR FAMILIA DE ENTRADA: mejor salida elegida en mitad 1 y su resultado en mitad 2 (sin filtro y con el mejor filtro):")
porfam = collections.defaultdict(list)
for f in filas: porfam[f["k"][0]].append(f)
for fam, L in sorted(porfam.items()):
    b0 = max([f for f in L if f["k"][1] == "todos"] or L, key=lambda f: f["sa"]); b1 = max(L, key=lambda f: f["sa"])
    pr(f"   {fam}: sin filtro -> {fmtx(b0['k'][2])}: m1 {b0['sa']:+.0f} ({b0['na']}) | m2 {b0['sb']:+.0f} ({b0['nb']}, acierta {b0['pb']:.0f} %)   ||   mejor filtro [{b1['k'][1]}] {fmtx(b1['k'][2])}: m1 {b1['sa']:+.0f} | m2 {b1['sb']:+.0f} ({b1['nb']})")
json.dump([dict(fam=f["k"][0], filtro=f["k"][1], salida=fmtx(f["k"][2]), na=f["na"], nb=f["nb"], sa=round(f["sa"], 1), sb=round(f["sb"], 1), s3=round(f["s3"], 1)) for f in rob],
          open("datos/estudios/integral/solana_busqueda_robustas.json", "w"), ensure_ascii=False, indent=0)
open("datos/estudios/integral/solana_busqueda.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
pr("\nC) TODAS LAS POSITIVAS EN LAS DOS MITADES (aunque sin top3 sea negativo):")
for f in sorted(pos_ab, key=lambda f: -min(f["sa"], f["sb"])):
    fam, fn, ex = f["k"]; c1 = cartera(f["ops"]); c2 = cartera(f["ops"], True); r = sorted(o[1] for o in f["ops"])
    pr(f"   [{fam}] + [{fn}] + [{fmtx(ex)}]: m1 n {f['na']} {f['pa']:.0f} % {f['sa']:+.0f} | m2 n {f['nb']} {f['pb']:.0f} % {f['sb']:+.0f} | sin top3 {f['s3']:+.0f} | mejores 3 trades {', '.join(f'{100*x:+.0f} %' for x in r[-3:])} | cartera 100 {c1[0]:+.0f} | reinvirtiendo caja {c2[1]:.0f}")
    for o in sorted(f["ops"], key=lambda o: -o[1])[:3]: pr(f"      top: solana | {o[3]} | {100*o[1]:+.0f} % | https://dexscreener.com/solana/{o[3]}")
open("datos/estudios/integral/solana_busqueda.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out[-30:]))
