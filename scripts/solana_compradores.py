"""Quién compra (Fran 8-dic 13:09 UTC "procede"): la ruta por niveles no separa ganadores de perdedores con velas; aquí se usan los TRADES del
grabador (rama datos-solana-min, solana_min/*: curva pump.fun buy/sell + PumpSwap ps_buy/ps_sell 6 h tras migrar, con billetera y SOL).
Universo: todos los tokens que MIGRARON con trades de PumpSwap registrados (sin sesgo: no se elige por resultado). MC USD = precio(SOL)*1e9*SOL/USD
(velas hora GT del pool SOL-USDC). En el 1.er trade que cruza cada nivel (0,05-0,5M; trade anterior debajo) se calculan rasgos de compradores con
datos HASTA ese momento, y el resultado con trades posteriores (hasta 6 h): entrada = 1.er trade >=60 s después del cruce (latencia), TP x1,5 / piso -25
y x2/-50 en precios de trade (venta al 1.er trade que toca), costos 2 %, 20 USD; SIGUE = MC llega a 2x. Mitades por fecha de migración.
Salida: datos/estudios/integral/solana_compradores.txt"""
import gzip, json, subprocess, collections, time, numpy as np
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
SOLV = sorted(json.load(open("datos/estudios/compradores/sol_usd_hora.json"))["data"]["attributes"]["ohlcv_list"])
SOLT = np.array([x[0] for x in SOLV]); SOLP = np.array([x[4] for x in SOLV])
def solusd(t): return float(SOLP[max(0, min(len(SOLP) - 1, np.searchsorted(SOLT, t) - 1))])
subprocess.run(["git", "fetch", "-q", "origin", "datos-solana-min"], check=True)
archs = [l for l in subprocess.run(["git", "ls-tree", "-r", "--name-only", "FETCH_HEAD"], capture_output=True, text=True).stdout.split() if l.startswith("solana_min/2026") and l.endswith(".jsonl.gz")]
# 26-dic: antes guardaba todos los trades como tuplas + todas las firmas en un set -> Killed por memoria.
# Ahora: columnas compactas (array), billeteras y mints como enteros, y la deduplicación de turnos
# solapados solo contra el archivo anterior (el solape es de 2 min entre turnos consecutivos).
import array, bisect
CRE = {}; MIG = {}; WID = {}; MID = {}; MINTS = []
cT = array.array("d"); cB = array.array("b"); cW = array.array("i"); cS = array.array("f"); cP = array.array("d"); cX = array.array("b"); cM = array.array("i")
prev_sigs = set()
for a in sorted(archs):
    raw = subprocess.run(["git", "show", f"FETCH_HEAD:{a}"], capture_output=True).stdout
    try: txt = gzip.decompress(raw).decode()
    except Exception: continue
    del raw
    cur_sigs = set()
    for l in txt.splitlines():
        try: d = json.loads(l)
        except Exception: continue
        ty = d.get("txType"); m = d.get("mint")
        if not m: continue
        sig = d.get("sig") or d.get("signature")
        if sig in prev_sigs or sig in cur_sigs: continue  # turnos solapados 2 min
        cur_sigs.add(sig)
        t = d.get("t") or d.get("ts")
        if ty == "create": CRE[m] = (t, d.get("traderPublicKey"), d.get("solAmount") or d.get("initialBuy") or 0); continue
        if ty == "migrate": MIG.setdefault(m, t); continue
        if ty in ("buy", "sell"):
            vs, vt = d.get("vSolInBondingCurve"), d.get("vTokensInBondingCurve")
            p = d.get("precio") or (vs / vt if vs and vt else None)
            fila = (t, ty == "buy", d.get("trader") or d.get("traderPublicKey"), d.get("sol") or d.get("solAmount") or 0, p, 0)
        elif ty in ("ps_buy", "ps_sell"):
            fila = (t, ty == "ps_buy", d.get("trader"), d.get("sol") or 0, d.get("precio"), 1)
        else: continue
        if t is None: continue
        mi = MID.get(m)
        if mi is None: mi = MID[m] = len(MINTS); MINTS.append(m)
        w = WID.get(fila[2])
        if w is None: w = WID[fila[2]] = len(WID)
        cT.append(float(t)); cB.append(1 if fila[1] else 0); cW.append(w); cS.append(float(fila[3] or 0)); cP.append(float(fila[4]) if fila[4] else 0.0); cX.append(fila[5]); cM.append(mi)
    prev_sigs = cur_sigs; del txt
