"""Registro de aprendizaje del frente W (Fran OK 10-dic 00:13 UTC: congelar reglas y registrar para reentrenar W el 20-dic). Paper, solo lectura.
NO cambia la regla ni el modelo: frente_w.py sigue igual. Para cada token evaluado EN POBLACIÓN (frente_w_evaluados.tsv, poblacion=1),
guarda las MISMAS variables que vio el modelo en vivo (reconstruidas con el código de frente_w.py desde universo_escaneos/ligero) y el
resultado W (x2 por cierre antes de -35 %, velas GT 1 min de la caché de medicion_frente_w.py; sin pedir nada a la API).
Salida: datos/frente_w_registro.tsv (una fila por token) y datos/frente_w_registro_resumen.txt.
Control: el puntaje recalculado debe coincidir con el guardado en vivo (salvo temperatura: si el día no estaba en pumpfun_vol.json al
evaluar, el vivo usó la mediana; se cuenta aparte)."""
import csv, json, gzip, os, time, math, glob, collections, statistics as st, datetime as dt
csv.field_size_limit(10**9)
src = open("scripts/frente_w.py").read()
ns = dict(csv=csv, json=json, os=os, math=math, glob=glob, collections=collections, st=st, dt=dt)
exec(src[src.index("num = lambda"):src.index("# ---------- 1) registrar")], ns)   # num, leer, escribir, temp, HIP, puntaje
num, leer, escribir, temp, HIP = ns["num"], ns["leer"], ns["escribir"], ns["temp"], ns["HIP"]
M = json.load(open("datos/frente_w_modelo.json")); ns["M"] = M; puntaje = ns["puntaje"]
CACHE = "datos/estudios/medicion_w/velas.json.gz"
cache = json.load(gzip.open(CACHE)) if os.path.exists(CACHE) else {}
ahora = int(time.time())
U = [r for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv") for r in leer(f) if (r.get("ts") or "").isdigit()]
U.sort(key=lambda r: int(r["ts"]))
por_tok = collections.defaultdict(list)
for r in U:
    if r["token"]: por_tok[r["token"]].append(r)
E = [r for r in leer("datos/frente_w_evaluados.tsv") if r["poblacion"] == "1"]
SEN = {r["token"]: r for r in leer("datos/frente_w.tsv")}
def resultado(tok, ts):
    c = cache.get(tok)
    if not c: return None
    post = sorted(tuple(x) for x in c["v"] if x[0] >= ts)
    if len(post) < 3 or not post[0][4] or post[0][0] - ts > 300: return None   # misma exigencia que medicion_frente_w (1.ª vela <= 5 min)
    p = post[0][4]
    for j in range(1, len(post)):
        cc = post[j][4]; nx = post[j + 1][1] if j + 1 < len(post) else cc
        if cc >= 2 * p or cc < 0.65 * p: return dict(y=int(cc >= 2 * p), motivo="TP x2" if cc >= 2 * p else "piso -35 %", mult=min(cc, nx) / p, pico=max(x[4] for x in post[1:j + 1]) / p)
    if ahora >= ts + 86400 + 600 and c.get("completo"): return dict(y=0, motivo="fin 24 h", mult=post[-1][4] / p, pico=max(x[4] for x in post[1:]) / p)
    return None   # abierta: se completa en otra corrida
filas = []; ctl = collections.Counter()
for e in E:
    tok, ts = e["token"], int(e["ts"]); rs = por_tok.get(tok)
    if not rs: ctl["sin fila universo"] += 1; continue
    # anclar a la fila que vio el vivo (ts de evaluados): si el ligero subió antes que el completo, el vivo usó la fila tardía (QEPE 3-dic)
    ts0 = ts; r = next((x for x in rs if int(x["ts"]) == ts0), rs[0])
    mc, liq, edad = num(r["mc"]), num(r["liq"]), num(r["edad_h"])
    liq_mc = liq / mc * 100 if liq and mc else None
    q = ([x for x in rs if int(x["ts"]) <= ts0 + 120] or [r])[-1]   # misma fila que frente_w.py
    hs = [t for t in HIP.get(tok, []) if t <= ts0 + 120]
    v5 = num(q["v5"])
    x = dict(mc=mc, liq_mc=liq_mc, c1=num(q["c1"]), c5=num(q["c5"]), v5mc=(v5 / mc * 100 if v5 is not None and mc else None), bs5=num(q["bs"]),
             sol=1 if r["cadena"] == "solana" else 0, bsc=1 if r["cadena"] == "bsc" else 0, edad=edad, holders=num(q.get("holders")),
             hchg1h=num(q.get("hold_chg1h")), hchg5m=num(q.get("hold_chg5m")), netos1h=num(q.get("netos1h")), org1h=num(q.get("organicos1h")),
             traders1h=num(q.get("traders1h")), oscore=num(q.get("organic_score")), top=num(q.get("top_holders")),
             temp=temp(dt.datetime.fromtimestamp(ts0, dt.UTC).date()), hip=len(hs), hip_reciente=1 if hs and ts0 + 120 - max(hs) < 6 * 3600 else 0,
             ret_k=0, max_k=0, dd_k=0, volmc_k=0, verdes_k=0)
    s_rec = puntaje(x); s_vivo = num(e["puntaje"]); temp_hoy = x["temp"]
    if s_vivo is not None and abs(s_rec - s_vivo) < 1e-3: ctl["puntaje igual"] += 1
    elif s_vivo is not None and abs(puntaje(dict(x, temp=None)) - s_vivo) < 1e-3:
        # el vivo no tenía el día en pumpfun_vol.json y usó la mediana: se registra lo que vio el modelo (temp vacía) y aparte temp_hoy
        x["temp"] = None; s_rec = puntaje(x); ctl["igual con temperatura del vivo (mediana)"] += 1
    else: ctl["distinto (revisar)"] += 1
    ts_m = int((SEN.get(tok) or {}).get("ts") or ts)   # la señal manda (igual que medicion_frente_w)
    res = resultado(tok, ts_m)
    filas.append(dict(ts=ts, hora_utc=dt.datetime.fromtimestamp(ts, dt.UTC).strftime("%Y-%m-%d %H:%M"), cadena=e["cadena"], token=tok, sym=e["sym"],
                      senal=e["senal"], temp_hoy=("" if temp_hoy is None else f"{temp_hoy:.4g}"), puntaje_vivo=e["puntaje"], puntaje_recalc=f"{s_rec:.4f}",
                      **{k: ("" if v is None else (f"{v:.6g}" if isinstance(v, float) else v)) for k, v in x.items()},
                      y_w=("" if res is None else res["y"]), motivo=("abierta/sin velas" if res is None else res["motivo"]),
                      mult=("" if res is None else f"{res['mult']:.4f}"), pico=("" if res is None else f"{res['pico']:.3f}")))
CAMPOS = ["ts", "hora_utc", "cadena", "token", "sym", "senal", "temp_hoy", "puntaje_vivo", "puntaje_recalc"] + M["keys"] + ["y_w", "motivo", "mult", "pico"]
escribir("datos/frente_w_registro.tsv", filas, CAMPOS)
out = [f"REGISTRO DE APRENDIZAJE W (paper; regla y modelo congelados, solo se guarda para reentrenar el 20-dic) | {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC",
       f"En población {len(E)} | registrados {len(filas)} | control puntaje: " + ", ".join(f"{k} {v}" for k, v in ctl.most_common())]
for cad in ("bsc", "robinhood", "solana"):
    f = [r for r in filas if r["cadena"] == cad]; c = [r for r in f if r["y_w"] != ""]; y = sum(int(r["y_w"]) for r in c)
    fs = [r for r in c if r["senal"] == "1"]; ys = sum(int(r["y_w"]) for r in fs)
    out.append(f"  {cad}: registrados {len(f)} | con resultado {len(c)} | x2 antes de -35 %: {y} ({y / len(c) * 100 if c else 0:.0f} %)"
               f" | tomadas por W {len(fs)} con {ys} x2 ({ys / len(fs) * 100 if fs else 0:.0f} %)")
open("datos/frente_w_registro_resumen.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
