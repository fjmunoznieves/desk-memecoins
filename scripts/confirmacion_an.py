"""Integral 3-dic (8): hipótesis de CONFIRMACIÓN. En los consensos, lo que más separó a ganadores fue el flujo de los primeros
5 minutos DESPUÉS de entrar (neto +2.280 vs -88, billeteras nuevas 70 vs 22). Pregunta: si en vez de comprar al verlos esperamos
k minutos y miramos el flujo (velas GT 1 min: subida, volumen, velas verdes, caída máxima), ¿se reconoce a los que van a subir?
Entrada = cierre del minuto k+1 (1 min de demora tras la ventana). Resultado W = x2 por cierre desde la entrada antes de -50 %, 24 h.
Método anti-casualidad: los cortes (terciles) y las combinaciones se eligen SOLO con la mitad 1 (fechas viejas) y se juzgan en la
mitad 2 (fechas nuevas, fuera de muestra). Solo series completas (>= 20 h de velas o ya muertas). Paper, solo estudio."""
import runpy, io, contextlib, itertools, statistics as st
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/noentramos_an.py")
T = [e for e in g["T"] if e["cob"] >= 20 or not e["viva"]]
# datos inválidos del escaneo: liquidez < 1 % del MC o subida 1 h > 100.000 % (TRUMP/EVAA/BROCCOLI falsos de BSC con c1 1e13, USDC)
T = [e for e in T if not ((e["liq_mc"] is not None and e["liq_mc"] < 1) or (e["c1"] is not None and e["c1"] > 1e5))]
usd = lambda m: 20 * m * 0.94 - 20
corte = sorted(e["ts"] for e in T)[len(T) // 2]
def trail(v, t_in, p_in, real):
    mx = p_in
    for c in v:
        if c[0] < t_in: continue
        o, h, l, cl = c[1:5]; niv = mx * 0.7
        if l <= niv: return (min(o, cl, niv) if real else min(o, niv)) / p_in
        mx = max(mx, h)
    return v[-1][4] / p_in
def resultado(v, t_in, p_in):
    for c in v:
        if c[0] < t_in: continue
        x = c[4] / p_in
        if x >= 2: return True
        if x <= 0.5: return False
    return False
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
for K in (5, 10, 15, 30):
    F = []
    for e in T:
        t0, p0, v = e["t0"], e["p0"], e["v"]
        w = [c for c in v if t0 <= c[0] < t0 + K * 60]
        nxt = [c for c in v if c[0] >= t0 + K * 60]
        if not nxt: continue
        t_in, p_in = nxt[0][0] + 60, nxt[0][4]          # 1 min de demora tras la ventana
        last = w[-1][4] if w else p0
        f = dict(e=e, t_in=t_in, p_in=p_in,
                 ret=last / p0 - 1,
                 vol=sum(c[5] for c in w),
                 volmc=sum(c[5] for c in w) / e["mc"] * 100 if e["mc"] else None,
                 verdes=sum(c[4] > c[1] for c in w) / K,
                 minutos=len(w) / K,
                 dd=min([c[3] for c in w] + [p0]) / p0 - 1,
                 c1=e["c1"], liq_mc=e["liq_mc"], mc=e["mc"])
        f["W"] = resultado(v, t_in, p_in)
        F.append(f)
    M1 = [f for f in F if f["e"]["ts"] < corte]; M2 = [f for f in F if f["e"]["ts"] >= corte]
    base1 = sum(f["W"] for f in M1) / len(M1) * 100; base2 = sum(f["W"] for f in M2) / len(M2) * 100
    p(f"=== Ventana de confirmación {K} min | n {len(F)} (m1 {len(M1)}, m2 {len(M2)}) | BASE sin filtro W m1 {base1:.0f} % m2 {base2:.0f} %")
    FEAT = ["ret", "vol", "volmc", "verdes", "minutos", "dd", "c1", "liq_mc", "mc"]
    conds = []
    for k in FEAT:
        X = sorted(f[k] for f in M1 if f[k] is not None)
        q1, q2 = X[len(X) // 3], X[2 * len(X) // 3]
        conds += [(f"{k}<{q1:.3g}", lambda f, k=k, q=q1: f[k] is not None and f[k] < q),
                  (f"{k}>={q2:.3g}", lambda f, k=k, q=q2: f[k] is not None and f[k] >= q)]
    def evalc(cs, L):
        S = [f for f in L if all(c(f) for _, c in cs)]
        return S, (sum(f["W"] for f in S) / len(S) * 100 if S else 0)
    cand = []
    for r in (1, 2, 3):
        for combo in itertools.combinations(conds, r):
            if len({n.split("<")[0].split(">")[0] for n, _ in combo}) < r: continue
            S1, w1 = evalc(combo, M1)
            if len(S1) >= 30: cand.append((w1, len(S1), combo))
    cand.sort(key=lambda x: -x[0])
    p("  Mejores 8 combinaciones elegidas en m1 -> juzgadas en m2 (fuera de muestra):")
    for w1, n1, combo in cand[:8]:
        S2, w2 = evalc(combo, M2)
        cap = []
        for real in (False, True):
            a = sorted((usd(trail(f["e"]["v"], f["t_in"], f["p_in"], real)) for f in S2), reverse=True)
            cap.append(f"{'real' if real else 'opt'} {sum(a):+.0f} sin top3 {sum(a[3:]):+.0f}")
        p(f"   {' y '.join(n for n, _ in combo):55s} | m1 n {n1:3d} W {w1:3.0f} % | m2 n {len(S2):3d} W {w2:3.0f} % (base {base2:.0f} %) | captura m2: {' | '.join(cap)}")
    a = sorted((usd(trail(f["e"]["v"], f["t_in"], f["p_in"], True)) for f in M2), reverse=True)
    p(f"  BASE sin filtro m2 captura real {sum(a):+.0f} sin top3 {sum(a[3:]):+.0f}")
open("datos/estudios/integral/confirmacion_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