del prev_sigs, cur_sigs
T = np.frombuffer(cT, dtype=np.float64); Bv = np.frombuffer(cB, dtype=np.int8); Wv = np.frombuffer(cW, dtype=np.int32)
Sv = np.frombuffer(cS, dtype=np.float32); Pv = np.frombuffer(cP, dtype=np.float64); Xv = np.frombuffer(cX, dtype=np.int8); Mv = np.frombuffer(cM, dtype=np.int32)
q(f"QUIÉN COMPRA (trades del grabador) | archivos {len(archs)} | tokens con trades {len(MINTS)} | trades {len(T)} | create {len(CRE)} | migraron {len(MIG)}")
# billeteras seriales: compran en muchos tokens distintos (bots / cazadores)
# 15-dic: sin mirar el futuro. Serial = ya había comprado >=20 tokens distintos ANTES del cruce (1.ª compra por token, bisect).
ib = np.nonzero(Bv == 1)[0]
o = np.lexsort((T[ib], Mv[ib], Wv[ib])); ib = ib[o]
k = np.ones(len(ib), bool); k[1:] = (Wv[ib][1:] != Wv[ib][:-1]) | (Mv[ib][1:] != Mv[ib][:-1])
ib = ib[k]  # 1.ª compra de cada billetera en cada token
o = np.lexsort((T[ib], Wv[ib])); ib = ib[o]
PW = Wv[ib]; PT = T[ib]
ini = np.searchsorted(PW, np.arange(len(WID))); fin = np.searchsorted(PW, np.arange(len(WID)), side="right")
del ib, o, k
# trades solo de los tokens que migraron, en tuplas (t, compra, billetera, sol, precio, pumpswap)
migm = np.array([MID[m] for m in MIG if m in MID], dtype=np.int32)
sel = np.nonzero(np.isin(Mv, migm))[0]
TR = collections.defaultdict(list)
for i in sel: TR[MINTS[Mv[i]]].append((float(T[i]), bool(Bv[i]), int(Wv[i]), float(Sv[i]), (float(Pv[i]) or None), int(Xv[i])))
del sel
def nser(w, t): return int(np.searchsorted(PT[ini[w]:fin[w]], t, side="right"))
NIV = [0.05, 0.1, 0.2, 0.3, 0.5]; E = []; RECH = collections.Counter()
for m, L in TR.items():
    if m not in MIG: continue
    L.sort(key=lambda x: x[0]); ps = [x for x in L if x[5] == 1 and x[4]]
    if len(ps) < 20: continue
    # 8-dic auditoría: hay pools de PumpSwap con quote que no es SOL (precio x1000 o x1e5: MC absurdos). Se exige que el 1.er precio de PumpSwap
    # empalme con el último de la curva (x0,5-x2) o, sin curva, MC al migrar 100-2.000 SOL.
    cur = [x for x in L if x[5] == 0 and x[4]]
    p0 = ps[0][4]
    if cur and not (0.5 <= p0 / cur[-1][4] <= 2): RECH["empalme"] += 1; continue
    if not cur and not (1e-7 <= p0 <= 2e-6): RECH["rango"] += 1; continue
    if not cur: RECH["sin curva"] += 1
    t0 = CRE[m][0] if m in CRE else L[0][0]; cre = WID.get(CRE[m][1]) if m in CRE else None
    su = solusd(ps[0][0]); mc = np.array([x[4] * 1e9 * su / 1e6 for x in ps]); tt = np.array([x[0] for x in ps])
    for N in NIV:
        x = np.flatnonzero((mc[1:] >= N) & (mc[:-1] < N))
        if not len(x): continue
        k = x[0] + 1; tk = tt[k]
        ent = np.flatnonzero(tt >= tk + 60)
        if not len(ent): continue
        je = ent[0]; e = mc[je]
        r_ = mc[je:] / e
        def res(a, F):
            h = np.flatnonzero((r_ >= a) | (r_ <= 1 - F))
            if not len(h): return r_[-1] - 1 - 0.02
            return (a - 1 if r_[h[0]] >= a else r_[h[0]] - 1) - 0.02
        H = [y for y in L if y[0] <= tk]; B = [y for y in H if y[1]]; S = [y for y in H if not y[1]]
        bsol = sum(y[3] for y in B); ssol = sum(y[3] for y in S)
        por = collections.Counter(); 
        for y in B: por[y[2]] += y[3]
        for y in S: por[y[2]] -= y[3]
        top = sorted((v for v in (collections.Counter({y[2]: 0 for y in B}) + collections.Counter()).values()), reverse=True)
        compras_w = collections.Counter()
        for y in B: compras_w[y[2]] += y[3]
        tops = sorted(compras_w.values(), reverse=True)
        snip = {y[2] for y in B if y[0] <= t0 + 10}
        snip_vend = sum(1 for w in snip if por[w] < 0.2 * compras_w[w])
        ult5 = [y for y in H if y[0] > tk - 300]; nb5 = {y[2] for y in ult5 if y[1]}
        prev = {y[2] for y in H if y[0] <= tk - 300}
        ser = {w for w in compras_w if nser(w, tk) >= 20}
        cre_neto = (compras_w.get(cre, 0) - sum(y[3] for y in S if y[2] == cre)) if cre is not None else np.nan
        r = {"min desde creación": (tk - t0) / 60, "min desde migración": (tk - MIG[m]) / 60, "compradores únicos": len(compras_w),
             "vendedores únicos": len({y[2] for y in S}), "SOL compra / venta": bsol / max(ssol, 1e-9),
             "top1 % de compras": tops[0] / bsol * 100 if bsol else np.nan, "top10 % de compras": sum(tops[:10]) / bsol * 100 if bsol else np.nan,
             "francotiradores 10 s": len(snip), "% francotiradores que ya vendieron": snip_vend / len(snip) * 100 if snip else np.nan,
             "compradores nuevos últimos 5 min": len(nb5 - prev), "% compras de seriales (>=20 tokens)": sum(compras_w[w] for w in ser) / bsol * 100 if bsol else np.nan,
             "compra mediana SOL": float(np.median([y[3] for y in B])) if B else np.nan, "creador vendió (%)": (100 - max(0, cre_neto) / max(1e-9, CRE[m][2] or 1e-9) * 100) if cre is not None and m in CRE and CRE[m][2] else np.nan,
             "trades por min (últimos 5)": len(ult5) / 5}
        E.append(dict(tok=m, t=MIG[m], niv=N, r=r, sigue=bool(mc[je:].max() >= 2 * mc[k]), u15=res(1.5, .25), u2=res(2.0, .5), cob=(tt[-1] - tt[je]) / 3600))
