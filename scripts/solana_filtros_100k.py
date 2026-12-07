"""Búsqueda de FILTROS combinados (Fran 7-dic 11:28 UTC: "estás fallando en querer comprar todo sin filtros"). Universo Z (mig180, 180 días,
sin sesgo). Señal = cruce de NIVEL (0,1M por defecto). Rasgos solo del pasado (los del modelo integral). Filtros = 1 o 2 condiciones
(rasgo <= / > cuantil 25/50/75 de ENTRENAMIENTO). Elige en el 60 % más viejo por fecha (n >= 25, ordena por sin top3), prueba SIN
cambiar en el 40 % más nuevo. Salidas: TP x2/piso -50, TP x2/piso -35, TP x1,5/piso -35, trailing 20 % desde x1,5/piso -35.
Salida: datos/estudios/integral/solana_filtros_100k.txt"""
import os, csv, itertools
os.environ["UNIV"] = "Z"; os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_rango.py").read()
exec(src[src.index("import os"):src.index("CAND = []")].replace('p2(f"SOLANA', 'pass  # ').replace('p2("Velocidad', 'pass  # '))
import time
NIV = float(os.environ.get("NIV", "0.1"))
A = collections.defaultdict(list)
for fa, col in (("datos/vector_profundo.tsv", "primera_compra"), ("datos/vector_ops_A_289.tsv", "primera_compra"), ("datos/consenso_A_compras.tsv", "ts")):
    for r in csv.DictReader(open(fa), delimiter="\t"):
        try: A[r["token"]].append((float(r[col]), r["billetera"]))
        except Exception: pass
NOM = ["edad_h", "vol1h/MC", "vol6h/MC", "sube1h", "verdes30", "volcruce/media60", "vel", "retro", "hora", "A_antes", "trades_vela_proxy"]
X, I, T_ = [], [], []
for i, x in enumerate(S):
    if abs(x["L"] - NIV) > 1e-9: continue
    s, k = x["s"], x["k"]; ts, c, o, vo, mc = s["ts"], s["c"], s["o"], s["vo"], s["mc"]; t = ts[k]
    w60 = (ts > t - 3600) & (ts <= t); w6 = (ts > t - 21600) & (ts <= t); w30 = (ts > t - 1800) & (ts <= t)
    m60 = vo[w60].mean() if w60.any() else 0
    X.append([(t - s["t0"]) / 3600, vo[w60].sum() / (mc[k] * 1e6), vo[w6].sum() / (mc[k] * 1e6), c[k] / c[max(0, np.searchsorted(ts, t - 3600))] - 1,
              float((c[w30] > o[w30]).mean()) if w30.any() else 0, vo[k] / m60 if m60 else 0, x["vel"], x["retro"], time.gmtime(t).tm_hour,
              len({b for tt, b in A.get(s["tok"], []) if tt <= t}), int(w60.sum())])
    I.append(i); T_.append(t)
X = np.nan_to_num(np.array(X, float), posinf=1e6); I = np.array(I); o_ = np.argsort(T_); X, I = X[o_], I[o_]
cut = int(len(I) * 0.6); tr, te = np.arange(cut), np.arange(cut, len(I))
SAL = ["TP x2 / piso -50 %", "TP x2 / piso -35 %", "TP x1.5 / piso -35 %", "trailing 20 % desde x1.5 / piso -35 %"]
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def met(idx, en):
    if len(idx) == 0: return 0, 0, 0, 0
    R = [res(int(I[j]), en)[0] for j in idx]; by = collections.defaultdict(float)
    for j, r in zip(idx, R): by[S[int(I[j])]["s"]["tok"]] += 20 * r
    return len(R), sum(r > 0 for r in R) / len(R), 20 * sum(R), sum(sorted(by.values())[:-3])
conds = []
for f in range(len(NOM)):
    for qq in (25, 50, 75):
        c_ = np.percentile(X[tr, f], qq)
        conds.append((f"{NOM[f]} <= {c_:.3g}", X[:, f] <= c_)); conds.append((f"{NOM[f]} > {c_:.3g}", X[:, f] > c_))
p(f"FILTROS al cruzar {NIV*1000:.0f}k en mig180 | cruces {len(I)} | entrena {len(tr)} (hasta {time.strftime('%Y-%m-%d', time.gmtime(T_[o_[cut-1]]))}) | prueba {len(te)} | costos 6 %")
for en in SAL:
    n, ac, u, s3_ = met(te, en); n2, ac2, u2, _ = met(tr, en)
    p(f"\n== Salida {en} | BASE sin filtro: entrena n {n2} acierto {ac2*100:.0f} % {u2:+.0f} | PRUEBA n {n} acierto {ac*100:.0f} % {u:+.0f} sin top3 {s3_:+.0f}")
    cand = []
    for k in (1, 2):
        for comb in itertools.combinations(range(len(conds)), k):
            m = np.logical_and.reduce([conds[c][1] for c in comb])
            itr = tr[m[tr]]
            if len(itr) < 25: continue
            n_, a_, u_, s_ = met(itr, en)
            if s_ > 0: cand.append((s_, u_, a_, n_, comb, m))
    cand.sort(key=lambda z: -z[0])
    p(f"   filtros positivos sin top3 en entrenamiento: {len(cand)} | los 10 mejores medidos en PRUEBA (sin cambiar):")
    pos = 0
    for s_, u_, a_, n_, comb, m in cand[:10]:
        n, ac, u, s3_ = met(te[m[te]], en); pos += u > 0 and s3_ > 0
        p(f"   {' Y '.join(conds[c][0] for c in comb)} | entrena n {n_} {a_*100:.0f} % {u_:+.0f} s3 {s_:+.0f} | PRUEBA n {n} {ac*100:.0f} % {u:+.0f} s3 {s3_:+.0f}")
    allp = [met(te[z[5][te]], en) for z in cand]
    p(f"   de TODOS los {len(cand)} filtros elegidos en entrenamiento: positivos en prueba {sum(1 for z in allp if z[2] > 0)} ({100*sum(1 for z in allp if z[2] > 0)/max(1,len(cand)):.0f} %), y sin top3 {sum(1 for z in allp if z[3] > 0)}; top10 que se sostienen: {pos}")
open(f"datos/estudios/integral/solana_filtros_{int(NIV*1000)}k.txt", "w").write("\n".join(O) + "\n")
