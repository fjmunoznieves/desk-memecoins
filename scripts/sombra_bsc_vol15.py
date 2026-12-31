"""SOMBRA BSC volumen 15 min SIN PISO (Fran 10-dic 10:42 UTC tarjeta "Sí, sombra BSC desde hoy"; paper, no toca W ni lo congelado).
Regla CONGELADA (sale de perfil_grandes 10-dic, met6: n46 41 % +805 sin top3 +583 mitades +510/+295 TP x5, dentro de muestra):
token BSC visto por PRIMERA vez en los escaneos desde DESDE con el perfil: edad <= 2,5 h, MC >= 10k, volumen 5 min / MC >= 3,46 %.
Vigilancia: velas GT 1 min desde que se vio (1.ª vela dentro de 5 min). Si el volumen de las velas hasta el minuto 15 suma >= 45.000 USD,
entra al cierre de la última vela del minuto 15. Salidas medidas en paralelo, SIN PISO, cierre a 24 h:
A) TP x5  B) TP x10 (TP solo si la vela tiene volumen >= 20 x TP USD, si no empate). 20 USD, costos 6 %. Sin datos = peor caso -20.
Uso: registrar | medir N | resumen"""
import csv, json, os, sys, time, urllib.request, urllib.error
DESDE = 1796899200   # 10-dic 11:00 UTC
F = "datos/sombra_bsc_vol15.tsv"; RES = "datos/sombra_bsc_vol15_resumen.txt"
CAMPOS = ["ts", "hora_utc", "token", "sym", "mc", "v5", "edad_h", "estado", "pool", "vol15", "p_entrada", "t_entrada", "mult", "usd20", "motivo", "t_salida", "mult_b", "usd20_b", "motivo_b"]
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
            if r.get("cadena") != "bsc" or not (r.get("ts") or "").isdigit(): continue
            t = r["token"]
            if t not in primero or int(r["ts"]) < int(primero[t]["ts"]): primero[t] = r
    n = 0
    for t, r in primero.items():
        ts = int(r["ts"]); mc = num(r["mc"]); v5 = num(r["v5"]) or 0; ed = num(r["edad_h"])
        if ts < DESDE or t in ya or not mc or ed is None: continue
        if ed <= 2.5 and mc >= 10000 and v5 / mc >= 0.0346:
            filas.append(dict(ts=ts, hora_utc=r["hora_utc"], token=t, sym=r["sym"], mc=r["mc"], v5=r["v5"], edad_h=r["edad_h"], estado="abierta")); n += 1
    escribir(filas); print("registrar: nuevas", n, "total", len(filas))
