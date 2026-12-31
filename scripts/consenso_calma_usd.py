"""Pendiente revisión 5 semanas (8-dic): factor calma vs frenesí de los consensos A llevado a plata (USD) con velas GT.
Reusa la sección (1) de factor_temp_an.py (consenso = 1.ª compra del 2.º operador A; compradores únicos en los 60 s siguientes,
filas 'min' de la escucha). Entrada = cierre de la 1.ª vela GT con inicio >= t2+60 s (máx 5 min de hueco). Salidas por cierre:
(a) TP x2 / piso -50 % / 24 h (la del estudio del 3-dic) y (b) TP x1,5 / piso -25 % / 6 h. 20 USD por entrada, costos 6 % y 2 %.
Grupos: calma = 0 compradores con el token seguido (filas 'min' en su 1.ª hora); frenesí = >=61 compradores. Paper, estudio."""
import datetime as dt, statistics as st
src = open("scripts/factor_temp_an.py").read().split("p(\"(1) FACTOR CONSENSO")[0]
g = {}; exec(src, g)
CONS, POOL, filas = g["CONS"], g["POOL"], g["filas"]
OUT = "datos/estudios/integral/consenso_calma_usd.txt"

def serie(k, te):
    best = None
    for vs in POOL.get(k, []):
        ent = [x for x in vs if x[0] >= te]
        if ent and ent[0][0] - te <= 300 and (best is None or len(ent) > len(best)): best = ent
    return best

def sim(b, tp, sl, h):
    e0 = b[0][1]; t0 = b[0][0]; last = e0
    for ts, c in b[1:]:
        if ts > t0 + h * 3600: break
        last = c
        if c >= tp * e0 or c <= sl * e0: return c / e0
    return last / e0

out = []; pr = lambda *a: out.append(" ".join(str(x) for x in a))
F = [f for f in filas if f["W"] == 60]
for f in F:
    b = serie(f["k"], f["t2"] + 60); f["b"] = b
    f["m_a"] = sim(b, 2, 0.5, 24); f["m_b"] = sim(b, 1.5, 0.75, 6)
med = sorted(f["t2"] for f in F)[len(F) // 2]
d0 = dt.datetime.fromtimestamp(min(f["t2"] for f in F), dt.UTC); d1 = dt.datetime.fromtimestamp(max(f["t2"] for f in F), dt.UTC)
pr(f"CONSENSOS A (2.º operador) {d0:%d-%m %H:%M} -> {d1:%d-%m %H:%M} UTC con vela GT de entrada: n {len(F)}. 20 USD por entrada. Mitad 2 desde {dt.datetime.fromtimestamp(med, dt.UTC):%d-%m %H:%M}.")
pr("Precio solo de velas GT (escucha/velas_*.tsv); salida al cierre de la vela que cruza el nivel.")
GR = [("TODOS (BASE sin filtro de calma/frenesí)", lambda f: True),
      ("calma: 0 compradores en 60 s, token seguido", lambda f: f["nb"] == 0 and f["seguido"]),
      ("0 compradores sin filas (no seguido)", lambda f: f["nb"] == 0 and not f["seguido"]),
      ("1-60 compradores", lambda f: 1 <= f["nb"] <= 60),
      ("frenesí: >=61 compradores", lambda f: f["nb"] >= 61)]
for sal, key in (("TP x2 / piso -50 % / 24 h", "m_a"), ("TP x1,5 / piso -25 % / 6 h", "m_b")):
    for cost in (0.06, 0.02):
        pr(f"\nSalida {sal}, costos {cost:.0%}")
        for nom, fn in GR:
            G = [f for f in F if fn(f)]
            if not G: continue
            u = [20 * f[key] * (1 - cost) - 20 for f in G]
            gan = [x for x in u if x > 0]; per = [x for x in u if x <= 0]
            s3 = sum(sorted(u)[:-3]) if len(u) > 3 else 0
            m1 = sum(x for x, f in zip(u, G) if f["t2"] < med); m2 = sum(x for x, f in zip(u, G) if f["t2"] >= med)
            pr(f"  {nom:45s} n {len(G):3d} | ganan {len(gan):3d} {sum(gan):+8.1f} | pierden {len(per):3d} {sum(per):+8.1f} | neto {sum(u):+8.1f} | sin top3 {s3:+8.1f} | m1 {m1:+7.1f} m2 {m2:+7.1f}" + (" (pista débil)" if len(G) < 30 else ""))
# auditoría: el mejor caso de calma
C = sorted([f for f in F if f["nb"] == 0 and f["seguido"]], key=lambda f: -f["m_a"])[:3]
pr("\nAuditoría top3 calma (token, entrada GT, múltiplo salida a):")
for f in C: pr(f"  {f['k']} t2 {dt.datetime.fromtimestamp(f['t2'], dt.UTC):%d-%m %H:%M} entrada {f['b'][0][1]:.3e} m_a {f['m_a']:.2f} m_b {f['m_b']:.2f}")
open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))

