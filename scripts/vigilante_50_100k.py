"""Vigilante 50-100k Solana (Fran OK 7-dic 11:37 UTC, tarjeta "Vigilante 50-100k en papel"). Paper, solo registra y mide; NO es regla.
Registrar: todo token Solana (pump y NO pump) visto por el escaneo (universo_escaneos + universo_ligero) con MC 50-100k y liq >= 15k,
la PRIMERA vez que entra a ese rango. Guarda la fila completa del escaneo de ese momento + billeteras A que compraron antes (consenso_A_compras).
Medir (>= 25 h después): velas GT 1 min del pool principal (GeckoTerminal), entrada = apertura de la vela siguiente a la señal, durante 24 h:
máximo por cierre (x), llega a 200k/500k, x2 antes de -50 %, x1,5 antes de -35 %, resultado TP x2/piso -50 con costos 6 %.
Limpieza: máximos y TP por cierre SOSTENIDO (mín. de 2 cierres seguidos); x>50 queda en estado "revisar". Solo se quitan picos hacia ARRIBA (vela con vol < 50 USD o > 3x el cierre vecino); se corta en huecos > 2 h.
Archivos: datos/vigilante_50_100k.tsv (estado pendiente/medido/sin datos). Uso: python3 scripts/vigilante_50_100k.py [registrar|medir|resumen] [max_medir]"""
import csv, sys, os, json, time, urllib.request, urllib.error, collections
F = "datos/vigilante_50_100k.tsv"
COLS = ["ts", "hora_utc", "token", "sym", "pump", "mc", "liq", "liq_mc", "edad_h", "v5", "c5", "c1", "bs", "holders", "hold_chg1h", "netos1h",
        "organicos1h", "traders1h", "organic_score", "top_holders", "fuente", "A_antes", "estado", "pool", "entrada", "max_x", "llega_200k",
        "llega_500k", "x2_antes_m50", "x15_antes_m35", "res_tp2_m50", "min_hasta_max"]
def leer():
    if not os.path.exists(F): return []
    return list(csv.DictReader(open(F), delimiter="\t"))
