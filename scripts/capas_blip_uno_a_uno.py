"""Fran 7-dic 12:07 UTC: sobre los 2.004 memes Solana de la tabla de grupos por MC máximo (solana_grupos_mc, 18-nov->4-dic), verificar las 5 capas
de Blip cambiando UNA a la vez (todas, quitar cada una, cada una sola) y ver cuántos de cada rango de MC pasan + resultado.
Punto de decisión = PRIMERA fila del escaneo (escaneos + ligero) con MC 50-150k y liq >= 15k (igual que capas_blip.py).
Resultado con velas de 1 h (las de la tabla): entrada apertura de la vela siguiente, TP x2 / piso -50 % por cierre horario, llenado min(cierre, próxima apertura), 6 % costos, 20 USD.
'Llega' = MC máximo sostenido DESPUÉS de la entrada. Salida: datos/estudios/integral/capas_blip_uno_a_uno.txt"""
import csv, collections, os
src = open("scripts/solana_grupos_mc.py").read()
exec(src[:src.index("pr(f\"SOLANA TOKEN COMO UN TODO")].replace("out = []; pr = lambda", "out = []; pr = lambda"))
fila = {}
filas = []
for fx in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
    for r in csv.DictReader(open(fx), delimiter="\t"):
        if r.get("cadena") != "solana": continue
        try: filas.append((float(r["ts"]), float(r["mc"]), float(r["liq"] or 0), r))
        except Exception: pass
filas.sort(key=lambda z: z[0]); vistos = set()
for ts, mc, lq, r in filas:
    t = r["token"]
    if t in vistos or not (50000 <= mc <= 150000) or lq < 15000: continue
    vistos.add(t); fila[t] = (ts, mc, lq, r)
def g(r, k):
    try: return float(r[k])
    except Exception: return None
CAP = [("edad<=1h", lambda r, mc, lq: (g(r, "edad_h") is not None and g(r, "edad_h") <= 1)),
       ("liq/MC 15-35%", lambda r, mc, lq: .15 <= lq / mc <= .35),
       ("c1>=+100%", lambda r, mc, lq: (g(r, "c1") or -1e9) >= 100),
       ("hold_chg1h>=+100%", lambda r, mc, lq: (g(r, "hold_chg1h") or -1e9) >= 100),
       ("bs>=1,5", lambda r, mc, lq: (g(r, "bs") or -1e9) >= 1.5)]
RG = [(0, .1, "<0,1M"), (.1, .5, "0,1-0,5M"), (.5, 1, "0,5-1M"), (1, 2, "1-2M"), (2, 1e9, "2M+")]
U = []
for t in V:
    if t["tok"] not in fila: continue
    ts, mc, lq, r = fila[t["tok"]]; v = t["v"]; sup = t["sup"]
    desp = [c for c in v if c[0] > ts]
    if len(desp) < 2: continue
    e = desp[0][1]
    if not e or e <= 0: continue
    cl = [min(desp[j][4], desp[j + 1][4]) if j + 1 < len(desp) else desp[j][4] for j in range(len(desp))]
    res = None
    for j, c in enumerate(desp):  # TP/piso por cierre horario simple (con 1 h el cierre sostenido de 2 velas es demasiado lento)
        if c[4] >= 2 * e: res = .94; break
        if c[4] <= .5 * e: res = (min(c[4], desp[j + 1][1]) if j + 1 < len(desp) else c[4]) / e - 1.06; break
    if res is None: res = desp[-1][4] / e - 1.06
    mmax = max(cl) * sup / 1e6
    U.append(dict(tok=t["tok"], sym=t["sym"], ts=ts, res=res, mmax=mmax, gvida=t["mcmax"], pasa=[f(r, mc, lq) for _, f in CAP]))
out = []
def p(s=""): out.append(s); print(s)
def rg(m): return next(et for lo, hi, et in RG if lo <= m < hi)
def linea(et, S):
    n = len(S)
    if not n: return p(f"{et:<34} n 0")
    c = collections.Counter(rg(x["mmax"]) for x in S); ok = sum(x["res"] > 0 for x in S); usd = sorted(20 * x["res"] for x in S)
    s3 = sum(usd[:-3]) if n > 3 else 0
    S2 = sorted(S, key=lambda x: x["ts"]); h = n // 2
    m1 = sum(20 * x["res"] for x in S2[:h]); m2 = sum(20 * x["res"] for x in S2[h:])
    alto = sum(x["mmax"] >= .5 for x in S)
    p(f"{et:<34} n {n:>4} | " + " ".join(f"{et2} {c[et2]:>3}" for _, _, et2 in RG) + f" | >=0,5M {100*alto/n:4.1f} % | x2 antes -50 {100*ok/n:3.0f} % | {sum(usd):+7.1f} USD | sin top3 {s3:+7.1f} | mitades {m1:+.0f}/{m2:+.0f}")
