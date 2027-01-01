"""1-ene-2027 (lista 144 #31): MÉTODO DE 7 PASOS de Fran (24-nov) sobre Robinhood 180 d, con datos ya guardados y SIN mirar
el futuro. Paso a paso (criterios fijados antes de medir):
 1) Monedas x100 de ciclos previos: tokens de la muestra RH 180 d cuyo precio en cadena (base_out, precio del pool por
    bloque) llegó a 100 x su primer precio. El token cuenta como "previo" solo DESPUÉS del bloque en que hizo x100.
 2) Sus primeros 20 compradores (Transfer pool -> billetera, datos/estudios/rh_bill/tr_*.jsonl.gz; sin pool, router ni 0x0).
 3) Activas 30 d: la billetera compró algo en los 30 días anteriores al momento de la señal.
 4) Sin bots: fuera las billeteras que compraron en el MISMO bloque de la 1.ª compra del pool en >=3 tokens (snipers de
    bloque 0) [criterio].
 5) Señal: un token nuevo donde compran >=3 de esas billeteras; entrada en el bloque del 3.er comprador "listo".
 6) Salida TP x2 (+20) / piso -50 % (-10) / 24 h al último precio; RUG (-20) si al final de la ventana el precio quedó
    < 0,2 x entrada. Costo 6 % ida y vuelta (el de RH minuto 1; SUPUESTO). Entradas 20 USD.
 7) Control: mismo momento de entrada pero con CUALQUIER billetera (3.er comprador distinto) en todos los tokens, y azar.
Contratos: t150 resultado_lista_rh180/rh180b (limpio = limpio_no_modificable); el resto "no cobrable".
MEDIDO sobre precio en cadena (papel). Salida: datos/estudios/rh_bill/metodo7_resumen.txt"""
import gzip, json, glob, csv, bisect, random, time, collections

D = "datos/estudios/rh_bill/"
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
NO = {PM, "0x8876789976decbfcbbbe364623c63652db8c0904", "0x0000000000000000000000000000000000000000",
      "0x000000000022d473030f116ddee9f6b43ac78ba3"}
BL = sorted((int(k), v) for k, v in json.load(open(D + "bloques.json")).items())
def ts(b):
    i = max(1, min(len(BL) - 1, bisect.bisect_left([x[0] for x in BL], b)))
    (b0, t0), (b1, t1) = BL[i - 1], BL[i]
    return t0 + (b - b0) * (t1 - t0) / (b1 - b0)

CL = {}
for f in glob.glob("datos/estudios/t150/resultado_lista_rh180*.tsv"):
    for r in csv.DictReader(open(f), delimiter="\t"): CL[r["token"].lower()] = r["clase"]

P = {}   # token -> (pool, serie [(bloque, precio)])
for f in glob.glob(D + "base_out_*.jsonl.gz"):
    for l in gzip.open(f, "rt"):
        j = json.loads(l); s = j["serie"]; s = json.loads(s) if isinstance(s, str) else s
        if len(s) >= 2 and s[0][1] > 0:
            P[j["tok"].lower()] = ((PM if len(j["pool"]) == 66 else j["pool"].lower()), [(int(x[0]), float(x[1])) for x in s])
BUY = {}  # token -> [(bloque, billetera)] en orden
for f in glob.glob(D + "tr_*.jsonl.gz"):
    for l in gzip.open(f, "rt"):
        j = json.loads(l); t = j["tok"].lower()
        if t not in P: continue
        tr = j["tr"]; tr = json.loads(tr.replace("'", '"')) if isinstance(tr, str) else tr
        pool = P[t][0]
        BUY[t] = sorted((int(b), to.lower()) for b, fr, to, a in tr if fr.lower() == pool and to.lower() not in NO and to.lower() != pool)
TOK = [t for t in P if BUY.get(t)]
print("tokens con precio y compras", len(TOK), flush=True)

# 1) x100 y su momento
X100 = []
for t in TOK:
    s = P[t][1]; p0 = s[0][1]
    b = next((b for b, p in s if p >= 100 * p0), None)
    if b: X100.append((b, t))
X100.sort()
# 4) bots: compras en el bloque de la 1.ª compra del pool
sn = collections.Counter()
for t in TOK:
    b0 = BUY[t][0][0]
    for w in {w for b, w in BUY[t] if b == b0}: sn[w] += 1
BOT = {w for w, n in sn.items() if n >= 3}
# actividad: billetera -> lista ordenada de tiempos de compra
ACT = collections.defaultdict(list)
for t in TOK:
    for b, w in BUY[t]: ACT[w].append(ts(b))
for w in ACT: ACT[w].sort()
def activa(w, t):
    a = ACT.get(w, []); i = bisect.bisect_left(a, t)
    return i > 0 and a[i - 1] >= t - 30 * 86400