q(f"migrados descartados por precio de PumpSwap que no empalma (quote no SOL): {dict(RECH)}")
q(f"cruces evaluados {len(E)} | por nivel: " + ", ".join(f"{N}M {sum(e['niv']==N for e in E)}" for N in NIV) + f" | cobertura tras entrar mediana {np.median([e['cob'] for e in E]):.1f} h")
if E:
    corte = sorted({e["t"] for e in E})[len({e["t"] for e in E}) // 2]
    q(f"Mitades: 1.ª < {time.strftime('%Y-%m-%d %H:%M', time.gmtime(corte))} UTC <= 2.ª | costos 2 %, 20 USD, latencia 60 s, precios de trade")
    for N in NIV:
        L = [e for e in E if e["niv"] == N]
        if not L: continue
        g = lambda k: sum(20 * e[k] for e in L)
        q(f"  {N}M: n {len(L)} sigue {np.mean([e['sigue'] for e in L])*100:.0f} % | BASE sin filtro x1,5/-25 neto {g('u15'):+.0f} | x2/-50 neto {g('u2'):+.0f}")
    A = [e for e in E if e["t"] < corte]; Bm = [e for e in E if e["t"] >= corte]
    q(""); q(f"RASGOS (todos los cruces juntos; quintiles cortados en 1.ª; sigue % y USD x1,5/-25 1.ª/2.ª; ★ = USD >0 en ambas y n>=15 c/u) | base sigue {np.mean([e['sigue'] for e in A])*100:.0f}/{np.mean([e['sigue'] for e in Bm])*100:.0f} %")
    for nr in E[0]["r"]:
        xa = [e["r"][nr] for e in A if np.isfinite(e["r"][nr])]
        if len(xa) < 30: q(f"  {nr}: pocos datos"); continue
        qs = np.quantile(xa, [.2, .4, .6, .8]); lin = []
        for i in range(5):
            lo = -np.inf if i == 0 else qs[i - 1]; hi = np.inf if i == 4 else qs[i]
            a = [e for e in A if lo < e["r"][nr] <= hi]; b = [e for e in Bm if lo < e["r"][nr] <= hi]
            if not a or not b: continue
            ua = sum(20 * e["u15"] for e in a); ub = sum(20 * e["u15"] for e in b)
            st = "★" if ua > 0 and ub > 0 and len(a) >= 15 and len(b) >= 15 else " "
            lin.append(f"Q{i+1}{st}({lo:.3g}..{hi:.3g}] n {len(a)}/{len(b)} sigue {np.mean([e['sigue'] for e in a])*100:.0f}/{np.mean([e['sigue'] for e in b])*100:.0f} % USD {ua:+.0f}/{ub:+.0f}")
        q(f"  {nr}: " + " | ".join(lin))
    q(""); q("PERFIL (medianas) siguen vs caen (todos los cruces)")
    for nr in E[0]["r"]:
        a = [e["r"][nr] for e in E if e["sigue"] and np.isfinite(e["r"][nr])]; b = [e["r"][nr] for e in E if not e["sigue"] and np.isfinite(e["r"][nr])]
        if a and b: q(f"  {nr:40s} siguen {np.median(a):.3g} | caen {np.median(b):.3g}")
open("datos/estudios/integral/solana_compradores.txt", "w").write("\n".join(O) + "\n")
