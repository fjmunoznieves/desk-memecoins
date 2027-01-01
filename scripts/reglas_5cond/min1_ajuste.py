# Siguiente ajuste sobre LIMPIOS de minuto 1 (filtros ya elegidos antes por autoajuste / sombra BSC), papel.
import csv, sys, random, time, calendar
csv.field_size_limit(10**9)
D = sys.argv[1]
ts = lambda s: calendar.timegm(time.strptime(s[:19], "%Y-%m-%d %H:%M:%S"))
FR = {}
for r in csv.DictReader(open(f"{D}/../ay_frh.tsv"), delimiter="\t"):
    FR.setdefault((r["conjunto"], r["token"].lower()), r["motivo_filtro"])
def fmt(nom, rows, univ=None):
    rows = sorted(rows); v = [u for _, u in rows]
    if not v: return f"  {nom}: n 0"
    g = sum(x for x in v if x > 0); q = sum(x for x in v if x <= 0); s = sorted(v); h = len(v) // 2
    az = ""
    if univ and len(univ) > len(v):
        random.seed(7); R = [sum(random.sample(univ, len(v))) for _ in range(2000)]
        az = f" | azar {sum(r >= sum(v) for r in R) / 20:.1f} %"
    return f"  {nom}: n {len(v)} | ganancias {g:+.1f} / pérdidas {q:+.1f} | neto {g + q:+.1f} | sin top3 {sum(s[:-3]) if len(s) > 3 else 0:+.1f}{az} | mitades {sum(v[:h]):+.1f} / {sum(v[h:]):+.1f}"
f = lambda x: float(x) if x not in ("", None) else None
print("== RH minuto 1: limpios (filtro anti-granja pasa) + filtros que el autoajuste eligió en APRENDE (reglas_vivas_20270101) ==")
R = [r for r in csv.DictReader(open(f"{D}/rh_min1_papel.tsv"), delimiter="\t") if r["estado"] == "cerrada" and r["usd20"]]
L = [r for r in R if FR.get(("RH min1", r["contrato"].lower())) == "pasa"]
U = [float(r["usd20"]) for r in L]
print(fmt("LIMPIOS tal cual", [(ts(r["t_senal_utc"]), float(r["usd20"])) for r in L]))
for nom, c in (("ventas_60s >= 16", lambda r: (f(r["ventas_60s"]) or 0) >= 16),
               ("compras_por_venta < 1,3684", lambda r: f(r["ventas_60s"]) and f(r["compras_60s"]) / f(r["ventas_60s"]) < 1.3684),
               ("salida q15 (pool quieto 15 min)", None)):
    if c is None:
        print(fmt("LIMPIOS con salida q15", [(ts(r["t_senal_utc"]), float(r["q15_usd20"])) for r in L if r["q15_usd20"]], [float(r["q15_usd20"]) for r in L if r["q15_usd20"]]))
    else:
        print(fmt("LIMPIOS + " + nom, [(ts(r["t_senal_utc"]), float(r["usd20"])) for r in L if c(r)], U))
print("  bot papel (compra+venta simulada) en limpios: simuladas", sum(1 for r in L if r["bot_sim"]), "| OK", sum(1 for r in L if r["bot_sim"].lower() in ("ok", "1", "true")))
print("\n== BSC minuto 1 honestos: limpios + sombra ventas>=1 y liq<30 BNB + salida 6 min ==")
B = [r for r in csv.DictReader(open(f"{D}/bsc_min1_papel.tsv"), delimiter="\t") if r["estado"] == "cerrada" and r["usd20"]]
LB = [r for r in B if FR.get(("BSC min1", r["contrato"].lower())) == "pasa"]
U6 = [float(r["s6_usd20"]) for r in LB if r["s6_usd20"]]
sf = lambda r: (f(r["ventas_60s"]) or 0) >= 1 and (f(r["liq_bnb"]) or 1e9) < 30
print(fmt("LIMPIOS tal cual", [(ts(r["t_senal_utc"]), float(r["usd20"])) for r in LB]))
print(fmt("LIMPIOS salida 6 min", [(ts(r["t_senal_utc"]), float(r["s6_usd20"])) for r in LB if r["s6_usd20"]]))
print(fmt("LIMPIOS + ventas>=1 y liq<30 BNB + salida 6 min", [(ts(r["t_senal_utc"]), float(r["s6_usd20"])) for r in LB if r["s6_usd20"] and sf(r)], U6))
print(fmt("LIMPIOS + cotización propia OK (venta simulada)", [(ts(r["t_senal_utc"]), float(r["s6_usd20"])) for r in LB if r["s6_usd20"] and r["cot_ratio"]], U6))
print("  cotización propia en limpios: con dato", sum(1 for r in LB if r["cot_ratio"]), "de", len(LB))