# 2) primeros 20 compradores de cada x100 (sin bots)
PRIM = {t: [w for w in dict.fromkeys(w for b, w in BUY[t]) if w not in BOT][:20] for _, t in X100}
LD = collections.defaultdict(list)   # billetera -> [(momento x100, token)] en que pasó a "lista"
for b, t in X100:
    for w in PRIM[t]: LD[w].append((ts(b), t))
for w in LD: LD[w].sort()

def resultado(t, be):
    s = P[t][1]; i = bisect.bisect_right([b for b, p in s], be) - 1
    if i < 0: return None
    pe = s[i][1]; tfin = ts(be) + 86400; last = pe
    for b, p in s[i + 1:]:
        if ts(b) > tfin: break
        last = p
        if p <= 0.5 * pe:
            fin = [pp for bb, pp in s if ts(bb) <= tfin][-1]
            return (-20.0, "rug") if fin < 0.2 * pe else (-10.0, "piso")
        if p >= 2 * pe: return 20.0, "tp"
    if last < 0.2 * pe: return -20.0, "rug"
    return 20 * (last / pe - 1), "24h"

COSTO = 0.06
SEN, BASE = [], []
for t in TOK:
    compras = BUY[t]; vistos = set(); listos = set(); ent = None
    for b, w in compras:
        if w in vistos: continue
        vistos.add(w)
        tb = ts(b)
        if len(vistos) == 3:
            r = resultado(t, b)
            if r: BASE.append(dict(t=tb, tok=t, u=r[0] - 20 * COSTO, m=r[1], cl=CL.get(t, "sin_revisar")))
        if ent is None and w not in BOT and activa(w, tb):
            if any(tx < tb and tt != t for tx, tt in LD.get(w, ())[:3]):
                listos.add(w)
                if len(listos) == 3: ent = b
    if ent is not None:
        r = resultado(t, ent)
        if r: SEN.append(dict(t=ts(ent), tok=t, u=r[0] - 20 * COSTO, m=r[1], cl=CL.get(t, "sin_revisar")))

def linea(lab, X, U=None):
    if not X: return f"  {lab}: n 0"
    X = sorted(X, key=lambda x: x["t"]); u = [x["u"] for x in X]; h = len(X) // 2; c = collections.Counter(x["m"] for x in X)
    s = (f"  {lab}: n {len(u)} | tp {c['tp']} piso {c['piso']} rug {c['rug']} 24h {c['24h']} | ganancias {sum(v for v in u if v > 0):+.1f} / "
         f"pérdidas {sum(v for v in u if v <= 0):+.1f} | neto {sum(u):+.1f} | sin top3 {sum(sorted(u)[:-3]):+.1f} | "
         f"mitad 1 {sum(x['u'] for x in X[:h]):+.1f} / mitad 2 {sum(x['u'] for x in X[h:]):+.1f}")
    if U and len(U) > len(X):
        random.seed(7); uu = [x["u"] for x in U]; R = [sum(random.sample(uu, len(X))) for _ in range(2000)]
        s += f" | azar mismo n: mediana {sorted(R)[1000]:+.1f}, sorteos >= {sum(r >= sum(u) for r in R) / 20:.1f} %"
    return s

lim = lambda L: [x for x in L if x["cl"] == "limpio_no_modificable"]
nol = lambda L: [x for x in L if x["cl"] != "limpio_no_modificable"]
out = [f"MÉTODO 7 PASOS (Fran 24-nov) en Robinhood 180 d | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}",
       f"tokens con precio en cadena y compras {len(TOK)} | x100 previos {len(X100)} | billeteras bot (bloque 0 en >=3 tokens) {len(BOT)} | "
       f"billeteras 'listas' distintas (1.os 20 de x100, sin bots) {len({w for v in PRIM.values() for w in v})}",
       "Papel con precio en cadena (medido); costo 6 % supuesto; rug -20. Limpio = t150 limpio_no_modificable.", "",
       "== CONTRATOS LIMPIOS (cifra principal) ==",
       linea("SEÑAL 7 pasos (>=3 billeteras listas)", lim(SEN), lim(BASE)),
       linea("control: todos los tokens, entrada al 3.er comprador cualquiera", lim(BASE)),
       "== no cobrable (modificable / trampa / sin revisar) ==",
       linea("SEÑAL 7 pasos", nol(SEN), nol(BASE)),
       linea("control 3.er comprador", nol(BASE)), "",
       "OJO: el precio en cadena no ve el retiro de liquidez sin swaps (23-dic: 164/308 pools muertos con retiro >=90 %), así que",
       "los rugs están SUBCONTADOS en señal y control por igual: las cifras positivas del control NO son cobrables.",
       "¿Qué mejorar? ver líneas: si la señal no supera al control ni al azar, las billeteras de los x100 no anticipan."]
txt = "\n".join(out) + "\n"; open(D + "metodo7_resumen.txt", "w").write(txt); print(txt)
