# W5 y TRANQUILOS con las 5 condiciones (papel). Uso: python3 -I w5_tranq_5cond.py <dir_datos> <filtro_rug_hist.tsv>
import csv, json, gzip, sys, random, time, datetime as D
csv.field_size_limit(10**9)
DD, FRH = sys.argv[1], sys.argv[2]
cache = json.load(gzip.open(f"{DD}/velas.json.gz"))
first = {}
for r in csv.DictReader(open(f"{DD}/frente_w_evaluados.tsv"), delimiter="\t"):
    if r["poblacion"] == "1" and r["token"] not in first: first[r["token"]] = r
REAL = {t.lower() for t in json.load(open(f"{DD}/ds_pob.json"))} | {t.lower() for t in json.load(open(f"{DD}/real_al_entrar.json"))}
V5 = {}
for f in ("v5_universo_escaneos", "v5_universo_ligero", "v5_universo_ligero_1"):
    for l in open(f"{DD}/{f}.tsv"):
        t, ts, v = l.rstrip("\n").split("\t")
        if t in first and ts == first[t]["ts"]:
            try: V5[t] = float(v)
            except: pass
# clase anti-rug/granja por token (filtro_rug_hist, conjuntos W/W-R por red)
CL = {}
for r in csv.DictReader(open(FRH), delimiter="\t"):
    if r["conjunto"] in ("RH W/W-R", "BSC W/W-R"):
        k = r["token"].lower()
        ve = r["ventas_externas_previas"]
        CL.setdefault(k, (r["motivo_filtro"], int(ve) if ve not in ("", None) else None))
def lim(v):
    o = []
    for i, c in enumerate(v):
        if i and i + 1 < len(v) and c[4] > 10 * v[i - 1][4] and v[i + 1][4] < 0.2 * c[4]: continue
        if i and i + 1 < len(v) and c[4] < 0.1 * v[i - 1][4] and v[i + 1][4] > 5 * c[4]: continue
        o.append(c)
    return o
AHORA = time.time()
P = []
for t, r in first.items():
    ts = int(r["ts"]); c = cache.get(t)
    path = op = None
    if c:
        v = lim(sorted(tuple(x) for x in c["v"])); post = [x for x in v if ts <= x[0] <= ts + 86400]
        if len(post) >= 3 and post[0][4]:
            path = [x[4] / post[0][4] for x in post]; op = [x[1] / post[0][4] for x in post]
    if path is None and AHORA < ts + 86400 + 6 * 3600: continue   # aún abierta
    cad = r["cadena"]; tl = t.lower()
    real = tl in REAL
    if cad == "solana":
        clase = "real" if real else ("rug_pump" if t.endswith("pump") else "sin_par")
    else:
        if not real: clase = "granja_sin_par"
        else:
            m = CL.get(tl)
            clase = "sin_clase" if m is None else ("pasa_venta" if m[0] == "pasa" and (m[1] or 0) >= 1 else ("pasa" if m[0] == "pasa" else ("sin_dato" if m[0] == "sin_dato" else "rech_" + m[0])))
    P.append(dict(t=t, cad=cad, ts=ts, p=float(r["puntaje"]) if r["puntaje"] else None, mc=float(r["mc"] or 0), path=path, op=op, clase=clase, v5=V5.get(t)))
def sim(x, tp, piso):
    if x["path"] is None: return -20.0   # sin velas tras 24 h = rug/sin datos
    pa, op = x["path"], x["op"]
    for j in range(1, len(pa)):
        cc = pa[j]; nx = op[j + 1] if j + 1 < len(pa) else cc
        if cc > 50: return None
        if cc >= tp or cc < piso: return 20 * min(cc, nx) * 0.94 - 20
    return 20 * pa[-1] * 0.94 - 20