# ---- consenso MADURO (token con >=7 días al consenso): nacimiento = ts - edad_h de universo_escaneos/ligero (+ meta de la escucha)
import csv as _csv
nac = {}
for fu in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
    for r in _csv.DictReader(open(fu), delimiter="\t"):
        try: nac.setdefault(r["token"], int(r["ts"]) - float(r["edad_h"]) * 3600)
        except (ValueError, TypeError): pass
def _iso(x):
    try: return dt.datetime.fromisoformat(x.replace("Z", "+00:00")[:25].split(".")[0] + ("+00:00" if "+" not in x[10:] else "")).timestamp()
    except Exception: return None
for r in _csv.DictReader(open("datos/escucha/meta_tokens.tsv"), delimiter="\t"):
    cs = [_iso(x.split("|")[2]) for x in (r.get("pools") or "").split(";") if x.count("|") >= 2] + [_iso(r.get("detectado") or "")]
    cs = [c for c in cs if c]
    if cs: nac[r["clave"]] = min(cs + ([nac[r["clave"]]] if r["clave"] in nac else []))
out2 = []
for f in F: f["edad_d"] = (f["t2"] - nac[f["k"]]) / 86400 if f["k"] in nac else None
GM = [("edad desconocida", lambda f: f["edad_d"] is None), ("joven < 1 d", lambda f: f["edad_d"] is not None and f["edad_d"] < 1),
      ("1-7 d", lambda f: f["edad_d"] is not None and 1 <= f["edad_d"] < 7), ("MADURO >= 7 d", lambda f: f["edad_d"] is not None and f["edad_d"] >= 7)]
out2.append("\nCONSENSO MADURO: mismos consensos por edad del token al consenso (edad: universo_escaneos/ligero y pools de escucha/meta_tokens)")
for sal, key in (("TP x2 / piso -50 % / 24 h", "m_a"), ("TP x1,5 / piso -25 % / 6 h", "m_b")):
    for cost in (0.06, 0.02):
        out2.append(f" Salida {sal}, costos {cost:.0%}")
        for nom, fn in GM:
            G = [f for f in F if fn(f)]
            if not G: continue
            u = [20 * f[key] * (1 - cost) - 20 for f in G]
            gan = [x for x in u if x > 0]; per = [x for x in u if x <= 0]
            s3 = sum(sorted(u)[:-3]) if len(u) > 3 else 0
            m1 = sum(x for x, f in zip(u, G) if f["t2"] < med); m2 = sum(x for x, f in zip(u, G) if f["t2"] >= med)
            out2.append(f"  {nom:20s} n {len(G):3d} | ganan {len(gan):3d} {sum(gan):+7.1f} | pierden {len(per):3d} {sum(per):+7.1f} | neto {sum(u):+7.1f} | sin top3 {s3:+7.1f} | m1 {m1:+6.1f} m2 {m2:+6.1f}" + (" (pista débil)" if len(G) < 30 else ""))
M = [f for f in F if f["edad_d"] is not None and f["edad_d"] >= 7]
out2.append(" Maduros uno a uno (token, edad d, m_a, m_b): " + "; ".join(f"{f['k'][:6]} {f['edad_d']:.0f}d {f['m_a']:.2f}/{f['m_b']:.2f}" for f in sorted(M, key=lambda f: f["t2"])))
open(OUT, "a").write("\n".join(out2) + "\n"); print("\n".join(out2))
