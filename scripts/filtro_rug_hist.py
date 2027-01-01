"""1-ene-2027 (lista 144, bloque BSC/RH): PRUEBA HISTÓRICA del filtro anti-rug (scripts/filtro_rug.py) con datos que ya
existen, sin RPC. Responde: ¿el filtro que se puso el 1-ene habría evitado los rugs en el histórico (180 d) y en el período
observado (desde 18-nov / 23-dic), y lo que deja pasar gana o pierde?

Se aplica EXACTAMENTE la misma regla de filtro_rug.evaluar() [(a) >50 % de compras previas del grupo, (b) <5 externos
distintos; grupo = billetera vista en >=10 tokens distintos o vía fábrica/router del grupo], pero con el conteo de
billeteras CAUSAL: para cada señal solo cuentan los tokens de señales ANTERIORES (la semilla de producción usa todo el
historial, que aquí sería mirar el futuro). (c1) retiro de liquidez y (c2) creador vendió no se pueden evaluar sin RPC:
quedan fuera (se dice en el resumen).
Variante extra "pasa + venta externa previa": además, al menos 1 billetera externa VENDIÓ antes de la entrada
(condición 1 de Fran: venta real de terceros, observable antes de entrar). Solo donde hay ventas en los datos.

Conjuntos (todos ya en el repo):
  RH 180 d   : datos/estudios/quien/rh180_cadena_*_robinhood.{tsv,jsonl}  (Transfer pool<->billetera, bloques desde t-300 s)
  RH W/W-R   : datos/estudios/quien/wr_cadena_robinhood.{tsv,jsonl}       (período observado)
  BSC W/W-R  : datos/estudios/quien/wr_cadena_bsc.{tsv,jsonl}             (período observado)
  RH min1    : datos/estudios/quien/rh_quien_*.tsv(.jsonl)                (observado 23-dic+; 'pre' = tx.from de swaps previos)
  BSC min1   : datos/bsc_min1_papel.tsv + bsc_todo30/anillo_bscmin1_tempranos.json (compradores de los primeros 30 s)
Cifras: usd20 de cada tabla (entrada 20 USD; rug = -20, medido en papel con precio del pool). "sin dato" = el filtro no
puede leer compradores -> no entra (si la regla sin filtro entraba, su usd20 queda en la línea 'regla sin filtro').
Salida: datos/estudios/quien/filtro_rug_hist.tsv y filtro_rug_hist_resumen.txt"""
import csv, json, glob, os, random, sys, collections, calendar, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
from filtro_rug import GRUPO_MIN_TOKENS, MIN_EXTERNOS, MAX_FRAC_GRUPO, VIA_GRUPO

Q = "datos/estudios/quien/"
ts = lambda s: calendar.timegm(time.strptime(s[:19], "%Y-%m-%d %H:%M:%S"))
OFF_ENTRADA = {"robinhood": 3000, "bsc": 667}   # bloques desde t-300 s hasta la entrada (0,1 s RH / 0,45 s BSC)


def senales():
    S = []   # dict(conj, t, tok, usd, compras=[wallets en orden], ventas_pre=[wallets], motivo, regla)
    for cad, pat in (("robinhood", Q + "rh180_cadena_*_robinhood"), ("robinhood", Q + "wr_cadena_robinhood"), ("bsc", Q + "wr_cadena_bsc")):
        for base in sorted(glob.glob(pat + ".tsv")):
            base = base[:-4]
            meta = {}
            for r in csv.DictReader(open(base + ".tsv"), delimiter="\t"):
                meta.setdefault(r["token"].lower(), r)
            conj0 = "RH 180 d" if "rh180" in base else ("RH W/W-R" if cad == "robinhood" else "BSC W/W-R")
            vistos = set()
            for l in open(base + ".jsonl"):
                j = json.loads(l); tk = j["tok"].lower(); r = meta.get(tk)
                if not r or tk in vistos: continue
                vistos.add(tk)
                off = OFF_ENTRADA[cad]
                comp = [w for b, k, w in j["ev"] if k == "B" and b <= off]
                ven = [w for b, k, w in j["ev"] if k == "S" and b <= off]
                S.append(dict(conj=conj0, cad=cad, t=int(float(r["t_entrada"])), tok=tk, usd=float(r["usd20"]),
                              compras=comp, ventas=ven, regla=r["regla"], con_ventas=True))
            # filas del tsv sin jsonl (no deberían existir) = sin dato
            for tk, r in meta.items():
                if tk not in vistos:
                    S.append(dict(conj=conj0, cad=cad, t=int(float(r["t_entrada"])), tok=tk, usd=float(r["usd20"]),
                                  compras=None, ventas=None, regla=r["regla"], con_ventas=True))
    # RH minuto 1 (observado)
    meta = {}
    for f in sorted(glob.glob(Q + "rh_quien_[0-9].tsv")):
        for r in csv.DictReader(open(f), delimiter="\t"): meta.setdefault(r["contrato"].lower(), r)
        vistos = set()
    pre = {}
    for f in sorted(glob.glob(Q + "rh_quien_[0-9].tsv.jsonl")):
        for l in open(f):
            j = json.loads(l); pre.setdefault(j["c"].lower(), j["pre"])
    for tk, r in meta.items():
        S.append(dict(conj="RH min1", cad="robinhood", t=ts(r["t"]), tok=tk, usd=float(r["usd20"]), compras=pre.get(tk),
                      ventas=None, regla="min1", con_ventas=False))
    # BSC minuto 1 (observado)
    T = json.load(open("datos/estudios/bsc_todo30/anillo_bscmin1_tempranos.json"))
    for r in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t"):
        if r.get("estado") != "cerrada" or not r.get("usd20"): continue
        S.append(dict(conj="BSC min1", cad="bsc", t=ts(r["t_senal_utc"]), tok=r["contrato"].lower(), usd=float(r["usd20"]),
                      compras=T.get(r["par"].lower()), ventas=None, regla="min1", con_ventas=False,
                      s6=(float(r["s6_usd20"]) if r.get("s6_usd20") else None)))
    return S