def guardar(R):
    with open(F, "w", newline="") as f:
        w = csv.DictWriter(f, COLS, delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(R)
def registrar():
    R = leer(); ya = {r["token"] for r in R}
    A = collections.defaultdict(list)
    for r in csv.DictReader(open("datos/consenso_A_compras.tsv"), delimiter="\t"):
        try: A[r["token"]].append((float(r["ts"]), r["billetera"]))
        except Exception: pass
    filas = []
    for fx in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
        if not os.path.exists(fx): continue
        for r in csv.DictReader(open(fx), delimiter="\t"):
            if r.get("cadena") != "solana": continue
            try: mc = float(r["mc"]); lq = float(r["liq"] or 0); ts = float(r["ts"])
            except Exception: continue
            filas.append((ts, mc, lq, r))
    filas.sort(key=lambda z: z[0]); n = 0
    for ts, mc, lq, r in filas:
        t = r["token"]
        if t in ya or not (50000 <= mc <= 100000) or lq < 15000: continue
        ya.add(t); n += 1
        d = {k: r.get(k, "") for k in COLS if k in r}
        d.update(ts=int(ts), token=t, pump=int(t.lower().endswith(("pump", "bonk", "moon"))), liq_mc=f"{lq/mc:.3f}",
                 A_antes=len({b for tt, b in A.get(t, []) if tt <= ts}), estado="pendiente")
        R.append(d)
    guardar(R); print("registrados nuevos", n, "| total", len(R))
def get(u):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(6 * (i + 1))
        except Exception: time.sleep(4)
G = "https://api.geckoterminal.com/api/v2/networks/solana"
def medir(maxn):
    R = leer(); now = time.time(); hechos = 0
    for r in R:
        if r["estado"] != "pendiente" or now - float(r["ts"]) < 25 * 3600: continue
        if hechos >= maxn: break
        hechos += 1; t = r["token"]; ts = int(float(r["ts"]))
        d = get(f"{G}/tokens/{t}/pools?page=1"); time.sleep(2.2)
        P = [p["attributes"]["address"] for p in (d or {}).get("data") or []]
        if not P: r["estado"] = "sin datos"; continue
        pool = P[0]; v = []
        hasta = ts + 25 * 3600
        for _ in range(2):
            x = get(f"{G}/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={hasta}"); time.sleep(2.2)
            L = ((x or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", [])
            if not L: break
            v += L; hasta = min(z[0] for z in L)
            if hasta <= ts - 120: break
        v = sorted({z[0]: z for z in v if z[0] >= ts - 60}.values())
        if len(v) < 5: r["estado"] = "sin datos"; r["pool"] = pool; continue
        # limpieza: picos hacia arriba y huecos > 2 h
        L = []
        for j, z in enumerate(v):
            if L and z[0] - L[-1][0] > 7200: break
            prev = L[-1][4] if L else z[1]
            if (z[5] < 50 and z[4] > prev * 1.5) or (prev and z[4] > 3 * prev and j + 1 < len(v) and v[j + 1][4] < z[4] / 3): continue
            L.append(z)
        k = next((j for j, z in enumerate(L) if z[0] > ts), None)
        if k is None or k + 1 >= len(L): r["estado"] = "sin datos"; r["pool"] = pool; continue
        e = L[k][1]; mc0 = float(r["mc"]); fin = ts + 24 * 3600
        W = [z for z in L[k:] if z[0] <= fin]
        cl = [min(W[j][4], W[j + 1][4]) if j + 1 < len(W) else W[j][4] for j in range(len(W))]  # cierre SOSTENIDO (2 velas): evita velas rotas
        mx = max(cl); jm = cl.index(mx)
        def antes(up, dn):
            for c in cl:
                if c >= up * e: return 1
                if c <= dn * e: return 0
            return 0
        res = None
        for j, c in enumerate(cl):
            fill = min(c, W[j + 1][1]) if j + 1 < len(W) else c
            if c >= 2 * e: res = 1 - 0.06; break
            if c <= 0.5 * e: res = fill / e - 1 - 0.06; break
        if res is None: res = cl[-1] / e - 1 - 0.06
        esc = mc0 / e if e else 0  # MC por unidad de precio (aprox. con el precio de entrada)
        r.update(estado="revisar" if mx / e > 50 else "medido", pool=pool, entrada=f"{e:.6g}", max_x=f"{mx/e:.2f}", llega_200k=int(mx * esc >= 200000),
                 llega_500k=int(mx * esc >= 500000), x2_antes_m50=antes(2, .5), x15_antes_m35=antes(1.5, .65), res_tp2_m50=f"{res:.3f}",
                 min_hasta_max=int((W[jm][0] - ts) / 60))
        if hechos % 25 == 0: guardar(R)
    guardar(R); print("medidos esta corrida", hechos)
def resumen():
    R = [r for r in leer() if r["estado"] == "medido"]
    p = sum(1 for r in leer() if r["estado"] == "pendiente"); sd = sum(1 for r in leer() if r["estado"] == "sin datos")
    out = [f"VIGILANTE 50-100k Solana (paper) | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | medidos {len(R)} | pendientes {p} | sin datos {sd}"]
    for et, S in (("todos", R), ("pump", [r for r in R if r["pump"] == "1"]), ("NO pump", [r for r in R if r["pump"] == "0"])):
        if not S: continue
        n = len(S); res = [float(r["res_tp2_m50"]) for r in S]
        out.append(f"  {et}: n {n} | llega 200k {100*sum(int(r['llega_200k']) for r in S)/n:.0f} % | 500k {100*sum(int(r['llega_500k']) for r in S)/n:.0f} % | "
                   f"x2 antes -50 % {100*sum(int(r['x2_antes_m50']) for r in S)/n:.0f} % (equilibrio ~39 %) | BASE sin filtro TP x2/-50: {20*sum(res):+.0f} USD")
    open("datos/vigilante_50_100k_resumen.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if a in ("registrar", "todo"): registrar()
    if a in ("medir", "todo"): medir(int(sys.argv[2]) if len(sys.argv) > 2 else 60)
    if a in ("resumen", "todo"): resumen()
