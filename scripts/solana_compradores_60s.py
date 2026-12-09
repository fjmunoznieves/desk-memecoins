"""Estudio A (Fran 9-dic 12:13 UTC, "aplica a, b, c"): ¿QUIÉN COMPRA en el primer minuto separa a los tokens Solana que suben?
Paper, solo lectura; no cambia ninguna regla. Fuente: grabador (rama datos-solana-min, cada compra/venta pump.fun y PumpSwap con billetera).

Para cada token nacido en pump.fun con el grabador activo:
- Punto de decisión T = nacimiento + D s (D = 60 y 300). Rasgos SOLO con trades hasta T: compradores únicos, vendedores, SOL comprado/vendido,
  bundle (compradores en los 2 primeros s sin el creador), parte del mayor comprador, el creador vende, retorno desde el 1.er trade,
  MC en SOL, y CALIDAD DE BILLETERAS sin mirar el futuro: entre los compradores hasta T, cuántos fueron compradores tempranos (<= D s)
  de tokens anteriores (nacidos >= 24 h antes) que hicieron x5 desde su T ('ganadoras previas'), y cuántos son 'seriales' (>= 20 tokens previos).
- Entrada: precio del primer trade con t >= T + 2 s (latencia). Salida TP x2 / piso -35 % sobre trades siguientes, vendiendo al precio del
  trade SIGUIENTE al cruce (pesimista), 24 h; serie cortada en huecos > 2 h. 20 USD, costos 6 %.
- Resultado 'sube' = toca x2 antes que -35 %. Base y por quintil de cada rasgo; ENTRENO = nacidos antes del 7-dic 12:00 UTC, PRUEBA = después.
Salida: datos/estudios/integral/solana_compradores_60s.txt"""
import gzip, glob, json, os, sys, collections, statistics as st, datetime as dt
D_DIR = sys.argv[1] if len(sys.argv) > 1 else "gmin"
OUT = "datos/estudios/integral/solana_compradores_60s.txt"
CORTE_TR = dt.datetime(2026, 12, 7, 12, tzinfo=dt.UTC).timestamp()
COST = 0.06
nace, crea, tr, vistos = {}, {}, collections.defaultdict(list), set()
for f in sorted(glob.glob(f"{D_DIR}/solana_min/*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            try: e = json.loads(l)
            except Exception: continue
            ty = e.get("txType"); m = e.get("mint")
            if not m: continue
            if ty == "create":
                if m not in nace: nace[m] = e.get("t") or e.get("ts"); crea[m] = e.get("traderPublicKey")
                continue
            if ty not in ("buy", "sell", "ps_buy", "ps_sell") or not e.get("precio"): continue
            sg = e.get("sig")
            k = (sg, m, e.get("trader"), ty)
            if sg and k in vistos: continue
            if sg: vistos.add(k)
            tr[m].append((e.get("t") or e["ts"], e.get("trader"), ty.endswith("buy"), e.get("sol") or 0, e["precio"]))
    except (EOFError, OSError):
        print("archivo dañado (se usa lo leído):", f, flush=True)
vistos = None
print("nacidos", len(nace), "con trades", sum(1 for m in nace if tr.get(m)), flush=True)

def sim(post, p):
    """post: trades después de la entrada. TP x2 / piso -35, venta al trade siguiente (pesimista)."""
    for j, x in enumerate(post):
        if x[4] >= 2 * p or x[4] < 0.65 * p:
            q = post[j + 1][4] if j + 1 < len(post) else x[4]
            return min(x[4], q) / p, x[4] >= 2 * p
    return (post[-1][4] / p if post else 1.0), False

def casos(D):
    C = []
    for m, t0 in nace.items():
        L = sorted(tr.get(m, []))
        if len(L) < 3 or not t0: continue
        T = t0 + D
        ini = [x for x in L if x[0] <= T]
        rest = [x for x in L if T + 2 <= x[0] <= t0 + 86400]
        for i in range(1, len(rest)):
            if rest[i][0] - rest[i - 1][0] > 7200: rest = rest[:i]; break
        if not ini or len(rest) < 2: continue
        p = rest[0][4]; mult, sube = sim(rest[1:], p)
        pico = max(x[4] for x in rest) / p
        compras = [x for x in ini if x[2]]; ventas = [x for x in ini if not x[2]]
        comp = {x[1] for x in compras}; bsol = sum(x[3] for x in compras); ssol = sum(x[3] for x in ventas)
        porc = collections.Counter()
        for x in compras: porc[x[1]] += x[3]
        C.append(dict(m=m, t0=t0, sube=sube, mult=mult, usd=20 * mult * (1 - COST) - 20, pico=pico, comp=comp,
                      nb=len(comp), ns=len({x[1] for x in ventas}), bsol=bsol, ssol=ssol, neto=bsol - ssol,
                      bundle=len({x[1] for x in compras if x[0] <= t0 + 2 and x[1] != crea.get(m)}),
                      top1=(max(porc.values()) / bsol if bsol else 0), dev_vende=int(any(x[1] == crea.get(m) for x in ventas)),
                      ret=ini[-1][4] / ini[0][4], mcsol=ini[-1][4] * 1e9, ntr=len(ini)))
    C.sort(key=lambda c: c["t0"])
    # calidad de billeteras SIN futuro: solo tokens nacidos >= 24 h antes del token evaluado
    hist_gana, hist_n = collections.Counter(), collections.Counter(); j = 0
    for c in C:
        while j < len(C) and C[j]["t0"] <= c["t0"] - 86400:
            for w in C[j]["comp"]:
                hist_n[w] += 1
                if C[j]["pico"] >= 5: hist_gana[w] += 1
            j += 1
        c["ganadoras"] = sum(1 for w in c["comp"] if hist_gana[w] >= 1 and hist_gana[w] / hist_n[w] >= 0.2)
        c["seriales"] = sum(1 for w in c["comp"] if hist_n[w] >= 20)
        c["nuevas"] = sum(1 for w in c["comp"] if hist_n[w] == 0)
        c["pct_ser"] = c["seriales"] / c["nb"] if c["nb"] else 0
        c["con_hist"] = j > 0
    return C

O = []
def p_(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def res(L):
    if not L: return "n 0"
    u = sorted((c["usd"] for c in L), reverse=True)
    return (f"n {len(L)} | x2 antes de -35 {sum(c['sube'] for c in L)} ({sum(c['sube'] for c in L)/len(L)*100:.1f} %) | "
            f"{sum(x for x in u if x > 0):+.0f} / {sum(x for x in u if x < 0):+.0f} = {sum(u):+.0f} USD | sin top3 {sum(u[3:]):+.0f}")
RASGOS = ["nb", "ns", "bsol", "ssol", "neto", "bundle", "top1", "dev_vende", "ret", "mcsol", "ntr", "ganadoras", "seriales", "nuevas", "pct_ser"]
p_(f"SOLANA - ¿quién compra en los primeros segundos? (grabador {dt.datetime.fromtimestamp(min(nace.values()), dt.UTC):%d-%b %H:%M} → "
   f"{dt.datetime.fromtimestamp(max(nace.values()), dt.UTC):%d-%b %H:%M} UTC) | paper | costos 6 % | entrada T+2 s | TP x2 / piso -35 % pesimista")
for D in (60, 300):
    C = casos(D)
    TR = [c for c in C if c["t0"] < CORTE_TR]; PR = [c for c in C if c["t0"] >= CORTE_TR]
    p_(f"\n===== Punto de decisión: {D} s después de nacer =====")
    p_(f"BASE sin filtro  todos: {res(C)}")
    p_(f"BASE sin filtro entreno: {res(TR)}")
    p_(f"BASE sin filtro  prueba: {res(PR)}")
    S = [c for c in C if c["pico"] >= 2]
    p_(f"Tokens que hacen x2 (pico) desde la entrada en 24 h: {len(S)} de {len(C)} ({len(S)/len(C)*100:.0f} %); tocan x2 ANTES de -35 %: {sum(c['sube'] for c in C)}")
    p_("Quintiles (cortes del ENTRENO) | % x2 antes de -35 en entreno → prueba | USD prueba")
    mejores = []
    for r in RASGOS:
        vals = sorted(c[r] for c in TR)
        if len(set(vals)) < 3: continue
        q = sorted(set(vals[int(len(vals) * k / 5)] for k in range(1, 5)))
        bordes = [-1e18] + q + [1e18]
        lin = []
        for a, b in zip(bordes, bordes[1:]):
            t_ = [c for c in TR if a < c[r] <= b]; e_ = [c for c in PR if a < c[r] <= b]
            if not t_ or not e_: continue
            ht = sum(c["sube"] for c in t_) / len(t_) * 100; he = sum(c["sube"] for c in e_) / len(e_) * 100
            lin.append(f"({a:.3g},{b:.3g}] {ht:.0f}→{he:.0f} % n{len(e_)} {sum(c['usd'] for c in e_):+.0f}")
            mejores.append((ht, he, r, a, b, len(t_), len(e_), sum(c["usd"] for c in e_)))
        p_(f"  {r:10s}: " + " | ".join(lin))
    p_("Tramos con >= 33 % en ENTRENO (equilibrio TP x2/-35) y cuánto dan en PRUEBA:")
    for ht, he, r, a, b, nt, ne, us in sorted(mejores, reverse=True)[:12]:
        if ht < 33: break
        p_(f"   {r} ({a:.3g},{b:.3g}] entreno {ht:.0f} % n{nt} → prueba {he:.0f} % n{ne} {us:+.0f} USD")
    G = [c for c in C if c["ganadoras"] >= 1]; N = [c for c in C if c["ganadoras"] == 0 and c["con_hist"]]
    p_(f"Con >= 1 billetera 'ganadora previa' entre los compradores: {res(G)}")
    p_(f"Sin ganadoras previas (con historial disponible):          {res(N)}")
    for k in (2, 3, 5):
        p_(f"   >= {k} ganadoras: {res([c for c in C if c['ganadoras'] >= k])}")
open(OUT, "w").write("\n".join(O) + "\n")
