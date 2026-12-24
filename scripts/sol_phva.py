"""PHVA Solana 24-dic (solo análisis, papel). Reusa el cargador de scripts/papel_compradores.py (rama datos-solana-min) sin tocar nada.
A) id5 papel compradores: TODOS los cruces 0,05/0,1/0,2M de migrados (sin filtro de compradores) con sus rasgos y resultado -> base/azar y filtros.
B) id7 1.ª subida a 500k: ancla = 1.er cierre de 1 min >= 350k (nunca antes), entra al 1.er trade tras esa vela, TP al tocar 500k,
   piso cierre -35 %, 24 h. También 2.ª+ subidas (rebotes) como comparación.
C) id6 cobertura del grabador: por token creado, minutos con trades de curva registrados y posición del create dentro del turno.
Salida: datos/estudios/phva_sol/*.jsonl.gz"""
import os, gzip, json, collections
src = open("scripts/papel_compradores.py").read()
exec(src[:src.index('SERF = ')])          # carga trades (TT, TY, MM, ...), CRE, MIG, POOL, trades(), nser(), solusd()
OUT = "datos/estudios/phva_sol"; os.makedirs(OUT, exist_ok=True)
def gz(nombre, filas):
    with gzip.open(f"{OUT}/{nombre}.jsonl.gz", "wt") as f:
        for r in filas: f.write(json.dumps(r, separators=(",", ":")) + "\n")
    print(nombre, len(filas), flush=True)
# ---------- A
A = []
for m in MIG:
    L = trades(m); ps = [x for x in L if x[5] == 1 and x[4]]
    if len(ps) < 20: continue
    cur = [x for x in L if x[5] == 0 and x[4]]; p0 = ps[0][4]
    if cur and not (0.5 <= p0 / cur[-1][4] <= 2): continue
    if not cur and not (1e-7 <= p0 <= 2e-6): continue
    su = solusd(ps[0][0]); mc = np.array([x[4] * 1e9 * su / 1e6 for x in ps]); tt = np.array([x[0] for x in ps])
    for N in NIV:
        x = np.flatnonzero((mc[1:] >= N) & (mc[:-1] < N))
        if not len(x): continue
        k = x[0] + 1; tk = tt[k]
        H = [y for y in L if y[0] <= tk]; B = [y for y in H if y[1]]
        cw = collections.Counter()
        for y in B: cw[y[2]] += y[3]
        bsol = sum(cw.values())
        ser = sum(v for w, v in cw.items() if nser(w, tk) >= 20) / bsol * 100 if bsol else 100
        ult5 = [y for y in H if y[0] > tk - 300]; prev = {y[2] for y in H if y[0] <= tk - 300}
        nuevos = len({y[2] for y in ult5 if y[1]} - prev); tpm = len(ult5) / 5
        top = max(cw.values()) / bsol if bsol else 1; maxop = max((y[3] for y in H), default=0)
        ent = np.flatnonzero(tt >= tk + 60)
        if not len(ent): continue
        je = ent[0]; e = mc[je]; r_ = mc[je:] / e; tr_ = tt[je:]
        h = np.flatnonzero(((r_ >= 1.5) | (r_ <= 0.75)) & (tr_ <= tt[je] + 6 * 3600))
        if len(h): res = (0.5 if r_[h[0]] >= 1.5 else r_[h[0]] - 1); est = "TP" if r_[h[0]] >= 1.5 else "piso"
        else:
            w = np.flatnonzero(tr_ <= tt[je] + 6 * 3600)[-1]; res = r_[w] - 1; est = "6h"
        A.append(dict(tok=m, niv=N, tmig=MIG[m], tcruce=tk, tent=float(tt[je]), mc=float(e * 1e6), ser=ser, nuevos=nuevos, tpm=tpm, top=top,
                      maxop=maxop, compradores=len(cw), est=est, res=float(res), ult=float(tt[-1]), ofi=bool(MIG[m] >= CONGELADO)))
gz("A_cruces", A)
# ---------- B (1 min de todos los trades del token; MC = precio*1e9*SOL/USD)
B = []; T20 = 1797638400   # 2026-12-20 00:00 UTC
for m, i in MID.items():
    a, b = _ini[i], _fin[i]
    if b - a < 30: continue
    t = TT[a:b]; p = PP[a:b]
    if not len(t) or t[-1] < T20: continue
    ok = (p == p) & (p > 0); t, p = t[ok], p[ok]
    if len(t) < 30: continue
    su = solusd(t[0]); mc = p * 1e9 * su
    # limpieza de saltos absurdos (precio x5 o /5 contra la mediana de los 20 previos y vuelve)
    minuto = (t // 60).astype(np.int64); um, idx = np.unique(minuto, return_index=True)
    cierre_idx = np.r_[idx[1:] - 1, len(t) - 1]; cm = mc[cierre_idx]
    med = np.array([np.median(cm[max(0, j - 10):j + 1]) for j in range(len(cm))])
    limpio = cm.copy(); bad = (cm > 3 * med) | (cm < med / 3); limpio[bad] = med[bad]
    ancl = []
    debajo = True
    for j in range(len(limpio)):
        if limpio[j] >= 350000 and debajo: ancl.append(j); debajo = False
        elif limpio[j] < 350000 * 0.8: debajo = True
    for n_sub, j in enumerate(ancl):
        tfin = (um[j] + 1) * 60
        if tfin < T20: continue
        k = np.searchsorted(t, tfin)
        if k >= len(t): continue
        pe = mc[k]; te = t[k]; res = None; est = None
        for jj in range(j + 1, len(um)):
            hi_idx = slice(idx[jj], cierre_idx[jj] + 1)
            if um[jj] * 60 > te + 86400: break
            if np.max(mc[hi_idx]) >= 500000 and limpio[jj] >= 450000: res = 500000 / pe - 1; est = "TP"; break
            if limpio[jj] <= pe * 0.65: res = limpio[jj] / pe - 1; est = "piso"; break
        if est is None:
            w = np.searchsorted(t, te + 86400) - 1; res = mc[w] / pe - 1; est = "24h" if t[-1] >= te + 86400 else "corte"
        B.append(dict(tok=m, sub=n_sub + 1, tent=float(te), pe=float(pe), edad_min=float((te - CRE.get(m, t[0])) / 60) if m in CRE else None,
                      migr=m in MIG, est=est, res=float(res), ult=float(t[-1]), ntr=int(len(t))))
gz("B_500k", B)
# ---------- C cobertura curva: por create, trades de curva registrados y span
C = []
for m, tc in CRE.items():
    if tc != tc or tc < T20 - 4 * 86400: continue
    i = MID.get(m)
    if i is None: continue
    a, b = _ini[i], _fin[i]; ty = TY[a:b]; t = TT[a:b]
    cur = t[(ty == 3) | (ty == 4)]; ps_ = t[ty >= 5]
    C.append(dict(tok=m, tc=float(tc), n_cur=int(len(cur)), span_cur=float(cur.max() - tc) if len(cur) else -1,
                  n_ps=int(len(ps_)), migr=m in MIG, tmig=float(MIG[m]) if m in MIG else None, span_ps=float(ps_.max() - ps_.min()) if len(ps_) else -1))
gz("C_cobertura", C)
