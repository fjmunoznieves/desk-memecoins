"""SOMBRA W-R RH LIMPIA (Fran OK 26-dic 19:28 UTC, tarjeta "Sí, como sombra en papel"). Paper, no cambia la regla ni el bot.
Toma las entradas W-R Robinhood (datos/frente_wr.tsv), clasifica el contrato de las nuevas (scripts/tokens150k.py) y simula la venta
(sim_venta de rh_min1_papel, eth_call). Cuenta en la sombra: clase limpio_*, venta 'ok' y liq <= 50k al entrar.
Se clasifica en la corrida horaria siguiente a la entrada (hasta ~1 h después), no en el segundo de entrar.
Salida: datos/wr_rh_sombra.tsv y datos/wr_rh_sombra_resumen.txt"""
import csv, json, os, subprocess, time, collections
os.environ["MINUTOS"] = "0"
INICIO_VIVO = 1798313340   # 2026-12-26 19:29 UTC (OK de Fran)
F = "datos/wr_rh_sombra.tsv"; CAMPOS = ["token", "sym", "t_entrada", "liq", "clase", "venta", "clasificado_ts", "estado", "usd20", "t_salida", "motivo", "bot_sim", "bot_ida_vuelta", "bot_retraso_s"]
S = {r["token"].lower(): r for r in csv.DictReader(open(F), delimiter="\t")} if os.path.exists(F) else {}
# 1) historial ya clasificado el 26-dic (para no reclasificar 202 tokens)
if not S and os.path.exists("datos/estudios/wr_mejora/sim_rh_wr.json"):
    sim = {o["token"].lower(): o for o in json.load(open("datos/estudios/wr_mejora/sim_rh_wr.json"))}
    for o in sim.values(): S[o["token"].lower()] = dict(token=o["token"], clase=o["clase"], venta=o["sim"].split(":")[0], clasificado_ts="26-dic estudio")
def bot_wr(tok, te):
    """27-dic, Fran: '¿si el bot hubiese estado activo las habría reconocido, entrado y vendido?'. Busca el pool v4 con ETH del
    token, arma la orden real del Universal Router y simula compra+venta (dirección falsa, no firma). bot_retraso_s = segundos
    entre la entrada W-R y esta simulación (corre en la tarea horaria, no en el segundo de la señal)."""
    try:
        import sys; sys.path.insert(0, "scripts"); import rh_swap as RS
        lat = int(RS.rpc("eth_blockNumber", [])[0], 16)
        pad = "0x" + "0" * 24 + tok.lower()[2:]
        L = None
        for back in (300000, 1500000, 6000000):
            L, e = RS.rpc("eth_getLogs", [{"address": RS.PM, "topics": [RS.INIT, None, "0x" + "0" * 64, pad], "fromBlock": hex(max(0, lat - back)), "toBlock": "latest"}])
            if L: break
        if not L: return {"bot_sim": "sin_pool_v4_eth", "bot_retraso_s": round(time.time() - float(te))}
        k = RS.poolkey(L[0]["topics"][1], int(L[0]["blockNumber"], 16))
        r = RS.simular_ida_vuelta(k, 6 * 10 ** 15)
        return {"bot_sim": r.get("estado"), "bot_ida_vuelta": round(r["ida_vuelta"], 4) if r.get("ida_vuelta") else "", "bot_retraso_s": round(time.time() - float(te))}
    except Exception as ex:
        return {"bot_sim": "error " + str(ex)[:40], "bot_retraso_s": round(time.time() - float(te))}
W = {}
for r in csv.DictReader(open("datos/frente_wr.tsv"), delimiter="\t"):
    if r["cadena"].lower() == "robinhood" and r["t_entrada"] and r["token"].lower() not in W: W[r["token"].lower()] = r
