"""Integral 3-dic (30), Fran 14:15 UTC: estudio 2 en paralelo = PRUEBA FUERA DE MUESTRA del puntaje integral en los tokens nuevos
(universo_escaneos MC >= 50k al verlos, primera vez, que NO estaban en la sombra; velas GT 1 min de -10 min a +24 h).
Nada se reajusta: modelo logístico entrenado con la mitad 1 de la sombra, corte del puntaje fijado con la validación cruzada de m1
(mejor 15 % -> 0,537), decisión a los 5 min, salida TP x2 con piso -35 % (venta al peor entre cierre y apertura siguiente).
También: mejor 10/25/40 %, salida mitad en x1,5 + trail 50 % y trail 50 %. Mismas variables que puntaje_integral.filas(5),
sacadas del escaneo (fila con ts <= verlo + 120 s), velas e hipótesis. Basura fuera: liq/MC < 1, c1 > 1e5, x200, velas absurdas.
Se informa por cadena (Solana aparte), sin top3, con tope 100 USD y cuántos de los que multiplican atrapa. Paper, solo estudio."""
import runpy, io, contextlib, csv, glob, gzip, json, collections, datetime as dt
import numpy as np
from sklearn.model_selection import KFold
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/puntaje_rejilla.py")
filas, corte, modelo, tope = g["filas"], g["corte"], g["modelo"], g["tope"]
with contextlib.redirect_stdout(buf): gp = runpy.run_path("scripts/perfil_an.py")
temp = gp["temp"]
SOMBRA = {r["direccion"] for r in csv.DictReader(open("datos/estudio_reglas_sombra.tsv"), delimiter="\t") if r["estado"] == "medido"}
num = lambda x: (float(x) if x not in ("", None, "None", "nan") else None)
usd = lambda m: 20 * m * 0.94 - 20
K = 5
# ---- modelo fijo (sombra m1) ----
X, Y, INFO = filas(K); keys = list(X[0].keys())
A = np.array([[np.nan if x[k] is None else float(x[k]) for k in keys] for x in X]); y = np.array(Y, dtype=int)
m1 = np.array([i["e"]["ts"] < corte for i in INFO]); i1 = np.where(m1)[0]; s1 = np.zeros(len(i1))
for tr, te in KFold(5, shuffle=True, random_state=0).split(i1): s1[te] = modelo().fit(A[i1[tr]], y[i1[tr]]).predict_proba(A[i1[te]])[:, 1]
mod = modelo().fit(A[m1], y[m1])
THR = {fr: np.quantile(s1, 1 - fr) for fr in (0.10, 0.15, 0.25, 0.40)}
# ---- tokens nuevos ----
U = collections.defaultdict(list)
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"): U[r["token"]].append(r)
HIP = collections.defaultdict(list)
for f in glob.glob("datos/h*_sombra.tsv"):
    h = f.split("/")[-1].replace("_sombra.tsv", "")
    if h not in ("h25", "h27", "h30", "h31s", "h33", "h34", "h34rt"): continue
    for r in csv.DictReader(open(f), delimiter="\t"):
        try: HIP[r["token"]].append(int(float(r["ts"])))
        except (ValueError, KeyError, TypeError): pass
def limpiar(v):
    lim = []
    for i, c in enumerate(v):
        if i and i + 1 < len(v) and c[4] > 10 * v[i - 1][4] and v[i + 1][4] < 0.2 * c[4]: continue
        if i and i + 1 == len(v) and c[4] > 10 * v[i - 1][4]: continue
        if i and i + 1 < len(v) and c[4] < 0.1 * v[i - 1][4] and v[i + 1][4] > 5 * c[4]: continue
        lim.append(c)
    return lim
