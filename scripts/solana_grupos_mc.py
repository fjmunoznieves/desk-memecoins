"""Solana 'token como un todo' por grupos de MC máximo (Fran 5-dic: 'estudia cada grupo, similitudes, luego relación entre grupos').
Entrada: datos/estudios/solana_hist/hora/velas_*.jsonl.gz (velas 1 h de toda la vida + info GT) + datos/universo_escaneos.tsv (foto al verlo).
- MC máximo de la vida = pico SOSTENIDO: 2 cierres horarios seguidos a ese nivel con volumen >= 0,5 % del MC, x suministro (criterio).
- Suministro: tokens pump/bonk/moon = 1e9; si no, fdv/último cierre si la vela es de las últimas 48 h; si no, MC del escaneo / precio al verlo.
- Falsos (criterio, del caso WIKI): liquidez al verlo < 2 % del MC, o pico >= 2M con < 100 holders hoy, o x20+ sin ningún retroceso de 20 % antes del pico, o pico en la última vela con pool vacío hoy.
- Punto de decisión = primera vez que el escaneo lo vio. Rasgos 'antes' = solo la foto del escaneo + datos fijos (mint/freeze, redes, nombre, descripción).
  Holders de hoy, gt_score y pico son DESPUÉS: solo describen grupos, nunca predicen.
- Regla W congelada para simular: entrada al abrir la vela siguiente a verlo, TP x2 / piso -35 % en cierre horario, llenado min(cierre, próxima apertura), costos 6 %.
Solo lectura, paper."""
import csv, glob, gzip, json, math, re, statistics as st, collections, datetime as dt
B = [0, .1, .5, 1, 2, 4, 6, 10, 20, 30, 50, 75, 100, 200, 300, 500, 1000, 1e12]  # millones USD
MIN_N = 20  # criterio: grupo con menos de 20 se junta con el vecino de abajo
AHORA = 1796439600  # 5-dic 03:00 UTC (fin de la bajada de velas)
first, fotos = {}, collections.defaultdict(list)
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if r["cadena"] == "solana" and r["token"]:
        first.setdefault(r["token"], r); fotos[r["token"]].append(r)
