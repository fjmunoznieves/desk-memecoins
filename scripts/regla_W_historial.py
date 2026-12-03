"""Integral 3-dic (34), Fran 15:10 UTC: la regla congelada (descarte liq/MC > 138 %, puntaje W a los 0 min, mejor 10 % corte de m1,
TP x2 / piso -35 % realista) sobre TODO el historial: sombra (m1 con puntaje de validación cruzada, m2 con modelo de m1) + TODOS los
tokens nuevos del universo (no solo comparables). Una sola cartera cronológica con tope 100 USD (20/entrada, máx 5, 1 por token).
Por cadena, por semana y sin top3. Paper, solo estudio."""
import runpy, io, contextlib, collections, datetime as dt
import numpy as np
from sklearn.model_selection import KFold
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/puntaje_W.py")
filas, corte, modelo, tope, W, sal, ok, usd, gv = g["filas"], g["corte"], g["modelo"], g["tope"], g["W"], g["sal"], g["ok"], g["usd"], g["gv"]
X, Y, INFO = filas(0); keys = list(X[0].keys())
idx = [i for i, x in enumerate(X) if ok(x["liq_mc"])]
A = np.array([[np.nan if X[i][k] is None else float(X[i][k]) for k in keys] for i in idx]); I = [INFO[i] for i in idx]
y = np.array([W(i["v"], i["ent"], i["p_in"]) for i in I]); m1 = np.array([i["e"]["ts"] < corte for i in I]); i1 = np.where(m1)[0]
s = np.zeros(len(I))
for tr, te in KFold(5, shuffle=True, random_state=0).split(i1): s[i1[te]] = modelo().fit(A[i1[tr]], y[i1[tr]]).predict_proba(A[i1[te]])[:, 1]
mod = modelo().fit(A[m1], y[m1]); s[~m1] = mod.predict_proba(A[~m1])[:, 1]; thr = np.quantile(s[m1], 0.9)
E = []
for i, sc, b in zip(I, s, m1):
    E.append(dict(fuente="sombra m1" if b else "sombra m2", ts=i["e"]["ts"], tok=i["e"]["tok"], sym=i["e"].get("sym"), cad=i["e"]["cad"], v=i["v"], ent=i["ent"], p=i["p_in"], sc=sc))
N = [n for n in gv["mc_ok"] if ok(n["x"]["liq_mc"]) and n["v"][1][4]]
sn = mod.predict_proba(np.array([[0.0 if k in ("ret_k", "max_k", "dd_k", "volmc_k", "verdes_k") else (np.nan if n["x"][k] is None else float(n["x"][k])) for k in keys] for n in N]))[:, 1]
for n, sc in zip(N, sn): E.append(dict(fuente="nuevos", ts=n["ts"], tok=n["tok"], sym=n["sym"], cad=n["cad"], v=n["v"], ent=1, p=n["v"][1][4], sc=sc))
sel = [e for e in E if e["sc"] >= thr]
for e in sel: e["z"] = sal(e["v"], e["ent"], e["p"]); e["u"] = usd(e["z"][2]); e["w"] = W(e["v"], e["ent"], e["p"])
out = []; p = out.append
def linea(lab, L, p=None):
    p = p or (lambda s: out.append(s))
    if not L: p(f"  {lab}: 0"); return
    u = sorted((e["u"] for e in L), reverse=True)
    p(f"  {lab}: n {len(L)} | acierto {sum(e['w'] for e in L)/len(L)*100:.0f} % | {sum(u):+.0f} USD | sin top3 {sum(u[3:]):+.0f} | tope100 {tope([(e['z'][0], e['z'][1], e['u']) for e in L])[0]:+.0f} | por entrada {sum(u)/len(u):+.2f}")
p(f"Regla congelada (corte {thr:.3f}) sobre todo el historial: {len(E)} tokens evaluables tras descarte, {len(sel)} entradas ({len(sel)/len(E)*100:.0f} %).")
p(f"Fechas {dt.datetime.fromtimestamp(min(e['ts'] for e in sel), dt.UTC):%d-%b} a {dt.datetime.fromtimestamp(max(e['ts'] for e in sel), dt.UTC):%d-%b}.")
linea("TODO junto (una cartera)", sel)
for f in ("sombra m1", "sombra m2", "nuevos"): linea(f, [e for e in sel if e["fuente"] == f])
for c in ("solana", "bsc", "robinhood"): linea(c, [e for e in sel if e["cad"] == c])
p("Por semana:")
W_ = collections.defaultdict(list)
for e in sel: W_[dt.datetime.fromtimestamp(e["ts"], dt.UTC).strftime("%G-S%V")].append(e)
for w in sorted(W_): linea(w, W_[w])
p("Mejores y peores 5:")
for e in sorted(sel, key=lambda e: -e["u"])[:5] + sorted(sel, key=lambda e: e["u"])[:5]:
    p(f"  {e['sym']} | {e['cad']} | {e['tok']} | {e['fuente']} | x{e['z'][2]:.2f} {e['u']:+.1f}")
open("datos/estudios/integral/regla_W_historial_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
# Mismo historial limitado a la población de la sombra (nuevos: edad <= 6 h, MC <= 4,4M, fuera del primer barrido; definido en el estudio 2)
comp = {gv["mc_ok"][i]["tok"] for i in gv["comp"]}
sel2 = [e for e in sel if e["fuente"] != "nuevos" or e["tok"] in comp]
out2 = []; p = out2.append
p("\nSolo población tipo sombra (tokens jóvenes):")
_o = out; out = out2
linea("TODO junto (una cartera)", sel2)
for c in ("solana", "bsc", "robinhood"): linea(c, [e for e in sel2 if e["cad"] == c])
p("  Tokens nuevos NO comparables (viejos o grandes) que la regla tomaría:")
linea("    no comparables", [e for e in sel if e["fuente"] == "nuevos" and e["tok"] not in comp])
open("datos/estudios/integral/regla_W_historial_3dic.txt", "a").write("\n".join(out2) + "\n")
print("\n".join(out2))
