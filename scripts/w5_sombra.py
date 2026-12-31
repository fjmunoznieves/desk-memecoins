import os
"""Sombra W5 (Fran 31-dic 3:10 a. m. Col: "ajusta todos los parámetros de W"). Parámetros FIJOS, aprendidos 3-20 dic y probados 21-31 dic:
Solana puntaje >= 0,20; BSC >= 0,25; Robinhood todos con MC <= 100k. Salida TP x5 / piso -15 % (RH -50 %), 24 h, 20 USD, costo 6 %.
Mide solo tokens de la población W vistos desde 31-dic 08:15 UTC, con las velas que guarda medicion_frente_w. Papel, no cambia W."""
import csv, json, gzip, datetime as D
csv.field_size_limit(10**9)
DESDE = 1798704900
PAR = {"solana": (.20, 5, .85, 1e18), "bsc": (.25, 5, .85, 1e18), "robinhood": (0, 3, .5, 1e5)}
cache = json.load(gzip.open("datos/estudios/medicion_w/velas.json.gz"))
first = {}
for r in csv.DictReader(open("datos/frente_w_evaluados.tsv"), delimiter="\t"):
    if r["poblacion"] == "1" and r["token"] not in first and int(r["ts"]) >= DESDE: first[r["token"]] = r
# 31-dic 08:30 UTC: filtro granja ANTES de medir (sin par en DexScreener = granja, no cobrable; se reporta aparte)
import urllib.request, time
DS = set(); POOL = {}
for cad in PAR:
    ts_ = [t for t, r in first.items() if r["cadena"] == cad]
    for i in range(0, len(ts_), 30):
        try:
            for p in json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.dexscreener.com/tokens/v1/{cad}/" + ",".join(ts_[i:i + 30]), headers={"User-Agent": "desk-estudio"}), timeout=30)):
                DS.add(p["baseToken"]["address"].lower())
                k = p["baseToken"]["address"]; l = (p.get("liquidity") or {}).get("usd") or 0
                if k not in POOL or l > POOL[k][1]: POOL[k] = (p["pairAddress"], l)
        except Exception: pass
        time.sleep(.3)
# 31-dic 09:20 UTC: un rug desaparece de DexScreener; "real" se fija la 1.a vez que tiene par y no se pierde.
# pump.fun sin par = rug o borrado, cuenta (no es granja). Instrucción Fran 10/14-dic: sin datos = -20.
RF = "datos/estudios/autoajuste/real_al_entrar.json"
REAL = set(json.load(open(RF))) if os.path.exists(RF) else set()
REAL |= DS; os.makedirs(os.path.dirname(RF), exist_ok=True); json.dump(sorted(REAL), open(RF, "w"))
GRANJA = {t for t in first if t.lower() not in REAL and not (first[t]["cadena"] == "solana" and t.endswith("pump"))}
first = {t: r for t, r in first.items() if t not in GRANJA}
# 31-dic 13:05 UTC: la caché de medicion_frente_w solo trae velas cerradas (corre 1 vez al día, ~04 UTC), así que
# las abiertas salían "sin velas aún" todo el día. Para las que no están en caché, velas GT de 15 min en vivo (no se guardan).
NET = {"solana": "solana", "bsc": "bsc", "robinhood": "robinhood"}
U0 = {}
for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero.tsv"):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["token"] in first and r["ts"] == first[r["token"]]["ts"]: U0[r["token"]] = r
def _usa(t, r):
    cut, tp, piso, mcm = PAR[r["cadena"]]
    w5 = r["puntaje"] and float(r["puntaje"]) >= cut and float(r["mc"] or 0) <= mcm
    try: tq = float(U0[t]["v5"]) < 4721
    except Exception: tq = False
    return w5 or tq
for t, r in first.items():
    if not _usa(t, r): continue
    ts0 = int(r["ts"]); c0 = cache.get(t)
    if c0 and sum(1 for x in c0["v"] if ts0 <= x[0] <= ts0 + 86400) >= 3: continue
    pk = next((k for k in POOL if k.lower() == t.lower()), None)
    if not pk: continue
    POOL[t] = POOL[pk]
    for intento in range(3):
      try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.geckoterminal.com/api/v2/networks/{NET[r['cadena']]}/pools/{POOL[t][0]}/ohlcv/minute?aggregate=15&limit=100&currency=usd&token={t}", headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=30))
        v = d["data"]["attributes"]["ohlcv_list"]
        if v: cache[t] = {"v": v, "cerrado": False, "vivo15": True}
        break
      except Exception as e: print("GT", t[:8], e); time.sleep(15)
    time.sleep(4)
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
        if cc >= tp or cc < piso: u = 20 * min(cc, nx) * .94 - 20; mot = f"x{tp}" if cc >= tp else "piso"; break
    if u is None and c.get("cerrado"): u = 20 * post[-1][4] / p * .94 - 20; mot = "fin 24 h"
    out.append((r, mot, u))