p(f"CAPAS BLIP UNA A UNA sobre los memes Solana de la tabla (18-nov->4-dic) | con fila 50-150k liq>=15k y velas después: {len(U)} de {len(V)}")
p("Rangos = MC máximo sostenido DESPUÉS de entrar (velas 1 h). TP x2/-50, 20 USD, 6 % costos. Equilibrio x2/-50 ~39 %.")
p("")
linea("BASE sin filtro (todos)", U)
linea("LAS 5 CAPAS", [x for x in U if all(x["pasa"])])
p("\n-- quitando UNA capa (las otras 4 se mantienen) --")
for i, (nm, _) in enumerate(CAP): linea(f"sin {nm}", [x for x in U if all(x["pasa"][j] for j in range(5) if j != i)])
p("\n-- cada capa SOLA --")
for i, (nm, _) in enumerate(CAP): linea(f"solo {nm}", [x for x in U if x["pasa"][i]])
p("\n-- capas en orden, acumulando --")
for k in range(1, 6): linea(" + ".join(n for n, _ in CAP[:k])[:34], [x for x in U if all(x["pasa"][:k])])
p("\n-- los que llegaron a >=0,5M después de entrar: qué capa los frenó --")
A = [x for x in U if x["mmax"] >= .5]; fr = collections.Counter()
for x in A:
    for i, (nm, _) in enumerate(CAP):
        if not x["pasa"][i]: fr[nm] += 1
p(f"n {len(A)} | pasan las 5: {sum(all(x['pasa']) for x in A)} | frenados por cada capa: " + ", ".join(f"{k} {v}" for k, v in fr.most_common()))
p(f"comparación BASE (todos, n {len(U)}): no pasan cada capa: " + ", ".join(f"{nm} {100*sum(not x['pasa'][i] for x in U)/len(U):.0f} %" for i, (nm, _) in enumerate(CAP)) +
  " | entre los >=0,5M: " + ", ".join(f"{nm} {100*sum(not x['pasa'][i] for x in A)/max(len(A),1):.0f} %" for i, (nm, _) in enumerate(CAP)))
import statistics as st
p("\n-- valor de cada rasgo: mediana todos vs llegaron >=0,5M (y % de cada grupo por tramo) --")
for nm, k in (("liq/MC", None), ("edad_h", "edad_h"), ("c1", "c1"), ("hold_chg1h", "hold_chg1h"), ("bs", "bs")):
    val = lambda x: (fila[x["tok"]][2] / fila[x["tok"]][1]) if k is None else g(fila[x["tok"]][3], k)
    a = [val(x) for x in U if val(x) is not None]; b = [val(x) for x in A if val(x) is not None]
    qs = [st.quantiles(a, n=4)[i] for i in range(3)] if len(a) > 4 else []
    def tr(v): return sum(1 for q in qs if v > q)
    ca = collections.Counter(tr(v) for v in a); cb = collections.Counter(tr(v) for v in b)
    p(f"  {nm:<11} mediana todos {st.median(a):.2f} | >=0,5M {st.median(b):.2f} | cuartiles {[round(q,2) for q in qs]} | % que llega >=0,5M por cuartil: " +
      " / ".join(f"{100*cb[i]/max(ca[i],1):.1f} %" for i in range(4)))
p("\nlos que pasan las 5 capas:")
for x in sorted([x for x in U if all(x["pasa"])], key=lambda x: x["ts"]):
    import time; p(f"  {time.strftime('%m-%d %H:%M', time.gmtime(x['ts']))} {x['sym']} {x['tok']} | máx después {x['mmax']:.2f}M | {20*x['res']:+.1f} USD")
open("datos/estudios/integral/capas_blip_uno_a_uno.txt", "w").write("\n".join(out) + "\n")
p("\n-- sorpresa a revisar: liq/MC ALTO (> 0,30, cuartil de arriba), que la capa 2 de Blip descarta --")
LQ = lambda x: fila[x["tok"]][2] / fila[x["tok"]][1]
linea("liq/MC > 0,30", [x for x in U if LQ(x) > .30])
linea("liq/MC > 0,30 + edad<=1h", [x for x in U if LQ(x) > .30 and x["pasa"][0]])
linea("liq/MC > 0,35 (fuera de la capa)", [x for x in U if LQ(x) > .35])
linea("liq/MC <= 0,30", [x for x in U if LQ(x) <= .30])
for x in sorted([x for x in A if LQ(x) > .30], key=lambda x: -x["mmax"]):
    p(f"  {x['sym']} {x['tok']} | liq/MC {LQ(x):.2f} | edad {g(fila[x['tok']][3],'edad_h')} h | máx después {x['mmax']:.2f}M | {20*x['res']:+.1f} USD")
