"""Integral 3-dic (20), Fran 13:22 UTC: las señales deben reproducir el comportamiento de los 1.610 cerca de su TECHO o su caída.
Para cada token (sombra, velas GT 1 min, escalones proporcionales r) se recorre su ruta desde que lo vimos y se marca el PRIMER
escalón donde la señal dispara. Se compara con su techo real (máximo cierre en 24 h):
  - a cuántos escalones del techo disparó (0 = en el techo, -1 = uno antes, +1 = uno después...)
  - captura: MC al disparar / MC del techo (100 % = vendió en el techo), y caída evitada: lo que cayó después del disparo.
Señales probadas (cada una y combinadas): debilitamiento en la llegada (más lento, vol/min cae, vela chica, menos verdes: n de 4),
y caída: cierre bajo el escalón anterior (q = 1 o 2 escalones bajo el máximo alcanzado). Umbrales elegidos en m1 por zona del techo;
se juzga en m2. Paper, solo estudio."""
import runpy, io, contextlib, statistics as st, math, itertools
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/ruta_pct.py")
T = g["T"]; corte = g["corte"]; rutas = g["rutas"]; ZON = g["ZON"]; zona = g["zona"]
out = []; p = out.append
p("Reproducir el techo de cada token con señales (sombra). dist = escalón donde disparó − escalón del techo (negativo = antes del techo).")
p("captura = MC al vender / MC techo (precio de venta realista: peor entre cierre y apertura siguiente). 'evita' = caída del techo al mínimo posterior que se evitó.")
for r in (1.10, 1.20):
    P = rutas(r); lr = math.log(r)
    MED = {}
    for z in range(4):
        Z1 = [a for e, v, f, arr in P.values() for a in arr if "d_mins" in a and zona(a["L"]) == z and e["ts"] < corte]
        if len(Z1) >= 50: MED[z] = {k: st.median(a[k] for a in Z1) for k in ("d_mins", "d_vol", "vela", "d_verdes")}
    def nsen(a):
        m = MED.get(zona(a["L"]))
        if not m or "d_mins" not in a: return 0
        return (a["d_mins"] > m["d_mins"]) + (a["d_vol"] < m["d_vol"]) + (a["vela"] < m["vela"]) + (a["d_verdes"] < m["d_verdes"])
    res = {}
    for s_deb, q in [("BASE1", 0), ("BASE24", 0)] + list(itertools.product((0, 2, 3, 4), (0, 1, 2))):
        if not s_deb and not q: continue
        L = []
        for e, v, f, arr in P.values():
            if len(arr) < 2: continue
            ktop = arr[-1]["k"]; mctop = max(c[4] for c in v) * f
            post_min = None; disp = None; topk = arr[0]["k"]; nxt = {a["i"]: a for a in arr[1:]}
            for jj in range(arr[0]["i"] + 1, len(v)):
                c = v[jj]; mc = c[4] * f
                if mc >= 20000: topk = max(topk, int(math.log(mc / 20000) / lr))
                if s_deb == "BASE24": continue
                if s_deb == "BASE1": hit = jj in nxt                                   # BASE sin señal: vende al llegar al escalón siguiente
                else: hit = (s_deb and jj in nxt and nsen(nxt[jj]) >= s_deb) or (q and mc < 20000 * r ** (topk - q))
                if hit:
                    nx = v[jj + 1][1] if jj + 1 < len(v) else c[4]
                    disp = dict(dist=topk - ktop, cap=min(c[4], nx) * f / mctop, i=jj); break
            if not disp: disp = dict(dist=topk - ktop, cap=v[-1][4] * f / mctop, i=len(v) - 1)
            mn = min(c[4] for c in v[arr[-1]["i"]:]) * f
            disp["evita"] = (1 - mn / mctop) * 100; disp["z"] = zona(arr[-1]["L"]); disp["ts"] = e["ts"]
            disp["subio"] = len(arr)
            L.append(disp)
        res[(s_deb, q)] = L
    p(f"\n##### r = {int(round((r-1)*100))} % | tokens con ruta (2+ escalones): {len(next(iter(res.values())))} de {len(T)}")
    for z, (lo, hi, lab) in enumerate(ZON):
        p(f"  -- techo en {lab}")
        filas = []
        for (s_deb, q), L in res.items():
            Z = [d for d in L if d["z"] == z]
            if len(Z) < 30: continue
            def m(S):
                if not S: return None
                return (sum(abs(d["dist"]) <= 1 for d in S) / len(S) * 100, sum(d["dist"] < -1 for d in S) / len(S) * 100, sum(d["dist"] > 1 for d in S) / len(S) * 100, st.median(d["cap"] for d in S) * 100)
            a1 = m([d for d in Z if d["ts"] < corte]); a2 = m([d for d in Z if d["ts"] >= corte])
            if not a1 or not a2: continue
            filas.append(((s_deb, q), len(Z), a1, a2, st.median(d["evita"] for d in Z)))
        bases = [x for x in filas if isinstance(x[0][0], str)]; filas = [x for x in filas if not isinstance(x[0][0], str)]
        filas.sort(key=lambda x: -x[2][3])            # elegida por captura mediana en m1
        for (s_deb, q), n, a1, a2, ev in bases + filas[:4]:
            nom = {"BASE1": "BASE sin señal: vende en el escalón siguiente", "BASE24": "BASE sin señal: aguanta 24 h"}.get(s_deb) or " + ".join(x for x in ((f"{s_deb}+ señales debilidad" if s_deb else ""), (f"cae {q} escalón(es) bajo el máximo" if q else "")) if x)
            p(f"     {nom:52s} n {n:3d} | ±1 escalón del techo m1 {a1[0]:3.0f} % / m2 {a2[0]:3.0f} % | muy antes {a1[1]:3.0f}/{a2[1]:3.0f} % | muy tarde {a1[2]:3.0f}/{a2[2]:3.0f} % | captura mediana del techo m1 {a1[3]:3.0f} % -> m2 {a2[3]:3.0f} % | caída posterior al techo mediana {ev:3.0f} %")
open("datos/estudios/integral/techo_ajuste_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
