"""Fran 7-dic 15:01 UTC: ¿las capas sirven distinto según el MC? Mismos cortes Blip, evaluados por TRAMO de MC de entrada.
Universo: memes Solana de la tabla de grupos MC (solana_grupos_mc, 18-nov->4-dic). Por tramo: PRIMERA foto del escaneo (escaneos+ligero) con MC en el tramo y liq >= 15k.
Resultado velas 1 h (TP x2 / piso -50 % por cierre horario, 6 % costos, 20 USD). Ganancias y pérdidas por separado. Salida: datos/estudios/integral/capas_por_tramo.txt"""
import csv, collections
src = open("scripts/capas_blip_uno_a_uno.py").read()
exec(src[:src.index("fila = {}")])
filas = []
for fx in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
    for r in csv.DictReader(open(fx), delimiter="\t"):
        if r.get("cadena") != "solana": continue
        try: filas.append((float(r["ts"]), float(r["mc"]), float(r["liq"] or 0), r))
        except Exception: pass
filas.sort(key=lambda z: z[0])
def g(r, k):
    try: return float(r[k])
    except Exception: return None
CAP = [("edad<=1h", lambda r, mc, lq: (g(r, "edad_h") is not None and g(r, "edad_h") <= 1)),
       ("liq/MC 15-35%", lambda r, mc, lq: .15 <= lq / mc <= .35),
       ("c1>=+100%", lambda r, mc, lq: (g(r, "c1") or -1e9) >= 100),
       ("holders1h>=+100%", lambda r, mc, lq: (g(r, "hold_chg1h") or -1e9) >= 100),
       ("compra/venta>=1,5", lambda r, mc, lq: (g(r, "bs") or -1e9) >= 1.5)]
EXTRA = [("liq > MC", lambda r, mc, lq: lq / mc > 1), ("edad<=1h + bs>=1,5 + liq>MC", lambda r, mc, lq: CAP[0][1](r, mc, lq) and CAP[4][1](r, mc, lq) and lq / mc > 1)]
Vd = {t["tok"]: t for t in V}
TR = [(50e3, 100e3, "50-100k"), (100e3, 200e3, "100-200k"), (200e3, 300e3, "200-300k"), (300e3, 500e3, "300-500k"), (500e3, 1e6, "500k-1M")]
out = []
def p(s=""): out.append(s); print(s)
def medir(t, ts):
    desp = [c for c in t["v"] if c[0] > ts]
    if len(desp) < 2 or not desp[0][1]: return None
    e = desp[0][1]; res = None
    for j, c in enumerate(desp):
        if c[4] >= 2 * e: res = .94; break
        if c[4] <= .5 * e: res = (min(c[4], desp[j + 1][1]) if j + 1 < len(desp) else c[4]) / e - 1.06; break
    return 20 * (res if res is not None else desp[-1][4] / e - 1.06)
def linea(et, S):
    u = [x[0] for x in S]; n = len(u)
    if not n: return p(f"  {et:<30} n 0")
    gp = sum(v for v in u if v > 0); pp = sum(v for v in u if v <= 0); s3 = sum(sorted(u)[:-3]) if n > 3 else 0
    S2 = sorted(S, key=lambda x: x[1]); h = n // 2
    p(f"  {et:<30} n {n:>4} | ganan {sum(v>0 for v in u):>3} ({100*sum(v>0 for v in u)/n:3.0f} %) | ganancias {gp:+7.1f} | pérdidas {pp:+8.1f} | NETO {gp+pp:+8.1f} | sin top3 {s3:+8.1f} | mitades {sum(x[0] for x in S2[:h]):+.0f}/{sum(x[0] for x in S2[h:]):+.0f}")
p("CAPAS POR TRAMO DE MC (mismos cortes Blip) | memes Solana 18-nov->4-dic | velas 1 h, TP x2/-50, 20 USD, 6 % costos | equilibrio acierto ~39 %")
for lo, hi, et in TR:
    vis = set(); U = []
    for ts, mc, lq, r in filas:
        t = r["token"]
        if t in vis or not (lo <= mc < hi) or lq < 15000 or t not in Vd: continue
        vis.add(t); m = medir(Vd[t], ts)
        if m is not None: U.append((m, ts, [f(r, mc, lq) for _, f in CAP], [f(r, mc, lq) for _, f in EXTRA]))
    p(f"\nTRAMO {et} (entrada en la 1.ª foto dentro del tramo)")
    linea("BASE sin filtro", U)
    for i, (nm, _) in enumerate(CAP): linea(f"solo {nm}", [x for x in U if x[2][i]])
    linea("LAS 5 CAPAS", [x for x in U if all(x[2])])
    for i, (nm, _) in enumerate(CAP): linea(f"5 capas sin {nm}", [x for x in U if all(x[2][j] for j in range(5) if j != i)])
    for i, (nm, _) in enumerate(EXTRA): linea(nm, [x for x in U if x[3][i]])
open("datos/estudios/integral/capas_por_tramo.txt", "w").write("\n".join(out) + "\n")
