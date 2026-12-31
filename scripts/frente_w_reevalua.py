"""Estudio (papel, NO cambia la regla W congelada). Fran 6-dic 21:18 UTC: medir/detectar tokens que la 1.ª vez NO cumplían la población
del frente W y después SÍ (caso Blip 2V1Vc…pump: 1.ª vista MC 11,6k liq 0; una hora después 144k / liq 31k, nunca reevaluado).
Para cada token evaluado con poblacion=0 desde el arranque, se busca la PRIMERA fila posterior (universo_escaneos + universo_ligero)
que cumple la población (edad <= 6 h, MC <= 4,4M, liq >= 15k, liq/MC <= 138 %), se puntúa con el MISMO modelo congelado y se mide
igual que W: entrada cierre del 1.er minuto desde esa fila, TP x2 / piso -35 % realista, 24 h, 20 USD, costos 6 %.
Reporta: reevaluados con puntaje >= corte (señal tardía) y BASE sin filtro (todos los que pasaron a cumplir), por cadena, sin top3,
cartera 100 (20 fijo, máx 5) y reinvirtiendo. Salida: datos/estudios/integral/frente_w_reevalua.txt"""
import os
src = open("scripts/frente_w.py").read()
exec(src[:src.index("# ---------- 1) registrar")])
exec(src[src.index("def get(u"):src.index("ahora = time.time(); medidas")])
U = [r for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv") for r in leer(f) if (r.get("ts") or "").isdigit()]
U.sort(key=lambda r: int(r["ts"]))
por = collections.defaultdict(list)
for r in U: por[r["token"]].append(r)
eva = {r["token"]: r for r in leer("datos/frente_w_evaluados.tsv")}
def pobl_de(r):
    mc, liq, edad = num(r["mc"]), num(r["liq"]), num(r["edad_h"])
    lm = liq / mc * 100 if liq and mc else None
    ok = bool(mc and mc <= 4.4e6 and edad is not None and edad <= 6 and liq and liq >= 15000 and (lm is None or lm <= 138))
    c1 = num(r["c1"])
    return ok and not (c1 is not None and c1 > 1e5), mc, lm, edad
def x_de(r, ts, mc, lm, edad):
    hs = [t for t in HIP.get(r["token"], []) if t <= ts + 120]; v5 = num(r["v5"])
    return dict(mc=mc, liq_mc=lm, c1=num(r["c1"]), c5=num(r["c5"]), v5mc=(v5 / mc * 100 if v5 is not None and mc else None), bs5=num(r.get("bs")),
                sol=1 if r["cadena"] == "solana" else 0, bsc=1 if r["cadena"] == "bsc" else 0, edad=edad, holders=num(r.get("holders")),
                hchg1h=num(r.get("hold_chg1h")), hchg5m=num(r.get("hold_chg5m")), netos1h=num(r.get("netos1h")), org1h=num(r.get("organicos1h")),
                traders1h=num(r.get("traders1h")), oscore=num(r.get("organic_score")), top=num(r.get("top_holders")),
                temp=temp(dt.datetime.fromtimestamp(ts, dt.UTC).date()), hip=len(hs), hip_reciente=1 if hs and ts + 120 - max(hs) < 6 * 3600 else 0,
                ret_k=0, max_k=0, dd_k=0, volmc_k=0, verdes_k=0)
C = []; ahora = time.time()
# 9-dic (Fran "aplica revaluación a bsc y robin a ver si se dejaron pasar tokens"): además de los que no cumplían la población la 1.ª vez
# (grupo 'fuera'), se reevalúan los que SÍ cumplían pero puntuaron < corte (grupo 'bajo corte'). Para cada token: primera fila posterior que
# cumple población (BASE) y primera fila posterior que cumple población Y puntaje >= corte (SEÑAL TARDÍA). La regla W no cambia.
for tok, e in eva.items():
    if e.get("senal") == "1": continue
    grupo = "fuera" if e["poblacion"] == "0" else "bajo corte"
    t0 = int(e["ts"]); base = None
    for r in por[tok]:
        ts = int(r["ts"])
        if ts <= t0: continue
        ok, mc, lm, edad = pobl_de(r)
        if not ok: continue
        s = puntaje(x_de(r, ts, mc, lm, edad))
        d = dict(tok=tok, cadena=r["cadena"], sym=r["sym"], ts=ts, t0=t0, mc0=num(e["mc"]), mc=mc, s=s, sen=s >= M["corte"], pool=r.get("pool") or "", grupo=grupo)
        if base is None and grupo == "fuera": base = d; C.append(dict(d, tipo="base"))
        if d["sen"]: C.append(dict(d, tipo="tardia")); break
print("reevaluables", len(C), "con señal", sum(c["sen"] for c in C), flush=True)
CACHE_F = "datos/estudios/integral/frente_w_reevalua_velas.json"
cache = json.load(open(CACHE_F)) if os.path.exists(CACHE_F) else {}
# 9-dic 15:17 UTC (Fran: "¿por qué hasta mañana?"): PARCIAL=1 mide también las que no cumplen 24 h con las velas que hay hasta ahora
# (cerrada si ya tocó TP/piso; si no, "abierta" a precio actual). No guarda esas velas en la caché (la caché es solo de series completas).
PARCIAL = os.environ.get("PARCIAL") == "1"
for c in C:
    k = c["tok"] + str(c["ts"])
    if ahora < c["ts"] + 86400 + 600:
        if not PARCIAL: c["estado"] = "esperando 24 h"; continue
        k = "parcial:" + k
    if k not in cache:
        pool = c["pool"]
        if not pool:
            g = get(f"https://api.geckoterminal.com/api/v2/networks/{c['cadena']}/tokens/{c['tok']}/pools?page=1"); time.sleep(2.1)
            pool = (g["data"][0]["attributes"]["address"] if g and g.get("data") else "")
        v = []
        if pool:
            for bt in (c["ts"] + 1000 * 60, c["ts"] + 1450 * 60):
                d = get(f"https://api.geckoterminal.com/api/v2/networks/{c['cadena']}/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={c['tok']}&before_timestamp={bt}"); time.sleep(2.1)
                if d: v += d["data"]["attributes"]["ohlcv_list"]
        cache[k] = v
        if not k.startswith("parcial:"): json.dump({a: b for a, b in cache.items() if not a.startswith("parcial:")}, open(CACHE_F, "w"))
    v = limpiar(sorted({tuple(x) for x in cache[k] if c["ts"] - 600 <= x[0] <= c["ts"] + 86400}))
    c0 = [x for x in v if x[0] >= c["ts"]]
    # auditoría 6-dic 21:40: velas que SUBEN con volumen < 50 USD son rotas (QRL 5FKU7… x8.293 con 26 USD; ACR 8zDDef… pool muerto)
    w = []
    for x in c0:
        if w and x[5] < 50 and x[4] > w[-1][4]: continue
        w.append(x)
    c0 = w
    # auditoría 6-dic 21:45: tras un hueco > 2 h sin velas el pool suele estar muerto (ACR 8zDDef…: 13 h sin velas y luego x16,5 con 1.280 USD,
    # sin par en DexScreener) -> se corta la serie en el hueco (no se puede vender a un precio que no existió)
    for i in range(1, len(c0)):
        if c0[i][0] - c0[i - 1][0] > 7200: c0 = c0[:i]; break
    if len(c0) < 3 or not c0[0][4]: c["estado"] = "sin datos"; continue
    p = c0[0][4]; pico = max(x[4] for x in c0[1:]) / p
    if pico > 200: c["estado"] = "dato raro"; continue
    mult, mot, tout = c0[-1][4] / p, ("fin 24 h" if not k.startswith("parcial:") else f"ABIERTA a precio actual ({(c0[-1][0] - c['ts'])/3600:.0f} h)"), c0[-1][0]
    for j in range(1, len(c0)):
        cc = c0[j][4]; nx = c0[j + 1][1] if j + 1 < len(c0) else cc
        if cc >= 2 * p or cc < 0.65 * p: mult, mot, tout = min(cc, nx) / p, ("TP x2" if cc >= 2 * p else "piso -35 %"), c0[j][0]; break
    c.update(estado="medido", mult=mult, mot=mot, usd=20 * mult * 0.94 - 20, pico=pico, tin=c0[0][0] + 60, tout=tout)
def cart(L, reinv=False):
    L = sorted(L, key=lambda c: c["tin"]); ab = []; caja = 100.0
    for c in L:
        ab = [a for a in ab if a[0] > c["tin"]]
        lim = int((caja + sum(a[1] for a in ab)) // 20) if reinv else 5
        if len(ab) >= max(lim, 0) or caja < 20: continue
        caja += 20 * (c["mult"] * 0.94 - 1); ab.append((c["tout"], 20))
    return caja - 100
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z)
def bloque(nom, L):
    M_ = [c for c in L if c.get("estado") == "medido"]; v = sorted(c["usd"] for c in M_)
    p(f"{nom}: n {len(L)} | medidos {len(M_)} | TP x2 {sum(c['mot']=='TP x2' for c in M_)} ({(sum(c['mot']=='TP x2' for c in M_)/len(M_)*100 if M_ else 0):.0f} %) | "
      f"pico x2+ en 24 h {sum(c['pico'] >= 2 for c in M_)} | {sum(v):+.1f} USD | sin top3 {sum(v[:-3]):+.1f} | cartera 100 {cart(M_):+.1f} | reinv {cart(M_, True):+.1f} | esperando {sum(c.get('estado')=='esperando 24 h' for c in L)} | sin datos {sum(c.get('estado') in ('sin datos','dato raro') for c in L)}")
p(f"FRENTE W - tokens que la 1.ª vez NO cumplían la población y después SÍ (estudio, regla congelada sin cambios) | {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC")
p(f"Evaluados fuera de población la 1.ª vez: {sum(e['poblacion']=='0' for e in eva.values())} | en población bajo el corte: {sum(e['poblacion']=='1' and e.get('senal') != '1' for e in eva.values())} | "
  f"señales tardías: fuera {sum(c['tipo']=='tardia' and c['grupo']=='fuera' for c in C)}, bajo corte {sum(c['tipo']=='tardia' and c['grupo']=='bajo corte' for c in C)}")
for etq, f in (("SEÑAL TARDÍA de tokens fuera de población la 1.ª vez", lambda c: c["tipo"] == "tardia" and c["grupo"] == "fuera"),
               ("SEÑAL TARDÍA de tokens que puntuaron bajo el corte la 1.ª vez", lambda c: c["tipo"] == "tardia" and c["grupo"] == "bajo corte"),
               ("BASE sin filtro (fuera de población la 1.ª vez y luego cumplieron)", lambda c: c["tipo"] == "base")):
    L = [c for c in C if f(c)]; p(""); bloque(etq, L)
    for ch in ("bsc", "robinhood", "solana"): bloque("   " + ch, [c for c in L if c["cadena"] == ch])
p(""); p("Señales tardías (más recientes primero):")
for c in sorted([c for c in C if c["tipo"] == "tardia"], key=lambda c: -c["ts"]):
    res = f"{c['mot']} x{c['mult']:.2f} {c['usd']:+.1f} USD (pico x{c['pico']:.2f})" if c.get("estado") == "medido" else c.get("estado")
    p(f"  {dt.datetime.fromtimestamp(c['ts'], dt.UTC):%Y-%m-%d %H:%M} | {c['grupo']} | {c['sym']} | {c['cadena']} | {c['tok']} | 1.ª vista MC {c['mc0']/1e3 if c['mc0'] else 0:.0f}k → cumple a {c['mc']/1e3:.0f}k ({(c['ts']-c['t0'])/3600:.1f} h después) | puntaje {c['s']:.2f} | {res} | https://dexscreener.com/{c['cadena']}/{c['tok']}")
open("datos/estudios/integral/frente_w_reevalua" + ("_parcial" if PARCIAL else "") + ".txt", "w").write("\n".join(O) + "\n")