N = []; desc = collections.Counter()
for f in sorted(glob.glob("datos/estudios/universo1m/velas1m_*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            d = json.loads(l); desc["leídos"] += 1
            if d["tok"] in SOMBRA: desc["ya en sombra"] += 1; continue
            ts = d["ts"]; v = limpiar(d["v"])
            c = [x for x in v if x[0] >= ts]
            if not c: desc["sin velas tras verlo"] += 1; continue
            t0 = c[0][0] + 60; post = [x for x in v if x[0] >= t0]
            rows = [r for r in U.get(d["tok"], []) if int(r["ts"]) <= ts + 120]; r = rows[-1] if rows else {}
            mc = num(r.get("mc")) or num(d.get("mc")); liq = num(r.get("liq")) or (d.get("info") or {}).get("liq")
            c1 = num(r.get("c1")); liq_mc = liq / mc * 100 if liq and mc else None
            if (liq_mc is not None and liq_mc < 1) or (c1 is not None and c1 > 1e5): desc["basura liq/MC o c1"] += 1; continue
            if len(post) < K + 5: desc[f"menos de {K+5} velas tras verlo"] += 1; continue
            p_in = post[K + 1][4]
            if not p_in or max(x[4] for x in post[K + 1:]) / p_in > 200: desc["x200 o precio 0"] += 1; continue
            w = post[:K + 1]; p0 = post[0][4]; t_dec = post[K + 1][0]; hs = [t for t in HIP.get(d["tok"], []) if t <= t_dec]
            v5 = num(r.get("v5"))
            x = dict(mc=mc, liq_mc=liq_mc, c1=c1, c5=num(r.get("c5")), v5mc=(v5 / mc * 100 if v5 is not None and mc else None), bs5=num(r.get("bs")),
                     sol=1 if d["cadena"] == "solana" else 0, bsc=1 if d["cadena"] == "bsc" else 0,
                     edad=num(r.get("edad_h")), holders=num(r.get("holders")), hchg1h=num(r.get("hold_chg1h")), hchg5m=num(r.get("hold_chg5m")),
                     netos1h=num(r.get("netos1h")), org1h=num(r.get("organicos1h")), traders1h=num(r.get("traders1h")), oscore=num(r.get("organic_score")),
                     top=num(r.get("top_holders")), temp=temp(dt.datetime.fromtimestamp(ts, dt.UTC).date()), hip=len(hs),
                     hip_reciente=1 if hs and t_dec - max(hs) < 6 * 3600 else 0,
                     ret_k=w[-1][4] / p0 - 1, max_k=max(c[2] for c in w) / p0 - 1, dd_k=min(c[3] for c in w) / p0 - 1,
                     volmc_k=sum(c[5] for c in w) / mc if mc else None, verdes_k=sum(c[4] > c[1] for c in w) / len(w))
            pico = max(x[4] for x in post[K + 1:]) / p_in
            N.append(dict(tok=d["tok"], sym=r.get("sym"), cad=d["cadena"], ts=ts, x=x, v=post, ent=K + 1, p_in=p_in, pico=pico))
    except EOFError: desc["archivo cortado " + f[-11:-9]] += 1
mc_ok = [n for n in N if n["x"]["mc"]]
An = np.array([[np.nan if n["x"][k] is None else float(n["x"][k]) for k in keys] for n in mc_ok])
S = mod.predict_proba(An)[:, 1]
def salida(v, ent, p_in, ex):
    tipo, a, b = ex; mx = p_in; mitad = None
    for j in range(ent + 1, len(v)):
        c = v[j][4]; mx = max(mx, c); nx = v[j + 1][1] if j + 1 < len(v) else c
        if tipo == "tp":
            if c >= a * p_in: return v[ent][0], v[j][0], min(c, nx) / p_in
            if c < (1 - b) * p_in: return v[ent][0], v[j][0], min(c, nx) / p_in
        elif tipo == "mitad":
            if mitad is None:
                if c >= 1.5 * p_in: mitad = min(c, nx) / p_in
                elif c < (1 - a) * p_in: return v[ent][0], v[j][0], min(c, nx) / p_in
            elif c < (1 - b) * mx: return v[ent][0], v[j][0], (mitad + min(c, nx) / p_in) / 2
        elif tipo == "trail":
            if c < (1 - a) * mx: return v[ent][0], v[j][0], min(c, nx) / p_in
    fin = v[-1][4] / p_in
    return v[ent][0], v[-1][0], ((mitad + fin) / 2 if mitad else fin)
EX = {"TP x2 piso -35 %": ("tp", 2.0, 0.35), "mitad x1,5 + trail 50 % (piso -50 %)": ("mitad", 0.5, 0.5), "trail 50 %": ("trail", 0.5, 0)}
corte_n = sorted(n["ts"] for n in mc_ok)[len(mc_ok) // 2]
out = []; p = out.append
p("PRUEBA FUERA DE MUESTRA del puntaje integral (estudio 2). Modelo y corte fijados con la sombra; nada se reajusta con estos tokens.")
p("Descartes: " + ", ".join(f"{k} {v}" for k, v in desc.items()) + f" | quedan {len(N)} (con MC {len(mc_ok)}).")
p(f"Fechas {dt.datetime.fromtimestamp(min(n['ts'] for n in mc_ok), dt.UTC):%d-%b} a {dt.datetime.fromtimestamp(max(n['ts'] for n in mc_ok), dt.UTC):%d-%b}. "
  f"Cadenas: " + ", ".join(f"{c} {k}" for c, k in collections.Counter(n['cad'] for n in mc_ok).most_common()))
mult = np.array([n["pico"] >= 1.5 for n in mc_ok]); mult2 = np.array([n["pico"] >= 2 for n in mc_ok])
p(f"Multiplican x1,5 desde la entrada (cierre a los {K+1} min): {mult.sum()} ({mult.mean()*100:.0f} %); x2: {mult2.sum()} ({mult2.mean()*100:.0f} %).")
p(f"Puntaje: mediana nuevos {np.median(S):.3f} vs sombra m1 (validación cruzada) {np.median(s1):.3f}.")
def bloque(lab, idx):
    p(f"\n== {lab} (n {len(idx)}, multiplican x1,5 {int(mult[idx].sum())}, x2 {int(mult2[idx].sum())}) ==")
    p("  toma | n | atrapa de los x1,5 | atrapa de los x2 | de lo tomado multiplica x1,5 | salida: USD total, sin top3, tope 100, gana %, m1/m2 de fecha")
    for fr, thr in THR.items():
        sel = [i for i in idx if S[i] >= thr]
        if not sel: p(f"  mejor {int(fr*100)} % | 0"); continue
        sm = np.array(sel)
        base = f"  mejor {int(fr*100):2d} % (corte {thr:.3f}) | {len(sel):4d} | {mult[sm].sum()/max(mult[idx].sum(),1)*100:3.0f} % | {mult2[sm].sum()/max(mult2[idx].sum(),1)*100:3.0f} % | {mult[sm].mean()*100:3.0f} %"
        p(base)
        for nom, ex in EX.items():
            L = [(mc_ok[i], salida(mc_ok[i]["v"], mc_ok[i]["ent"], mc_ok[i]["p_in"], ex)) for i in sel]
            u = sorted((usd(z[2]) for _, z in L), reverse=True)
            h1 = sum(usd(z[2]) for n, z in L if n["ts"] < corte_n); h2 = sum(usd(z[2]) for n, z in L if n["ts"] >= corte_n)
            t1 = tope([(z[0], z[1], usd(z[2])) for n, z in L if n["ts"] < corte_n])[0]; t2 = tope([(z[0], z[1], usd(z[2])) for n, z in L if n["ts"] >= corte_n])[0]
            p(f"       {nom:36s} | {sum(u):+7.0f} | sin top3 {sum(u[3:]):+7.0f} | tope100 m1 {t1:+5.0f} m2 {t2:+5.0f} | gana {sum(x > 0 for x in u)/len(u)*100:3.0f} % | m1 {h1:+6.0f} m2 {h2:+6.0f}")
todos = list(range(len(mc_ok)))
t_ini = min(n["ts"] for n in mc_ok)
# Comparables a la sombra (criterio con dato de la sombra): no del primer barrido del 18-nov (tokens viejos ya existentes),
# edad al verlo <= 6 h (cuartil 3 de la sombra) y MC <= 4,4M (percentil 95 de la sombra).
comp = [i for i in todos if mc_ok[i]["ts"] > t_ini + 3600 and mc_ok[i]["x"]["edad"] is not None and mc_ok[i]["x"]["edad"] <= 6 and mc_ok[i]["x"]["mc"] <= 4.4e6]
p(f"Primer barrido 18-nov (tokens que ya existían): {sum(mc_ok[i]['ts'] <= t_ini + 3600 for i in todos)}. Comparables a la sombra (edad <= 6 h, MC <= 4,4M, fuera del primer barrido): {len(comp)}.")
bloque("TODOS los nuevos", todos)
for cad in ("solana", "bsc", "robinhood"): bloque(f"solo {cad}", [i for i in todos if mc_ok[i]["cad"] == cad])
bloque("COMPARABLES a la sombra (todas las cadenas)", comp)
bloque("COMPARABLES a la sombra, solo solana", [i for i in comp if mc_ok[i]["cad"] == "solana"])
p("\nBASE sin filtro (tomar todos, misma salida TP x2 piso -35 %), por cadena:")
for cad in ("solana", "bsc", "robinhood", None):
    L = [salida(n["v"], n["ent"], n["p_in"], ("tp", 2.0, 0.35)) for n in mc_ok if cad is None or n["cad"] == cad]
    Lc = [salida(mc_ok[i]["v"], mc_ok[i]["ent"], mc_ok[i]["p_in"], ("tp", 2.0, 0.35)) for i in comp if cad is None or mc_ok[i]["cad"] == cad]
    uc = [usd(z[2]) for z in Lc]
    if uc: p(f"  comparables {cad or 'todas'}: n {len(uc)} | {sum(uc):+.0f} | por entrada {sum(uc)/len(uc):+.2f}")
    u = sorted((usd(z[2]) for z in L), reverse=True)
    if u: p(f"  {cad or 'todas'}: n {len(u)} | {sum(u):+.0f} | sin top3 {sum(u[3:]):+.0f} | por entrada {sum(u)/len(u):+.2f}")
thr = THR[0.15]
p(f"\nEntradas de la combinación fija (mejor 15 %, corte {thr:.3f}, TP x2 piso -35 %), solo COMPARABLES, ordenadas por fecha:")
for i in sorted([i for i in comp if S[i] >= thr], key=lambda i: mc_ok[i]["ts"]):
    n = mc_ok[i]; z = salida(n["v"], n["ent"], n["p_in"], ("tp", 2.0, 0.35))
    p(f"  {dt.datetime.fromtimestamp(n['ts'], dt.UTC):%d-%b %H:%M} | {n['sym']} | {n['cad']} | {n['tok']} | MC {n['x']['mc']/1e3:.0f}k | puntaje {S[i]:.2f} | pico x{n['pico']:.1f} | sale x{z[2]:.2f} {usd(z[2]):+.1f} USD")
open("datos/estudios/integral/puntaje_validacion_2927_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
