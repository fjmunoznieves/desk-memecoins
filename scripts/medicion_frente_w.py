"""Medición del frente W por cadena (paper, solo lectura). Fran 4-dic 14:57 UTC: "si puedes ir mostrándolo ya ... bsc, robinhood, solana".
No cambia la regla congelada: solo mide, para el estudio del 20-dic.
1) POBLACIÓN (frente_w_evaluados.tsv poblacion=1): velas GT 1 min desde que se vio; misma regla (TP x2 / piso -35 %, llenado realista,
   costos 6 %, 20 USD) a TODAS, tomadas o no. Por cadena y por tramo de puntaje: ¿el corte 0,32 deja plata en la mesa?
2) FUERA DE LA POBLACIÓN: por qué quedó fuera (liq < 15k, liq/MC > 138 %, edad > 6 h, MC > 4,4M, c1 absurdo) y cuántos están hoy en x2+
   de MC según DexScreener con liq >= 10k y liq/MC >= 1 % (cota baja: sin velas).
3) SALIDAS: regla base vs sombra BSC (mitad x2 + trail 30 %) sobre toda la población BSC cerrada.
Caché de velas cerradas en datos/estudios/medicion_w/velas.json.gz (no se vuelven a pedir). Salida: datos/estudios/medicion_w/medicion_AAAA-MM-DD.txt"""
import csv, json, gzip, os, time, collections, datetime as dt, urllib.request
csv.field_size_limit(10**9)
D = "datos/estudios/medicion_w/"; os.makedirs(D, exist_ok=True)
CACHE = D + "velas.json.gz"
src = open("scripts/frente_w.py").read(); ns = dict(json=json, urllib=urllib, time=time)
exec(src[src.index("def salida_b"):src.index("num = lambda")], ns)
exec(src[src.index("def get(u"):src.index("ahora = time.time()")], ns)
salida_b, get, limpiar = ns["salida_b"], ns["get"], ns["limpiar"]
num = lambda x: (float(x) if x not in ("", None, "None", "nan") else None)
leer = lambda f: list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []
E = leer("datos/frente_w_evaluados.tsv"); SEN = {r["token"]: r for r in leer("datos/frente_w.tsv")}
# señales recuperadas a mano (QUANTUM, 抄底: conflicto al guardar 3-dic) no están en evaluados: se agregan como población tomada
_ev = {r["token"]: r for r in E}
for t, r in SEN.items():
    if t in _ev: _ev[t].update(ts=r["ts"], mc=r["mc"], puntaje=r["puntaje"], senal="1", poblacion="1")   # la señal manda (抄底: fila evaluada 1 h después)
    else: E.append(dict(ts=r["ts"], token=t, cadena=r["cadena"], sym=r["sym"], mc=r["mc"], poblacion="1", puntaje=r["puntaje"], senal="1"))
CAD = ("solana", "bsc", "robinhood")
ahora = int(time.time())
cache = json.load(gzip.open(CACHE)) if os.path.exists(CACHE) else {}
# DexScreener: pool y estado actual de todos los evaluados (30 por llamada)
ds = {}
by = collections.defaultdict(list)
# 26-dic: antes pedía DexScreener para los 195k evaluados (más de 1 h). Ahora solo: población sin pool conocido y sin caché cerrada,
# y fuera de población de los últimos 7 días (sección 2).
for r in E:
    if r["poblacion"] == "1": nec = not (SEN.get(r["token"]) or {}).get("pool") and not (cache.get(r["token"]) or {}).get("cerrado")
    else: nec = (r.get("ts") or "").isdigit() and int(r["ts"]) >= ahora - 7 * 86400
    if nec: by[r["cadena"]].append(r["token"])
for cad, toks in by.items():
    for i in range(0, len(toks), 30):
        for p in get(f"https://api.dexscreener.com/tokens/v1/{cad}/" + ",".join(toks[i:i + 30])) or []:
            t = p["baseToken"]["address"]; l = (p.get("liquidity") or {}).get("usd") or 0
            if t not in ds or l > ds[t]["liq"]: ds[t] = dict(liq=l, mc=p.get("marketCap") or p.get("fdv"), pool=p["pairAddress"])
        time.sleep(0.25)