CORTE = D.datetime(2026, 12, 21, tzinfo=D.UTC).timestamp()
def linea(nom, X, tp, piso, univ=None):
    u = [(x["ts"], sim(x, tp, piso)) for x in X]; u = sorted((a, b) for a, b in u if b is not None)
    vals = [b for _, b in u]
    if not vals: return f"  {nom}: n 0"
    g = sum(v for v in vals if v > 0); q = sum(v for v in vals if v <= 0); s = sorted(vals)
    h = len(vals) // 2
    az = ""
    if univ:
        U = [w for w in (sim(x, tp, piso) for x in univ) if w is not None]
        if len(U) > len(vals):
            random.seed(7); R = [sum(random.sample(U, len(vals))) for _ in range(2000)]
            az = f" | azar {sum(r >= sum(vals) for r in R) / 20:.1f} %"
    ap = sum(b for a, b in u if a < CORTE); pr = sum(b for a, b in u if a >= CORTE)
    return (f"  {nom}: n {len(vals)} | ganancias {g:+.1f} / pérdidas {q:+.1f} | neto {g + q:+.1f} | sin top3 {sum(s[:-3]) if len(s) > 3 else 0:+.1f}{az}"
            f" | 3-20 dic {ap:+.1f} / 21 dic-1 ene {pr:+.1f} | mitades {sum(vals[:h]):+.1f} / {sum(vals[h:]):+.1f} | sin velas -20: {sum(1 for x in X if x['path'] is None)}")
PAR = {"solana": (.20, 5, .85, 1e18), "bsc": (.25, 5, .85, 1e18), "robinhood": (0, 3, .5, 1e5)}
print(f"W5 y TRANQUILOS con condiciones | {D.datetime.now(D.UTC):%Y-%m-%d %H:%M} UTC | población W 1.a vista {min(x['ts'] for x in P):.0f}..{max(x['ts'] for x in P):.0f}")
print("azar = % de 2000 sorteos del mismo n entre TODOS los tokens reales de la misma red (misma salida) con neto >= al de la regla.")
print("Papel (medido sobre velas 15 min guardadas por medicion_frente_w; costo 6 % supuesto); sin velas tras 24 h = -20 (medido como rug/sin datos).")
for regla in ("W5", "TRANQUILOS"):
    print(f"\n######## {regla} ########")
    for cad in ("solana", "bsc", "robinhood"):
        if regla == "W5":
            cut, tp, piso, mcm = PAR[cad]
            sel = lambda x: x["p"] is not None and x["p"] >= cut and x["mc"] <= mcm
        else:
            tp, piso = 3, .5
            sel = lambda x: x["v5"] is not None and x["v5"] < 4721
        base = [x for x in P if x["cad"] == cad]
        reales = [x for x in base if x["clase"] not in ("granja_sin_par", "sin_par")]
        X = [x for x in base if sel(x)]
        print(f"[{cad}] TP x{tp} / piso {piso}")
        if cad == "solana":
            print(linea("LIMPIOS? reales (par DS) — sin filtro de billeteras (cond. 1 y 4 NO medidas)", [x for x in X if x["clase"] == "real"], tp, piso, reales))
            print(linea("reales + pump sin par (rugs a -20)", [x for x in X if x["clase"] in ("real", "rug_pump")], tp, piso, reales))
        else:
            print(linea("LIMPIOS (filtro anti-granja pasa, cond. 4)", [x for x in X if x["clase"] in ("pasa", "pasa_venta")], tp, piso, reales))
            print(linea("LIMPIOS + >=1 venta externa previa (cond. 1+4)", [x for x in X if x["clase"] == "pasa_venta"], tp, piso, reales))
            print(linea("reales sin clase (cond. 4 sin verificar)", [x for x in X if x["clase"] == "sin_clase"], tp, piso))
            print(linea("reales sin compradores leídos en la ventana (sin_dato)", [x for x in X if x["clase"] == "sin_dato"], tp, piso))
            print(linea("NO COBRABLE rechazados por granja (mayoría grupo / pocos externos)", [x for x in X if x["clase"].startswith("rech_")], tp, piso))
            print(linea("NO COBRABLE granja sin par DS", [x for x in X if x["clase"] == "granja_sin_par"], tp, piso))
        print(linea("BASE sin filtro", X, tp, piso))
if len(sys.argv) > 3:   # exportar reales sin clase (EVM) de W5 o TRANQUILOS para leer compradores en cadena
    with open(sys.argv[3], "w") as o:
        o.write("regla\tcadena\ttoken\tt_entrada\n")
        for x in P:
            if x["cad"] == "solana" or x["clase"] != "sin_clase": continue
            cut, tp, piso, mcm = PAR[x["cad"]]
            w5 = x["p"] is not None and x["p"] >= cut and x["mc"] <= mcm
            tq = x["v5"] is not None and x["v5"] < 4721
            if w5 or tq: o.write(f"{'W5+TRANQ' if w5 and tq else ('W5' if w5 else 'TRANQ')}\t{x['cad']}\t{x['t']}\t{x['ts']}\n")
