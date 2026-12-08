"""Continuación desde 1M (Fran 8-dic 12:40 UTC eligió "Continuación desde 1M"). Universo: cada token Solana que el escaneo vio con MC >=1M
(universo_escaneos, se sabe en el momento: sin mirar el futuro); entrada = apertura de la 1.ª vela 1 min después de la 1.ª vista >=1M.
Velas: datos/estudios/universo1m (GT 1 min). Salidas en cierres, venta pesimista min(cierre, apertura siguiente). Costos 2/3/6 %. 20 USD.
Mitades por fecha de entrada, sin top3, por edad del token. Rasgos al entrar (escaneo + velas previas) para separar los que siguen de los que caen.
Salida: datos/estudios/integral/solana_continuacion_1m.txt"""
import csv, gzip, json, glob, time, numpy as np
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def fl(x):
    try: return float(x)
    except Exception: return np.nan
vis = {}
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if r["cadena"] != "solana": continue
    mc = fl(r["mc"])
    if not mc >= 1e6 or r["token"] in vis: continue
    vis[r["token"]] = dict(ts=float(r["ts"]), mc=mc, edad=fl(r["edad_h"]), liq=fl(r["liq"]), c1=fl(r["c1"]), c5=fl(r["c5"]), v5=fl(r["v5"]),
                           hold=fl(r["holders"]), hch=fl(r["hold_chg1h"]), org=fl(r["organic_score"]), sym=r["sym"], top=fl(r["top_holders"]))
V = {}
for f in glob.glob("datos/estudios/universo1m/*.gz"):
    for l in gzip.open(f, "rt"):
        try: d = json.loads(l)
        except Exception: continue
        if d.get("tok") in vis and d.get("v"): V[d["tok"]] = np.array(d["v"], float)
SAL = [("TP x2 / piso -50", "tp", 2.0, 0.5, None), ("TP x1,5 / piso -25", "tp", 1.5, 0.25, None), ("TP +20 % / piso -15", "tp", 1.2, 0.15, None),
       ("trail 30 desde x1,3 / piso -30", "tr", 1.3, 0.3, 0.3), ("trail 20 desde x1,2 / piso -20", "tr", 1.2, 0.2, 0.2), ("tiempo 24 h / piso -30", "ti", 24, 0.3, None)]
def sal(ts, o, c, k, tipo, a, F, Tr):
    e = o[k]; r = c[k:] / e; rm = np.maximum.accumulate(r)
    def venta(j): return (min(c[k + j], o[k + j + 1]) if k + j + 1 < len(c) else c[k + j]) / e - 1
    if tipo == "tp":
        h = np.flatnonzero((r >= a) | (r <= 1 - F))
        if not len(h): return r[-1] - 1
        return a - 1 if r[h[0]] >= a else venta(h[0])
    if tipo == "ti":
        lim = np.flatnonzero(ts[k:] >= ts[k] + a * 3600); fin = lim[0] if len(lim) else len(r) - 1
        h = np.flatnonzero(r[:fin + 1] <= 1 - F)
        return venta(h[0]) if len(h) else r[fin] - 1
    pre = rm < a; h = np.flatnonzero((pre & (r <= 1 - F)) | (~pre & (r <= rm * (1 - Tr))))
    return venta(h[0]) if len(h) else r[-1] - 1
F = []
for tok, v in V.items():
    s = vis[tok]; ts, o, c = v[:, 0], v[:, 1], v[:, 4]
    k = int(np.searchsorted(ts, s["ts"], side="right"))
    if k >= len(ts) - 2 or o[k] <= 0: continue
    cob = (ts[-1] - ts[k]) / 3600
    def ret(hh):
        j = np.searchsorted(ts, ts[k] - hh * 3600)
        return c[k - 1] / c[j] - 1 if k - 1 > j and c[j] > 0 else np.nan
    pico = float(np.max(c[k:]) / o[k])
    F.append(dict(tok=tok, sym=s["sym"], t=s["ts"], edad=s["edad"], cob=cob, pico=pico, mc=s["mc"],
                  r=dict(edad=s["edad"], liq_mc=s["liq"] / s["mc"] * 100, c1=s["c1"], c5=s["c5"], v5_mc=s["v5"] / s["mc"] * 100, hold=s["hold"],
                         hch=s["hch"], org=s["org"], top=s["top"], r6h=ret(6), r24=ret(24), mc_M=s["mc"] / 1e6),
                  res={n: sal(ts, o, c, k, *x) for n, *x in SAL}))
