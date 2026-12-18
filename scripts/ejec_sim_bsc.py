"""EJECUCIÓN SIMULADA BSC del frente W-R (paper, sin firmar nada). Fran 18-dic 18:15 UTC ("procede"): paso entre "gana en papel" y
"gana en real". No cambia ninguna regla congelada; solo registra.
1) FOTO EN VIVO: por cada señal W-R BSC de <= 30 min lee por RPC público (eth_call, gratis) las reservas del pool de la señal
   (PancakeSwap V2: getReserves/token0) y el precio BNB (par WBNB/USDT V2) -> lado cotizado en USD e impacto de comprar 20 USD.
   Pools que no son V2 (V3/otros) quedan con tipo 'no_v2' y se estiman con la liquidez de la señal. -> datos/ejec_sim_bsc.tsv
2) RESUMEN papel vs real estimado sobre las señales W-R BSC medidas -> datos/ejec_sim_bsc_resumen.txt
   real = 20*mult*(1-buy_tax)*(1-sell_tax)*(1-0,25 %)^2*(1-imp)^2 - 20 - 0,10 gas; papel = 20*mult*0,94 - 20.
   Impuestos = GoPlus de la foto 'senal W-R' de holders_evm (o la 1.ª del token); imp = foto en vivo si existe, si no liq/2 de la señal.
   Supuesto (criterio): la venta tiene el mismo impacto que la compra (la liquidez al salir no se conoce). Rug = -20 (no se pudo vender)."""
import csv, json, os, time, urllib.request
OUT, RES = "datos/ejec_sim_bsc.tsv", "datos/ejec_sim_bsc_resumen.txt"
CAMPOS = ["ts_senal", "hora_senal", "token", "sym", "consultado_utc", "atraso_min", "pool", "tipo_pool", "quote", "reserva_quote_usd",
          "impacto20_pct", "bnb_usd", "error"]
RPCS = ["https://bsc-dataseed.bnbchain.org", "https://bsc-rpc.publicnode.com"]
WBNB, USDT = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c", "0x55d398326f99059ff775485246999027b3197955"
STABLE = {USDT, "0x8ac76a51cc950d9822d68b83fe1ad97b32cd580d", "0xe9e7cea3dedca5984780bafc599bd69add087d56", "0x8d0d000ee44948fc98c9b98a4fa4921476f08b0d"}
PAR_BNB = "0x16b9a82891338f9ba80e2d6970fdda79d1eb0dae"  # PancakeSwap V2 USDT/WBNB
FEE, GAS = 0.0025, 0.10
def leer(f): return list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []
def call(to, data):
    err = None
    for u in RPCS:
        try:
            q = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call", "params": [{"to": to, "data": data}, "latest"]}).encode()
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, q, {"content-type": "application/json", "User-Agent": "desk-paper/1.0"}), timeout=10))
            if "result" in r: return r["result"]
            err = str(r.get("error"))[:100]
        except Exception as e: err = str(e)[:100]
    raise RuntimeError(err)

def v2(pool):
    t0 = "0x" + call(pool, "0x0dfe1681")[-40:]; t1 = "0x" + call(pool, "0xd21220a7")[-40:]  # token0(), token1()
    res = call(pool, "0x0902f1ac")  # getReserves()
    return t0.lower(), t1.lower(), int(res[2:66], 16), int(res[66:130], 16)
def decimales(tok): return int(call(tok, "0x313ce567"), 16)
def bnb_usd():
    t0, t1, r0, r1 = v2(PAR_BNB)
    return (r0 / r1) if t0 == USDT else (r1 / r0)  # ambos 18 decimales
def foto(s, ahora):
    ts = int(float(s["ts"])); d = {"ts_senal": ts, "hora_senal": time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts)), "token": s["token"],
        "sym": s.get("sym", ""), "consultado_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime(ahora)), "atraso_min": round((ahora - ts) / 60, 1),
        "pool": s.get("pool", "")}
    try:
        b = bnb_usd(); d["bnb_usd"] = round(b, 2)
        t0, t1, r0, r1 = v2(d["pool"]); tok = s["token"].lower()
        q, rq = (t1, r1) if t0 == tok else (t0, r0) if t1 == tok else (None, None)
        if q is None: raise RuntimeError("el pool no contiene el token")
        if q != WBNB and q not in STABLE:
            d.update(tipo_pool="v2_quote_otro", quote=q, error="quote sin precio USD (se usa liq de la señal)"); return d
        usd = rq / 10 ** decimales(q) * (b if q == WBNB else 1)
        d.update(tipo_pool="v2", quote=q, reserva_quote_usd=round(usd), impacto20_pct=round(20 / (usd + 20) * 100, 3))
    except Exception as e: d.update(tipo_pool="no_v2_o_error", error=str(e)[:120])
    return d
def num(x):
    try: return float(x)
    except Exception: return None