open("datos/estudios/integral/capas_blip_uno_a_uno.txt", "w").write("\n".join(out) + "\n")
p("\n-- auditoría: liq/MC > 1 (liquidez mayor que el MC: pool casi sin circulante, típico de precio manipulable) --")
linea("liq/MC > 1", [x for x in U if LQ(x) > 1])
linea("liq/MC 0,35-1", [x for x in U if .35 < LQ(x) <= 1])
# lista para auditar con velas de 1 min
with open("/tmp/claude-0/-home-user/9c5abfb8-2fa7-59c9-af62-7af34d35aefe/scratchpad/liqmc1.tsv", "w") as fo:
    for x in U:
        if LQ(x) > 1:
            r = fila[x["tok"]][3]; fo.write(f"{int(x['ts'])}\t{x['tok']}\t{x['sym']}\t{r['mc']}\t{r['liq']}\t{20*x['res']:.1f}\n")
p("\n== HUELLA POR TOKEN (Fran 12:27): cada token con sus 5 casillas, sin orden. 1 = cumple la capa. Orden de casillas: edad<=1h, liq/MC 15-35%, c1>=+100%, hold_chg1h>=+100%, bs>=1,5 ==")
H = collections.defaultdict(list)
for x in U: H["".join("1" if b else "0" for b in x["pasa"])].append(x)
p("huella | n | " + " | ".join(et for _, _, et in RG) + " | % >=0,5M | x2 antes -50 | USD")
for k, S in sorted(H.items(), key=lambda kv: -sum(x["mmax"] >= .5 for x in kv[1]) / len(kv[1])):
    c = collections.Counter(rg(x["mmax"]) for x in S)
    p(f"{k} | {len(S):>3} | " + " | ".join(f"{c[et]:>3}" for _, _, et in RG) + f" | {100*sum(x['mmax']>=.5 for x in S)/len(S):5.1f} % | {100*sum(x['res']>0 for x in S)/len(S):3.0f} % | {sum(20*x['res'] for x in S):+.1f}")
p("\nnúmero de capas cumplidas (sin importar cuáles):")
for m in range(6): linea(f"cumple {m} de 5", [x for x in U if sum(x["pasa"]) == m])
p("\nhuella de cada token que llegó a >=0,5M después de entrar (casillas: edad, liq/MC, c1, hold_chg, bs):")
for x in sorted(A, key=lambda x: -x["mmax"]):
    r = fila[x["tok"]][3]
    p(f"  {''.join('1' if b else '0' for b in x['pasa'])} {x['sym']} {x['tok']} | máx después {x['mmax']:.2f}M | edad {r['edad_h']} h, liq/MC {LQ(x):.2f}, c1 {r['c1']}, hold_chg {r['hold_chg1h']}, bs {r['bs']}")
open("datos/estudios/integral/capas_blip_uno_a_uno.txt", "w").write("\n".join(out) + "\n")
p("\n== UTILIDADES SEPARADAS POR HUELLA (Fran 12:56): ganancias y pérdidas aparte, neto, y cuánto del neto viene del mejor token ==")
p("huella | n | ganan | pierden | ganancias USD | pérdidas USD | neto | neto sin el mejor token")
filas_h = []
for k, S in H.items():
    u = [20 * x["res"] for x in S]; gp = sum(v for v in u if v > 0); pp = sum(v for v in u if v <= 0)
    filas_h.append((gp + pp, k, len(S), sum(v > 0 for v in u), sum(v <= 0 for v in u), gp, pp, gp + pp - max(u)))
for net, k, n, a, b, gp, pp, sm in sorted(filas_h, reverse=True):
    p(f"{k} | {n:>3} | {a:>3} | {b:>3} | {gp:+8.1f} | {pp:+8.1f} | {net:+8.1f} | {sm:+8.1f}")
for k in [k for net, k, *_ in sorted(filas_h, reverse=True) if net > 0]:
    p(f"\n tokens huella {k}:")
    for x in sorted(H[k], key=lambda x: -x["res"]):
        p(f"   {x['sym']} {x['tok']} | liq/MC {LQ(x):.2f} | {20*x['res']:+.1f} USD | máx después {x['mmax']:.2f}M")
open("datos/estudios/integral/capas_blip_uno_a_uno.txt", "w").write("\n".join(out) + "\n")