L = [f"(granjas sin par DexScreener excluidas: {len(GRANJA)})", f"SOMBRA W5 (papel) | {D.datetime.now(D.UTC):%Y-%m-%d %H:%M} UTC | desde 31-dic 08:15 UTC | parámetros fijos"]
for cad in PAR:
    u = [x[2] for x in out if x[0]["cadena"] == cad and x[2] is not None]
    g = sum(x for x in u if x > 0); q = sum(x for x in u if x < 0); s = sorted(u)
    L.append(f"{cad}: cerradas {len(u)} | ganan {sum(x > 0 for x in u)} | ganancias {g:+.1f} | pérdidas {q:+.1f} | neto {g + q:+.1f} | sin top3 {sum(s[:-3]) if len(s) > 3 else 0:+.1f} | abiertas/sin velas {sum(1 for x in out if x[0]['cadena'] == cad and x[2] is None)}")
for r, mot, u in sorted(out, key=lambda x: x[0]["ts"]):
    L.append(f"  {r['ts']} {r['cadena']} {r['sym']} {r['token']} puntaje {float(r['puntaje']):.2f} | {mot} | {'' if u is None else f'{u:+.1f}'}")
open("datos/w5_sombra_resumen.txt", "w").write("\n".join(L) + "\n"); print("\n".join(L[:4]))
# W-R BSC ajustada (31-dic): mismas entradas W-R BSC, salida TP x8 / piso -50 %, desde 31-dic 08:15 UTC
WR = []
for r in csv.DictReader(open("datos/frente_wr.tsv"), delimiter="\t"):
    if r["cadena"] != "bsc" or not r["t_entrada"] or float(r["t_entrada"]) < DESDE: continue
    c = cache.get(r["token"]); te = float(r["t_entrada"]); u = None; mot = "sin velas aún"
    if c:
        post = [x for x in sorted(tuple(x) for x in c["v"]) if te - 60 <= x[0] <= te + 86400]
        if len(post) >= 3 and post[0][4]:
            p = post[0][4]; mot = "abierta"
            for j in range(1, len(post)):
                cc = post[j][4] / p; nx = post[j + 1][1] / p if j + 1 < len(post) else cc
                if cc >= 8 or cc < .5: u = 20 * min(cc, nx) * .94 - 20; mot = "x8" if cc >= 8 else "piso"; break
            if u is None and c.get("cerrado"): u = 20 * post[-1][4] / p * .94 - 20; mot = "fin 24 h"
    if u is None and time.time() > ts + 86400 + 6 * 3600: u = -20; mot = "sin velas tras 24 h (rug/borrado = -20)"
    WR.append((r, mot, u))
u = [x[2] for x in WR if x[2] is not None]
L2 = [f"W-R BSC AJUSTADA x8/-50: cerradas {len(u)} | neto {sum(u):+.1f} | abiertas {len(WR) - len(u)}"] + [f"  {r['hora_utc']} {r['sym']} {r['token']} | {m} | {'' if v is None else f'{v:+.1f}'}" for r, m, v in WR]
open("datos/w5_sombra_resumen.txt", "a").write("\n".join(L2) + "\n"); print(L2[0])
# REGLA "TRANQUILOS" (31-dic 04:00 Col): tokens REALES (par DexScreener) de la población W con volumen 5 min < 4.721 USD al verlos,
# las 3 redes, TP x3 / piso -50 %, 24 h. Aprendida 3-20 dic, probada 21-31 dic (n86 +345,5, sin top3 +195,6). Parámetros fijos.
U = {}
for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero.tsv"):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["token"] in first: U[(r["token"], r["ts"])] = r
TQ = []
for t, r in first.items():
    u0 = U.get((t, r["ts"]))
    try: v5 = float(u0["v5"])
    except Exception: continue
    if v5 >= 4721: continue
    c = cache.get(t); ts = int(r["ts"]); u = None; mot = "sin velas aún"
    if c:
        post = [x for x in sorted(tuple(x) for x in c["v"]) if ts <= x[0] <= ts + 86400]
        if len(post) >= 3 and post[0][4]:
            p = post[0][4]; mot = "abierta"
            for j in range(1, len(post)):
                cc = post[j][4] / p; nx = post[j + 1][1] / p if j + 1 < len(post) else cc
                if cc >= 3 or cc < .5: u = 20 * min(cc, nx) * .94 - 20; mot = "x3" if cc >= 3 else "piso"; break
            if u is None and c.get("cerrado"): u = 20 * post[-1][4] / p * .94 - 20; mot = "fin 24 h"
    if u is None and time.time() > ts + 86400 + 6 * 3600: u = -20; mot = "sin velas tras 24 h (rug/borrado = -20)"
    TQ.append((r, mot, u, v5))
uu = [x[2] for x in TQ if x[2] is not None]
L3 = [f"TRANQUILOS (v5<4.721, reales, x3/-50): cerradas {len(uu)} | ganancias {sum(v for v in uu if v > 0):+.1f} | pérdidas {sum(v for v in uu if v < 0):+.1f} | neto {sum(uu):+.1f} | abiertas {len(TQ) - len(uu)}"]
L3 += [f"  {r['ts']} {r['cadena']} {r['sym']} {r['token']} v5 {v5:.0f} | {m} | {'' if v is None else f'{v:+.1f}'}" for r, m, v, v5 in TQ]
open("datos/w5_sombra_resumen.txt", "a").write("\n".join(L3) + "\n"); print(L3[0])
