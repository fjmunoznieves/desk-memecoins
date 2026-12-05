"""Fran 5-dic 12:16 UTC: 'en lugar de buscar el x2 en las migraciones, enfócate en x1,5'. Y escalones al minuto.
Datos: datos/estudios/solana_hist/gh/ + velas_00 (velas GT de 1 min desde el nacimiento: pool de la curva pump-fun + pool principal, 1000 min c/u).
A) MIGRACIÓN: entrada N min después de que nace el pool post-migración (apertura de la vela siguiente), salida TP x1,3/x1,5/x2 con piso,
   en cierre de 1 min, llenado min(cierre, próxima apertura), costos 6 %, hasta el fin de la serie (~1000 min).
B) ESCALONES AL MINUTO (curva + pool unidos, MC = precio x 1e9): cruce confirmado = 2 cierres seguidos >= M; misma salida.
Mitades por fecha, sin top3, cartera 100 USD (5 cupos de 20) y reinvirtiendo. Paper, solo lectura."""
import glob, gzip, json, statistics as st
COST = .06
R = {}
for fn in glob.glob("datos/estudios/solana_hist/gh/velas_*.jsonl.gz") + glob.glob("datos/estudios/solana_hist/velas_*.jsonl.gz"):
    try:
        for l in gzip.open(fn, "rt"):
            try: d = json.loads(l)
            except ValueError: continue
            if d["tok"].endswith("pump"): R[d["tok"]] = d
    except (EOFError, OSError): pass
def limpia(v):
    v = sorted(c for c in v if c[4] and c[4] > 0)
    # velas absurdas: cierre > 20x la mediana de las 5 vecinas (criterio, como en auditoría 3-dic)
    out = []
    for i, c in enumerate(v):
        vec = [x[4] for x in v[max(0, i - 3):i + 4] if x is not c]
        if vec and c[4] > 20 * st.median(vec): continue
        out.append(c)
    return out
def salida(v, i, tp, piso):
    if i + 1 >= len(v): return None
    ent = v[i + 1][1]
    if not ent or ent <= 0: return None
    for j in range(i + 1, len(v)):
        c = v[j][4]
        if c >= tp * ent: return tp - 1 - COST, v[j][0]
        if c <= piso * ent:
            nx = v[j + 1][1] if j + 1 < len(v) else c
            return min(c, nx) / ent - 1 - COST, v[j][0]
    return v[-1][4] / ent - 1 - COST, v[-1][0]
def cartera(ops, reinv=False):
    ops = sorted(ops); eq = 100.0; abiertas = []; pnl = 0
    for t0, r, t1 in ops:
        abiertas = [a for a in abiertas if a > t0]
        if len(abiertas) >= 5: continue
        tam = eq / 5 if reinv else 20; eq += tam * r; pnl += tam * r; abiertas.append(t1)
    return pnl, eq
out = []; pr = lambda *a: out.append(" ".join(str(x) for x in a))
def informe(nm, ops):
    if len(ops) < 10: return pr(f"   {nm}: n {len(ops)} (pocos)")
    ops = sorted(ops); r = [o[1] for o in ops]; h = len(r) // 2
    c, _ = cartera(ops); _, eq = cartera(ops, True)
    pe = [x for x in r if x <= 0]; ga = [x for x in r if x > 0]
    pr(f"   {nm}: n {len(r)} | aciertan {100*sum(x>0 for x in r)/len(r):.0f} % | 20 USD c/u {sum(20*x for x in r):+.0f} (mitad1 {sum(20*x for x in r[:h]):+.0f}, mitad2 {sum(20*x for x in r[h:]):+.0f}, sin top3 {sum(sorted(20*x for x in r)[:-3]):+.0f}) | pérdida media {100*st.mean(pe) if pe else 0:.0f} % ganancia media {100*st.mean(ga) if ga else 0:.0f} % | cartera 100 USD {c:+.0f} | reinvirtiendo {eq:.0f} USD")
mig = []
for t, d in R.items():
    P = d.get("pools") or []
    cur = [p for p in P if p.get("dex") == "pump-fun"]; amm = [p for p in P if p.get("dex") != "pump-fun" and p.get("v")]
    if not cur or not amm: continue
    v = limpia(amm[0]["v"])
    if len(v) < 5: continue
    mig.append((t, d, v))
pr(f"SOLANA x1,5 (Fran 5-dic). Tokens pump con velas 1 min: {len(R)} | migrados con velas del pool post-migración: {len(mig)}")
pr(f"Equilibrio con costos 6 %: x1,3/piso -25 % necesita 49 % de aciertos; x1,5/piso -35 % 48 %; x2/piso -35 % 33 %.")
for SOLO_VISTOS in (False, True):
  pr("\n=== " + ("SOLO tokens que el escaneo ya había visto al momento de entrar (sin sesgo de futuro)" if SOLO_VISTOS else "TODOS (incluye tokens que el escaneo vio después: sesgo de futuro)") + " ===")
  pr("\nA) ENTRAR EN LA MIGRACIÓN (minutos después de que nace el pool nuevo):")
  for espera in (1, 5, 15, 30, 60):
      for tp, piso in ((1.3, .75), (1.5, .65), (2, .65)):
          ops = []
          for t, d, v in mig:
              i = next((k for k, c in enumerate(v) if c[0] >= v[0][0] + espera * 60), None)
              if i is None: continue
              if v[i][0] < d["visto_ts"] and SOLO_VISTOS: continue  # sin sesgo de futuro: el escaneo ya lo había visto
              s = salida(v, i, tp, piso)
              if s: ops.append((v[i][0], s[0], s[1]))
          informe(f"espera {espera} min, TP x{tp:g} piso {int((piso-1)*100)} %", ops)
  pr("\nB) ESCALONES AL MINUTO (curva + pool, desde el nacimiento; entrar al confirmar 2 cierres sobre el escalón):")
  H = [0.03, 0.05, 0.1, 0.2, 0.3, 0.5, 0.8, 1]
  for M in H:
      for tp, piso in ((1.3, .75), (1.5, .65)):
          ops = []
          for t, d in R.items():
              v = limpia([c for p in d.get("pools") or [] for c in (p.get("v") or [])])
              mc = [c[4] * 1e9 / 1e6 for c in v]
              i = next((k for k in range(1, len(mc)) if min(mc[k - 1], mc[k]) >= M), None)
              if i is None or mc[0] >= M: continue
              if v[i][0] < d["visto_ts"] and SOLO_VISTOS: continue
              s = salida(v, i, tp, piso)
              if s: ops.append((v[i][0], s[0], s[1]))
          informe(f"escalón {M:g}M, TP x{tp:g} piso {int((piso-1)*100)} %", ops)
open("datos/estudios/integral/solana_migracion_x15.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
