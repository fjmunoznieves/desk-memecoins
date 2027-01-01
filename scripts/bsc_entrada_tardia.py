"""1-ene-2027 (lista 144 #112, parte BSC): ¿era cierto el "muy tarde para entrar"? Mismo planteamiento que RH 23-dic
(rh_entrada_tardia_23dic.md) sobre la muestra BSC 180 d (datos/estudios/bsc180: 50 pares/día al azar, velas GT de 1 min
desde la creación del par, del MISMO par).
  temprana = cierre de la 1.ª vela (minuto 1 del par)
  tardía xK = cierre de la 1.ª vela cuyo máximo llega a K x el precio de apertura de la 1.ª vela (K = 1,75 / 2 / 3 / 5)
  salida: TP x2 (+20 USD) o piso -50 % (-10 USD), lo que toque primero en las velas siguientes (si en la misma vela tocan los
  dos, se toma el piso: peor caso; si el par muere -velas se acaban <60 min tras la entrada y último cierre <0,2x- cuenta
  RUG -20 aunque haya tocado el piso); si no toca ninguno: RUG (-20) si las velas se acaban antes de 60 min desde la entrada y el
  último cierre es < 0,5 x entrada; si no, al último cierre. Costo ida y vuelta 12 % (el mismo de BSC minuto 1; SUPUESTO).
Contratos: datos/estudios/trampas_bsc180.tsv. LIMPIO = sin marcas de trampa y no actualizable (cifra principal);
el resto se rotula "no cobrable". Tokens sin velas no tienen entrada posible (se informan aparte).
Cifras de PAPEL con velas GT (MEDIDO sobre velas, no cobro real). Salida datos/estudios/bsc180/entrada_tardia_resumen.txt"""
import gzip, json, glob, csv, time, collections

D = "datos/estudios/bsc180/"
TR = {r["token"].lower(): r for r in csv.DictReader(open("datos/estudios/trampas_bsc180.tsv"), delimiter="\t")}
COSTO = 0.12
V = []
for f in sorted(glob.glob(D + "velas_*.jsonl.gz")):
    for l in gzip.open(f, "rt"):
        j = json.loads(l)
        v = j["v"] if isinstance(j["v"], list) else json.loads(j["v"])
        v5 = j.get("v5") or []
        v5 = v5 if isinstance(v5, list) else json.loads(v5)
        V.append((j["tok"].lower(), int(float(j["t"])), sorted(v) + sorted(v5)))


def salida(v, i, pe):
    for x in v[i + 1:]:
        h, lo = float(x[2]), float(x[3])
        if lo <= 0.5 * pe:   # piso; si el par muere (velas se acaban <60 min tras la entrada y último cierre <0,2x) = rug -20
            if v[-1][0] - v[i][0] < 3600 and float(v[-1][4]) < 0.2 * pe: return -20.0, "rug"
            return -10.0, "piso"
        if h >= 2 * pe: return 20.0, "tp"
    c = float(v[-1][4])
    if v[-1][0] - v[i][0] < 3600 and c < 0.5 * pe: return -20.0, "rug"
    return 20 * (c / pe - 1), "fin"


R = collections.defaultdict(list); sin = 0
for tok, t, v in V:
    if not v: sin += 1; continue
    tr = TR.get(tok)
    clase = ("sin_revisar" if not tr else "limpio" if tr["marcas"] == "-" and tr["actualizable"] == "no" else
             "actualizable" if tr["marcas"] == "-" else "trampa")
    p0 = float(v[0][1]) or float(v[0][4])
    if p0 <= 0: continue
    u, m = salida(v, 0, float(v[0][4])); R[("temprana", clase)].append((t, u - 20 * COSTO, m))
    for K in (1.75, 2, 3, 5):
        i = next((i for i, x in enumerate(v) if float(x[2]) >= K * p0), None)
        if i is None: continue
        pe = max(float(v[i][4]), 1e-30)
        u, m = salida(v, i, pe); R[(f"tardía x{K}", clase)].append((t, u - 20 * COSTO, m))


def linea(lab, X):
    if not X: return f"  {lab}: n 0"
    X = sorted(X); u = [x[1] for x in X]; h = len(X) // 2
    c = collections.Counter(x[2] for x in X)
    return (f"  {lab}: n {len(u)} | tp {c['tp']} piso {c['piso']} rug {c['rug']} fin {c['fin']} | ganancias {sum(x for x in u if x > 0):+.1f} / "
            f"pérdidas {sum(x for x in u if x <= 0):+.1f} | neto {sum(u):+.1f} | sin top3 {sum(sorted(u)[:-3]):+.1f} | "
            f"mitad 1 {sum(x[1] for x in X[:h]):+.1f} / mitad 2 {sum(x[1] for x in X[h:]):+.1f} | por entrada {sum(u) / len(u):+.2f}")


out = [f"BSC 180 d: ¿entrar tarde pierde? | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | muestra {len(V)} pares, sin velas {sin}",
       "Papel con velas GT de 1 min (medido sobre velas; costo 12 % supuesto; rug = -20). Limpio = sin marcas y no actualizable.", ""]
for clase, tit in (("limpio", "CONTRATOS LIMPIOS (cifra principal)"), ("actualizable", "actualizables sin marcas (no cobrable)"),
                   ("trampa", "trampas (no cobrable)"), ("sin_revisar", "contrato sin revisar (no cobrable)")):
    out.append(f"== {tit} ==")
    for ent in ("temprana", "tardía x1.75", "tardía x2", "tardía x3", "tardía x5"):
        out.append(linea(ent, R[(ent, clase)]))
    out.append("")
txt = "\n".join(out) + "\n"; open(D + "entrada_tardia_resumen.txt", "w").write(txt); print(txt)
