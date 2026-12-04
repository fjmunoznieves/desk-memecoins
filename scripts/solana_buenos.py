"""Estudio Solana (aparte, paper): ¿qué tenían, en sus primeros minutos, los tokens de pump.fun que después fueron buenos?
(Fran 4-dic 21:54 UTC: "evalúa todos los que parecen buen token en solana, quizás encontremos lo que nos falta"). No cambia ninguna regla.
Datos: rama datos-solana-min (grabador: cada compra/venta con billetera desde el nacimiento).
Punto de decisión D = 2, 5 y 10 min después del 1.er trade. Entrada = precio del PRIMER trade después de D (realista: no el de D).
Resultado en los 60 min siguientes, con precios de trades: BUENO = llega a x2 de la entrada antes de caer −35 % (misma salida de la regla W:
TP x2 / piso −35 %); USD por 20 con 6 % de costos. Solo tokens con D+60 min observados.
Rasgos en D (solo lo que se sabía en D). Cortes por quintiles (dato), y cada quintil en las dos mitades (por hora de nacimiento)."""
import subprocess, json, gzip, glob, collections, statistics as st, sys, os
D_ = "/tmp/rama_solana"
if not os.environ.get("SIN_CLONAR"):
    subprocess.run(f"rm -rf {D_} && git clone -q --depth 1 --branch datos-solana-min $(git remote get-url origin) {D_}", shell=True, check=True)
E = [json.loads(l) for f in sorted(glob.glob(f"{D_}/solana_min/*/*.jsonl.gz")) for l in gzip.open(f, "rt")]
vistos = set(); tr = collections.defaultdict(list); cre = {}
for e in E:
    if e.get("txType") == "create": cre.setdefault(e["mint"], e)
    elif e.get("txType") in ("buy", "sell") and e.get("precio"):
        k = e.get("sig"), e["mint"], e["trader"], e["txType"]
        if k in vistos: continue
        vistos.add(k); tr[e["mint"]].append(e)
t_fin = max(e["ts"] for L in tr.values() for e in L)
COSTO = 0.06; H = 60 * 60
def resultado(F, p_in):
    for e in F:
        if e["precio"] >= 2 * p_in: return "TP", 2.0
        if e["precio"] <= 0.65 * p_in: return "piso", 0.65
    return "abierto", F[-1]["precio"] / p_in if F else 1.0
