# Autoajuste de las reglas vivas en papel (Fran 1-ene): W-R, RH minuto 1, papel compradores.
# Mismo método que auto_reales_vars.py: aprende con días viejos, prueba en días no vistos,
# filtros de una variable en cortes por cuantil, rugs y sin datos a -20, sin top3, mitades.
# SOLO calcula y reporta sugerencias: no cambia ninguna regla en vivo ni escribe en sus archivos.
# Lo corre autoajuste_diario.py (reemplaza __CORTE__); también corre solo: python3 scripts/auto_reglas_vivas.py
import csv, datetime as D
csv.field_size_limit(10**9)
try: CORTE_GLOBAL = float("__CORTE__")
except ValueError:
    h = D.datetime.now(D.UTC); CORTE_GLOBAL = (h-D.timedelta(days=10)).replace(hour=0,minute=0,second=0,microsecond=0).timestamp()

def num(s):
    try: return float(s)
    except (TypeError, ValueError): return None
def ts_utc(s): return D.datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=D.UTC).timestamp()
def dia(ts): return D.datetime.fromtimestamp(ts, D.UTC).strftime("%d-%m")
def st(u):
    # (n, neto, sin top3, mitad 1, mitad 2, ganancias, pérdidas); u ya viene en orden de tiempo
    if not u: return (0,0,0,0,0,0,0)
    s = sorted(u); h = len(u)//2
    return (len(u), round(sum(u),1), round(sum(s[:-3]) if len(u)>3 else 0,1), round(sum(u[:h]),1), round(sum(u[h:]),1),
            round(sum(x for x in u if x>0),1), round(sum(x for x in u if x<0),1))
def fmt(a): return f"n {a[0]} | ganancias +{a[5]} / pérdidas {a[6]} | neto {a[1]:+} | sin top3 {a[2]:+} | mitades {a[3]:+} / {a[4]:+}"

def corte_regla(X):
    # días viejos para aprender: el corte global (hoy-10 d); si deja < 40 % para aprender
    # (regla joven), se corta al inicio del día que deja ~60 % de los días para aprender.
    if not X: return CORTE_GLOBAL, "sin filas"
    n_ap = sum(1 for x in X if x["ts"] < CORTE_GLOBAL)
    if n_ap >= 0.4*len(X) and n_ap >= 60: return CORTE_GLOBAL, "global hoy-10 d"
    dias = sorted({D.datetime.fromtimestamp(x["ts"], D.UTC).date() for x in X})
    if len(dias) < 4: return None, f"solo {len(dias)} días: no alcanza para aprender y probar"
    d = dias[int(len(dias)*0.6)]
    return D.datetime(d.year, d.month, d.day, tzinfo=D.UTC).timestamp(), f"regla joven: 60 % de {len(dias)} días"

def ajustar(nombre, X, V, nmin=25):
    X = sorted(X, key=lambda x: x["ts"])
    corte, como = corte_regla(X)
    print(f"\n== {nombre} ==")
    if corte is None: print("  ", como); return
    tr = [x for x in X if x["ts"] < corte]; te = [x for x in X if x["ts"] >= corte]
    print(f"  aprende {dia(X[0]['ts'])} .. < {dia(corte)} ({como}) | prueba {dia(corte)} .. {dia(X[-1]['ts'])} (días no vistos al elegir)")
    print(f"  REGLA TAL CUAL  APRENDE {fmt(st([x['u'] for x in tr]))}")
    print(f"  REGLA TAL CUAL  PRUEBA  {fmt(st([x['u'] for x in te]))}")
    C = []
    for v in V:
        xs = sorted(x[v] for x in tr if x.get(v) is not None)
        if len(xs) < 40: continue
        for q in sorted({xs[int(len(xs)*k)] for k in (.2,.33,.5,.67,.8)}):
            for op in (">=","<"):
                f = (lambda x,v=v,q=q,op=op: x.get(v) is not None and ((x[v]>=q) if op==">=" else (x[v]<q)))
                u = [x["u"] for x in tr if f(x)]
                if len(u) < nmin or len(u) == len(tr): continue  # filtro que no quita nada no es filtro
                a = st(u)
                if a[2] > 0 and a[3] > 0 and a[4] > 0: C.append((a[2], v, op, q, a, f))
    C.sort(key=lambda c: -c[0])
    if not C:
        print("  sin filtro de una variable que en APRENDE tenga sin top3 + y ambas mitades +: no hay sugerencia"); return
    print("  filtros candidatos (elegidos solo con APRENDE; PRUEBA = días no vistos):")
    for s3, v, op, q, a, f in C[:4]:
        b = st([x["u"] for x in te if f(x)])
        ok = "PASA" if (b[0] >= 10 and b[2] > 0 and b[3] > 0 and b[4] > 0) else "NO PASA"
        print(f"    {v} {op} {round(q,4)}\n      APRENDE {fmt(a)}\n      PRUEBA  {fmt(b)} -> {ok} (prueba n>=10, sin top3 +, ambas mitades +)")
    print("  (sugerencia en papel: no se cambia la regla en vivo; cambiarla requiere OK de Fran)")

