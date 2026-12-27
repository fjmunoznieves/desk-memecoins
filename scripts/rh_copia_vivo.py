"""COPIA DE COMPRAS Robinhood en papel (Fran 23-dic 00:34 UTC: "puedes probarlo en el historial y de aquí en adelante").
Regla (sale del estudio 180 d en cadena, 22-dic; NO elegida por mí, es la que salió positiva y está rotulada dudosa):
  billetera "con historial" = en los 14 días previos compró y vendió >= 3 tokens distintos y tiene <= 2000 operaciones.
  Entrada: la PRIMERA compra de una billetera con historial en un token Robinhood -> comprar 60 s después (20 USD, costos 6 %).
  Solo contratos limpios (no trampa, no modificables; revisión en GitHub tokens150k.yml, lista rhcopia).
  Salida: TP x2 / piso -50 % en velas GT 1 min, vendiendo al cierre de la vela siguiente (pesimista, tope x2);
  si el pool deja de operar antes de 23 h sin tocar TP ni piso: liquidez hoy < 1.000 USD = rug (-20), si no, último precio; 24 h = cierre.
Datos de compras: grabador BSC + Robinhood (rama datos-solana-min, evm_min), que solo ve tokens que el escaneo vio.
Uso: registrar | medir N | resumen.  RAMA = carpeta con evm_min (clon ralo)."""
import csv, glob, gzip, json, os, sys, time, datetime as dt, urllib.request, urllib.error, collections
DESDE = int(os.environ.get("DESDE", 1797984000))   # 23-dic 00:00 UTC
RAMA = os.environ.get("RAMA", "/tmp/rama_evm")
F = "datos/rh_copia_vivo.tsv"; RES = "datos/rh_copia_vivo_resumen.txt"
CLASES = "datos/rh_copia_clases.tsv"; LISTA = "datos/estudios/t150/rhcopia.tsv"; RESULT = "datos/estudios/t150/resultado_rhcopia.tsv"
CAMPOS = ["ts", "hora_utc", "token", "sym", "billetera", "usd_billetera", "estado", "clase", "pool", "p_entrada", "t_entrada", "mult", "usd20", "motivo", "t_salida", "liq_fin"]
def leer(f):
    return list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []
