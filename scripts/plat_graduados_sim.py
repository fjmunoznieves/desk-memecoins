"""Meteora DBC / Raydium LaunchLab: ¿se gana comprando al graduarse? BASE sin filtro sobre una muestra AL AZAR de graduaciones
nacidas en el grabador (no elegidas por FDV de hoy: eso sería mirar el futuro). Velas GT 1 min del pool post-graduación.
Entrada = cierre de la 1.ª vela con inicio >= graduación + 60 s (máx 5 min de hueco). Salidas por cierre: TP x2/-50 %/24 h y
TP x1,5/-25 %/6 h. 20 USD, costos 6 % y 2 %. Velas: el máximo de una vela se ignora; solo se usan cierres. Paper, estudio."""
import gzip, json, csv, statistics as st
D = "datos/estudios/plat"; OUT = f"{D}/graduados_sim.txt"
plat = {r["mint"]: r["plat"] for r in csv.DictReader(open(f"{D}/migraciones_gt.tsv"), delimiter="\t")}
T = []; sinp = 0
for l in gzip.open(f"{D}/velas.jsonl.gz", "rt"):
    d = json.loads(l); v = [c for c in d["v"] if c[4] and c[4] > 0]
    ent = [c for c in v if c[0] >= d["mig_ts"] + 60]
    if not ent or ent[0][0] - d["mig_ts"] > 360: sinp += 1; continue
    e0, t0 = ent[0][4], ent[0][0]
    def sim(tp, sl, h):
        last = e0
        for c in ent[1:]:
            if c[0] > t0 + h * 3600: break
            last = c[4]
            if last >= tp * e0: return tp  # vende al nivel del TP (una vela rota no infla)
            if last <= sl * e0: return last / e0
        return last / e0
    T.append(dict(tok=d["tok"], p=plat.get(d["tok"], "?"), t=d["mig_ts"], a=sim(2, .5, 24), b=sim(1.5, .75, 6), e0=e0, nv=len(ent)))
out = [f"GRADUADOS plataformas, muestra al azar: con velas de entrada {len(T)} | sin pool/vela a tiempo {sinp}. BASE sin filtro, 20 USD."]
med = sorted(x["t"] for x in T)[len(T) // 2] if T else 0
for nom, k in (("TP x2 / -50 % / 24 h", "a"), ("TP x1,5 / -25 % / 6 h", "b")):
    for cost in (.06, .02):
        for pn in ("todas", "meteora_dbc", "raydium_launchlab"):
            G = [x for x in T if pn == "todas" or x["p"] == pn]
            if not G: continue
            u = [20 * x[k] * (1 - cost) - 20 for x in G]; g = [y for y in u if y > 0]; q = [y for y in u if y <= 0]
            s3 = sum(sorted(u)[:-3]) if len(u) > 3 else 0
            m1 = sum(y for y, x in zip(u, G) if x["t"] < med); m2 = sum(y for y, x in zip(u, G) if x["t"] >= med)
            out.append(f"{nom}, costos {cost:.0%}, {pn:17s} n {len(G):3d} | ganan {len(g):3d} {sum(g):+7.1f} | pierden {len(q):3d} {sum(q):+7.1f} | neto {sum(u):+7.1f} | sin top3 {s3:+7.1f} | m1 {m1:+6.1f} m2 {m2:+6.1f}")
out.append("Top3 auditoría (mint, plataforma, entrada USD, múltiplo a/b, velas): " + "; ".join(f"{x['tok']} {x['p']} {x['e0']:.3e} {x['a']:.2f}/{x['b']:.2f} n{x['nv']}" for x in sorted(T, key=lambda x: -x["a"])[:3]))
open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))
