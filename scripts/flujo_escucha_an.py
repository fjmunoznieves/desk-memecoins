"""Integral 3-dic (9): COMPRA NETA y BILLETERAS NUEVAS por minuto (filas 'min' de la escucha: compradores nc, vendedores nv,
billeteras nuevas, SOL comprado y vendido) en TODOS los pools que la escucha siguió, no solo consensos.
Momento 0 = primera fila 'min' del pool (cuando la escucha empieza a verlo). Variables = suma de los primeros K minutos.
Entrada = cierre GT 1 min del minuto K+1 (velas de la escucha, datos/escucha/velas_*.tsv). W = x2 por cierre antes de -50 %, en lo que
haya de velas (máx 24 h); se exige >= 6 h de velas o haber muerto. Cortes (terciles) y combinaciones elegidos en m1 y juzgados en m2.
Precio de la escucha NO se usa (solo GT). Paper, solo estudio."""
import csv, glob, collections, itertools, statistics as st
MIN = collections.defaultdict(dict)   # pool -> {minuto: (nc, nv, nuevos, sol, sv, compradores_distintos)}
for f in sorted(glob.glob("datos/escucha/ev_2026*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["tipo"] != "min": continue
        try:
            kv = dict(x.split("=") for x in r["firma"].split(";"))
            m = int(float(r["recv_ts"]) // 60) - 1
            MIN[r["clave"]][m] = (int(kv["nc"]), int(kv["nv"]), int(kv.get("nuevos", 0)), float(r["sol"] or 0), float(kv.get("sv", 0)))
        except Exception: continue
VEL = collections.defaultdict(dict)
for f in sorted(glob.glob("datos/escucha/velas_2026*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        try: VEL[r["clave"]][int(r["ts"])] = (float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"]), float(r["vol_usd"] or 0))
        except Exception: continue
usd = lambda m: 20 * m * 0.94 - 20
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
p(f"Pools con filas 'min': {len(MIN)} | con velas GT: {sum(1 for k in MIN if k in VEL)}")
for K in (3, 5, 10, 15):
    F = []
    for pool, mins in MIN.items():
        if pool not in VEL or len(mins) < 2: continue
        m0 = min(mins); t0 = m0 * 60
        ws = [mins.get(m0 + i, (0, 0, 0, 0.0, 0.0)) for i in range(K)]
        vel = sorted((t, *v) for t, v in VEL[pool].items())
        nxt = [c for c in vel if c[0] >= t0 + K * 60]
        if not nxt: continue
        t_in, p_in = nxt[0][0] + 60, nxt[0][4]
        post = [c for c in vel if c[0] >= t_in]
        if not post or not p_in: continue
        cob = (post[-1][0] - t_in) / 3600
        W = None; muerto = False
        for c in post:
            if c[0] - t_in > 86400: break
            x = c[4] / p_in
            if x >= 2: W = True; break
            if x <= 0.5: W = False; muerto = True; break
        if W is None:
            if cob < 6: continue          # serie corta y sin desenlace: fuera
            W = False
        nc = sum(w[0] for w in ws); nv = sum(w[1] for w in ws); nu = sum(w[2] for w in ws); sc = sum(w[3] for w in ws); sv = sum(w[4] for w in ws)
        pre = [c for c in vel if t0 - 600 <= c[0] < t0]
        F.append(dict(pool=pool, t0=t0, t_in=t_in, p_in=p_in, post=post, W=W,
                      nc=nc, nv=nv, nuevos=nu, neto=sc - sv, sol=sc, pct_compra=(nc / (nc + nv) if nc + nv else None),
                      nuevos_pc=(nu / nc if nc else None), act=sum(1 for w in ws if w[0] + w[1] > 0) / K,
                      ret_ventana=(nxt[0][4] / pre[-1][4] - 1) if pre else None))
    F.sort(key=lambda f: f["t0"])
    corte = F[len(F) // 2]["t0"] if F else 0
    M1 = [f for f in F if f["t0"] < corte]; M2 = [f for f in F if f["t0"] >= corte]
    b1 = sum(f["W"] for f in M1) / len(M1) * 100; b2 = sum(f["W"] for f in M2) / len(M2) * 100
    p(f"\n=== Primeros {K} min de flujo | n {len(F)} (m1 {len(M1)}, m2 {len(M2)}) | BASE sin filtro W m1 {b1:.0f} % m2 {b2:.0f} %")
    FEAT = ["nc", "nv", "nuevos", "neto", "sol", "pct_compra", "nuevos_pc", "act", "ret_ventana"]
    conds = []
    for k in FEAT:
        X = sorted(f[k] for f in M1 if f[k] is not None)
        if len(X) < 30: continue
        q1, q2 = X[len(X) // 3], X[2 * len(X) // 3]
        if q1 == q2: q2 = next((x for x in X if x > q1), q2)
        conds += [(f"{k}<{q1:.3g}", lambda f, k=k, q=q1: f[k] is not None and f[k] < q), (f"{k}>={q2:.3g}", lambda f, k=k, q=q2: f[k] is not None and f[k] >= q)]
    p("  Una variable (terciles de m1): W en m1 -> m2")
    for n, c in conds:
        S1 = [f for f in M1 if c(f)]; S2 = [f for f in M2 if c(f)]
        if S1 and S2: p(f"   {n:24s} m1 n {len(S1):4d} W {sum(f['W'] for f in S1)/len(S1)*100:3.0f} % | m2 n {len(S2):4d} W {sum(f['W'] for f in S2)/len(S2)*100:3.0f} %")
    cand = []
    for r in (2, 3):
        for combo in itertools.combinations(conds, r):
            if len({n.split("<")[0].split(">")[0] for n, _ in combo}) < r: continue
            S1 = [f for f in M1 if all(c(f) for _, c in combo)]
            if len(S1) >= 30: cand.append((sum(f["W"] for f in S1) / len(S1) * 100, len(S1), combo))
    cand.sort(key=lambda x: -x[0])
    p("  Mejores 6 combinaciones elegidas en m1 -> m2 fuera de muestra, captura en m2 (20 USD, 6 %, TP x2 / SL -50 % por cierre, vende en la apertura siguiente si es peor):")
    for w1, n1, combo in cand[:6]:
        S2 = [f for f in M2 if all(c(f) for _, c in combo)]
        a = []
        for f in S2:
            m = f["post"][-1][4] / f["p_in"]
            for i, c in enumerate(f["post"]):
                x = c[4] / f["p_in"]
                if x >= 2 or x <= 0.5:
                    nx = f["post"][i + 1][1] if i + 1 < len(f["post"]) else c[4]; m = min(c[4], nx) / f["p_in"]; break
            a.append(usd(m))
        a.sort(reverse=True)
        p(f"   {' y '.join(n for n, _ in combo):50s} | m1 n {n1:3d} W {w1:3.0f} % | m2 n {len(S2):3d} W {(sum(f['W'] for f in S2)/len(S2)*100 if S2 else 0):3.0f} % (base {b2:.0f} %) | captura m2 {sum(a):+.0f} sin top3 {sum(a[3:]):+.0f}")
open("datos/estudios/integral/flujo_escucha_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