# 1) población
def medir(r):
    ts = int(r["ts"]); tok = r["token"]
    c = cache.get(tok)
    # caché válida solo si la primera vela está a <= 5 min de verlo (4-dic: velas sembradas que empezaban 49 min tarde, 抄底)
    if c and c.get("cerrado") and (c.get("completo") or max((x[0] for x in c["v"]), default=0) >= ts + 86400 - 3600) and (c.get("verificado") or any(0 <= x[0] - ts <= 300 for x in c["v"])): v = limpiar(sorted(tuple(x) for x in c["v"]))
    else:
        pool = (SEN.get(tok) or {}).get("pool") or (ds.get(tok) or {}).get("pool")
        if not pool: return None
        v = []; fallo = False
        for bt in sorted({min(ts + 1000 * 60, ahora), min(ts + 1450 * 60, ahora)}):
            d = get(f"https://api.geckoterminal.com/api/v2/networks/{r['cadena']}/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={tok}&before_timestamp={bt}")
            if d: v += d["data"]["attributes"]["ohlcv_list"]
            else: fallo = True   # 4-dic: si falla la 1.ª llamada, la 2.ª trae velas que empiezan tarde (抄底 +49 min) -> no medir
            time.sleep(2.2)
        if fallo and v: FALLOS.append(r["sym"]); return None
        v = limpiar(sorted({tuple(x) for x in v if ts - 600 <= x[0] <= ts + 86400}))
    post = [x for x in v if x[0] >= ts]
    if len(post) < 3 or not post[0][4]: cache[tok] = dict(v=v, cerrado=ahora > ts + 3 * 86400); return None
    p = post[0][4]
    # 1-ene-2027: vela de entrada rota (pool recién sembrado, precio x1.000 más bajo) daba TP falsos -> entrada inválida si p < 1/3 de la mediana de las 5 siguientes
    sig5 = sorted(x[4] for x in post[1:6] if x[4])
    if sig5 and p < sig5[len(sig5) // 2] / 3: VROTA.append(r["token"]); return None
    pico = max(x[4] for x in post[1:]) / p
    res = None
    for j in range(1, len(post)):
        cc = post[j][4]; nx = post[j + 1][1] if j + 1 < len(post) else cc
        # 1-ene-2027: el TP es una orden a x2: nunca paga más de x2 (antes una vela rota pagaba x100.000 -> Solana "no tomadas +280.825")
        if cc >= 2 * p or cc < 0.65 * p: res = ("TP x2", min(cc, nx, 2 * p) / p) if cc >= 2 * p else ("piso -35 %", min(cc, nx) / p); break
    if res is None and ahora >= ts + 86400: res = ("fin 24 h", post[-1][4] / p)
    # 9-dic: la caché solo se cierra pasadas 24 h + 10 min; antes se cerraba al tocar TP y la salida W-3 (que sigue después de x2)
    # se medía con velas cortadas (KALT: 22 velas, W-3 +56,8 en vez de +194,7)
    cache[tok] = dict(v=v, cerrado=ahora > ts + 86400 + 600, completo=ahora > ts + 86400 + 600, verificado=True)
    mb = salida_b(post, p)[0] if r["cadena"] == "bsc" and (res is not None) else None
    return dict(pico=pico, motivo=res[0] if res else "abierta", mult=res[1] if res else post[-1][4] / p, cerrado=res is not None, mb=mb)
P = [r for r in E if r["poblacion"] == "1" and r["cadena"] in CAD]
M = {}; t0 = time.time(); FALLOS = []; PARCIAL = []; VROTA = []
for i, r in enumerate(P):
    m = medir(r)
    if m: M[r["token"]] = m
    if time.time() - t0 > 3.5 * 3600: PARCIAL.append(len(P) - i - 1); print("[tope 3,5 h] quedan", len(P) - i - 1, flush=True); break   # 26-dic: la caché queda guardada y la próxima corrida sigue
    if i % 20 == 0:
        print(f"[progreso] {i}/{len(P)} {time.time() - t0:.0f} s", flush=True); json.dump(cache, gzip.open(CACHE, "wt"))
json.dump(cache, gzip.open(CACHE, "wt"))
usd = lambda m: 20 * m * 0.94 - 20
out = []; o = out.append
o(f"MEDICIÓN FRENTE W POR CADENA (paper) | {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC | desde 03-dic 16:10 UTC | regla congelada, solo se mide")
o(f"Evaluados {len(E)} | población {len(P)} | con velas GT 1 min {len(M)} | cerradas (TP, piso o 24 h) {sum(m['cerrado'] for m in M.values())}")
o(f"Fallas de API (no medidos esta vez, se reintentan): {len(FALLOS)} | vela de entrada rota (no medibles, fuera del total): {len(VROTA)}")
if PARCIAL: o(f"PARCIAL: tope de 3,5 h, quedaron {PARCIAL[0]} tokens sin medir en esta corrida (siguen en la próxima; la caché avanza)")
o("Regla a TODA la población: TP x2 / piso -35 %, llenado realista, 20 USD c/u, costos 6 %. 'W' = tocó x2 antes de -35 %.")
TR = [(0, .15), (.15, .2), (.2, .25), (.25, .32), (.32, 9)]
for cad in CAD + ("TODAS",):
    L = [(r, M[r["token"]]) for r in P if r["token"] in M and (cad == "TODAS" or r["cadena"] == cad)]
    C = [(r, m) for r, m in L if m["cerrado"]]
    if not L: o(f"\n[{cad.upper()}] sin casos con velas"); continue
    tom = [(r, m) for r, m in C if r["senal"] == "1"]; no = [(r, m) for r, m in C if r["senal"] != "1"]
    W = lambda X: sum(m["motivo"] == "TP x2" for _, m in X)
    s = lambda X: sum(usd(m["mult"]) for _, m in X)
    o(f"\n[{cad.upper()}] población {sum(1 for r in P if cad == 'TODAS' or r['cadena'] == cad)} | con velas {len(L)} | cerradas {len(C)} | W {W(C)} ({W(C) / len(C) * 100 if C else 0:.0f} %)")
    o(f"  Tomadas (puntaje >= 0,32): {len(tom)}, W {W(tom)}, {s(tom):+.1f} USD | NO tomadas: {len(no)}, W {W(no)} (x2 perdidos), {s(no):+.1f} USD | si se tomaban todas: {s(C):+.1f} USD")
    u = sorted((usd(m["mult"]) for _, m in C), reverse=True)
    o(f"  Todas sin top3: {sum(u[3:]):+.1f} USD")
    for a, b in TR:
        X = [(r, m) for r, m in C if r["puntaje"] and a <= float(r["puntaje"]) < b]
        if X: o(f"    puntaje {a:.2f}-{(b if b < 9 else 1):.2f}: n {len(X)} | W {W(X)} ({W(X) / len(X) * 100:.0f} %) | {s(X):+.1f} USD")
    if cad == "bsc":
        B = [m for _, m in C if m["mb"] is not None]
        if B: o(f"  Salidas BSC (población cerrada, n {len(B)}): regla base {sum(usd(m['mult']) for m in B):+.1f} USD | sombra mitad x2 + trail 30 % {sum(usd(m['mb']) for m in B):+.1f} USD")
o("\nx2 PERDIDOS (W no tomados), mayor pico 24 h primero:")
perd = sorted(((r, m) for r, m in ((r, M.get(r["token"])) for r in P) if m and m["motivo"] == "TP x2" and r["senal"] != "1"), key=lambda x: -x[1]["pico"])
for r, m in perd[:15]:
    o(f"  {r['sym']} | {r['cadena']} | {r['token']} | puntaje {float(r['puntaje']):.2f} | pico x{m['pico']:.1f} | https://dexscreener.com/{r['cadena']}/{r['token']}")
# 2) fuera de la población
U = {}
for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
    for r in leer(f):
        if (r.get("ts") or "").isdigit() and r["token"] and (r["token"] not in U or int(r["ts"]) < int(U[r["token"]]["ts"])): U[r["token"]] = r
def motivo(t):
    r = U.get(t)
    if not r: return "sin fila"
    mc, liq, edad, c1 = num(r["mc"]), num(r["liq"]), num(r["edad_h"]), num(r.get("c1"))
    if edad is None or edad > 6: return "edad > 6 h"
    if not mc or mc > 4.4e6: return "MC > 4,4M"
    if not liq or liq < 15000: return "liq < 15k"
    if liq / mc * 100 > 138: return "liq/MC > 138 %"
    if c1 is not None and c1 > 1e5: return "c1 absurdo"
    return "otro"
o("\nFUERA DE LA POBLACIÓN (últimos 7 días): hoy en x2+ de MC (DexScreener, liq >= 10k y liq/MC >= 1 %, sin x200 = dato basura; cota baja, sin velas)")
for cad in CAD:
    F = [r for r in E if r["poblacion"] != "1" and r["cadena"] == cad and (r.get("ts") or "").isdigit() and int(r["ts"]) >= ahora - 7 * 86400]
    cnt = collections.Counter(motivo(r["token"]) for r in F)
    sube = []
    for r in F:
        d = ds.get(r["token"]); mc0 = num(r["mc"])
        if d and d["mc"] and mc0 and d["liq"] >= 1e4 and d["liq"] / d["mc"] >= 0.01 and 2 <= d["mc"] / mc0 <= 200: sube.append((r, d["mc"] / mc0))
    c2 = collections.Counter(motivo(r["token"]) for r, _ in sube)
    o(f"  [{cad}] fuera {len(F)}: " + ", ".join(f"{k} {v}" for k, v in cnt.most_common()) + f" | hoy x2+ {len(sube)}" + (": " + ", ".join(f"{k} {v}" for k, v in c2.most_common()) if sube else ""))
    for r, x in sorted(sube, key=lambda z: -z[1])[:5]:
        o(f"      {r['sym']} | {r['token']} | x{x:.1f} | {motivo(r['token'])} | https://dexscreener.com/{cad}/{r['token']}")
o("\nPocos casos: es para tener conocimiento, no para concluir. Decisión con datos el 20-dic.")
f = D + f"medicion_{dt.datetime.now(dt.UTC):%Y-%m-%d}.txt"; open(f, "w").write("\n".join(out) + "\n")
print("\n".join(out))
