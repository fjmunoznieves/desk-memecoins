"""VENTA SIMULADA SOLANA (Jupiter) - pendiente correcciones #11 (31-dic) e ítem 138 de la lista de 144 (1-ene-2027). Paper, solo lectura.
No firma ni envía nada: solo pide COTIZACIONES públicas a Jupiter (lite-api.jup.ag, gratis, sin llave) y lee la cuenta del mint con el
RPC público (getAccountInfo jsonParsed). Sin Helius, sin claves.
Por token: (1) cotización de compra de 20 USD en SOL -> token; (2) cotización de venta de ESOS tokens -> SOL; ida y vuelta % = venta/compra - 1.
Sin ruta de venta = "no vendible ahora" (para el conteo vale como rug: -20 USD). (3) mint: freezeAuthority / mintAuthority / programa
(Token-2022 con extensiones como transferFee = posible trampa).
Limitación (dicho claro): la cotización es del MOMENTO de la corrida, no del momento de la entrada. Mide si hoy se puede salir y cuánto
cuesta la ida y vuelta con el pool actual. Para medir al entrar hay que llamarla en vivo (lista de entrada: variable LISTA).
Grupos: papel compradores oficial (datos/papel_compradores.tsv), papel compradores en vivo (datos/papel_vivo.tsv),
token objetivos >=300k y <100k (datos/estudios/quien/obj_sol_lista.tsv).
Salida: datos/estudios/quien/sol_venta_sim.tsv + sol_venta_sim_resumen.txt"""
import json, os, time, urllib.request, urllib.parse, statistics, collections
UA = {"User-Agent": "desk-estudio", "Content-Type": "application/json"}
JUP = "https://lite-api.jup.ag/swap/v1/quote"
SOL = "So11111111111111111111111111111111111111112"; USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
RPCS = ["https://solana-rpc.publicnode.com", "https://api.mainnet-beta.solana.com"]
USD = float(os.environ.get("USD", 20)); SLIP = int(os.environ.get("SLIP_BPS", 1500)); PAUSA = float(os.environ.get("PAUSA", 1.1))
FIN = time.time() + float(os.environ.get("SEGUNDOS", 3000))
OUT = "datos/estudios/quien/sol_venta_sim.tsv"; RES = "datos/estudios/quien/sol_venta_sim_resumen.txt"
n = collections.Counter()

def get(url, tries=4):
    for i in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="ignore")[:300]
            if e.code == 429: n["jup_429"] += 1; time.sleep(5 * (i + 1)); continue
            try: return {"_err": json.loads(body).get("errorCode") or json.loads(body).get("error") or body, "_code": e.code}
            except Exception: return {"_err": body, "_code": e.code}
        except Exception as e:
            time.sleep(2 * (i + 1)); last = str(e)[:100]
    return {"_err": "sin_respuesta"}

def quote(a, b, amt):
    time.sleep(PAUSA)
    return get(f"{JUP}?inputMint={a}&outputMint={b}&amount={int(amt)}&slippageBps={SLIP}&restrictIntermediateTokens=true")

def rpc(m, p):
    for u in RPCS * 2:
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers=UA)
            r = json.load(urllib.request.urlopen(q, timeout=30))
            if "result" in r: return r["result"]
        except Exception: time.sleep(1)
    return None

def mint_info(m):
    r = rpc("getAccountInfo", [m, {"encoding": "jsonParsed"}])
    if not r or not r.get("value"): return {"prog": "?", "freeze": "?", "mint_auth": "?", "ext": ""}
    v = r["value"]; d = v.get("data", {})
    info = d.get("parsed", {}).get("info", {}) if isinstance(d, dict) else {}
    prog = "t22" if v.get("owner", "").startswith("TokenzQd") else ("spl" if v.get("owner", "").startswith("Tokenkeg") else v.get("owner", "?")[:8])
    ext = ",".join(sorted(e.get("extension", "") for e in info.get("extensions", []) or []))
    return {"prog": prog, "freeze": "si" if info.get("freezeAuthority") else "no", "mint_auth": "si" if info.get("mintAuthority") else "no", "ext": ext}

def lista():
    G = collections.OrderedDict()
    def lee(fn, grupo, col="tok", fgrupo=None):
        if not os.path.exists(fn): return
        L = open(fn).read().splitlines(); h = L[0].split("\t")
        for l in L[1:]:
            x = dict(zip(h, l.split("\t")))
            t = x.get(col)
            if t and t not in G: G[t] = fgrupo(x) if fgrupo else grupo
    lee("datos/papel_compradores.tsv", "papel_oficial")
    lee("datos/papel_vivo.tsv", "papel_vivo")
    lee("datos/estudios/quien/obj_sol_lista.tsv", "", "token", lambda x: "obj_" + x.get("grupo", "?"))
    if os.environ.get("LISTA"):
        for t in os.environ["LISTA"].split(","):
            if t.strip(): G[t.strip()] = "lista"
    return G

