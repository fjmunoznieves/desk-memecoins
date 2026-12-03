"""Integral jueves (3-dic): simulación de consensos en vivo con velas GT (1 min ~50 h, luego 15 min hasta 7 d).
Tope de capital (Fran 25-nov): caja 100 USD, 20 USD por entrada, máx 5 abiertas, 1 por token, la caja sube/baja. Costos 6 %.
Estudio de salidas (1) y de demora (5). Paper, no regla."""
import json, sys, statistics as st
C = json.load(open(sys.argv[1])); V = json.load(open("datos/estudios/integral/velas_cons.json"))
H = 7 * 86400; COSTO = 0.06
seen = set(); E = []
for tok, ts, sym, t30, mx, pool, pr in C:
    if tok in seen: continue
    seen.add(tok); v = V.get(f"{tok}|{ts}")
    if not v or not v["m1"]: continue
    m1 = [c for c in v["m1"] if c[0] >= ts - 60]
    last1 = m1[-1][0] if m1 else ts
    vel = m1 + [c for c in v["m15"] if c[0] > last1]
    vel = [c for c in vel if c[0] <= ts + H and c[1] > 0]
    if len(vel) < 3: continue
    E.append(dict(tok=tok, ts=ts, sym=sym, vel=vel, p_log=float(pr or 0), t30=t30))
E.sort(key=lambda x: x["ts"])
def entrada(e, demora):
    t = e["ts"] + demora
    for c in e["vel"]:
        if c[0] + 60 > t: return c[0], (c[4] if demora else c[1])
    return None, None
def salir(e, t0, p0, regla):
    mx = p0; mitad = None
    for c in e["vel"]:
        if c[0] < t0: continue
        o, h, l, cl = c[1], c[2], c[3], c[4]; age = c[0] - t0
        if regla.startswith("tiempo"):
            if age >= int(regla[6:]) * 3600: return c[0], o / p0, None
            continue
        tr = 0.30
        if regla.startswith("trail"): tr = int(regla[5:]) / 100
        stop_ini = 0.50 if (regla == "ancho" and age < 1800) else tr
        nivel = max(mx * (1 - tr), p0 * (1 - stop_ini)) if regla == "ancho" and age < 1800 else mx * (1 - tr)
        if regla == "ancho" and age < 1800: nivel = p0 * (1 - stop_ini) if mx == p0 else max(p0 * 0.5, mx * (1 - tr))
        if l <= nivel:
            px = min(o, nivel)
            if mitad: return c[0], 0.5 * mitad + 0.5 * px / p0, None
            return c[0], px / p0, None
        mx = max(mx, h)
        if regla == "parcial" and mitad is None and h >= 2 * p0: mitad = 2.0
    c = e["vel"][-1]
    r = c[4] / p0
    return c[0], (0.5 * mitad + 0.5 * r) if mitad else r, "abierta"
def simular(regla="trail30", demora=0, tope=True, filtro=None):
    ops = []
    for e in E:
        if filtro and not filtro(e): continue
        t0, p0 = entrada(e, demora)
        if not p0: continue
        ts, mult, est = salir(e, t0, p0, regla)
        ops.append(dict(e=e, t0=t0, t1=ts, mult=mult, est=est))
    caja = 100.0; abiertas = []; tomadas = []; salt = 0
    for o in sorted(ops, key=lambda x: x["t0"]):
        for a in [a for a in abiertas if a["t1"] <= o["t0"]]:
            caja += a["monto"] * a["mult"] * (1 - COSTO); abiertas.remove(a)
        if tope and (len(abiertas) >= 5 or caja < 20): salt += 1; continue
        monto = 20.0
        if tope: caja -= monto
        o["monto"] = monto; o["usd"] = monto * o["mult"] * (1 - COSTO) - monto
        abiertas.append(o); tomadas.append(o)
    for a in abiertas: caja += a["monto"] * a["mult"] * (1 - COSTO)
    u = sorted(o["usd"] for o in tomadas); n = len(u)
    corte = E[len(E)//2]["ts"]
    return dict(n=n, salt=salt, total=sum(u), sin3=sum(u[:-3]) if n > 3 else 0, gana=sum(1 for x in u if x > 0),
                m1=sum(o["usd"] for o in tomadas if o["t0"] < corte), m2=sum(o["usd"] for o in tomadas if o["t0"] >= corte),
                caja=caja, abiertas=sum(1 for o in tomadas if o["est"]))
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
fmt = lambda r: f"entradas {r['n']:3d} (saltadas {r['salt']:3d}) gana {r['gana']:3d} | USD {r['total']:+7.1f} sin top3 {r['sin3']:+7.1f} | m1 {r['m1']:+6.1f} m2 {r['m2']:+6.1f} | abiertas al final {r['abiertas']}"
p(f"Consensos con velas: {len(E)} (de {len(seen)} tokens). Entrada = apertura de la vela de la entrada registrada. 7 días máx.")
p("\nBASE trail30 (stop −30 desde el máximo):")
p("  SIN tope : " + fmt(simular("trail30", tope=False)))
p("  CON tope : " + fmt(simular("trail30")))
p("\n(1) Salidas, CON tope 100/20 (y sin tope):")
for rg in ("trail20", "trail40", "trail50", "parcial", "ancho", "tiempo1", "tiempo6", "tiempo24"):
    p(f"  {rg:9s} tope: " + fmt(simular(rg)))
    p(f"  {'':9s} sin : " + fmt(simular(rg, tope=False)))
p("\n(5) Demora tras la entrada registrada (trail30, con tope / sin tope):")
for d in (0, 30, 120, 300, 900):
    p(f"  +{d:4d} s tope: " + fmt(simular("trail30", demora=d)))
    p(f"  {'':7s} sin : " + fmt(simular("trail30", demora=d, tope=False)))
p("\nNotas: precios GT en velas (no de la A); costos 6 %; 'parcial' = vende mitad en x2 y trail30 el resto; 'ancho' = stop −50 % los primeros 30 min, luego trail30; 'tiempoN' = sale a las N h.")
txt = "\n".join(out); print(txt); open("datos/estudios/integral/sim_3dic.txt", "w").write(txt + "\n")