F.sort(key=lambda f: f["t"]); corte = F[len(F) // 2]["t"]
def st(L, n, cost):
    v = sorted([20 * (f["res"][n] - cost) for f in L], reverse=True)
    if not v: return "n 0"
    g = sum(x for x in v if x > 0); p = sum(x for x in v if x <= 0)
    return f"n {len(v)} gana {sum(x>0 for x in v)/len(v)*100:.0f} % gan {g:+.0f} pérd {p:+.0f} neto {g+p:+.0f} s3 {sum(v[3:]):+.0f}"
q(f"CONTINUACIÓN DESDE 1M (Solana, vistos por el escaneo con MC >=1M) | tokens vistos {len(vis)} | con velas 1 min {len(F)} | cobertura tras entrar mediana {np.median([f['cob'] for f in F]):.0f} h")
q(f"Fechas {time.strftime('%Y-%m-%d', time.gmtime(F[0]['t']))} -> {time.strftime('%Y-%m-%d', time.gmtime(F[-1]['t']))} | mitades 1.ª < {time.strftime('%Y-%m-%d %H:%M', time.gmtime(corte))} <= 2.ª")
q(f"Pico por cierre tras entrar: x2+ {sum(f['pico']>=2 for f in F)} ({sum(f['pico']>=2 for f in F)/len(F)*100:.0f} %), x1,5+ {sum(f['pico']>=1.5 for f in F)}, x1,2+ {sum(f['pico']>=1.2 for f in F)}")
GR = [("TODOS (BASE sin filtro)", lambda f: True), ("edad <24 h (cruce reciente)", lambda f: f["edad"] < 24), ("edad 1-7 d", lambda f: 24 <= f["edad"] < 168),
      ("edad >7 d", lambda f: f["edad"] >= 168), ("cobertura >=24 h", lambda f: f["cob"] >= 24)]
for gn, fn in GR:
    U = [f for f in F if fn(f)]; a = [f for f in U if f["t"] < corte]; b = [f for f in U if f["t"] >= corte]
    q(""); q(f"=== {gn} | n {len(U)} | x2+ {sum(f['pico']>=2 for f in U)}")
    for n, *_ in SAL:
        for cost in (0.02, 0.06):
            q(f"  {n:32s} costos {cost*100:.0f} % | 1.ª {st(a, n, cost)} || 2.ª {st(b, n, cost)}")
# rasgos: quintiles cortados en la 1.ª mitad, resultado TP x1,5/-25 costos 2 % y % x1,5 por cierre
q(""); q("RASGOS AL ENTRAR (quintiles cortados en 1.ª mitad; resultado TP x1,5 / piso -25, costos 2 %; ★ = neto >0 en ambas mitades y n>=15 cada una)")
n0 = "TP x1,5 / piso -25"; A = [f for f in F if f["t"] < corte]; B = [f for f in F if f["t"] >= corte]
for nr in F[0]["r"]:
    xa = [f["r"][nr] for f in A if np.isfinite(f["r"][nr])]
    if len(xa) < 50: q(f"  {nr}: pocos datos ({len(xa)})"); continue
    qs = np.quantile(xa, [.2, .4, .6, .8]); lin = []
    for i in range(5):
        lo = -np.inf if i == 0 else qs[i - 1]; hi = np.inf if i == 4 else qs[i]
        a = [f for f in A if lo < f["r"][nr] <= hi]; b = [f for f in B if lo < f["r"][nr] <= hi]
        na = sum(20 * (f["res"][n0] - .02) for f in a); nb = sum(20 * (f["res"][n0] - .02) for f in b)
        star = "★" if na > 0 and nb > 0 and len(a) >= 15 and len(b) >= 15 else " "
        lin.append(f"Q{i+1}{star}({lo:.3g}..{hi:.3g}] n {len(a)}/{len(b)} {na:+.0f}/{nb:+.0f}")
    q(f"  {nr}: " + " | ".join(lin))
q(""); q("TOP 10 por pico (auditar): " )
for f in sorted(F, key=lambda f: -f["pico"])[:10]:
    q(f"  {f['sym']} {f['tok']} edad {f['edad']:.0f} h MC {f['mc']/1e6:.2f}M pico x{f['pico']:.1f} | https://dexscreener.com/solana/{f['tok']}")
open("datos/estudios/integral/solana_continuacion_1m.txt", "w").write("\n".join(O) + "\n")