nuevos = [k for k in W if k not in S or not S[k].get("clase")]
if nuevos:
    os.makedirs("/tmp/wrs", exist_ok=True)
    with open("/tmp/wrs/lista.tsv", "w") as f:
        f.write("cadena\ttoken\tsym\tprimera_vista\tmc_primera\tmc_max\thora_max\n")
        for k in nuevos: f.write(f"robinhood\t{W[k]['token']}\t{W[k]['sym']}\t\t\t\t\n")
    subprocess.run(["python3", "scripts/tokens150k.py"], env=dict(os.environ, LISTA="/tmp/wrs/lista.tsv", SALIDA="/tmp/wrs/res.tsv"), check=False)
    R = {r["token"].lower(): r for r in csv.DictReader(open("/tmp/wrs/res.tsv"), delimiter="\t")} if os.path.exists("/tmp/wrs/res.tsv") else {}
    src = open("scripts/rh_min1_papel.py").read().split("est = json.load")[0]; exec(src)
    for k in nuevos:
        cl = (R.get(k) or {}).get("clase", "")
        S.setdefault(k, {}).update(token=W[k]["token"], clase=cl, venta=sim_venta(W[k]["token"]).split(":")[0] if cl else "", clasificado_ts=str(int(time.time())))
        if int(float(W[k]["t_entrada"])) >= INICIO_VIVO: S[k].update(**bot_wr(W[k]["token"], W[k]["t_entrada"]))
for k, r in W.items():
    s = S.setdefault(k, {"token": r["token"]})
    s.update(sym=r["sym"], t_entrada=r["t_entrada"], liq=r["liq"], estado="cerrada" if r["usd20"] else "abierta", usd20=r["usd20"], t_salida=r.get("t_salida", ""), motivo=r.get("motivo", ""))
with open(F, "w") as f:
    f.write("\t".join(CAMPOS) + "\n")
    for s in sorted(S.values(), key=lambda s: int(s.get("t_entrada") or 0)):
        if s.get("t_entrada"): f.write("\t".join(str(s.get(c, "")) for c in CAMPOS) + "\n")
ok = lambda s: s.get("clase", "").startswith("limpio") and s.get("venta") == "ok" and s.get("liq") and float(s["liq"]) <= 50000
def bloque(nom, L):
    C = [float(s["usd20"]) for s in L if s["usd20"]]; o = sorted(C); ab = sum(1 for s in L if not s["usd20"])
    dias = collections.defaultdict(float)
    for s in L:
        if s["usd20"]: dias[time.strftime("%m-%d", time.gmtime(int(s["t_entrada"])))] += float(s["usd20"])
    # con tope: 100 USD, entradas de 20, máx 5 abiertas, la caja baja con las pérdidas (una por token)
    ev = sorted((int(s["t_entrada"]), int(s["t_salida"] or 0), float(s["usd20"])) for s in L if s["usd20"] and s.get("t_salida"))
    caja, abiertas, tom, salt = 100.0, [], 0, 0
    for te, ts, u in ev:
        for x in [a for a in abiertas if a[0] <= te]: caja += 20 + x[1]; abiertas.remove(x)
        if len(abiertas) < 5 and caja >= 20: caja -= 20; abiertas.append((ts, u)); tom += 1
        else: salt += 1
    caja += sum(20 + a[1] for a in abiertas)
    return (f"{nom}: n {len(C)} cerradas (+{ab} abiertas) | gana {sum(x > 0 for x in C)} ({(sum(x > 0 for x in C) / len(C) * 100) if C else 0:.0f} %) | "
            f"ganancias {sum(x for x in C if x > 0):+.1f} / pérdidas {sum(x for x in C if x <= 0):.1f} | neto {sum(C):+.1f} | sin top3 {sum(o[:-3]):+.1f} | "
            f"días + {sum(v > 0 for v in dias.values())}/{len(dias)} | con tope 100 USD: tomadas {tom}, saltadas {salt}, caja final {caja:.1f}")
V = [s for s in S.values() if s.get("t_entrada") and ok(s)]
out = [f"SOMBRA W-R RH LIMPIA (limpio + venta ok + liq <= 50k) | actualizado {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC | paper, no cambia la regla",
       bloque("EN VIVO desde 26-dic 19:29 UTC", [s for s in V if int(s["t_entrada"]) >= INICIO_VIVO]),
       bloque("Historial 9-26 dic (antes del OK)", [s for s in V if int(s["t_entrada"]) < INICIO_VIVO]),
       f"bot en papel (desde 27-dic, simulación compra+venta con la orden real): simuladas {sum(1 for s in V if s.get('bot_sim'))} | OK {sum(1 for s in V if s.get('bot_sim') == 'ok')} | sin pool v4 ETH {sum(1 for s in V if s.get('bot_sim') == 'sin_pool_v4_eth')}",
       f"Sin clasificar aún: {sum(1 for k in W if not S.get(k, {}).get('clase'))} | fuera de la sombra (trampa/modificable/venta falla/liq>50k): {sum(1 for s in S.values() if s.get('t_entrada') and not ok(s))}"]
open("datos/wr_rh_sombra_resumen.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
