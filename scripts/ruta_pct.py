"""Integral 3-dic (19), pedido de Fran 13:19 UTC: escalones PROPORCIONALES (mismo % en todo rango; r = 10 % y 20 %, criterio inicial),
reglas por rango, CONFIRMACIÓN en el escalón siguiente y cruce con hipótesis (h25/h27/h30/h31s/h33/h34/h34rt con señal antes de la
entrada) y señales de perfil al verlos. Muestra: sombra (velas GT 1 min 24 h, series completas, datos basura fuera).
Parte 1: ruta y aviso del máximo con escalones proporcionales.
Parte 2: regla integral por rango, todo elegido en m1 y juzgado en m2:
  ENTRADA en la llegada a un escalón nuevo si los últimos c escalones fueron 'fuertes' (no más lento que el anterior y vol/min no cae)
          c = 0, 1, 2 (confirmación) ; filtro previo: perfil (ninguno / 2+ señales / 3+) y/o hipótesis nuestra antes de entrar.
          Compra al cierre de la vela siguiente.
  SALIDA  al llegar a un escalón nuevo con 's' señales de debilitamiento (más lento, vol/min cae, vela de llegada chica, menos verdes;
          cortes = mediana m1 de la zona) o cuando el cierre cae k escalones bajo el máximo alcanzado, o fin de 24 h. Venta al peor entre
          ese cierre y la apertura siguiente.
Dinero: 20 USD por entrada, 6 % costos; sin tope, sin top3, mitades; con tope 100 por mitad (máx 5 abiertas, 1 por token). Paper."""
import runpy, io, contextlib, statistics as st, math, csv, glob, os, itertools, collections
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/noentramos_an.py")
T = [e for e in g["T"] if (e["cob"] >= 20 or not e["viva"]) and e["mc"] and not ((e["liq_mc"] is not None and e["liq_mc"] < 1) or (e["c1"] is not None and e["c1"] > 1e5))]
corte = sorted(e["ts"] for e in T)[len(T) // 2]
HIP = collections.defaultdict(list)
for f in glob.glob("datos/h*_sombra.tsv"):
    h = os.path.basename(f).replace("_sombra.tsv", "")
    if h not in ("h25", "h27", "h30", "h31s", "h33", "h34", "h34rt"): continue
    for r in csv.DictReader(open(f), delimiter="\t"):
        try: HIP[r["token"]].append(int(float(r["ts"])))
        except (ValueError, KeyError, TypeError): pass
def marcas(e):
    c1, liq, mc, c5, bs5 = e["c1"], e["liq_mc"], e["mc"], e["c5"], e["bs5"]
    return sum([c1 is not None and c1 >= 107, liq is not None and liq < 21, mc is not None and mc >= 175000, c5 is not None and c5 < 0, bs5 is not None and bs5 < 1.4])
ZON = [(0, 100000, "20-100k"), (100000, 300000, "100-300k"), (300000, 1000000, "300k-1M"), (1000000, 1e13, "1M+")]
zona = lambda L: next(i for i, (lo, hi, _) in enumerate(ZON) if lo <= L < hi)
def rutas(r):
    lr = math.log(r); P = {}
    for e in T:
        v = [c for c in e["v"] if c[0] >= e["t0"]]
        if len(v) < 5: continue
        f = e["mc"] / e["p0"]; arr = []; top = -1
        for i, c in enumerate(v):
            mc = c[4] * f
            if mc < 20000: continue
            k = int(math.log(mc / 20000) / lr)
            if k <= top: continue
            top = k; L = 20000 * r ** k
            i0 = arr[-1]["i"] if arr else max(0, i - 30); tr = v[i0:i + 1]; mins = max((c[0] - v[i0][0]) / 60, 1)
            a = dict(e=e, k=k, L=L, i=i, t=c[0], mins=mins, volmin=sum(x[5] for x in tr) / mins / L * 1e4,
                     verdes=sum(x[4] > x[1] for x in tr) / len(tr) * 100, vela=(c[4] / c[1] - 1) * 100 if c[1] else 0)
            if arr:
                pa = arr[-1]; a["d_mins"] = mins / pa["mins"]; a["d_vol"] = a["volmin"] / pa["volmin"] if pa["volmin"] else 1
                a["d_verdes"] = a["verdes"] - pa["verdes"]; a["fuerte"] = a["d_mins"] <= 1 and a["d_vol"] >= 1
            arr.append(a)
        for j, a in enumerate(arr): a["dist"] = len(arr) - 1 - j; a["pos"] = j
        P[e["tok"]] = (e, v, f, arr)
    return P
out = []; p = out.append
p("Escalones proporcionales: cada escalón = +r % de MC desde 20k (r = 10 % y 20 %, criterio inicial). Velas GT 1 min de la sombra.")
for r in (1.10, 1.20):
    P = rutas(r)
    R = [a for e, v, f, arr in P.values() for a in arr if "d_mins" in a]
    p(f"\n##### r = {int(round((r-1)*100))} % | tokens {len(P)} | con 2+ escalones nuevos {sum(1 for x in P.values() if len(x[3]) >= 2)} | llegadas con tramo anterior {len(R)}")
    # Parte 1: aviso combinado del máximo por zona (cortes = mediana m1)
    MED = {}
    for z, (lo, hi, lab) in enumerate(ZON):
        Z1 = [a for a in R if zona(a["L"]) == z and a["e"]["ts"] < corte]
        if len(Z1) < 50: continue
        MED[z] = {k: st.median(a[k] for a in Z1) for k in ("d_mins", "d_vol", "vela", "d_verdes")}
    for a in R:
        m = MED.get(zona(a["L"]))
        a["nsen"] = (a["d_mins"] > m["d_mins"]) + (a["d_vol"] < m["d_vol"]) + (a["vela"] < m["vela"]) + (a["d_verdes"] < m["d_verdes"]) if m else 0
    p("  Parte 1 - aviso del máximo: % de llegadas que estaban en el máximo o a 1 escalón (dist 0-1), según cuántas señales de debilitamiento (m1 / m2)")
    for z, (lo, hi, lab) in enumerate(ZON):
        Z = [a for a in R if zona(a["L"]) == z]
        if len(Z) < 100: continue
        b = sum(a["dist"] <= 1 for a in Z) / len(Z) * 100
        cel = []
        for s in (0, 2, 3, 4):
            x = []
            for h in (lambda a: a["e"]["ts"] < corte, lambda a: a["e"]["ts"] >= corte):
                S = [a for a in Z if h(a) and (a["nsen"] == s if s < 3 else a["nsen"] >= s)]
                x.append(f"{sum(a['dist'] <= 1 for a in S) / len(S) * 100:3.0f}" if len(S) >= 10 else "  -")
            cel.append(f"{s}{'+' if s >= 3 else ''} señ {x[0]}/{x[1]}")
        # ¿el escalón ANTERIOR ya avisaba? % con 3+ señales en dist 1 vs dist 3+
        a1 = [a for a in Z if a["dist"] == 1]; a3 = [a for a in Z if a["dist"] >= 3]
        ant = f"{sum(a['nsen'] >= 3 for a in a1) / max(len(a1), 1) * 100:3.0f} % vs {sum(a['nsen'] >= 3 for a in a3) / max(len(a3), 1) * 100:3.0f} %"
        p(f"   {lab:9s} base {b:3.0f} % | " + " | ".join(cel) + f" | escalón previo al máximo con 3+ señales {ant} (lejos del máximo)")
    # Parte 2: regla integral por zona
    usd = lambda m: 20 * m * 0.94 - 20
    def operar(e, v, f, arr, j, k_stop, s_sal):
        a = arr[j]; i = a["i"] + 1
        if i >= len(v): return None
        p_in = v[i][4]; t_in = v[i][0]; topk = a["k"]
        nxt = {x["i"]: x for x in arr[j + 1:]}
        for jj in range(i + 1, len(v)):
            c = v[jj]; mc = c[4] * f
            if mc >= 20000: topk = max(topk, int(math.log(mc / 20000) / math.log(r)))
            sal = False
            if jj in nxt and s_sal and nxt[jj]["nsen"] >= s_sal: sal = True
            if mc < 20000 * r ** (topk - k_stop): sal = True
            if sal:
                nx = v[jj + 1][1] if jj + 1 < len(v) else c[4]
                return t_in, c[0], min(c[4], nx) / p_in
        return t_in, v[-1][0], v[-1][4] / p_in
    def tope(L):
        caja = 100.0; ab = []; tom = []
        for t_in, t_out, u, x in sorted(L, key=lambda y: y[0]):
            for y in [y for y in ab if y[0] <= t_in]: caja += 20 + y[1]; ab.remove(y)
            if len(ab) >= 5 or caja < 20: continue
            caja -= 20; ab.append((t_out, u)); tom.append(u)
        return sum(tom), len(tom)
    p("  Parte 2 - regla integral por zona (entrada en llegada a escalón nuevo de esa zona). Elegida en m1, juzgada en m2.")
    filas = []
    for z, (lo, hi, lab) in enumerate(ZON):
        for conf, pf, hip, k_stop, s_sal in itertools.product((0, 1, 2), (0, 2, 3), (False, True), (2, 4), (0, 3, 4)):
            ops = []
            for e, v, f, arr in P.values():
                if pf and marcas(e) < pf: continue
                for j, a in enumerate(arr):
                    if zona(a["L"]) != z or j < conf: continue
                    if conf and not all(arr[j - q].get("fuerte") for q in range(conf)): continue
                    if hip and not any(t <= a["t"] for t in HIP.get(e["tok"], [])): continue
                    o = operar(e, v, f, arr, j, k_stop, s_sal)
                    if o: ops.append((o[0], o[1], usd(o[2]), e)); break
            if len(ops) < 20: continue
            o1 = [x for x in ops if x[3]["ts"] < corte]; o2 = [x for x in ops if x[3]["ts"] >= corte]
            if len(o1) < 10 or len(o2) < 10: continue
            s = sorted((x[2] for x in ops), reverse=True)
            filas.append(dict(z=lab, lab=f"conf {conf} | perfil {'-' if not pf else str(pf) + '+'} | hip {'sí' if hip else '-'} | stop {k_stop} esc | sale con {s_sal or '-'} señales",
                              n=len(ops), n1=len(o1), n2=len(o2), u1=sum(x[2] for x in o1), u2=sum(x[2] for x in o2), tot=sum(s), sin3=sum(s[3:]),
                              p1=sum(x[2] for x in o1) / len(o1), p2=sum(x[2] for x in o2) / len(o2), g=sum(x[2] > 0 for x in ops) / len(ops) * 100,
                              t1=tope(o1), t2=tope(o2)))
    p(f"   Combinaciones evaluadas (n >= 20 y >= 10 por mitad): {len(filas)} en 4 zonas. Riesgo de azar: alguna saldrá + solo por probar muchas.")
    for lo, hi, lab in ZON:
        F = [x for x in filas if x["z"] == lab]
        if not F: continue
        F.sort(key=lambda x: -x["p1"])
        base = [x for x in F if x["lab"].startswith("conf 0 | perfil - | hip - | stop 2 esc | sale con - ")]
        p(f"   -- {lab}: {len(F)} combinaciones; positivas en m1, m2 y sin top3: {sum(1 for x in F if x['u1'] > 0 and x['u2'] > 0 and x['sin3'] > 0)}")
        for x in base + F[:5]:
            p(f"      {x['lab']:68s} | n {x['n']:3d} ({x['n1']}/{x['n2']}) | prom/entrada m1 {x['p1']:+5.1f} -> m2 {x['p2']:+5.1f} | total {x['tot']:+6.0f} sin top3 {x['sin3']:+6.0f} | gana {x['g']:3.0f} % | tope100 m1 {x['t1'][0]:+5.0f} m2 {x['t2'][0]:+5.0f}")
open("datos/estudios/integral/ruta_pct_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