print("\n################ REGLAS VIVAS EN PAPEL (solo sugerencias; nada se cambia en vivo) ################")

# --- W-R (frente_wr.tsv): medido = usd20 de la regla; 'sin datos final' = -20 (rug/sin datos); pendiente se excluye
W = []
for r in csv.DictReader(open("datos/frente_wr.tsv"), delimiter="\t"):
    e = r["estado"]
    if e == "medido" and num(r["usd20"]) is not None: u = num(r["usd20"])
    elif e == "sin datos final": u = -20.0
    else: continue
    mc, liq = num(r["mc"]), num(r["liq"])
    W.append(dict(ts=int(r["ts"]), cad=r["cadena"], u=u, mc=mc, liq=liq, edad_h=num(r["edad_h"]), puntaje=num(r["puntaje"]),
                  liqmc=(liq/mc) if liq and mc else None,
                  sub_visto=(mc/num(r["mc_visto"])) if mc and num(r["mc_visto"]) else None))
for cad in ("bsc", "robinhood"):
    X = [x for x in W if x["cad"] == cad]
    print(f"\n[W-R {cad}] filas {len(X)} (sin datos final a -20: {sum(1 for x in X if x['u']==-20.0)})", end="")
    ajustar(f"W-R {cad} (datos/frente_wr.tsv)", X, ["mc","liq","edad_h","puntaje","liqmc","sub_visto"])

# --- RH minuto 1 (rh_min1_papel.tsv): cerradas; rug ya viene -20
R = []
for r in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t"):
    if r["estado"] != "cerrada": continue
    u = num(r["usd20"]); u = -20.0 if u is None else u
    c, v = num(r["compras_60s"]), num(r["ventas_60s"])
    R.append(dict(ts=ts_utc(r["t_senal_utc"]), u=u, compras_60s=c, ventas_60s=v, subida_60s=num(r["subida_60s"]),
                  atraso_s=num(r["atraso_deteccion_s"]), compras_por_venta=(c/(v+1)) if c is not None and v is not None else None))
print(f"\n[RH minuto 1] cerradas {len(R)} (rugs -20: {sum(1 for x in R if x['u']==-20.0)})", end="")
ajustar("RH minuto 1 (datos/rh_min1_papel.tsv)", R, ["compras_60s","ventas_60s","subida_60s","atraso_s","compras_por_venta"])

# --- Papel compradores (papel_compradores.tsv): usd de la regla; precio GT fuera de escala = dato dudoso -> -20 (peor caso)
P = []
for r in csv.DictReader(open("datos/papel_compradores.tsv"), delimiter="\t"):
    u = num(r["usd"])
    if u is None or r["gt"] != "ok": u = -20.0
    P.append(dict(ts=float(r["tent"]), u=u, nivel=num(r["niv"]), mc_ent=num(r["mc_ent"]), seriales=num(r["ser"]),
                  nuevos=num(r["nuevos"]), trades_min=num(r["tpm"]), min_mig_a_cruce=(float(r["tcruce"])-float(r["tmig"]))/60))
print(f"\n[Papel compradores] filas {len(P)} (GT fuera/sin dato a -20: {sum(1 for x in P if x['u']==-20.0)})", end="")
ajustar("Papel compradores (datos/papel_compradores.tsv)", P, ["nivel","mc_ent","seriales","nuevos","trades_min","min_mig_a_cruce"])
