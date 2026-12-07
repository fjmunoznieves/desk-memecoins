"""Descarte POR CAPAS (Fran 7-dic 11:30 UTC: "existen muchos tokens que llegan a lo deseado ... debe existir algo en común ... ir descartando
por capas hasta llegar a nuestros objetivos"). Universo Z (mig180, 180 d, sin sesgo). Señal = cruce de NIV. Ganador = llega a x2 (TP x2)
antes de -50 %. Cada capa = descartar los tokens con un rasgo en la zona donde casi no hay ganadores (rasgo <= o > cuantil 10..90 de
entrenamiento). Codicioso: en cada capa se elige el descarte que más sube el acierto en ENTRENAMIENTO (60 % más viejo) conservando
>= 75 % de los ganadores que quedan. Se aplica igual a PRUEBA (40 % más nuevo). Reporta por capa: quedan, ganadores, acierto, USD y sin top3.
Salida: datos/estudios/integral/solana_capas_<NIV>k.txt"""
import os, csv
os.environ["UNIV"] = "Z"; os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_rango.py").read()
exec(src[src.index("import os"):src.index("CAND = []")].replace('p2(f"SOLANA', 'pass  # ').replace('p2("Velocidad', 'pass  # '))
import time
NIV = float(os.environ.get("NIV", "0.1")); EN = "TP x2 / piso -50 %"
A = collections.defaultdict(list)
for fa, col in (("datos/vector_profundo.tsv", "primera_compra"), ("datos/vector_ops_A_289.tsv", "primera_compra"), ("datos/consenso_A_compras.tsv", "ts")):
    for r in csv.DictReader(open(fa), delimiter="\t"):
        try: A[r["token"]].append((float(r[col]), r["billetera"]))
        except Exception: pass
NOM = ["edad desde migración (h)", "vol 1 h / MC", "vol 6 h / MC", "subida 1 h", "% velas verdes 30 min", "vol vela cruce / media 60",
       "velocidad desde la mitad (min)", "retroceso en el tramo", "hora UTC", "billeteras A antes", "velas con trades 60 min",
       "caída máx desde el pico previo", "MC máx previo / nivel", "vol 5 min / MC", "subida 5 min"]
X, I, T_ = [], [], []
for i, x in enumerate(S):
    if abs(x["L"] - NIV) > 1e-9: continue
    s, k = x["s"], x["k"]; ts, c, o, vo, mc = s["ts"], s["c"], s["o"], s["vo"], s["mc"]; t = ts[k]
    w60 = (ts > t - 3600) & (ts <= t); w6 = (ts > t - 21600) & (ts <= t); w30 = (ts > t - 1800) & (ts <= t); w5 = (ts > t - 300) & (ts <= t)
    m60 = vo[w60].mean() if w60.any() else 0; pk = mc[:k + 1].max()
    X.append([(t - s["t0"]) / 3600, vo[w60].sum() / (mc[k] * 1e6), vo[w6].sum() / (mc[k] * 1e6), c[k] / c[max(0, np.searchsorted(ts, t - 3600))] - 1,
              float((c[w30] > o[w30]).mean()) if w30.any() else 0, vo[k] / m60 if m60 else 0, x["vel"], x["retro"], time.gmtime(t).tm_hour,
              len({b for tt, b in A.get(s["tok"], []) if tt <= t}), int((w60 & (vo > 0)).sum()),
              1 - mc[:k + 1].min() / pk if pk else 0, pk / NIV, vo[w5].sum() / (mc[k] * 1e6), c[k] / c[max(0, np.searchsorted(ts, t - 300))] - 1])
    I.append(i); T_.append(t)
X = np.nan_to_num(np.array(X, float), posinf=1e6); I = np.array(I); o_ = np.argsort(T_); X, I = X[o_], I[o_]
R = np.array([res(int(i), EN)[0] for i in I]); W = R > 0
cut = int(len(I) * 0.6); tr = np.zeros(len(I), bool); tr[:cut] = True; te = ~tr
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def lin(m):
    if m.sum() == 0: return "quedan 0"
    by = collections.defaultdict(float)
    for j in np.where(m)[0]: by[S[int(I[j])]["s"]["tok"]] += 20 * R[j]
    return f"quedan {m.sum()} | ganadores {(W & m).sum()} | acierto {100*W[m].mean():.0f} % | {20*R[m].sum():+.0f} USD | sin top3 {sum(sorted(by.values())[:-3]):+.0f}"
p(f"DESCARTE POR CAPAS al cruzar {NIV*1000:.0f}k | mig180 sin sesgo | cruces {len(I)} | entrena {tr.sum()} (jun→{time.strftime('%d-%b', time.gmtime(T_[o_[cut-1]]))}) | prueba {te.sum()} | ganador = x2 antes de -50 % | equilibrio ~39 %")
p(f"capa 0 (todos): ENTRENA {lin(tr)} || PRUEBA {lin(te)}")
vivo = np.ones(len(I), bool); usadas = []
for capa in range(1, 7):
    best = None
    for f in range(len(NOM)):
        for qq in range(10, 100, 10):
            c_ = np.percentile(X[tr & vivo, f], qq)
            for lado in ("<=", ">"):
                desc = (X[:, f] <= c_) if lado == "<=" else (X[:, f] > c_)
                q_ = vivo & ~desc; a = tr & q_; b = tr & vivo
                if a.sum() < 20 or (W & a).sum() < 0.75 * (W & b).sum(): continue
                g = W[a].mean()
                if best is None or g > best[0]: best = (g, f, lado, c_, q_)
    if best is None or best[0] <= W[tr & vivo].mean() + 0.01: break
    g, f, lado, c_, vivo = best
    p(f"capa {capa}: descarta {NOM[f]} {lado} {c_:.3g} | ENTRENA {lin(tr & vivo)} || PRUEBA {lin(te & vivo)}")
open(f"datos/estudios/integral/solana_capas_{int(NIV*1000)}k.txt", "w").write("\n".join(O) + "\n")