def medir(maxn):
    filas = leer(F); ahora = time.time(); k = 0
    for r in filas:
        if r["estado"] != "abierta" or k >= maxn: continue
        ts = int(r["ts"])
        if ahora < ts + 2400: continue
        k += 1
        if not r["pool"]:
            d = get(f"https://api.geckoterminal.com/api/v2/networks/bsc/tokens/{r['token'].lower()}/pools?page=1"); time.sleep(2.1)
            if d and d.get("data"): r["pool"] = (d["data"][0].get("attributes") or {}).get("address") or d["data"][0]["id"].split("_", 1)[-1]
            else:
                # 27-dic: sin pool en GT tras 24 h = no evaluable (antes quedaba "abierta" para siempre y trababa la cola)
                if ahora > ts + 86400 + 600: r.update(estado="sin datos", motivo="sin pool en GT (no evaluable)")
                continue
        v = []
        for bt in (ts + 1000 * 60, ts + 1450 * 60):
            if bt - 1000 * 60 > ahora: break
            d = get(f"https://api.geckoterminal.com/api/v2/networks/bsc/pools/{r['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={r['token'].lower()}&before_timestamp={min(bt, int(ahora))}")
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
            if ahora > ts + 86400 + 600: r.update(estado="sin datos", motivo="sin velas GT en 5 min (no evaluable: no se sabe si habría entrado)")
            continue
        w = [c for c in v if c[0] <= ts + 900]; post = [c for c in v if c[0] > ts + 900]
        vol = sum(c[5] for c in w); r["vol15"] = f"{vol:.0f}"
        if vol < 45000:
            r.update(estado="no entra", motivo="volumen 15 min < 45k"); continue
        p = w[-1][4]; r.update(p_entrada=f"{p:.6g}", t_entrada=w[-1][0])
        fin = ahora > ts + 86400 + 600
        for tp, suf in ((5, ""), (10, "_b")):
            res = None
            for c in post:
                if c[4] >= tp * p: res = ((float(tp) if c[5] >= 20 * tp else 1.0), f"TP x{tp}" if c[5] >= 20 * tp else "TP sin volumen = empate"); break
            if res is None and fin and post: res = (min(post[-1][4] / p, tp), "fin 24 h")
            if res is None and fin and not post: res = (0.0, "sin velas tras entrar = peor caso -20")   # 27-dic: antes trababa la cola
            if res: r.update({"mult" + suf: f"{res[0]:.4f}", "usd20" + suf: f"{20 * (res[0] * 0.94 - 1):.2f}", "motivo" + suf: res[1]})
        if r.get("usd20") and r.get("usd20_b"): r["estado"] = "medida"
        elif r.get("usd20"): r["estado"] = "abierta"
    escribir(filas); print("medir: revisadas", k)
def resumen():
    filas = leer(F); sd = [r for r in filas if r["estado"] == "sin datos"]
    ent = sorted([r for r in filas if r.get("p_entrada")], key=lambda r: int(r["ts"]))
    txt = (f"SOMBRA BSC VOLUMEN 15 MIN SIN PISO (paper, regla congelada desde 10-dic 11:00 UTC; no toca W) | {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC\n"
           f"perfil visto {len(filas)} | no entran (vol15<45k) {sum(r['estado']=='no entra' for r in filas)} | entradas {len(ent)} | esperando {sum(r['estado']=='abierta' and not r.get('p_entrada') for r in filas)} | sin velas GT, no evaluables {len(sd)}\n")
    for suf, nom in (("", "TP x5"), ("_b", "TP x10")):
        m = [r for r in ent if r.get("usd20" + suf)]; u = sorted([float(r["usd20" + suf]) for r in m], reverse=True); h = len(m) // 2
        g = sum(x for x in u if x > 0); p = sum(x for x in u if x < 0)
        m1 = sum(float(r["usd20" + suf]) for r in m[:h]); m2 = sum(float(r["usd20" + suf]) for r in m[h:])
        txt += f"{nom} sin piso: cerradas {len(m)} | acierto {100*sum(x>0 for x in u)/max(len(m),1):.0f} % | ganancias +{g:.1f} / pérdidas {p:.1f} | neto {g+p:+.1f} | sin top3 {sum(u[3:]):+.1f} | mitades {m1:+.1f} / {m2:+.1f}\n"
    txt += "Referencia histórica (dentro de muestra, 18-nov..9-dic, tope 5): TP x5 n46 41 % +805 s3 +583 mitades +510/+295; TP x10 n45 31 % +1.157 s3 +653. Decidir con n>=30.\n"
    for r in ent[-10:]: txt += f"  {r['hora_utc']} {r['sym']} {r['token']} vol15 {r['vol15']} | x5: {r.get('motivo') or 'abierta'} {r.get('usd20') or ''} | x10: {r.get('motivo_b') or 'abierta'} {r.get('usd20_b') or ''} https://dexscreener.com/bsc/{r['token']}\n"
    open(RES, "w").write(txt); print(txt)
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if a in ("registrar", "todo"): registrar()
    if a in ("medir", "todo"): medir(int(sys.argv[2]) if len(sys.argv) > 2 else 30)
    if a in ("resumen", "todo"): resumen()