def escribir(f, rows, campos):
    with open(f, "w", newline="") as fh:
        w = csv.DictWriter(fh, campos, delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(rows)
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def tsf(s):
    return float(s) if isinstance(s, (int, float)) else dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
def get(u):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(6 * (i + 1))
        except Exception: time.sleep(4)
    return None
def clases():
    c = {r["token"]: r["clase"] for r in leer(CLASES)}
    for r in [x for fr in [RESULT] + sorted(glob.glob("datos/estudios/t150/resultado_lista_copia*.tsv")) for x in leer(fr)]:
        if r.get("clase") and r["clase"] != "sin_datos_red": c[r["token"].lower()] = r["clase"]
    escribir(CLASES, [dict(token=t, clase=v) for t, v in sorted(c.items())], ["token", "clase"])
    return c
def registrar():
    filas = leer(F); ya = {r["token"] for r in filas}
    T = []
    for f in sorted(glob.glob(f"{RAMA}/evm_min/*/*.jsonl.gz")):
        try:
            for l in gzip.open(f, "rt"):
                if '"robinhood"' not in l or '"billetera"' not in l: continue
                d = json.loads(l)
                try: T.append((tsf(d["t"]), d["billetera"].lower(), d["token"].lower(), d["tipo"], float(d.get("usd") or 0), d.get("sym", ""), d.get("id")))
                except Exception: pass
        except Exception as e: print("err", f, e)
    T = sorted({x[6]: x for x in T}.values())
    if not T: print("registrar: sin trades"); return
    ultimo = max([int(r["ts"]) for r in filas] + [DESDE])
    nuevos = [x for x in T if x[0] > ultimo and x[3] == "buy"]
    n = 0
    if nuevos:
        corte = nuevos[0][0]
        P = collections.defaultdict(lambda: [0, 0]); N = collections.Counter()
        for x in T:
            if not (corte - 14 * 86400 <= x[0] < corte): continue
            N[x[1]] += 1; P[(x[1], x[2])][0 if x[3] == "buy" else 1] += 1
        NT = collections.Counter(w for (w, t), (b, s) in P.items() if b and s)
        H = {w for w in NT if NT[w] >= 3 and N[w] <= 2000}
        print("billeteras con historial", len(H), "desde", dt.datetime.utcfromtimestamp(corte - 14 * 86400).strftime("%d-%m %H:%M"))
        for x in nuevos:
            if x[1] not in H or x[2] in ya: continue
            ya.add(x[2]); n += 1
            filas.append(dict(ts=int(x[0]), hora_utc=dt.datetime.utcfromtimestamp(x[0]).strftime("%Y-%m-%d %H:%M"), token=x[2], sym=x[5], billetera=x[1], usd_billetera=round(x[4], 2), estado="abierta"))
    C = clases()
    for r in filas:
        if not r.get("clase") and r["token"] in C: r["clase"] = C[r["token"]]
    pend = [r for r in filas if not r.get("clase")]
    escribir(LISTA, [dict(cadena="robinhood", token=r["token"], sym=r["sym"], primera_vista=r["hora_utc"]) for r in pend], ["cadena", "token", "sym", "primera_vista", "mc_primera", "mc_max", "hora_max"])
    escribir(F, filas, CAMPOS); print("registrar: nuevas", n, "total", len(filas), "sin clase de contrato", len(pend), "último trade", dt.datetime.utcfromtimestamp(T[-1][0]).strftime("%d-%m %H:%M"))
def medir(maxn):
    filas = leer(F); ahora = time.time(); k = 0
    for r in filas:
        if r["estado"] != "abierta" or k >= maxn: continue
        ts = int(r["ts"]); e0 = ts + 60
        if ahora < ts + 25 * 3600: continue
        k += 1
        if not r["pool"]:
            d = get(f"https://api.geckoterminal.com/api/v2/networks/robinhood/tokens/{r['token']}/pools?page=1"); time.sleep(2.1)
            if d and d.get("data"): r["pool"] = (d["data"][0].get("attributes") or {}).get("address") or d["data"][0]["id"].split("_", 1)[-1]
            else: r.update(estado="cerrada", mult="0", usd20="-20.0", motivo="sin pool GT (rug)"); continue
        v = []
        for bt in (e0 + 1000 * 60, e0 + 1450 * 60):
            d = get(f"https://api.geckoterminal.com/api/v2/networks/robinhood/pools/{r['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={r['token']}&before_timestamp={int(bt)}")
            if d: v += d["data"]["attributes"]["ohlcv_list"]
            time.sleep(2.1)
        v = sorted({tuple(c) for c in v if e0 <= c[0] + 60 and c[0] <= e0 + 86400})
        out = []
        for i, c in enumerate(v):   # solo quitar picos aislados HACIA ARRIBA (regla 6-dic)
            a = v[i - 1][4] if i else None; b = v[i + 1][4] if i + 1 < len(v) else None
            if a and b and c[4] > 2 * a and c[4] > 2 * b: continue
            out.append(c)
        if len(out) < 2:
            r.update(estado="cerrada", mult="0", usd20="-20.0", motivo="sin operaciones en 24 h (-20)"); continue
        p0 = out[0][1] if out[0][0] >= e0 - 60 else out[0][4]; r["p_entrada"] = p0; r["t_entrada"] = int(out[0][0])
        res = None
        for i, c in enumerate(out[1:], 1):
            nx = out[i + 1][4] if i + 1 < len(out) else c[4]
            if c[4] >= 2 * p0: res = (min(2.0, nx / p0), "TP x2", c[0]); break
            if c[4] <= 0.5 * p0: res = (min(c[4], nx) / p0, "piso -50", c[0]); break
        if res is None:
            if out[-1][0] < e0 + 23 * 3600:
                d = get(f"https://api.geckoterminal.com/api/v2/networks/robinhood/pools/{r['pool']}"); time.sleep(2.1)
                liq = num(((d or {}).get("data") or {}).get("attributes", {}).get("reserve_in_usd")) or 0; r["liq_fin"] = round(liq)
                res = (0.0, "deja de operar, liquidez <1k (rug)", out[-1][0]) if liq < 1000 else (out[-1][4] / p0, "deja de operar, liquidez ok", out[-1][0])
            else: res = (out[-1][4] / p0, "cierre 24 h", out[-1][0])
        m, mot, tsal = res
        r.update(estado="cerrada", mult=round(m, 4), usd20=round(-20.0 if m == 0 else 20 * m * 0.94 - 20, 2), motivo=mot, t_salida=int(tsal))
    escribir(F, filas, CAMPOS); print("medir:", k)
def linea(L, tit):
    if not L: return f"{tit}: n 0"
    L = sorted(L, key=lambda r: int(r["ts"])); u = [float(r["usd20"]) for r in L]; h = len(u) // 2
    g = sum(x for x in u if x > 0); p = sum(x for x in u if x < 0); s3 = sum(sorted(u, reverse=True)[3:])
    rug = sum(1 for r in L if "rug" in r["motivo"] or "-20" in r["motivo"])
    return (f"{tit}: n {len(u)} | ganan {sum(x > 0 for x in u)} ({100 * sum(x > 0 for x in u) / len(u):.0f} %, equilibrio ~33 %) | ganancias +{g:.1f} | pérdidas {p:.1f} | NETO {g + p:+.1f} | sin top3 {s3:+.1f} | mitades {sum(u[:h]):+.1f} / {sum(u[h:]):+.1f} | rugs {rug}")
def resumen():
    filas = leer(F); C = clases()
    for r in filas:
        if not r.get("clase") and r["token"] in C: r["clase"] = C[r["token"]]
    escribir(F, filas, CAMPOS)
    cer = [r for r in filas if r["estado"] == "cerrada"]
    lim = [r for r in cer if r.get("clase") == "limpio_no_modificable"]
    txt = [f"COPIA DE COMPRAS ROBINHOOD (papel) | actualizado {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC | desde {dt.datetime.utcfromtimestamp(DESDE):%Y-%m-%d %H:%M} UTC",
           f"Entradas {len(filas)} | cerradas {len(cer)} | abiertas {len(filas) - len(cer)} | sin clase de contrato {sum(1 for r in filas if not r.get('clase'))}",
           linea(lim, "OFICIAL contratos limpios (TP x2 / piso -50, rugs -20)"),
           linea([r for r in lim if (num(r.get("usd_billetera")) or 0) >= 50],
                 "SOMBRA PHVA 27-dic limpios + compra copiada >= 50 USD (papel, no cambia la regla)"),
           linea(cer, "todas (incluye trampa/modificable, solo referencia)"),
           "Criterio 20-dic: >= 30 medidas, acierto >= 33 %, sin top3 +, ambas mitades +."]
    open(RES, "w").write("\n".join(txt) + "\n"); print("\n".join(txt))
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "resumen"
    if a == "registrar": registrar()
    elif a == "medir": medir(int(sys.argv[2]) if len(sys.argv) > 2 else 40)
    else: resumen()
