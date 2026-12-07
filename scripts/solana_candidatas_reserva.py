"""Prueba FUERA DE MUESTRA de las 2 candidatas congeladas en mig180 (6-dic 23:37 UTC, datos/estudios/integral/solana_candidatas_mig180.json)
y del modelo integral. Nada se ajusta aquí: reglas, salidas y modelo quedan como se congelaron.
Universos de prueba: (1) RESERVA = tokens mig180 (Z) que NO estaban bajados al congelar ('tokens_vistos'); (2) M = migraciones del grabador
(4-dic en adelante, sin sesgo, nunca usadas para elegir). Cada línea: n, acierto, USD (20 c/u, costos 6 %), sin top3, mitades al azar,
cartera 100 y reinvirtiendo; al lado BASE sin filtro del mismo nivel y salida. Reutilizable a diario (Fran 7-dic).
Salida: datos/estudios/integral/solana_candidatas_reserva.txt"""
import os, json, csv
os.environ["UNIV"] = "ZM"; os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_rango.py").read()
exec(src[src.index("import os"):src.index("CAND = []")].replace('p2(f"SOLANA', 'pass  # ').replace('p2("Velocidad', 'pass  # '))
import time
CJ = json.load(open("datos/estudios/integral/solana_candidatas_mig180.json")); VISTOS = set(CJ["tokens_vistos"])
CANDS = [("A 0,5M vel<=20, TP x2/piso -35/máx 6 h", 0.5, 20, None, "TP x2 / piso -35 % / máx 6 h"),
         ("B 0,3M vel<=10 ret<=15 %, TP x2/piso -20", 0.3, 10, .15, "TP x2 / piso -20 %")]
def univ(x):
    s = x["s"]
    if s["u"] == "M": return "M"
    return "Zvisto" if s["tok"] in VISTOS else "Zreserva"
O2 = []
def q(*z): O2.append(" ".join(str(y) for y in z)); print(*z, flush=True)
rng = random.Random(7)
def linea(I, en):
    if not I: return "n 0"
    R = [res(i, en) for i in I]; tot = sum(20 * r[0] for r in R); ac = sum(r[0] > 0 for r in R) / len(R)
    t = f"n {len(I)} | acierto {ac*100:.0f} % | {tot:+.1f} USD | sin top3 {s3(I, R)[0]:+.1f} | cartera 100 {cartera(R):+.1f} | reinv {cartera(R, True):+.1f}"
    if len(I) >= 10:
        ok = 0
        for _ in range(1000):
            idx = list(range(len(I))); rng.shuffle(idx); h = len(idx) // 2
            ok += sum(20 * R[j][0] for j in idx[:h]) > 0 and sum(20 * R[j][0] for j in idx[h:]) > 0
        t += f" | mitades ambas + {ok/10:.0f} %"
    else: t += " | pocos casos"
    return t
cnt = collections.Counter(univ({"s": s}) if s["u"] != "M" else "M" for s in T)
q(f"PRUEBA FUERA DE MUESTRA candidatas mig180 | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | tokens con velas válidas: Z visto {cnt['Zvisto']} | Z reserva {cnt['Zreserva']} | M grabador {cnt['M']} | costos {COST*100:.0f} %")
for nom, L, v, rt, en in CANDS:
    q(""); q(nom)
    for u in ("Zvisto", "Zreserva", "M"):
        I = [i for i, x in enumerate(S) if univ(x) == u and x["L"] == L and x["vel"] <= v and (rt is None or x["retro"] <= rt)]
        B = [i for i, x in enumerate(S) if univ(x) == u and x["L"] == L]
        et = {"Zvisto": "en muestra (donde se eligió)", "Zreserva": "RESERVA (fuera de muestra)", "M": "M grabador (fuera de muestra)"}[u]
        q(f"   {et}: {linea(I, en)}"); q(f"      BASE sin filtro (todo cruce {L}M, misma salida): {linea(B, en)}")
        if u != "Zvisto":
            for i in sorted(I, key=lambda i: -res(i, en)[0])[:3]:
                s, k = S[i]["s"], S[i]["k"]
                q(f"      caso {s['tok']} | {time.strftime('%Y-%m-%d %H:%M', time.gmtime(s['ts'][k]))} | {res(i, en)[0]*100:+.0f} % | vol vela entrada {s['vo'][k+1]:.0f} USD | https://dexscreener.com/solana/{s['tok']}")
# modelo integral: entrena en Z visto, prueba en Z reserva y M
from sklearn.ensemble import HistGradientBoostingClassifier
A = collections.defaultdict(list)
for fa, col in (("datos/vector_profundo.tsv", "primera_compra"), ("datos/vector_ops_A_289.tsv", "primera_compra"), ("datos/consenso_A_compras.tsv", "ts")):
    for r in csv.DictReader(open(fa), delimiter="\t"):
        try: A[r["token"]].append((float(r[col]), r["billetera"]))
        except Exception: pass
EN = "TP x2 / piso -50 %"; X, Y, U, I = [], [], [], []
for i, x in enumerate(S):
    if x["L"] > 0.5: continue
    s, k = x["s"], x["k"]; ts, c, o, vo, mc = s["ts"], s["c"], s["o"], s["vo"], s["mc"]; t = ts[k]
    w60 = (ts > t - 3600) & (ts <= t); w6 = (ts > t - 21600) & (ts <= t); w30 = (ts > t - 1800) & (ts <= t)
    m60 = vo[w60].mean() if w60.any() else 0
    X.append([x["L"], (t - s["t0"]) / 3600, vo[w60].sum() / (mc[k] * 1e6), vo[w6].sum() / (mc[k] * 1e6),
              c[k] / c[max(0, np.searchsorted(ts, t - 3600))] - 1, float((c[w30] > o[w30]).mean()) if w30.any() else 0,
              vo[k] / m60 if m60 else 0, x["vel"], x["retro"], time.gmtime(t).tm_hour,
              len({b for tt, b in A.get(s["tok"], []) if tt <= t}), len({b for tt, b in A.get(s["tok"], []) if t - 21600 <= tt <= t})])
    Y.append(1 if res(i, EN)[0] > 0 else 0); U.append(univ(x)); I.append(i)
X = np.nan_to_num(np.array(X, dtype=float), posinf=1e6); Y = np.array(Y); U = np.array(U); I = np.array(I)
tr = U == "Zvisto"
mod = HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.05, random_state=0).fit(X[tr], Y[tr])
p = mod.predict_proba(X)[:, 1]
q(""); q(f"MODELO INTEGRAL (gradient boosting, cruces 0,1-0,5M, objetivo x2 antes de -50 %, salida TP x2/piso -50): entrena en Z visto n {tr.sum()} (acierto base {Y[tr].mean()*100:.0f} %; equilibrio ~39 %)")
for u in ("Zreserva", "M"):
    m = U == u
    q(f"   {u} BASE sin filtro: {linea(list(I[m]), EN)}")
    for pc in (0.8, 0.9):
        c_ = np.quantile(p[tr], pc); sel = list(I[m & (p >= c_)])
        q(f"   {u} top {100-pc*100:.0f} % (prob >= {c_:.2f}, corte fijado en entrenamiento): {linea(sel, EN)}")
open("datos/estudios/integral/solana_candidatas_reserva.txt", "w").write("\n".join(O2) + "\n")
