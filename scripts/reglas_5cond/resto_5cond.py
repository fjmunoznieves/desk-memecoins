# Cortes adicionales con las 5 condiciones (papel; datos ya guardados). Uso: python3 -I resto_5cond.py <dir>
import csv, sys, random, time, calendar
csv.field_size_limit(10**9)
D = sys.argv[1]
def fmt(nom, rows, univ=None):
    # rows: lista de (t, usd)
    rows = sorted(rows); v = [u for _, u in rows]
    if not v: return f"  {nom}: n 0"
    g = sum(x for x in v if x > 0); q = sum(x for x in v if x <= 0); s = sorted(v); h = len(v) // 2
    az = ""
    if univ and len(univ) > len(v):
        random.seed(7); R = [sum(random.sample(univ, len(v))) for _ in range(2000)]
        az = f" | azar {sum(r >= sum(v) for r in R) / 20:.1f} %"
    return (f"  {nom}: n {len(v)} | ganancias {g:+.1f} / pérdidas {q:+.1f} | neto {g + q:+.1f} | sin top3 {sum(s[:-3]) if len(s) > 3 else 0:+.1f}{az}"
            f" | mitades {sum(v[:h]):+.1f} / {sum(v[h:]):+.1f}")
ts = lambda s: calendar.timegm(time.strptime(s[:19], "%Y-%m-%d %H:%M:%S"))
FR = list(csv.DictReader(open(f"{D}/../ay_frh.tsv"), delimiter="\t"))
CLS = {}
for r in FR:
    CLS.setdefault((r["conjunto"], r["token"].lower()), r)
print("== A) filtro_rug_hist por regla (usd20 de cada tabla; azar contra todas las filas del mismo conjunto y regla) ==")
for conj, regla in (("BSC W/W-R", "W-R"), ("RH W/W-R", "W-R"), ("BSC W/W-R", "W"), ("RH W/W-R", "W"), ("RH 180 d", "tranquilo"), ("RH 180 d", "resto"), ("RH min1", "min1"), ("BSC min1", "min1")):
    X = [r for r in FR if r["conjunto"] == conj and r["regla"] == regla]
    U = [float(r["usd20"]) for r in X]
    row = lambda f: [(ts(r["t_utc"]), float(r["usd20"])) for r in X if f(r)]
    print(f"[{conj} | {regla}]")
    print(fmt("LIMPIOS (pasa, cond. 4)", row(lambda r: r["motivo_filtro"] == "pasa"), U))
    if conj not in ("RH min1", "BSC min1"):
        print(fmt("LIMPIOS + >=1 venta externa previa (cond. 1+4)", row(lambda r: r["motivo_filtro"] == "pasa" and (r["ventas_externas_previas"] or "0") not in ("", "0")), U))
    print(fmt("NO COBRABLE (mayoría grupo / pocos externos)", row(lambda r: r["motivo_filtro"] in ("mayoria_grupo", "pocos_externos"))))
    print(fmt("sin dato de compradores", row(lambda r: r["motivo_filtro"] == "sin_dato")))
    print(fmt("BASE sin filtro", row(lambda r: True)))
print("\n== B) Copia RH (datos/rh_copia_vivo.tsv) cruzada con el filtro anti-granja de RH min1 por token ==")
C = [r for r in csv.DictReader(open(f"{D}/rh_copia_vivo.tsv"), delimiter="\t") if r["estado"] == "cerrada" and r["usd20"]]
def k(r):
    m = CLS.get(("RH min1", r["token"].lower()))
    return m["motivo_filtro"] if m else "sin_clase"
for nom, sel in (("OFICIAL contratos limpios", lambda r: r["clase"] == "limpio_no_modificable"),
                 ("SOMBRA limpios + compra copiada >= 50 USD", lambda r: r["clase"] == "limpio_no_modificable" and float(r["usd_billetera"] or 0) >= 50)):
    X = [r for r in C if sel(r)]; U = [float(r["usd20"]) for r in X]
    print(f"[{nom}] clases filtro: " + ", ".join(f"{c} {sum(1 for r in X if k(r) == c)}" for c in ("pasa", "mayoria_grupo", "pocos_externos", "sin_clase")))
    print(fmt("LIMPIOS (contrato limpio + filtro anti-granja pasa)", [(int(r["ts"]), float(r["usd20"])) for r in X if k(r) == "pasa"], U))
    print(fmt("NO COBRABLE (granja: mayoría grupo / pocos externos)", [(int(r["ts"]), float(r["usd20"])) for r in X if k(r) in ("mayoria_grupo", "pocos_externos")]))
    print(fmt("sin clase anti-granja (token no está en RH min1)", [(int(r["ts"]), float(r["usd20"])) for r in X if k(r) == "sin_clase"]))
    print(fmt("todas las de esta línea", [(int(r["ts"]), float(r["usd20"])) for r in X]))