def filtrar(S, GMIN=GRUPO_MIN_TOKENS, MINX=MIN_EXTERNOS, MAXF=MAX_FRAC_GRUPO):
    """Conteo causal por cadena: billetera -> tokens distintos vistos en señales ANTERIORES (todas las tablas de esa cadena)."""
    for cad in ("robinhood", "bsc"):
        L = sorted([s for s in S if s["cad"] == cad], key=lambda s: s["t"])
        n = collections.Counter(); toks = set()
        for s in L:
            c = s["compras"]
            if c is None or len(c) == 0:
                s["motivo"] = "sin_dato"; continue
            via = VIA_GRUPO.get(cad, set())
            grupo = 0; ext = set(); tot = 0
            for w in c:
                w = w.lower(); tot += 1
                if w in via or n[w] + (0 if s["tok"] in toks else 1) >= GMIN: grupo += 1
                else: ext.add(w)
            s["grupo_frac"] = grupo / tot; s["externos"] = len(ext)
            s["venta_ext"] = (sum(1 for w in (s["ventas"] or []) if n[w.lower()] + 1 < GMIN and w.lower() not in via)
                              if s["con_ventas"] else None)
            s["motivo"] = ("mayoria_grupo" if grupo / tot > MAXF else
                           "pocos_externos" if len(ext) < MINX else "pasa")
        # actualiza el conteo DESPUÉS de evaluar todas las señales del mismo instante (sin mirar el futuro)
            if s["tok"] not in toks:
                toks.add(s["tok"])
                for w in {x.lower() for x in c}: n[w] += 1
    return S


def linea(lab, X, univ=None, seed=7):
    if not X: return f"  {lab}: n 0"
    u = [x["usd"] for x in X]; X2 = sorted(X, key=lambda x: x["t"]); h = len(X2) // 2
    g = sum(v for v in u if v > 0); p = sum(v for v in u if v <= 0)
    rug = sum(1 for x in X if x["usd"] <= -19.99)
    m1 = sum(x["usd"] for x in X2[:h]); m2 = sum(x["usd"] for x in X2[h:])
    s = (f"  {lab}: n {len(u)} | ganan {sum(v > 0 for v in u)} | rugs/-20 {rug} ({rug / len(u):.0%}) | ganancias {g:+.1f} / "
         f"pérdidas {p:+.1f} | neto {sum(u):+.1f} | sin top3 {sum(sorted(u)[:-3]):+.1f} | mitad 1 {m1:+.1f} / mitad 2 {m2:+.1f}")
    if univ and len(univ) > len(X):
        random.seed(seed); U = [x["usd"] for x in univ]
        R = [sum(random.sample(U, len(X))) for _ in range(2000)]
        s += f" | azar (mismo n): mediana {sorted(R)[1000]:+.1f}, sorteos >= {sum(r >= sum(u) for r in R) / 20:.1f} %"
    return s