def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    px = quote(SOL, USDC, 1e9)
    solusd = int(px["outAmount"]) / 1e6 if "outAmount" in px else None
    if not solusd: raise SystemExit(f"sin precio SOL de Jupiter: {px}")
    lam = USD / solusd * 1e9
    hechos = set()
    if os.path.exists(OUT):
        hechos = {l.split("\t")[1] for l in open(OUT).read().splitlines()[1:]}
    f = open(OUT, "a")
    if not hechos:
        f.write("ts\ttoken\tgrupo\tsolusd\tcompra_ok\tcompra_err\tcompra_impacto_pct\ttokens\tventa_ok\tventa_err\tventa_impacto_pct\tida_vuelta_pct\tusd_vuelta\truta\tprog\tfreeze\tmint_auth\text\n")
    G = lista(); n["lista"] = len(G)
    for t, g in G.items():
        if t in hechos: continue
        if time.time() > FIN: n["corte_tiempo"] += 1; break
        mi = mint_info(t)
        b = quote(SOL, t, lam)
        row = [str(int(time.time())), t, g, f"{solusd:.2f}"]
        if "outAmount" not in b:
            row += ["0", str(b.get("_err"))[:60], "", "", "0", "sin_compra", "", "", "0", ""]
        else:
            tok = int(b["outAmount"])
            s = quote(t, SOL, tok)
            if "outAmount" in s:
                back = int(s["outAmount"]) / 1e9 * solusd
                ruta = "+".join(r.get("swapInfo", {}).get("label", "?") for r in s.get("routePlan", []))
                row += ["1", "", f"{float(b.get('priceImpactPct') or 0) * 100:.2f}", str(tok), "1", "",
                        f"{float(s.get('priceImpactPct') or 0) * 100:.2f}", f"{(back / USD - 1) * 100:.2f}", f"{back:.2f}", ruta]
            else:
                row += ["1", "", f"{float(b.get('priceImpactPct') or 0) * 100:.2f}", str(tok), "0", str(s.get("_err"))[:60], "", "", "0", ""]
        row += [mi["prog"], mi["freeze"], mi["mint_auth"], mi["ext"]]
        f.write("\t".join(row) + "\n"); f.flush(); n["medidos"] += 1
    f.close(); resumen(solusd)

def resumen(solusd):
    L = open(OUT).read().splitlines(); h = L[0].split("\t"); R = [dict(zip(h, l.split("\t"))) for l in L[1:]]
    out = [f"VENTA SIMULADA SOLANA (Jupiter, cotización, paper) | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | SOL {solusd:.2f} USD | entrada {USD:.0f} USD | slippage máx {SLIP/100:.0f} %",
           "Cotización del momento de la corrida (no del momento de entrada). Sin ruta de venta = no vendible hoy = -20 USD (medido).",
           "grupo | n | con compra | vendibles | no vendibles | ida y vuelta mediana % | peor 10 % | pierde >10 % en ida y vuelta | freeze | mint_auth | Token-2022 (normal en pump.fun nuevo) | con transferFee/otras ext. de riesgo"]
    for g in sorted({r["grupo"] for r in R}):
        X = [r for r in R if r["grupo"] == g]
        comp = [r for r in X if r["compra_ok"] == "1"]; ven = [r for r in X if r["venta_ok"] == "1"]
        iv = sorted(float(r["ida_vuelta_pct"]) for r in ven if r["ida_vuelta_pct"])
        med = f"{statistics.median(iv):.1f}" if iv else "-"
        p10 = f"{iv[max(0, len(iv)//10 - 1)]:.1f}" if iv else "-"
        out.append(f"{g} | {len(X)} | {len(comp)} | {len(ven)} | {len(X)-len(ven)} | {med} | {p10} | {sum(1 for v in iv if v < -10)} | "
                   f"{sum(r['freeze']=='si' for r in X)} | {sum(r['mint_auth']=='si' for r in X)} | {sum(r['prog']=='t22' for r in X)} | {sum(any(k in r['ext'] for k in ('transferFee','permanentDelegate','nonTransferable','transferHook','pausable')) for r in X)}")
    e = collections.Counter(r["compra_err"] or r["venta_err"] for r in R if r["venta_ok"] != "1")
    out.append("motivos sin venta: " + ", ".join(f"{k} {v}" for k, v in e.most_common(8)))
    out.append("contadores: " + json.dumps(n))
    open(RES, "w").write("\n".join(out) + "\n"); print("\n".join(out))

if __name__ == "__main__":
    main()