def resumen(wr, fotos):
    hold = {}
    for h in leer("datos/frente_w_holders.tsv"):
        if h.get("cadena") != "bsc" or num(h.get("buy_tax")) is None: continue
        k = h["token"].lower(); pri = 0 if h.get("origen") == "senal W-R" else 1
        if k not in hold or pri < hold[k][0]: hold[k] = (pri, h)
    F = {f["token"].lower(): f for f in fotos if num(f.get("impacto20_pct")) is not None}
    filas = []
    for s in wr:
        if s.get("cadena") != "bsc" or s.get("estado") not in ("medido", "sin datos final", "sin datos"): continue
        k = s["token"].lower(); h = hold.get(k, (9, {}))[1]
        bt, st = num(h.get("buy_tax")), num(h.get("sell_tax")); hp = h.get("honeypot") == "True"
        if k in F: imp, fu = num(F[k]["impacto20_pct"]) / 100, "vivo"
        elif num(s.get("liq")): imp, fu = 20 / (num(s["liq"]) / 2 + 20), "liq señal"
        else: imp, fu = None, "-"
        if s["estado"] != "medido":
            filas.append((s, -20.0, -20.0 - GAS, bt, st, imp, fu, "rug")); continue
        m = num(s["mult"]); pap = num(s["usd20"])
        if hp: real = -20 - GAS
        else: real = 20 * m * (1 - (bt or 0)) * (1 - (st or 0)) * (1 - FEE) ** 2 * (1 - (imp or 0)) ** 2 - 20 - GAS
        filas.append((s, pap, real, bt, st, imp, fu, "honeypot" if hp else ""))
    filas.sort(key=lambda f: float(f[0]["ts"]))
    def bloque(nom, L):
        p = [f[1] for f in L]; r = [f[2] for f in L]; n = len(L); h = n // 2
        st = lambda v: sum(sorted(v, reverse=True)[3:])
        return (f"{nom}: n{n} | papel {sum(p):+.1f} (gana {sum(x for x in p if x > 0):+.1f} / pierde {sum(x for x in p if x < 0):+.1f}, sin top3 {st(p):+.1f}, "
                f"mitades {sum(p[:h]):+.1f}/{sum(p[h:]):+.1f}) | REAL ESTIMADO {sum(r):+.1f} (gana {sum(x for x in r if x > 0):+.1f} / pierde "
                f"{sum(x for x in r if x < 0):+.1f}, sin top3 {st(r):+.1f}, mitades {sum(r[:h]):+.1f}/{sum(r[h:]):+.1f}) | diferencia {sum(r) - sum(p):+.1f}")
    con = [f for f in filas if f[3] is not None]
    L = [f"EJECUCIÓN SIMULADA BSC frente W-R (paper, sin firmar) | {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC",
         "real = 20*mult*(1-imp. compra)(1-imp. venta)(1-0,25 % comisión pool)^2(1-impacto)^2 - 20 - 0,10 gas | papel = 20*mult*0,94 - 20 | rug = -20",
         "impacto de la venta = el de la compra (criterio: la liquidez al salir no se conoce)",
         bloque("Todas (con rugs)", filas), bloque("Solo medidas (sin rugs)", [f for f in filas if f[7] != "rug"]),
         bloque("Con impuestos GoPlus medidos", con),
         f"sin impuestos GoPlus: {len(filas) - len(con)} (se asumió 0 %) | honeypot GoPlus: {sum(f[7] == 'honeypot' for f in filas)} | "
         f"impacto por foto en vivo: {sum(f[6] == 'vivo' for f in filas)}, por liq de la señal: {sum(f[6] == 'liq señal' for f in filas)}",
         "", "hora_senal\ttoken\tsym\testado\tpapel\treal_est\tbuy_tax\tsell_tax\timpacto20_pct\tfuente_impacto"]
    for s, p, r, bt, st, imp, fu, nota in filas:
        L.append(f"{s['hora_utc']}\t{s['token']}\t{s['sym']}\t{nota or s['estado']}\t{p:+.2f}\t{r:+.2f}\t{'' if bt is None else bt}\t"
                 f"{'' if st is None else st}\t{'' if imp is None else round(imp * 100, 3)}\t{fu}")
    open(RES, "w").write("\n".join(L) + "\n"); print("\n".join(L[:7]))
def main():
    wr = leer("datos/frente_wr.tsv"); fotos = leer(OUT); ya = {f["token"].lower() for f in fotos if not f.get("error")}
    ahora = int(time.time()); nuevas = []
    for s in wr:
        if s.get("cadena") != "bsc" or not s.get("pool") or s["token"].lower() in ya: continue
        if (ahora - float(s["ts"])) / 60 > 30: continue  # solo en vivo
        nuevas.append(foto(s, ahora)); print("foto", nuevas[-1])
    if nuevas:
        ex = os.path.exists(OUT) and os.path.getsize(OUT) > 0
        with open(OUT, "a", newline="") as h:
            w = csv.DictWriter(h, CAMPOS, delimiter="\t", extrasaction="ignore")
            if not ex: w.writeheader()
            w.writerows(nuevas)
        fotos = leer(OUT)
    resumen(wr, fotos)
if __name__ == "__main__": main()
