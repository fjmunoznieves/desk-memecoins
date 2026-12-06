"""Solana: el patrón VELOCIDAD medido en plata (Fran 6-dic 09:07 UTC). Paper, estudio aparte.
Señal: primer cruce de 0,2 / 0,3 / 0,5M (vela anterior por debajo) si llegó desde 0,1M en <= 15 / 30 / 60 min (criterio fijado ANTES de medir,
no los terciles del estudio de fichas) y con peor retroceso desde 0,1M <= 30 % (criterio). Entrada apertura de la vela siguiente; costos 6 %.
Universos por separado: V todo cruce (SESGO: el escaneo pudo no ver a los rápidos que murieron) | V solo después de que el escaneo lo vio
(lo que de verdad podíamos operar) | M migraciones del grabador (sin sesgo, pocas). Mitades al azar 1.000, sin top3, cartera 100, reinvirtiendo."""
import os
os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_vida_patron.py").read()
exec(src[src.index("import gzip"):src.index("# 1) Descriptivo")])
T = [s for s in T if s["u"] in "VM" and re.search(r"(pump|bonk|moon)$", s["tok"])]
out2 = []
def p2(*z): out2.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def sal(s, k, tp=None, fl=None, tr=None):
    c, o, ts = s["c"], s["o"], s["ts"]; e = o[k + 1]; mx = e
    for j in range(k + 1, len(c)):
        fill = min(c[j], o[j + 1] if j + 1 < len(o) else c[j])
        if tp and c[j] >= tp * e: return tp - 1 - COST, ts[k], ts[j]
        if fl and c[j] <= fl * e: return fill / e - 1 - COST, ts[k], ts[j]
        if tr and mx >= tr[0] * e and c[j] <= mx * (1 - tr[1]): return fill / e - 1 - COST, ts[k], ts[j]
        mx = max(mx, c[j])
    return c[-1] / e - 1 - COST, ts[k], ts[-1]
EX = {"TP x2 / piso -35 %": dict(tp=2, fl=.65), "TP x3 / piso -35 %": dict(tp=3, fl=.65), "TP x2 / piso -50 %": dict(tp=2, fl=.5),
      "TP x3 / piso -50 %": dict(tp=3, fl=.5), "trailing 30 % desde x1,5 / piso -35 %": dict(tr=(1.5, .3), fl=.65),
      "trailing 40 % desde x2 / piso -50 %": dict(tr=(2, .4), fl=.5)}
def cartera(R, reinv=False):
    R = sorted(R, key=lambda z: z[1]); ab = []; caja = 100.0
    for x, t0, t1 in R:
        ab = [a for a in ab if a[0] > t0]
        if len(ab) >= 5: continue
        tam = max(0.0, (caja + sum(a[1] for a in ab)) / 5) if reinv else 20
        caja += tam * x; ab.append((t1, tam))
    return caja - 100
rng = random.Random(9)
p2(f"SOLANA VELOCIDAD en plata | tokens V {sum(s['u']=='V' for s in T)} | M {sum(s['u']=='M' for s in T)} | costos {COST*100:.0f} %")
for univ in ("V todo cruce (SESGADO)", "V solo después de visto", "M grabador (sin sesgo)"):
    p2(f"\n== {univ}")
    for L in (0.2, 0.3, 0.5):
        for mins in (15, 30, 60, None):
            X = []
            for s in T:
                if (s["u"] == "M") != univ.startswith("M"): continue
                mc, ts, c = s["mc"], s["ts"], s["c"]; m = mc >= L
                if not m.any(): continue
                k = int(np.argmax(m))
                if k == 0 or k + 1 >= len(c): continue
                if univ.startswith("V solo") and ts[k] < s["visto"]: continue
                m01 = mc >= 0.1; k01 = int(np.argmax(m01))
                if mins is not None:
                    if (ts[k] - ts[k01]) / 60 > mins: continue
                    hi = c[k01]; dd = 0
                    for x in c[k01:k + 1]: hi = max(hi, x); dd = max(dd, 1 - x / hi)
                    if dd > .3: continue
                X.append((s, k))
            if len(X) < 10: p2(f"   {L:g}M | {'rápido <= %d min' % mins if mins else 'BASE sin filtro'} | n {len(X)} (pocos)"); continue
            for en, kw in EX.items():
                R = [sal(s, k, **kw) for s, k in X]; tot = sum(20 * r[0] for r in R)
                by = collections.defaultdict(float)
                for (s, k), r in zip(X, R): by[s["tok"]] += 20 * r[0]
                s3 = sum(sorted(by.values())[:-3]); toks = list(by); ok = 0
                for _ in range(1000):
                    A = set(rng.sample(toks, len(toks) // 2)); a = sum(v for t, v in by.items() if t in A); ok += a > 0 and tot - a > 0
                p2(f"   {L:g}M | {'rápido <= %d min y retroceso <= 30 %%' % mins if mins else 'BASE sin filtro'} | {en} | n {len(X)} | acierto {100*sum(r[0]>0 for r in R)/len(R):.0f} % | "
                   f"{tot:+.0f} | sin top3 {s3:+.0f} | cartera 100 {cartera(R):+.0f} | reinvirtiendo {cartera(R, True):+.0f} | mitades ambas + {ok/10:.0f} %")
os.makedirs("datos/estudios/integral", exist_ok=True); open("datos/estudios/integral/solana_velocidad.txt", "w").write("\n".join(out2) + "\n")