out = []; o = out.append
o("TOKENS BUENOS EN SOLANA (estudio aparte, paper; precios de trades pump.fun, no de velas)")
o("Bueno = desde la entrada (1.er trade después de D) llega a x2 antes de caer −35 %, en los 60 min siguientes. USD por 20, costos 6 %.")
RES = {}
for Dm in (2, 5, 10):
    D = Dm * 60; F = []
    for m, L in tr.items():
        L.sort(key=lambda e: (e["ts"], e["t"])); t0 = L[0]["ts"]
        if t_fin - t0 < D + H: continue
        antes = [e for e in L if e["ts"] - t0 <= D]; despues = [e for e in L if D < e["ts"] - t0 <= D + H]
        if len(antes) < 5 or not despues: continue      # sin actividad en D: nadie lo vería
        p0 = antes[0]["precio"]; p_in = despues[0]["precio"]
        mot, mult = resultado(despues[1:], p_in)
        comp = [e for e in antes if e["txType"] == "buy"]; vent = [e for e in antes if e["txType"] == "sell"]
        sc = sum(e["sol"] for e in comp) or 1e-9; sv = sum(e["sol"] for e in vent)
        por_b = collections.Counter(); [por_b.update({e["trader"]: e["sol"]}) for e in comp]
        dev = cre.get(m, {}).get("traderPublicKey")
        ult = [e for e in antes if e["ts"] - t0 > D - 60]
        F.append(dict(mint=m, sym=cre.get(m, {}).get("symbol", "?"), t0=t0, mot=mot, mult=mult,
                      usd=20 * (mult * (1 - COSTO) - 1), bueno=mot == "TP",
                      subio_ya=antes[-1]["precio"] / p0, trades=len(antes), compradores=len(por_b),
                      sol_comprado=sc, venta_compra=sv / sc, top1=max(por_b.values()) / sc * 100 if por_b else 0,
                      bundle=sum(e["sol"] for e in comp if e["ts"] - t0 <= 2) / sc * 100,
                      dev_compra=cre.get(m, {}).get("solAmount", 0) or 0, dev_vendio=int(any(e["trader"] == dev for e in vent)),
                      ult_min_trades=len(ult), ult_min_compra=sum(e["sol"] for e in ult if e["txType"] == "buy") - sum(e["sol"] for e in ult if e["txType"] == "sell"),
                      pico_post=max(e["precio"] for e in despues) / p_in))
    RES[Dm] = F
    if len(F) < 30: o(f"\nD = {Dm} min: pocos tokens ({len(F)})"); continue
    corte = st.median(f["t0"] for f in F)
    n_b = sum(f["bueno"] for f in F)
    o(f"\n=== D = {Dm} min después del 1.er trade | tokens {len(F)} | buenos {n_b} ({n_b/len(F)*100:.0f} %) | equilibrio ~33 % | "
      f"BASE sin filtro (entrar a todos) {sum(f['usd'] for f in F):+.0f} USD, sin top3 {sum(sorted(f['usd'] for f in F)[:-3]):+.0f}")
    for k, lab in (("subio_ya", "ya subió (x desde el 1.er trade)"), ("trades", "trades hasta D"), ("compradores", "compradores distintos"),
                   ("sol_comprado", "SOL comprado"), ("venta_compra", "SOL vendido / comprado"), ("top1", "% del mayor comprador"),
                   ("bundle", "% comprado en 2 s"), ("dev_compra", "SOL del creador al crear"), ("ult_min_trades", "trades en el último minuto"),
                   ("ult_min_compra", "SOL neto del último minuto")):
        xs = sorted(f[k] for f in F); q = [xs[int(len(xs) * i / 5)] for i in range(1, 5)]
        fila = []
        for i in range(5):
            lo = q[i - 1] if i else -1e18; hi = q[i] if i < 4 else 1e18
            S = [f for f in F if lo < f[k] <= hi]
            if not S: fila.append("  -  "); continue
            a = [f for f in S if f["t0"] <= corte]; b = [f for f in S if f["t0"] > corte]
            pct = lambda X: sum(f["bueno"] for f in X) / len(X) * 100 if X else 0
            fila.append(f"Q{i+1}≤{hi if i < 4 else xs[-1]:.3g}: {pct(S):.0f} % ({pct(a):.0f}/{pct(b):.0f}) {sum(f['usd'] for f in S):+.0f}")
        o(f"  {lab}: " + " | ".join(fila))
    o(f"  creador ya vendió en D: sí {sum(f['bueno'] for f in F if f['dev_vendio'])}/{sum(f['dev_vendio'] for f in F)} buenos | "
      f"no {sum(f['bueno'] for f in F if not f['dev_vendio'])}/{sum(1 - f['dev_vendio'] for f in F)}")
F = RES.get(5, [])
o("\nBuenos con D = 5 min (mayor pico después de entrar):")
for f in sorted([f for f in F if f["bueno"]], key=lambda f: -f["pico_post"])[:8]:
    o(f"  {f['sym']} | solana | {f['mint']} | ya x{f['subio_ya']:.1f} en 5 min, {f['compradores']} compradores, {f['sol_comprado']:.1f} SOL | "
      f"después x{f['pico_post']:.1f} | https://dexscreener.com/solana/{f['mint']}")
o("(Entre paréntesis: % buenos en mitad 1 / mitad 2. Una pista sirve solo si es mejor que 33 % en ambas mitades.)")
os.makedirs("datos/estudios/integral", exist_ok=True)
open("datos/estudios/integral/solana_buenos.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
