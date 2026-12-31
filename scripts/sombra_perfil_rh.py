"""SOMBRA perfil Robinhood (Fran 10-dic 10:30 UTC: "quería aplicar las tres" = sí a medir en sombra el perfil RH; paper, no toca W).
Regla CONGELADA (sale de perfil_grandes 10-dic, n68 54 % +172 sin top3 +119 mitades +27/+144):
token Robinhood visto por PRIMERA vez en los escaneos desde DESDE, edad <= 0,5 h, MC >= 10k, volumen 5 min / MC >= 1,79 %.
Entrada: cierre de la 1.ª vela GT 1 min dentro de 5 min desde que se vio. Salida: TP x2 (si la vela tiene volumen >= 40 USD,
si no cuenta empate) / piso -35 % (al cierre o al nivel, lo peor) / cierre a las 24 h. 20 USD, costos 6 %. Uso: registrar | medir N | resumen"""
import csv, json, os, sys, time, urllib.request, urllib.error
DESDE = 1796899200   # 10-dic 11:00 UTC
F = "datos/sombra_perfil_rh.tsv"; RES = "datos/sombra_perfil_rh_resumen.txt"
CAMPOS = ["ts", "hora_utc", "token", "sym", "mc", "v5", "edad_h", "estado", "pool", "p_entrada", "t_entrada", "mult", "usd20", "motivo", "t_salida"]
def leer(f):
    return list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []
def escribir(rows):
    with open(F, "w", newline="") as fh:
        w = csv.DictWriter(fh, CAMPOS, delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(rows)
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def get(u):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(6 * (i + 1))
        except Exception: time.sleep(4)
    return None
def registrar():
    filas = leer(F); ya = {r["token"] for r in filas}; primero = {}
    for fn in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
        for r in leer(fn):
            if r.get("cadena") != "robinhood" or not (r.get("ts") or "").isdigit(): continue
            t = r["token"]
            if t not in primero or int(r["ts"]) < int(primero[t]["ts"]): primero[t] = r
    n = 0
    for t, r in primero.items():
        ts = int(r["ts"]); mc = num(r["mc"]); v5 = num(r["v5"]) or 0; ed = num(r["edad_h"])
        if ts < DESDE or t in ya or not mc or ed is None: continue
        if ed <= 0.5 and mc >= 10000 and v5 / mc >= 0.0179:
            filas.append(dict(ts=ts, hora_utc=r["hora_utc"], token=t, sym=r["sym"], mc=r["mc"], v5=r["v5"], edad_h=r["edad_h"], estado="abierta")); n += 1
    escribir(filas); print("registrar: nuevas", n, "total", len(filas))
def medir(maxn):
    filas = leer(F); ahora = time.time(); k = 0
    for r in filas:
        if r["estado"] != "abierta" or k >= maxn: continue
        ts = int(r["ts"])
        if ahora < ts + 1800: continue
        k += 1
        if not r["pool"]:
            d = get(f"https://api.geckoterminal.com/api/v2/networks/robinhood/tokens/{r['token']}/pools?page=1"); time.sleep(2.1)
            if d and d.get("data"): r["pool"] = (d["data"][0].get("attributes") or {}).get("address") or d["data"][0]["id"].split("_", 1)[-1]
            else: continue
        v = []
        for bt in (ts + 1000 * 60, ts + 1450 * 60):
            if bt - 1000 * 60 > ahora: break
            d = get(f"https://api.geckoterminal.com/api/v2/networks/robinhood/pools/{r['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={r['token']}&before_timestamp={min(bt, int(ahora))}")
            if d: v += d["data"]["attributes"]["ohlcv_list"]
            time.sleep(2.1)
        v = sorted({tuple(c) for c in v if ts <= c[0] <= ts + 86400})
        out = []
        for i, c in enumerate(v):   # solo quitar picos aislados HACIA ARRIBA
            a = v[i - 1][4] if i else c[4]; b = v[i + 1][4] if i + 1 < len(v) else c[4]
            if i and c[4] > 3 * max(a, b): continue
            out.append(c)
        v = out
        if not v or v[0][0] - ts > 300:
            if ahora > ts + 86400 + 600: r.update(estado="sin datos", motivo="sin velas en 5 min (peor caso -20)")
            continue
        p = v[0][4]; r.update(p_entrada=f"{p:.6g}", t_entrada=v[0][0]); res = None
        for c in v[1:]:
            if c[4] >= 2 * p: res = ((2.0 if c[5] >= 40 else 1.0), "TP x2" if c[5] >= 40 else "TP sin volumen = empate", c[0]); break
            if c[4] < 0.65 * p: res = (min(c[4] / p, 0.65), "piso -35 %", c[0]); break
        if res is None and ahora > ts + 86400 + 600: res = (v[-1][4] / p, "fin 24 h", v[-1][0])
        if res: r.update(estado="medida", mult=f"{res[0]:.4f}", usd20=f"{20 * (res[0] * 0.94 - 1):.2f}", motivo=res[1], t_salida=res[2])
    escribir(filas); print("medir: revisadas", k)
def resumen():
    filas = leer(F); m = [r for r in filas if r["estado"] == "medida"]; u = sorted([float(r["usd20"]) for r in m], reverse=True)
    sd = [r for r in filas if r["estado"] == "sin datos"]; h = len(m) // 2
    mm = sorted(m, key=lambda r: int(r["ts"])); m1 = sum(float(r["usd20"]) for r in mm[:h]); m2 = sum(float(r["usd20"]) for r in mm[h:])
    g = sum(x for x in u if x > 0); p = sum(x for x in u if x < 0)
    txt = (f"SOMBRA PERFIL ROBINHOOD (paper, regla congelada desde 10-dic 11:00 UTC; no toca W) | {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC\n"
           f"señales {len(filas)} | medidas {len(m)} | abiertas {sum(r['estado']=='abierta' for r in filas)} | sin datos {len(sd)} (peor caso {-20*len(sd)})\n"
           f"acierto {100*sum(float(r['usd20'])>0 for r in m)/max(len(m),1):.0f} % | ganancias +{g:.1f} / pérdidas {p:.1f} | neto {g+p:+.1f} | sin top3 {sum(u[3:]):+.1f} | mitades {m1:+.1f} / {m2:+.1f}\n"
           f"Referencia histórica (dentro de muestra, 18-nov..9-dic): n68 acierto 54 % neto +172 sin top3 +119 mitades +27/+144. Decidir con n>=30.\n")
    for r in mm[-10:]: txt += f"  {r['hora_utc']} {r['sym']} {r['token']} {r['motivo']} {r['usd20']} https://dexscreener.com/robinhood/{r['token']}\n"
    open(RES, "w").write(txt); print(txt)
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if a in ("registrar", "todo"): registrar()
    if a in ("medir", "todo"): medir(int(sys.argv[2]) if len(sys.argv) > 2 else 30)
    if a in ("resumen", "todo"): resumen()