def main():
    S = filtrar(senales())
    os.makedirs(Q, exist_ok=True)
    with open(Q + "filtro_rug_hist.tsv", "w") as o:
        o.write("conjunto\tregla\tt_utc\ttoken\tusd20\tmotivo_filtro\tgrupo_frac\texternos\tventas_externas_previas\n")
        for s in sorted(S, key=lambda s: (s["conj"], s["t"])):
            o.write(f"{s['conj']}\t{s['regla']}\t{time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(s['t']))}\t{s['tok']}\t{s['usd']:.2f}\t"
                    f"{s['motivo']}\t{s.get('grupo_frac', '') if s.get('grupo_frac') is None else round(s['grupo_frac'], 3)}\t"
                    f"{s.get('externos', '')}\t{'' if s.get('venta_ext') is None else s['venta_ext']}\n")
    out = [f"PRUEBA HISTÓRICA DEL FILTRO ANTI-RUG (filtro_rug.py, criterios a+b; conteo de billeteras causal) | generado "
           f"{time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}",
           "Entradas 20 USD; usd20 de cada tabla (papel con precio del pool, rug = -20). MEDIDO sobre datos guardados; c1 (retiro de "
           "liquidez) y c2 (creador vendió) NO evaluados aquí (necesitan RPC). Cifras de papel: NO cobrables hasta cumplir las 5 condiciones.",
           f"Umbrales: grupo >= {GRUPO_MIN_TOKENS} tokens (definición 31-dic), externos >= {MIN_EXTERNOS} (corte 5+ indep. 31-dic), "
           f"mayoría grupo > {MAX_FRAC_GRUPO:.0%} (pedido de Fran): CRITERIO, no optimizados.", ""]
    for conj in ("RH 180 d", "RH min1", "RH W/W-R", "BSC min1", "BSC W/W-R"):
        X = [s for s in S if s["conj"] == conj]
        if not X: continue
        d0 = time.strftime('%Y-%m-%d', time.gmtime(min(s['t'] for s in X))); d1 = time.strftime('%Y-%m-%d', time.gmtime(max(s['t'] for s in X)))
        out.append(f"== {conj} ({d0} a {d1}) ==")
        out.append(linea("regla sin filtro (todas)", X))
        P = [s for s in X if s["motivo"] == "pasa"]
        out.append(linea("PASA el filtro (contratos limpios según a+b)", P, X))
        if X[0]["con_ventas"]:
            PV = [s for s in P if (s.get("venta_ext") or 0) >= 1]
            out.append(linea("PASA + >=1 venta externa antes de entrar", PV, X))
        for m in ("mayoria_grupo", "pocos_externos", "sin_dato"):
            out.append(linea(f"rechazada {m} (no cobrable)", [s for s in X if s["motivo"] == m]))
        if conj == "BSC min1":
            P6 = [dict(s, usd=s["s6"]) for s in P if s.get("s6") is not None]
            X6 = [dict(s, usd=s["s6"]) for s in X if s.get("s6") is not None]
            out.append(linea("salida 6 min: todas", X6)); out.append(linea("salida 6 min: PASA", P6, X6))
        regs = sorted({s["regla"] for s in X})
        if len(regs) > 1:
            for rg in regs:
                out.append(linea(f"[{rg}] PASA", [s for s in P if s["regla"] == rg], [s for s in X if s["regla"] == rg]))
        out.append("")
    # UMBRALES CON DATO (pedido 18-nov: nada a criterio): rejilla aprendida en la 1.ª mitad por fecha de cada conjunto
    # (mejor neto sin top3 con n>=20) y probada en la 2.ª mitad, contra azar del mismo n en la 2.ª mitad.
    out.append("== UMBRALES DEL FILTRO APRENDIDOS CON DATO (aprende mitad 1 por fecha, prueba mitad 2; n>=20 en aprendizaje) ==")
    import copy, itertools
    base = senales(); REJ = list(itertools.product((5, 10, 20), (1, 3, 5, 8, 12, 20), (0.2, 0.35, 0.5, 0.7, 0.9)))
    RES = {}
    for g, mx, mf in REJ:
        S2 = filtrar(copy.deepcopy(base), g, mx, mf); RES[(g, mx, mf)] = S2
    for conj in ("RH 180 d", "RH min1", "RH W/W-R", "BSC min1", "BSC W/W-R"):
        X0 = sorted([s for s in base if s["conj"] == conj], key=lambda s: s["t"])
        if len(X0) < 40: continue
        tcorte = X0[len(X0) // 2]["t"]
        mejor = None
        for k, S2 in RES.items():
            A = [s["usd"] for s in S2 if s["conj"] == conj and s["t"] < tcorte and s["motivo"] == "pasa"]
            if len(A) < 20: continue
            v = sum(sorted(A)[:-3])
            if mejor is None or v > mejor[0]: mejor = (v, k, len(A))
        if not mejor:
            out.append(f"  {conj}: ninguna combinación deja >=20 señales en la mitad 1"); continue
        v, k, nA = mejor; S2 = RES[k]
        B = [s for s in S2 if s["conj"] == conj and s["t"] >= tcorte]
        out.append(f"  {conj}: corte {time.strftime('%Y-%m-%d %H:%M', time.gmtime(tcorte))} | mejor en mitad 1: grupo>={k[0]} tokens, "
                   f"externos>={k[1]}, mayoría grupo>{k[2]:.0%} (n {nA}, sin top3 {v:+.1f})")
        out.append("    prueba mitad 2 con esos umbrales ->" + linea("PASA", [s for s in B if s["motivo"] == "pasa"], B)[1:])
        out.append("    mitad 2 sin filtro ->" + linea("todas", B)[1:])
    txt = "\n".join(out) + "\n"
    open(Q + "filtro_rug_hist_resumen.txt", "w").write(txt); print(txt)


if __name__ == "__main__":
    main()
