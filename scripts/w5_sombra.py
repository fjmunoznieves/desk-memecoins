"""Sombra W5 (Fran 31-dic 3:10 a. m. Col: "ajusta todos los parámetros de W"). Parámetros FIJOS, aprendidos 3-20 dic y probados 21-31 dic:
Solana puntaje >= 0,20; BSC >= 0,25; Robinhood todos con MC <= 100k. Salida TP x5 / piso -15 % (RH -50 %), 24 h, 20 USD, costo 6 %.
Mide solo tokens de la población W vistos desde 31-dic 08:15 UTC, con las velas que guarda medicion_frente_w. Papel, no cambia W."""
import csv, json, gzip, datetime as D
csv.field_size_limit(10**9)
DESDE = 1798704900
PAR = {"solana": (.20, 5, .85, 1e18), "bsc": (.25, 5, .85, 1e18), "robinhood": (0, 5, .5, 1e5)}
cache = json.load(gzip.open("datos/estudios/medicion_w/velas.json.gz"))
first = {}
for r in csv.DictReader(open("datos/frente_w_evaluados.tsv"), delimiter="\t"):
    if r["poblacion"] == "1" and r["token"] not in first and int(r["ts"]) >= DESDE: first[r["token"]] = r
out = []; tot = {}
for t, r in first.items():
    cut, tp, piso, mcm = PAR[r["cadena"]]
    if not r["puntaje"] or float(r["puntaje"]) < cut or float(r["mc"] or 0) > mcm: continue
    c = cache.get(t); ts = int(r["ts"])
    if not c: out.append((r, "sin velas aún", None)); continue
    v = sorted(tuple(x) for x in c["v"]); post = [x for x in v if ts <= x[0] <= ts + 86400]
    if len(post) < 3 or not post[0][4]: out.append((r, "sin velas aún", None)); continue
    p = post[0][4]; u = None; mot = "abierta"
    for j in range(1, len(post)):
        cc = post[j][4] / p; nx = post[j + 1][1] / p if j + 1 < len(post) else cc
        if cc >= tp or cc < piso: u = 20 * min(cc, nx) * .94 - 20; mot = "x5" if cc >= tp else "piso"; break
    if u is None and c.get("cerrado"): u = 20 * post[-1][4] / p * .94 - 20; mot = "fin 24 h"
    out.append((r, mot, u))
L = [f"SOMBRA W5 (papel) | {D.datetime.now(D.UTC):%Y-%m-%d %H:%M} UTC | desde 31-dic 08:15 UTC | parámetros fijos"]
for cad in PAR:
    u = [x[2] for x in out if x[0]["cadena"] == cad and x[2] is not None]
    g = sum(x for x in u if x > 0); q = sum(x for x in u if x < 0); s = sorted(u)
    L.append(f"{cad}: cerradas {len(u)} | ganan {sum(x > 0 for x in u)} | ganancias {g:+.1f} | pérdidas {q:+.1f} | neto {g + q:+.1f} | sin top3 {sum(s[:-3]) if len(s) > 3 else 0:+.1f} | abiertas/sin velas {sum(1 for x in out if x[0]['cadena'] == cad and x[2] is None)}")
for r, mot, u in sorted(out, key=lambda x: x[0]["ts"]):
    L.append(f"  {r['ts']} {r['cadena']} {r['sym']} {r['token']} puntaje {float(r['puntaje']):.2f} | {mot} | {'' if u is None else f'{u:+.1f}'}")
open("datos/w5_sombra_resumen.txt", "w").write("\n".join(L) + "\n"); print("\n".join(L[:4]))