def f(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d
def med(v):
    v = [x for x in v if x is not None]; return st.median(v) if v else None
def pct(v):
    v = [x for x in v if x is not None]; return 100 * sum(1 for x in v if x) / len(v) if v else None
def zig(cl, up=1.0, dn=0.5):
    """patas: subidas de +100 % separadas por caídas de -50 % (criterio)"""
    legs, lo, hi, modo = 0, cl[0], cl[0], "sube"
    for c in cl:
        if modo == "sube":
            if c >= lo * (1 + up) and hi < lo * (1 + up): legs += 1
            hi = max(hi, c)
            if c <= hi * dn: modo, lo = "baja", c
        else:
            lo = min(lo, c)
            if c >= lo * (1 + up): modo, hi, legs = "sube", c, legs + 1
    return legs
T = []; VISTOS = set()
for fn in sorted(glob.glob("datos/estudios/solana_hist/hora/velas_*.jsonl.gz")):
    for l in gzip.open(fn, "rt"):
        try: d = json.loads(l)
        except ValueError: continue
        t = d["tok"]; P = [p for p in d["pools"] if p.get("vh")]
        if not P or t not in first or t in VISTOS: continue  # un token puede estar en dos tandas: contar una vez
        VISTOS.add(t)
        p = max(P, key=lambda p: sum(c[5] for c in p["vh"]))
        v = [c for c in p["vh"] if c[4] and c[4] > 0]
        if len(v) < 2: continue
        cl = [c[4] for c in v]; fo = first[t]; vt = int(fo["ts"])
        mcv = f(fo["mc"]); antes = [c for c in v if c[0] <= vt and c[0] > vt - 3 * 3600]
        pv = antes[-1][4] if antes else None
        if re.search(r"(pump|bonk|moon)$", t): sup = 1e9
        elif p.get("fdv") and v[-1][0] > AHORA - 48 * 3600: sup = p["fdv"] / cl[-1]
        elif mcv and pv: sup = mcv / pv
        else: continue
        # pico sostenido: dos cierres horarios seguidos a ese nivel y volumen de esas 2 velas >= 0,5 % del MC (criterio; saca mechas de 1 compra)
        sost = [min(cl[i], cl[i + 1]) if (v[i][5] + v[i + 1][5]) >= 0.005 * min(cl[i], cl[i + 1]) * sup else 0 for i in range(len(cl) - 1)]
        if not sost or max(sost) <= 0: continue
        ipk = max(range(len(sost)), key=lambda i: sost[i]); pk = sost[ipk]; mcmax = pk * sup / 1e6
        dd_antes = min((c / max(cl[:i + 1]) for i, c in enumerate(cl[:ipk + 1])), default=1)
        info = d.get("info") or {}; hd = (info.get("holders") or {})
        liqv0, mcv0 = f(fo["liq"]), f(fo["mc"])
        falso = (pk / cl[0] >= 20 and dd_antes > 0.8) or (ipk >= len(cl) - 2 and p.get("liq", 0) < 1000) or \
                (bool(liqv0) and bool(mcv0) and liqv0 / mcv0 < 0.02) or (mcmax >= 2 and (hd.get('count') or 0) < 100)
        # liquidez < 2 % del MC al verlo = precio manipulable; pico >= 2M con < 100 holders hoy = nunca tuvo gente real (un token real que pasó 2M deja cientos de holders aunque muera). Criterios.

        dist = hd.get("distribution_percentage") or {}
        nombre = f"{info.get('name') or ''} {d['sym']}"; desc = info.get("description") or ""
        # tras el punto de decisión
        desp = [c for c in v if c[0] > vt]
        ent = desp[0][1] if desp else None; res = None; mult_desp = None
        if ent and ent > 0:
            sd = [sost[i] for i in range(len(sost)) if v[i][0] > vt] or [0]
            mult_desp = max(sd) / ent
            res = desp[-1][4] / ent - 1
            for j, c in enumerate(desp):
                if c[4] >= 2 * ent: res = 1.0; break
                if c[4] <= .65 * ent:
                    nx = desp[j + 1][1] if j + 1 < len(desp) else c[4]; res = min(c[4], nx) / ent - 1; break
            res -= 0.06
        T.append(dict(tok=t, sym=d["sym"], vt=vt, edad=f(fo["edad_h"]), mcv=mcv, liqv=f(fo["liq"]), hold=f(fo["holders"]),
            hchg=f(fo["hold_chg1h"]), org=f(fo["organic_score"]), top=f(fo["top_holders"]), net=f(fo["netos1h"]),
            trad=f(fo["traders1h"]), c1=f(fo["c1"]), bs=f(fo["bs"]), fuente=(fo.get("fuente") or "")[:25], hora=dt.datetime.fromtimestamp(vt, dt.timezone.utc).hour,
            mint=info.get("mint_authority") == "no", freeze=info.get("freeze_authority") == "no",
            tw=bool(info.get("twitter_handle")), web=bool(info.get("websites")), desc=bool(desc.strip()),
            pumpf=t.endswith("pump"), cats=info.get("categories") or [], words=set(re.findall(r"[a-z]{3,}", (nombre + " " + desc[:200]).lower())),
            holders_hoy=hd.get("count"), top10_hoy=f(dist.get("top_10")), gt=info.get("gt_score"),
            vivo=f(p.get("vol24"), 0) > 1000, h_pico=(v[ipk][0] - v[0][0]) / 3600, patas=zig(cl), dd_antes=dd_antes,
            mcmax=mcmax, falso=falso, ent=ent, res=res, mult_desp=mult_desp,
            mcmax_desp=(mult_desp * ent * sup / 1e6 if mult_desp else None), v=v, sup=sup))
out = []; pr = lambda *a: out.append(" ".join(str(x) for x in a))
nf = sum(t["falso"] for t in T); V0 = [t for t in T if not t["falso"]]
VIEJO = 400  # h: nacidos antes del 18-nov (la ventana del escaneo) = tokens establecidos (xStocks, stablecoins, staking...), criterio
OLD = [t for t in V0 if t["edad"] is None or t["edad"] > VIEJO]; V = [t for t in V0 if t["edad"] is not None and t["edad"] <= VIEJO]
pr(f"SOLANA TOKEN COMO UN TODO, grupos por MC máximo de la vida (cierre horario). Tokens con velas {len(T)} | falsos fuera {nf} | viejos (nacidos antes del 18-nov) {len(OLD)} aparte | memes nacidos en la ventana {len(V)}")
pr(f"Universo: Solana que vio el escaneo 18-nov -> 4-dic (tokens con MC >= 30k primero). Velas de 1 h desde el nacimiento (hasta 41 días).")
def grupo(m):
    for i in range(len(B) - 1):
        if B[i] <= m < B[i + 1]: return i
    return len(B) - 2
cnt = collections.Counter(grupo(t["mcmax"]) for t in V)
# juntar vecinos casi vacíos (de arriba hacia abajo)
G = [[i] for i in range(len(B) - 1)]
k = len(G) - 1
while k > 0:
    if sum(cnt[i] for i in G[k]) < MIN_N: G[k - 1] += G[k]; G.pop(k)
    k -= 1
if sum(cnt[i] for i in G[0]) < MIN_N and len(G) > 1: G[1] = G[0] + G[1]; G.pop(0)
def etq(g):
    lo, hi = B[g[0]], B[g[-1] + 1]
    return f"{lo:g}-{hi:g}M" if hi < 1e11 else f"{lo:g}M+"
gid = {i: j for j, g in enumerate(G) for i in g}
for t in V: t["g"] = gid[grupo(t["mcmax"])]
pr("\n1) CUÁNTOS HAY POR GRUPO (n = tokens reales):")
pr("   rangos completos sin juntar: " + " | ".join(f"{etq([i])}: {cnt[i]}" for i in range(len(B) - 1)))
pr(f"   juntando los de menos de {MIN_N} con el vecino (criterio): " + " | ".join(f"{etq(g)}: {sum(cnt[i] for i in g)}" for g in G))
co = collections.Counter(grupo(t["mcmax"]) for t in OLD)
pr(f"   aparte, los {len(OLD)} viejos (nacidos antes del 18-nov; aquí están los de 100M, 500M, 1000M+): " + " | ".join(f"{etq([i])}: {co[i]}" for i in range(len(B) - 1) if co[i]))
for i in range(len(B) - 2, 8, -1):
    X = sorted([t for t in OLD if grupo(t["mcmax"]) == i], key=lambda t: -t["mcmax"])[:3]
    if X: pr(f"     {etq([i])}: " + "; ".join(f"{t['sym']} {t['tok']} ({', '.join(t['cats'][:2]) or 'sin categoría'})" for t in X))
allw = collections.Counter(w for t in V for w in t["words"])
pr("\n2) CÓMO ES CADA GRUPO (mediana o %; 'al verlo' = foto del escaneo; 'vida' = después, solo describe)")
cols = "grupo | n | %pump | edad al verlo h | MC al verlo k | holders al verlo | top holders % | orgánico | h nacer->pico | patas | caída máx antes del pico | vivo hoy % | holders hoy | top10 hoy % | sin mint % | twitter % | web % | temas que más se repiten"
pr("   " + cols)
for j, g in enumerate(G):
    X = [t for t in V if t["g"] == j]
    if not X: continue
    wc = collections.Counter(w for t in X for w in t["words"])
    lift = sorted([(w, (wc[w] / len(X)) / (allw[w] / len(V))) for w in wc if wc[w] >= max(3, .08 * len(X))], key=lambda x: -x[1])[:8]
    lift = [w for w, _ in lift if w not in ("pump", "fun", "the", "and", "coin", "token")]
    m = lambda k: med([t[k] for t in X])
    fmt = lambda x, d=0: "-" if x is None else f"{x:.{d}f}"
    pr(f"   {etq(g)} | {len(X)} | {fmt(pct([t['pumpf'] for t in X]))} | {fmt(m('edad'),1)} | {fmt((m('mcv') or 0)/1e3)} | {fmt(m('hold'))} | {fmt(m('top'),1)} | {fmt(m('org'),2)} | "
       f"{fmt(m('h_pico'))} | {fmt(m('patas'),1)} | {fmt((1-(m('dd_antes') or 1))*100)} % | {fmt(pct([t['vivo'] for t in X]))} | {fmt(m('holders_hoy'))} | {fmt(m('top10_hoy'))} | "
       f"{fmt(pct([t['mint'] and t['freeze'] for t in X]))} | {fmt(pct([t['tw'] for t in X]))} | {fmt(pct([t['web'] for t in X]))} | {', '.join(lift[:4])}")
# 3) relación entre grupos: ¿qué se sabía al verlo que separe a los que luego subieron de grupo?
pr("\n3) RELACIÓN ENTRE GRUPOS: tokens vistos jóvenes (< 24 h) y con MC al verlo < 1M; ¿cuántos llegaron después a 10M+ y a x2 desde la entrada?")
J = [t for t in V if t["edad"] is not None and t["edad"] < 24 and t["mcv"] and t["mcv"] < 1e6 and t["res"] is not None]
J.sort(key=lambda t: t["vt"]); h = len(J) // 2; M1, M2 = J[:h], J[h:]
base = lambda X: (100 * sum((t["mcmax_desp"] or 0) >= 10 for t in X) / max(1, len(X)), 100 * sum(t["mult_desp"] >= 2 for t in X) / max(1, len(X)))
pr(f"   n={len(J)} (mitad 1 {len(M1)}, mitad 2 {len(M2)}). Base: llegan a 10M+ {base(J)[0]:.1f} % | tocan x2 {base(J)[1]:.1f} % | equilibrio regla W ~33 % de x2 en cierre")
RAS = [("edad", "edad al verlo h"), ("mcv", "MC al verlo"), ("liqv", "liquidez al verlo"), ("hold", "holders al verlo"), ("hchg", "cambio holders 1 h"),
       ("org", "puntaje orgánico"), ("top", "top holders %"), ("net", "compradores netos 1 h"), ("trad", "traders 1 h"), ("c1", "cambio precio 1 h"), ("bs", "compras/ventas")]
pr("   rasgo (tercil bajo / medio / alto) -> % que llega a 10M+ en mitad 1 | mitad 2  y  % W (x2 antes de -35 %) mitad 1 | mitad 2")
def ters(X, k):
    v = sorted(t[k] for t in X if t[k] is not None)
    return (v[len(v) // 3], v[2 * len(v) // 3]) if len(v) >= 30 else None
pistas = []
for k, nm in RAS:
    q = ters(J, k)
    if not q: continue
    fila = []
    for lo, hi, tn in ((-1e18, q[0], "bajo"), (q[0], q[1], "medio"), (q[1], 1e18, "alto")):
        r = []
        for X in (M1, M2):
            Y = [t for t in X if t[k] is not None and lo <= t[k] < hi]
            r.append((100 * sum((t["mcmax_desp"] or 0) >= 10 for t in Y) / max(1, len(Y)), 100 * sum(t["res"] > 0.5 for t in Y) / max(1, len(Y)), len(Y)))
        fila.append(f"{tn} {r[0][0]:.1f}|{r[1][0]:.1f} W {r[0][1]:.0f}|{r[1][1]:.0f} (n {r[0][2]}|{r[1][2]})")
        if min(r[0][1], r[1][1]) >= 33: pistas.append(f"{nm} {tn}")
    pr(f"   {nm} [{q[0]:.3g} / {q[1]:.3g}]: " + " ; ".join(fila))
for k, nm in (("mint", "sin mint/freeze"), ("tw", "con twitter"), ("web", "con web"), ("desc", "con descripción"), ("pumpf", "nacido en pump.fun")):
    r = []
    for X in (M1, M2):
        for val in (True, False):
            Y = [t for t in X if bool(t[k]) == val]
            r.append(f"{100*sum((t['mcmax_desp'] or 0)>=10 for t in Y)/max(1,len(Y)):.1f}%/W{100*sum(t['res']>0.5 for t in Y)/max(1,len(Y)):.0f}% n{len(Y)}")
    pr(f"   {nm}: sí {r[0]} vs no {r[1]} (mitad 1) | sí {r[2]} vs no {r[3]} (mitad 2)")
pr("   rasgos que pasan 33 % de W en AMBAS mitades: " + (", ".join(pistas) if pistas else "ninguno"))
# 4) simulación cartera 100 USD
def cartera(X, reinv=False):
    X = sorted(X, key=lambda t: t["vt"]); eq = 100.0; abiertas = []; pnl = 0
    for t in X:
        abiertas = [a for a in abiertas if a > t["vt"]]
        if len(abiertas) >= 5: continue
        tam = (eq / 5) if reinv else 20; g = tam * t["res"]; eq += g; pnl += g; abiertas.append(t["vt"] + 24 * 3600)
    return pnl, eq
def sim(X, nm):
    if len(X) < 10: return pr(f"   {nm}: n {len(X)} (muy pocos)")
    r = [t["res"] for t in X]; s3 = sorted(r)[:-3]
    p1 = sum(20 * t["res"] for t in X[:len(X) // 2]); p2 = sum(20 * t["res"] for t in X[len(X) // 2:])
    c, eq = cartera(X); c2, eq2 = cartera(X, True)
    pr(f"   {nm}: n {len(X)} | W {100*sum(x>0.5 for x in r)/len(r):.0f} % | 20 USD c/u: total {sum(20*x for x in r):+.0f}, mitad1 {p1:+.0f}, mitad2 {p2:+.0f}, sin top3 {sum(20*x for x in s3):+.0f} | "
       f"cartera 100 USD (5 cupos) {c:+.0f} | reinvirtiendo termina en {eq2:.0f} USD")
pr("\n4) REGLA W SIMULADA desde que el escaneo lo vio (vela 1 h, costos 6 %), jóvenes < 24 h con MC < 1M:")
sim(J, "todos")
for p in pistas: pass
sim([t for t in J if t["edad"] < 1.1], "edad < 1,1 h")
sim([t for t in J if t["tw"] and t["web"]], "con twitter y web")
sim([t for t in J if t["mcv"] >= 3e5], "MC al verlo >= 300k")
pr("\n4b) LOS MEMES DE LA VENTANA QUE LLEGARON A 2M+ SOSTENIDO (qué los empujó: nombre, categoría, redes, vida):")
for t in sorted([t for t in V if t["mcmax"] >= 2], key=lambda t: -t["mcmax"]):
    pr(f"   {t['sym']} | solana | {t['tok']} | MC máx {t['mcmax']:.1f}M | visto a {t['edad']:.1f} h con MC {(t['mcv'] or 0)/1e3:.0f}k y {t['hold'] or '-'} holders | "
       f"{t['h_pico']:.0f} h al pico, {t['patas']} patas | holders hoy {t['holders_hoy']} top10 {t['top10_hoy']} % | {'tw ' if t['tw'] else ''}{'web ' if t['web'] else ''}| "
       f"{', '.join(t['cats'][:2])} | vivo hoy {'sí' if t['vivo'] else 'no'} | https://dexscreener.com/solana/{t['tok']}")
# 5) los grandes: cómo eran al verlos
pr("\n5) LOS QUE LLEGARON A 10M+ DESPUÉS DE VERLOS (contrato completo):")
for t in sorted([t for t in V if (t["mcmax_desp"] or 0) >= 10 and t["edad"] is not None and t["edad"] < 24 * 30], key=lambda t: -t["mcmax_desp"])[:25]:
    pr(f"   {t['sym']} | solana | {t['tok']} | MC al verlo {t['mcv']/1e3:.0f}k edad {t['edad']:.1f} h holders {t['hold'] or '-'} -> MC máx después {t['mcmax_desp']:.1f}M "
       f"(x{t['mult_desp']:.1f}) | patas {t['patas']} | h al pico {t['h_pico']:.0f} | https://dexscreener.com/solana/{t['tok']}")
open("datos/estudios/integral/solana_grupos_mc.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
# 6) dos familias dentro de los grandes y si algo al verlo las separa
out2 = []; pr2 = lambda *a: out2.append(" ".join(str(x) for x in a))
GR = [t for t in V if t["mcmax"] >= 1]
A = [t for t in GR if (t["top10_hoy"] or 100) < 70]; Bf = [t for t in GR if (t["top10_hoy"] or 100) >= 90]
pr2(f"\n6) DOS FAMILIAS ENTRE LOS MEMES QUE PASARON 1M ({len(GR)}): repartidos hoy (top10 < 70 %) {len(A)} vs concentrados hoy (top10 >= 90 %) {len(Bf)} (criterio)")
for nm, X in (("repartidos", A), ("concentrados", Bf)):
    m = lambda k: med([t[k] for t in X])
    pr2(f"   {nm}: vivos hoy {pct([t['vivo'] for t in X]):.0f} % | holders hoy {m('holders_hoy')} | edad al verlo {m('edad'):.1f} h | h al pico {m('h_pico'):.0f} | patas {m('patas')} | "
        f"con holders en la foto del escaneo {pct([t['hold'] is not None for t in X]):.0f} % | holders al verlo {m('hold')} | pump.fun {pct([t['pumpf'] for t in X]):.0f} %")
pr2("   ¿lo que se ve al verlo (jóvenes < 24 h, MC < 1M) separa? holders presentes en la foto vs ausentes:")
for X, nm in ((M1, "mitad 1"), (M2, "mitad 2")):
    for val in (True, False):
        Y = [t for t in X if (t["hold"] is not None) == val]
        pr2(f"     {nm} holders {'presentes' if val else 'ausentes'}: n {len(Y)} | W {100*sum(t['res']>0.5 for t in Y)/max(1,len(Y)):.0f} % | llegan a 1M+ {100*sum((t['mcmax_desp'] or 0)>=1 for t in Y)/max(1,len(Y)):.1f} % | resultado 20 USD c/u {sum(20*t['res'] for t in Y):+.0f}")
open("datos/estudios/integral/solana_grupos_mc.txt", "a").write("\n".join(out2) + "\n"); print("\n".join(out2))
# 7) los repartidos se vieron viejos: ¿sirve entrar a memes que ya sobrevivieron días? (solo info al verlo)
n0 = len(out)
pr("\n7) PRUEBA: memes de la ventana vistos ya con días de vida (regla W desde que el escaneo lo vio, vela 1 h, costos 6 %):")
VV = sorted([t for t in V if t["res"] is not None and t["edad"] is not None], key=lambda t: t["vt"])
for lo, hi in ((24, 72), (72, 400), (24, 400)):
    X = [t for t in VV if lo <= t["edad"] < hi]; sim(X, f"edad {lo}-{hi} h")
    sim([t for t in X if t["hold"] and t["hold"] >= 1000], f"edad {lo}-{hi} h y 1.000+ holders al verlo")
open("datos/estudios/integral/solana_grupos_mc.txt", "a").write("\n".join(out[n0:]) + "\n"); print("\n".join(out[n0:]))
