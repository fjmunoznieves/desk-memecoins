"""Integral 3-dic (25), Fran 13:47 UTC: CICLO DE VIDA de los ~500 que multiplicaron (x1,5+ por cierre en 24 h desde verlos) de los 1.610.
Cada ruta se parte en TRAMOS (zigzag por cierre de vela 1 min; un tramo termina cuando el precio se da vuelta Z % desde su extremo;
Z = 15 %, criterio inicial): sube / baja. Para cada tramo: % de cambio, minutos, volumen/min (USD), MC al empezar, velas verdes.
Fases: ASCENSO = tramos antes del máximo (subidas y sus retrocesos), MÁXIMO = tramo que llega al techo, DESPUÉS = caídas y
re-pruebas (subidas posteriores que vuelven a >= 90 % del techo) hasta morir (cerrar <= 20 % del techo).
Se compara con los que NO multiplicaron (mismo método) para ver qué tramos son distintos. Paper, solo estudio."""
import runpy, io, contextlib, statistics as st, csv, collections
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/noentramos_an.py")
TT = [e for e in g["T"] if e["mc"] and not ((e["liq_mc"] is not None and e["liq_mc"] < 1) or (e["c1"] is not None and e["c1"] > 1e5))]
corte = sorted(e["ts"] for e in TT)[len(TT) // 2]
Z = 0.15
def zigzag(v):
    """tramos [(i0, i1, dir)] por cierre; dir +1 sube, -1 baja"""
    if len(v) < 3: return []
    T = []; i0 = 0; ext = 0; d = 0
    for i in range(1, len(v)):
        c = v[i][4]; e0 = v[ext][4]
        if d >= 0 and c > e0 or d <= 0 and c < e0:
            if d == 0: d = 1 if c > v[i0][4] else -1
            if (d == 1 and c > e0) or (d == -1 and c < e0): ext = i
        if d == 1 and c <= v[ext][4] * (1 - Z): T.append((i0, ext, 1)); i0 = ext; ext = i; d = -1
        elif d == -1 and c >= v[ext][4] * (1 + Z): T.append((i0, ext, -1)); i0 = ext; ext = i; d = 1
        elif d == 0 and abs(c / v[i0][4] - 1) >= Z: d = 1 if c > v[i0][4] else -1; ext = i
    if ext > i0: T.append((i0, ext, d if d else 1))
    return T
def zona(mc): return "<100k" if mc < 1e5 else "100-300k" if mc < 3e5 else "300k-1M" if mc < 1e6 else "1M+"
FIL = []; RES = []
for e in TT:
    v = [c for c in e["v"] if c[0] >= e["t0"]][1:]
    if len(v) < 10 or not v[0][4]: continue
    p_in = v[0][4]; f = e["mc"] / e["p0"]
    jt = max(range(len(v)), key=lambda j: v[j][4]); techo = v[jt][4] / p_in
    mult = techo >= 1.5
    tr = zigzag(v)
    if not tr: continue
    leg = []
    for k, (a, b, d) in enumerate(tr):
        mins = max((v[b][0] - v[a][0]) / 60, 1); seg = v[a:b + 1]
        fase = "ascenso" if b < jt else ("maximo" if b == jt else "despues")
        leg.append(dict(k=k, dir=d, cambio=(v[b][4] / v[a][4] - 1) * 100, mins=mins, volmin=sum(x[5] for x in seg) / mins,
                        mc0=v[a][4] * f, verdes=sum(x[4] > x[1] for x in seg) / len(seg) * 100, fase=fase,
                        nivel=v[b][4] / v[jt][4]))
    asc = [l for l in leg if l["fase"] in ("ascenso", "maximo")]
    sub = [l for l in asc if l["dir"] == 1]; ret = [l for l in asc if l["dir"] == -1]
    desp = [l for l in leg if l["fase"] == "despues"]
    reprueba = sum(1 for l in desp if l["dir"] == 1 and l["nivel"] >= 0.9)
    muere = next(((v[j][0] - v[jt][0]) / 60 for j in range(jt, len(v)) if v[j][4] <= 0.2 * v[jt][4]), None)
    vs = [l["volmin"] for l in sub]
    R = dict(e=e, mult=mult, techo=techo, zona=zona(e["mc"]), n_sub=len(sub), n_ret=len(ret),
             ret_max=min((l["cambio"] for l in ret), default=0), ret_med=st.median([l["cambio"] for l in ret]) if ret else 0,
             sub1=sub[0]["cambio"] if sub else 0, sub1_min=sub[0]["mins"] if sub else None,
             min_al_techo=(v[jt][0] - v[0][0]) / 60, vol_crece=(vs[-1] / vs[0]) if len(vs) >= 2 and vs[0] else None,
             primer_dir=leg[0]["dir"], primer_cambio=leg[0]["cambio"], reprueba=reprueba, muere_min=muere,
             caida_1=desp[0]["cambio"] if desp and desp[0]["dir"] == -1 else None)
    RES.append(R)
    for l in leg: FIL.append(dict(tok=e["tok"], sym=e.get("sym"), cad=e["cad"], multiplico=int(mult), techo=round(techo, 2), **{k: (round(x, 3) if isinstance(x, float) else x) for k, x in l.items()}))
out = []; p = out.append
M = [r for r in RES if r["mult"]]; N = [r for r in RES if not r["mult"]]
p(f"Tokens con ruta: {len(RES)} | multiplicaron x1,5+: {len(M)} | no: {len(N)}. Tramos por zigzag de {int(Z*100)} % (criterio).")
def med(S, k):
    X = [r[k] for r in S if r[k] is not None]; return st.median(X) if X else float("nan")
def pc(S, c): return sum(1 for r in S if c(r)) / len(S) * 100 if S else float("nan")
CMP = [("Primer tramo tras verlo: % que BAJA primero", lambda S: pc(S, lambda r: r["primer_dir"] == -1)),
       ("Primer tramo: cambio mediano %", lambda S: med(S, "primer_cambio")),
       ("Subidas antes del techo (mediana)", lambda S: med(S, "n_sub")), ("Retrocesos antes del techo (mediana)", lambda S: med(S, "n_ret")),
       ("Retroceso más hondo antes del techo % (mediana)", lambda S: med(S, "ret_max")), ("Retroceso típico antes del techo %", lambda S: med(S, "ret_med")),
       ("Primera subida % (mediana)", lambda S: med(S, "sub1")), ("Primera subida minutos", lambda S: med(S, "sub1_min")),
       ("Minutos hasta el techo", lambda S: med(S, "min_al_techo")), ("Volumen/min última subida vs primera (x)", lambda S: med(S, "vol_crece")),
       ("Primera caída tras el techo %", lambda S: med(S, "caida_1")), ("% que re-prueba el techo (vuelve a >= 90 %)", lambda S: pc(S, lambda r: r["reprueba"] > 0)),
       ("Minutos del techo hasta morir (<= 20 % del techo)", lambda S: med(S, "muere_min")), ("% que muere en 24 h", lambda S: pc(S, lambda r: r["muere_min"] is not None))]
for zn in ("TODOS", "<100k", "100-300k", "300k-1M", "1M+"):
    Mz = [r for r in M if zn == "TODOS" or r["zona"] == zn]; Nz = [r for r in N if zn == "TODOS" or r["zona"] == zn]
    if len(Mz) < 20: continue
    p(f"\n=== MC al verlos {zn}: multiplicaron {len(Mz)} | no {len(Nz)}")
    p("  Rasgo del ciclo | multiplicaron (m1 / m2) | no multiplicaron (m1 / m2)")
    for nom, fn in CMP:
        a = [fn([r for r in Mz if r["e"]["ts"] < corte]), fn([r for r in Mz if r["e"]["ts"] >= corte])]
        b = [fn([r for r in Nz if r["e"]["ts"] < corte]), fn([r for r in Nz if r["e"]["ts"] >= corte])]
        p(f"  {nom:50s} | {fn(Mz):7.3g} ({a[0]:.3g} / {a[1]:.3g}) | {fn(Nz):7.3g} ({b[0]:.3g} / {b[1]:.3g})")
# secuencia típica de los multiplicadores: patrón de tramos hasta el techo
p("\n=== Secuencias más comunes hasta el techo (S = subida, B = bajada; tamaño: s <30 %, M 30-100 %, G >100 %)")
def letra(l): 
    a = abs(l["cambio"]); t = "s" if a < 30 else "M" if a < 100 else "G"
    return ("S" if l["dir"] == 1 else "B") + t
SEQ = collections.defaultdict(lambda: [0, 0])
porTok = collections.defaultdict(list)
for x in FIL: porTok[x["tok"]].append(x)
for t, L in porTok.items():
    L = [l for l in L if l["fase"] in ("ascenso", "maximo")][:6]
    s = "-".join(letra(l) for l in L)
    SEQ[s][0 if L and L[0]["multiplico"] else 1] += 1
for s, (m, n) in sorted(SEQ.items(), key=lambda x: -x[1][0])[:15]:
    p(f"  {s:40s} multiplicaron {m:3d} | no {n:3d} | % que multiplica con esta secuencia {m/(m+n)*100:3.0f} %")
with open("datos/estudios/integral/ciclo_tramos_tokens.tsv", "w", newline="") as f:
    w = csv.DictWriter(f, delimiter="\t", fieldnames=list(FIL[0].keys())); w.writeheader(); w.writerows(FIL)
open("datos/estudios/integral/ciclo_multiplicadores_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
