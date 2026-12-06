"""Dentro de los casos que pasan las 3 reglas de rango congeladas (6-dic 09:30 UTC), ¿alguna otra variable separa ganadores de perdedores?
Fran 6-dic 09:43 UTC. Solo descriptivo sobre el historial; NO cambia las reglas congeladas. Variables medidas en el momento del cruce (solo pasado):
velas (edad, volumen 1 h y 6 h / MC, subida 1 h, MC al cruzar / nivel, velocidad, retroceso), A (consenso_A_compras antes del cruce),
escaneo (última fila de universo_escaneos antes del cruce: liq/MC, holders, top_holders, traders1h, netos1h, organic_score).
Terciles: n, acierto, USD; para la mejor separación: mitades al azar y sin top3. Salida datos/estudios/integral/solana_rango_variables.txt"""
import os, csv
os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_rango_forward.py").read()
exec(src[src.index("import os"):src.index("O2 = []")])
A = collections.defaultdict(list)
for r in csv.DictReader(open("datos/consenso_A_compras.tsv"), delimiter="\t"):
    try: A[r["token"]].append((float(r["ts"]), r["billetera"]))
    except: pass
for fa in ("datos/vector_profundo.tsv", "datos/vector_ops_A_289.tsv"):  # primera compra de cada A en el año (Fran 6-dic 10:00: usar el trabajo integral)
    for r in csv.DictReader(open(fa), delimiter="\t"):
        try: A[r["token"]].append((float(r["primera_compra"]), r["billetera"]))
        except: pass
U = collections.defaultdict(list)
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if r.get("cadena") == "solana": U[r["token"]].append(r)
def fnum(x):
    try: return float(x)
    except: return float("nan")
O3 = []; rng = random.Random(7)
def q3(*z): O3.append(" ".join(str(y) for y in z)); print(*z, flush=True)
q3(f"VARIABLES DENTRO DE LAS 3 REGLAS (universo {os.environ.get('UNIV', 'VM')}, descriptivo; reglas congeladas sin cambios; C = tokens de billeteras A 180 días, SESGADO)")
for nom, L, v, rt, en in REGLAS:
    I = [i for i, x in enumerate(S) if x["L"] == L and x["vel"] <= v and (rt is None or x["retro"] <= rt)]
    F = []
    for i in I:
        x = S[i]; s = x["s"]; k = x["k"]; ts, mc, vo, c = s["ts"], s["mc"], s["vo"], s["c"]; t = ts[k]
        f = dict(edad_h=(t - s["t0"]) / 3600 if s.get("t0") else float("nan"),
                 vol1h_mc=vo[(ts > t - 3600) & (ts <= t)].sum() / (mc[k] * 1e6), vol6h_mc=vo[(ts > t - 21600) & (ts <= t)].sum() / (mc[k] * 1e6),
                 sube1h=c[k] / c[max(0, np.searchsorted(ts, t - 3600))] - 1, mc_sobre_nivel=mc[k] / L, vel=x["vel"], retro=x["retro"])
        a = [b for tt, b in A.get(s["tok"], []) if t - 6 * 3600 <= tt <= t]
        f["A_6h_billeteras"] = len(set(a))
        f["A_antes_total"] = len({b for tt, b in A.get(s["tok"], []) if tt <= t})
        fil = [r for r in U.get(s["tok"], []) if fnum(r["ts"]) <= t]
        if fil:
            r = fil[-1]; m = fnum(r["mc"])
            f.update(liq_mc=fnum(r["liq"]) / m if m else float("nan"), holders=fnum(r["holders"]), top_holders=fnum(r["top_holders"]),
                     traders1h=fnum(r["traders1h"]), netos1h=fnum(r["netos1h"]), organic=fnum(r["organic_score"]))
        F.append((i, f, res(i, en)))
    tot = sum(20 * r[0] for _, _, r in F); gan = sum(r[0] > 0 for _, _, r in F)
    q3(f"\n=== {nom}: n {len(F)} | acierto {100*gan/len(F):.0f} % | {tot:+.0f} USD | con fila de escaneo antes del cruce: {sum('liq_mc' in f for _, f, _ in F)} | con A en 6 h previas: {sum(f['A_6h_billeteras']>0 for _, f, _ in F)}")
    claves = ["edad_h", "vol1h_mc", "vol6h_mc", "sube1h", "mc_sobre_nivel", "vel", "retro", "A_6h_billeteras", "A_antes_total", "liq_mc", "holders", "top_holders", "traders1h", "netos1h", "organic"]
    mejor = None
    for kk in claves:
        P = [(f[kk], i, r) for i, f, r in F if kk in f and f[kk] == f[kk]]
        if len(P) < 15: q3(f"   {kk}: solo {len(P)} casos con dato, no se evalúa"); continue
        if kk in ("A_6h_billeteras", "A_antes_total"):
            grupos = [("sin A", [p for p in P if p[0] == 0]), ("con A", [p for p in P if p[0] > 0])]
        else:
            qs = np.quantile([p[0] for p in P], [1/3, 2/3])
            grupos = [("bajo", [p for p in P if p[0] <= qs[0]]), ("medio", [p for p in P if qs[0] < p[0] <= qs[1]]), ("alto", [p for p in P if p[0] > qs[1]])]
        txt = []
        for g, G in grupos:
            if not G: txt.append(f"{g} n0"); continue
            u = sum(20 * p[2][0] for p in G); txt.append(f"{g} n{len(G)} {100*sum(p[2][0]>0 for p in G)/len(G):.0f} % {u:+.0f}")
            if len(G) >= 15:
                Ii = [p[1] for p in G]; Rr = [p[2] for p in G]; s3v = s3(Ii, Rr)[0]
                ok = 0
                for _ in range(1000):
                    idx = list(range(len(G))); rng.shuffle(idx); h = len(idx) // 2
                    ok += sum(20 * Rr[j][0] for j in idx[:h]) > 0 and sum(20 * Rr[j][0] for j in idx[h:]) > 0
                cand = (u / len(G), kk, g, len(G), u, s3v, ok / 10, sum(20 * p[2][0] for p in G if S[p[1]]["s"]["u"] == "M"), sum(S[p[1]]["s"]["u"] == "M" for p in G))
                if mejor is None or cand[0] > mejor[0]: mejor = cand
        q3(f"   {kk}: " + " | ".join(txt) + (f" | cortes {qs[0]:.3g} / {qs[1]:.3g}" if kk not in ("A_6h_billeteras", "A_antes_total") else ""))
    if mejor:
        q3(f"   >> grupo con más USD por entrada (n>=15): {mejor[1]} {mejor[2]} n{mejor[3]} {mejor[4]:+.0f} | sin top3 {mejor[5]:+.0f} | mitades ambas + {mejor[6]:.0f} % | M grabador n{mejor[8]} {mejor[7]:+.0f}  (criterio de búsqueda: elegido mirando el historial, NO es regla)")
open("datos/estudios/integral/solana_rango_variables" + ("" if os.environ.get("UNIV", "VM") == "VM" else "_" + os.environ["UNIV"]) + ".txt", "w").write("\n".join(O3) + "\n")