print("\n== C) W-R RH limpia (datos/wr_rh_sombra.tsv) cruzada con filtro anti-granja (RH W/W-R) ==")
W = [r for r in csv.DictReader(open(f"{D}/wr_rh_sombra.tsv"), delimiter="\t") if r["estado"] == "cerrada" and r["usd20"]]
def kw(r):
    m = CLS.get(("RH W/W-R", r["token"].lower()))
    return (m["motivo_filtro"], m["ventas_externas_previas"]) if m else ("sin_clase", "")
try: L = [r for r in W if r["clase"] == "limpio_no_modificable" and r["venta"] == "ok" and float(r["liq"] or 1e18) <= 50000]
except Exception: L = []
U = [float(r["usd20"]) for r in W]
print(f"  limpia (limpio+venta ok+liq<=50k) clases: " + ", ".join(f"{c} {sum(1 for r in L if kw(r)[0] == c)}" for c in ("pasa", "mayoria_grupo", "pocos_externos", "sin_dato", "sin_clase")))
print(fmt("LIMPIA + filtro pasa (cond. 4)", [(int(float(r["t_entrada"])), float(r["usd20"])) for r in L if kw(r)[0] == "pasa"], U))
print(fmt("LIMPIA + filtro pasa + >=1 venta externa previa (cond. 1+4)", [(int(float(r["t_entrada"])), float(r["usd20"])) for r in L if kw(r)[0] == "pasa" and kw(r)[1] not in ("", "0")], U))
print(fmt("NO COBRABLE (granja)", [(int(float(r["t_entrada"])), float(r["usd20"])) for r in L if kw(r)[0] in ("mayoria_grupo", "pocos_externos")]))
print(fmt("limpia sin clase anti-granja", [(int(float(r["t_entrada"])), float(r["usd20"])) for r in L if kw(r)[0] in ("sin_clase", "sin_dato")]))
print(fmt("limpia (todas)", [(int(float(r["t_entrada"])), float(r["usd20"])) for r in L]))
print(fmt("BASE sin filtro (todas las cerradas de la tabla)", [(int(float(r["t_entrada"])), float(r["usd20"])) for r in W]))
print("\n== D) Papel compradores Solana con venta simulada Jupiter (datos/estudios/quien/sol_venta_sim.tsv) ==")
PC = [r for r in csv.DictReader(open(f"{D}/papel_compradores.tsv"), delimiter="\t") if r["usd"] not in ("", None)]
VS = {r["token"]: r for r in csv.DictReader(open(f"{D}/sol_venta_sim.tsv"), delimiter="\t") if r["grupo"] == "papel_oficial"}
ofi = [r for r in PC if r["ofi"] == "True"]
print(f"  filas con usd {len(PC)} | oficiales {len(ofi)} | con venta simulada {sum(1 for r in PC if r['tok'] in VS)}")
def adj(r, nov):
    u = float(r["usd"]); m = (u + 20) / 20 / 0.98          # quitar costo 2 % supuesto
    if nov and r["tok"] in VS and VS[r["tok"]]["venta_ok"] != "1": return -20.0
    return 20 * m * 0.944 - 20                               # ida y vuelta medida -5,6 %
for nom, X in (("OFICIAL (desde congelado)", ofi), ("todas (oficial + referencia)", PC)):
    t = lambda r: int(float(r["tent"]))
    print(f"[{nom}]")
    print(fmt("tal cual (costo 2 % supuesto)", [(t(r), float(r["usd"])) for r in X]))
    print(fmt("costo ida y vuelta -5,6 % medido", [(t(r), adj(r, False)) for r in X]))
    print(fmt("costo -5,6 % + no vendible hoy = -20 (peor caso)", [(t(r), adj(r, True)) for r in X]))
    print(fmt("solo vendibles hoy (venta simulada OK, cond. 2) con costo -5,6 %", [(t(r), adj(r, False)) for r in X if r["tok"] in VS and VS[r["tok"]]["venta_ok"] == "1"]))
