"""Integral 3-dic (10): perfil al verlos de GANADORES vs PERDEDORES por tramo de MC (pedido de Fran: tabla tipo consensos, para tener
rango de acción). Muestra: 1.610 de la sombra con velas GT 1 min (series completas, sin datos inválidos).
Ganador = x2 por cierre antes de -50 % en 24 h desde la entrada (cierre del minuto siguiente a verlos). Perdedor = -50 % por cierre primero.
Variables solo de antes o en el momento de verlos (fila del escaneo con ts <= verlo + 120 s; temperatura = día anterior / mediana 30 d).
Rango de acción = tercil (cortes con la mitad 1 de fechas) con más ganadores en m1, y cómo le fue en m2 (fuera de muestra). Paper."""
import runpy, io, contextlib, csv, json, statistics as st, datetime as dt, collections
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/noentramos_an.py")
T = [e for e in g["T"] if (e["cob"] >= 20 or not e["viva"]) and not ((e["liq_mc"] is not None and e["liq_mc"] < 1) or (e["c1"] is not None and e["c1"] > 1e5))]
num = lambda x: (float(x) if x not in ("", None, "None", "nan") else None)
U = collections.defaultdict(list)
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"): U[r["token"]].append(r)
D = "datos/estudios/temperatura/"
pf = {dt.datetime.fromtimestamp(int(t), dt.UTC).date(): float(v) for t, v in json.load(open(D + "pumpfun_vol.json"))["totalDataChart"]}
def temp(d):
    y = d - dt.timedelta(days=1); prev = [pf[y - dt.timedelta(days=k)] for k in range(1, 31) if y - dt.timedelta(days=k) in pf]
    return pf[y] / st.median(prev) if y in pf and len(prev) >= 20 else None
for e in T:
    rows = [r for r in U.get(e["tok"], []) if int(r["ts"]) <= e["ts"] + 120]
    r = rows[-1] if rows else {}
    e["edad"] = num(r.get("edad_h")); e["holders"] = num(r.get("holders")); e["hchg1h"] = num(r.get("hold_chg1h")); e["netos1h"] = num(r.get("netos1h"))
    e["v5mc"] = e["v5"] / e["mc"] * 100 if e["v5"] is not None and e["mc"] else None
    e["temp"] = temp(dt.datetime.fromtimestamp(e["ts"], dt.UTC).date())
    pre = [c for c in g["V"].get(e["tok"], [])] if "V" in g else []
    e["res"] = None
    for c in e["v"]:
        x = c[4] / e["p0"]
        if x >= 2: e["res"] = "G"; break
        if x <= 0.5: e["res"] = "P"; break
    if e["res"] is None: e["res"] = "N"
corte = sorted(e["ts"] for e in T)[len(T) // 2]
FEAT = [("MC al verlos (k)", "mc", 1e-3), ("Edad (h)", "edad", 1), ("Liquidez / MC (%)", "liq_mc", 1), ("Subida 1 h (%)", "c1", 1), ("Cambio 5 min (%)", "c5", 1),
        ("Volumen 5 min (k USD)", "v5", 1e-3), ("Volumen 5 min / MC (%)", "v5mc", 1), ("Compras/ventas 5 min", "bs5", 1), ("Holders", "holders", 1),
        ("Holders cambio 1 h (%)", "hchg1h", 1), ("Netos 1 h", "netos1h", 1), ("Temperatura pump.fun", "temp", 1)]
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
BANDS = [(0, 3e4, "<30k"), (3e4, 1e5, "30-100k"), (1e5, 2.5e5, "100-250k"), (2.5e5, 1e6, "250k-1M"), (1e6, 1e13, "1M+"), (0, 1e13, "TODOS")]
for a, b, lab in BANDS:
    L = [e for e in T if e["mc"] and a <= e["mc"] < b]
    if len(L) < 40: continue
    G = [e for e in L if e["res"] == "G"]; P = [e for e in L if e["res"] == "P"]
    p(f"\n=== MC al verlos {lab}: n {len(L)} | ganadores {len(G)} ({len(G)/len(L)*100:.0f} %) | perdedores {len(P)} ({len(P)/len(L)*100:.0f} %) | resto ni x2 ni -50 % {len(L)-len(G)-len(P)}")
    p("  Variable | mediana ganadores | mediana perdedores | rango de acción (tercil elegido en m1) | ganadores m1 -> m2 dentro del rango (base m1 / m2)")
    M1 = [e for e in L if e["ts"] < corte]; M2 = [e for e in L if e["ts"] >= corte]
    b1 = sum(e["res"] == "G" for e in M1) / max(len(M1), 1) * 100; b2 = sum(e["res"] == "G" for e in M2) / max(len(M2), 1) * 100
    for nom, k, f in FEAT:
        gv = [e[k] * f for e in G if e[k] is not None]; pv = [e[k] * f for e in P if e[k] is not None]
        X = sorted(e[k] for e in M1 if e[k] is not None)
        if len(gv) < 5 or len(pv) < 5 or len(X) < 30: continue
        q1, q2 = X[len(X) // 3], X[2 * len(X) // 3]
        tr = [("<", lambda x: x < q1, f"< {q1*f:.3g}"), ("m", lambda x: q1 <= x < q2, f"{q1*f:.3g} a {q2*f:.3g}"), (">", lambda x: x >= q2, f">= {q2*f:.3g}")]
        best = None
        for _, c, txt in tr:
            S1 = [e for e in M1 if e[k] is not None and c(e[k])]
            if len(S1) >= 15:
                w = sum(e["res"] == "G" for e in S1) / len(S1) * 100
                if best is None or w > best[0]: best = (w, c, txt, len(S1))
        if best is None: continue
        S2 = [e for e in M2 if e[k] is not None and best[1](e[k])]
        w2 = sum(e["res"] == "G" for e in S2) / len(S2) * 100 if S2 else float("nan")
        marca = "SE SOSTIENE" if S2 and w2 > b2 + 3 and best[0] > b1 + 3 else ("débil" if S2 and w2 > b2 else "no se sostiene")
        p(f"  {nom:24s} | {st.median(gv):10.3g} | {st.median(pv):10.3g} | {best[2]:22s} | m1 {best[0]:3.0f} % (n {best[3]}) -> m2 {w2:3.0f} % (n {len(S2)}) | base {b1:.0f} / {b2:.0f} % | {marca}")
open("datos/estudios/integral/perfil_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
