"""Estudio Solana (aparte): ¿los holders son personas distintas? (Fran 4-dic 20:35 UTC: "debes identificar cuando los holders son las
mismas personas... imposible que 561 personas salgan al tiempo"). Paper, solo estudio, no cambia ninguna regla.
Datos: rama datos-solana-min (grabador: cada compra/venta con billetera, desde el nacimiento en pump.fun).
Por token (>= 30 trades): billeteras, BUNDLE (compradores en los 2 primeros segundos de vida y su % del SOL comprado), SALIDA SINCRONIZADA
(el segundo con más ventas: % del SOL vendido total y n billeteras), y resultado (pico desde el 1.er trade y caída desde el pico al último trade).
Luego: ¿los tokens con bundle o salida sincronizada alta se derrumban más? Cortes por quintiles (dato), no a criterio."""
import subprocess, json, gzip, glob, collections, statistics as st, sys
D = "/tmp/rama_solana"
subprocess.run(f"rm -rf {D} && git clone -q --depth 1 --branch datos-solana-min $(git remote get-url origin) {D}", shell=True, check=True)
E = [json.loads(l) for f in sorted(glob.glob(f"{D}/solana_min/*/*.jsonl.gz")) for l in gzip.open(f, "rt")]
vistos = set(); tr = collections.defaultdict(list); cre = {}
for e in E:
    if e.get("txType") == "create": cre.setdefault(e["mint"], e)
    elif e.get("txType") in ("buy", "sell") and e.get("precio"):
        k = e.get("sig"), e["mint"], e["trader"], e["txType"]
        if k in vistos: continue          # turnos solapados: sin duplicar
        vistos.add(k); tr[e["mint"]].append(e)
F = []
VENT = 60 * 60   # ventana igual para todos: primeros 60 min desde el 1.er trade (evita sesgo de tokens vistos más o menos tiempo)
t_fin = max(e["ts"] for L in tr.values() for e in L)
for m, L in tr.items():
    L.sort(key=lambda e: (e["ts"], e["t"])); t0 = L[0]["ts"]; p0 = L[0]["precio"]
    if t_fin - t0 < VENT: continue                 # sin 60 min observados todavía
    L = [e for e in L if e["ts"] - t0 <= VENT]
    if len(L) < 30: continue
    comp = [e for e in L if e["txType"] == "buy"]; vent = [e for e in L if e["txType"] == "sell"]
    sol_c = sum(e["sol"] for e in comp) or 1e-9; sol_v = sum(e["sol"] for e in vent) or 1e-9
    b = [e for e in comp if e["ts"] - t0 <= 2]
    por_seg = collections.defaultdict(list)
    for e in vent: por_seg[e["ts"]].append(e)
    seg = max(por_seg.values(), key=lambda X: sum(e["sol"] for e in X)) if por_seg else []
    pk = max(e["precio"] for e in L); ult = L[-1]["precio"]
    F.append(dict(mint=m, sym=cre.get(m, {}).get("symbol", "?"), n=len(L), billeteras=len({e["trader"] for e in L}),
                  bundle_n=len({e["trader"] for e in b}), bundle_pct=sum(e["sol"] for e in b) / sol_c * 100,
                  sinc_pct=sum(e["sol"] for e in seg) / sol_v * 100, sinc_n=len({e["trader"] for e in seg}),
                  pico=pk / p0, caida=(1 - ult / pk) * 100, min_vida=(L[-1]["ts"] - t0) / 60))
out = []; o = out.append
o(f"CLUSTERS SOLANA (estudio aparte, paper) | ventana igual 60 min desde el 1.er trade | tokens con >= 30 trades: {len(F)} | trades {sum(f['n'] for f in F)}")
if len(F) < 20: o("Pocos tokens todavía."); print("\n".join(out)); sys.exit()
for k, lab in (("bundle_pct", "% del SOL comprado en los 2 primeros segundos (bundle)"), ("sinc_pct", "% del SOL vendido en un solo segundo (salida sincronizada)")):
    xs = sorted(f[k] for f in F); q = [xs[int(len(xs) * i / 5)] for i in range(1, 5)]
    o(f"\n{lab}: mediana {st.median(xs):.1f} %")
    for i in range(5):
        lo = -1 if i == 0 else q[i - 1]; hi = 1e9 if i == 4 else q[i]
        S = [f for f in F if lo < f[k] <= hi] if i else [f for f in F if f[k] <= hi]
        if S: o(f"  Q{i+1} ({lo if i else 0:.1f}-{hi if i < 4 else 100:.1f} %): n {len(S)} | caída desde pico mediana {st.median(f['caida'] for f in S):.0f} % | "
                f"se derrumban (>=80 % desde pico) {sum(f['caida'] >= 80 for f in S) / len(S) * 100:.0f} % | x2 desde 1.er trade {sum(f['pico'] >= 2 for f in S) / len(S) * 100:.0f} %")
o("\nEjemplos de salida sincronizada más fuerte:")
for f in sorted(F, key=lambda f: -f["sinc_pct"])[:5]:
    o(f"  {f['sym']} | solana | {f['mint']} | {f['sinc_n']} billeteras vendieron {f['sinc_pct']:.0f} % del SOL vendido en 1 segundo | de {f['billeteras']} billeteras | caída {f['caida']:.0f} % | https://dexscreener.com/solana/{f['mint']}")
open("datos/estudios/integral/solana_clusters.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
