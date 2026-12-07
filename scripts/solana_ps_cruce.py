"""Quién compra al cruzar 100k (Fran 7-dic 11:20 UTC: "identificar 3-4 tokens diarios en 50-100k con buena proyección a 200k+").
Fuente: trades del grabador en la rama datos-solana-min (curva pump.fun + PumpSwap 6 h tras la migración, desde 6-dic 13:46 UTC).
Señal = primer trade PumpSwap con MC >= NIVEL (MC = precio SOL x 1e9 x SOL_USD). Rasgos SOLO con trades anteriores a la señal
(desde la creación). Resultado con trades posteriores: x2 antes de -50 % (entrada = precio del primer trade DESPUÉS de la señal, latencia
>= LAT s), dentro de lo grabado (6 h). Costos 6 %. Corte de cada rasgo = mediana de la 1.ª mitad por fecha; se mide en la 2.ª mitad.
Uso: python3 scripts/solana_ps_cruce.py /tmp/rama_solana  → datos/estudios/integral/solana_ps_cruce.txt"""
import sys, os, json, gzip, glob, collections, statistics, random
RAMA = sys.argv[1] if len(sys.argv) > 1 else "/tmp/rama_solana"
SOL_USD = float(os.environ.get("SOL_USD", "62")); NIVEL = float(os.environ.get("NIVEL", "100000")); LAT = 5; COST = 0.06
ev = collections.defaultdict(list); creador = {}; t_create = {}; t_mig = {}; vistos = set()
for f in sorted(glob.glob(f"{RAMA}/solana_min/*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            d = json.loads(l); tx = d.get("txType"); m = d.get("mint")
            if not m: continue
            if tx == "create": creador.setdefault(m, d.get("traderPublicKey")); t_create.setdefault(m, d.get("t") or d.get("ts")); continue
            if tx == "migrate": t_mig.setdefault(m, d.get("t") or d.get("ts")); continue
            if tx in ("buy", "sell", "ps_buy", "ps_sell"):
                k = d.get("sig", "") + tx
                if k in vistos: continue
                vistos.add(k)
                ev[m].append((d.get("t") or d.get("ts"), tx, d.get("trader"), float(d.get("sol") or 0), float(d.get("precio") or 0)))
    except (EOFError, OSError, ValueError): pass
filas = []
for m, E in ev.items():
    E.sort()
    ps = [e for e in E if e[1].startswith("ps_") and e[4] > 0]
    if not ps: continue
    j = next((i for i, e in enumerate(ps) if e[4] * 1e9 * SOL_USD >= NIVEL), None)
    if j is None or j == 0: continue
    if ps[j - 1][4] * 1e9 * SOL_USD >= NIVEL: continue
    ts0 = ps[j][0]; antes = [e for e in E if e[0] <= ts0]; desp = [e for e in ps if e[0] >= ts0 + LAT]
    if len(desp) < 3: continue
    pe = desp[0][4]; res = None; mx = 0
    for e in desp:
        if e[4] >= 2 * pe: res = 1 - COST; break
        if e[4] <= 0.5 * pe: res = e[4] / pe - 1 - COST; break
    if res is None:
        if desp[-1][0] - ts0 < 3 * 3600: continue  # sin terminar: fuera
        res = desp[-1][4] / pe - 1 - COST
    b = [e for e in antes if e[1].endswith("buy")]; s = [e for e in antes if e[1].endswith("sell")]
    vb = collections.Counter(); [vb.__setitem__(e[2], vb[e[2]] + e[3]) for e in b]
    tot = sum(vb.values()) or 1e-9
    w10 = [e for e in antes if e[0] > ts0 - 600]
    cr = creador.get(m)
    tc = t_create.get(m)
    prim = [e for e in b if tc and e[0] - tc <= 2]
    rasgos = {
        "compradores únicos": len(vb), "vendedores/compradores": len({e[2] for e in s}) / max(1, len(vb)),
        "SOL neto (compra-venta)": sum(e[3] for e in b) - sum(e[3] for e in s),
        "% vol top1 comprador": max(vb.values()) / tot if vb else 0, "% vol top5 compradores": sum(x for _, x in vb.most_common(5)) / tot,
        "trades últimos 10 min": len(w10), "% compras últimos 10 min": sum(e[1].endswith("buy") for e in w10) / max(1, len(w10)),
        "creador vendió (1/0)": int(any(e[2] == cr for e in s)) if cr else -1,
        "SOL compradores en 2 s del nacimiento (bundle)": sum(e[3] for e in prim),
        "min desde migración": (ts0 - t_mig[m]) / 60 if m in t_mig else -1,
        "min desde nacimiento": (ts0 - tc) / 60 if tc else -1}
    filas.append(dict(m=m, ts=ts0, res=res, r=rasgos, nac=tc is not None))
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def lin(F):
    if not F: return "n 0"
    R = [f["res"] for f in F]; by = collections.defaultdict(float)
    for f in F: by[f["m"]] += 20 * f["res"]
    return f"n {len(F)} | acierto {100*sum(r>0 for r in R)/len(R):.0f} % | {20*sum(R):+.1f} USD | sin top3 {sum(sorted(by.values())[:-3]):+.1f}"
filas.sort(key=lambda f: f["ts"])
p(f"QUIÉN COMPRA AL CRUZAR {NIVEL/1000:.0f}k (trades grabador, PARCIAL desde 6-dic 13:46 UTC) | SOL {SOL_USD} USD | entrada +{LAT} s | x2 antes de -50 % en 6 h | costos 6 %")
p(f"cruces medidos {len(filas)} (con nacimiento grabado {sum(f['nac'] for f in filas)}) | equilibrio x2/-50 ≈ 39 %")
p(f"BASE sin filtro: {lin(filas)}")
h = len(filas) // 2; A, B = filas[:h], filas[h:]
p(f"  1.ª mitad: {lin(A)} | 2.ª mitad: {lin(B)}")
p("\nRasgo (corte = mediana 1.ª mitad) | aprende (1.ª mitad) | PRUEBA (2.ª mitad) | todo")
for k in filas[0]["r"] if filas else []:
    va = [f["r"][k] for f in A if f["r"][k] != -1]
    if not va: continue
    c = statistics.median(va)
    for lado, cond in (("<=", lambda x: x <= c), (">", lambda x: x > c)):
        a = [f for f in A if f["r"][k] != -1 and cond(f["r"][k])]; b = [f for f in B if f["r"][k] != -1 and cond(f["r"][k])]
        p(f"  {k} {lado} {c:.3g} | {lin(a)} | PRUEBA {lin(b)} | todo {lin(a+b)}")
os.makedirs("datos/estudios/integral", exist_ok=True)
open(f"datos/estudios/integral/solana_ps_cruce{'' if NIVEL==100000 else '_'+str(int(NIVEL/1000))+'k'}.txt", "w").write("\n".join(O) + "\n")
