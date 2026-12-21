"""Revisa el código de los tokens de señales W-R (BSC y Robinhood) buscando trampas: funciones que congelan al comprador
("Token is frozen", selector 0x16503bfe) o que bloquean la venta por DEX ("Blocked DEX"). Solo lectura.
Salida: datos/estudios/trampas_evm.tsv (una fila por token) y un resumen por pantalla."""
import csv, json, re, sys, urllib.request, os


def chain_ids():   # copiado de billeteras.py (importarlo ejecutaría ese script)
    ids = {"bsc": "56"}
    try:
        with urllib.request.urlopen("https://api.etherscan.io/v2/chainlist", timeout=30) as r:
            for c in json.load(r).get("result", []):
                if "robinhood" in c.get("chainname", "").lower() and "test" not in c.get("chainname", "").lower():
                    ids["robinhood"] = str(c["chainid"])
    except Exception: pass
    return ids


def rpcs_robinhood(cid):
    try:
        with urllib.request.urlopen(urllib.request.Request("https://chainid.network/chains.json", headers={"User-Agent": "desk-scan"}), timeout=30) as r:
            for c in json.load(r):
                if str(c.get("chainId")) == str(cid):
                    return [u for u in c.get("rpc", []) if u.startswith("https") and "${" not in u]
    except Exception: pass
    return []

MARCAS = {"congela": b"Token is frozen", "bloquea_dex": b"Blocked DEX", "sel_16503bfe": bytes.fromhex("6316503bfe")}
PALABRAS = (b"frozen", b"freeze", b"blacklist", b"blocked", b"not allowed", b"whitelist", b"paused", b"antibot", b"cooldown")

def rpc(urls, m, p):
    for u in urls:
        try:
            req = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                                         headers={"Content-Type": "application/json", "User-Agent": "desk-scan"})
            with urllib.request.urlopen(req, timeout=20) as r:
                j = json.load(r)
                if "result" in j: return j["result"]
        except Exception: continue
    return None

ids = chain_ids(); RPC = {"bsc": ["https://bsc-dataseed.bnbchain.org"]}
if "robinhood" in ids: RPC["robinhood"] = rpcs_robinhood(ids["robinhood"])
print("cadenas", ids, {k: v[:2] for k, v in RPC.items()})
filas = list(csv.DictReader(open("datos/frente_wr.tsv"), delimiter="\t"))
os.makedirs("datos/estudios", exist_ok=True)
out = open("datos/estudios/trampas_evm.tsv", "w")
out.write("hora_utc\tcadena\ttoken\tsym\testado\tusd20\tbytes\tmarcas\tpalabras\tactualizable\tdueno\n")
vistos = {}
for r in filas:
    ch = r["cadena"]
    if ch not in RPC or not RPC[ch]: continue
    t = r["token"]
    if (ch, t) not in vistos:
        c = rpc(RPC[ch], "eth_getCode", [t, "latest"]) or "0x"
        m = re.match(r"0x363d3d373d3d3d363d73([0-9a-fA-F]{40})5af4", c)
        if m: c = rpc(RPC[ch], "eth_getCode", ["0x" + m.group(1), "latest"]) or "0x"
        b = bytes.fromhex(c[2:]) if len(c) > 2 else b""
        # actualizable: proxy mínimo (1167, fijo) no cuenta; EIP-1967 (ranura de implementación) o beacon sí
        imp = rpc(RPC[ch], "eth_getStorageAt", [t, "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc", "latest"]) or "0x0"
        bea = rpc(RPC[ch], "eth_getStorageAt", [t, "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50", "latest"]) or "0x0"
        act = "si" if int(imp, 16) or int(bea, 16) else "no"
        o = rpc(RPC[ch], "eth_call", [{"to": t, "data": "0x8da5cb5b"}, "latest"])
        if not o or len(o) < 66: dueno = "sin_funcion"
        else:
            a = int(o[-40:], 16); dueno = "renunciado" if a in (0, 0xdead, 0x000000000000000000000000000000000000dEaD) else "activo"
        vistos[(ch, t)] = (len(b), ",".join(k for k, v in MARCAS.items() if v in b) or "-",
                           ",".join(p.decode() for p in PALABRAS if p in b.lower()) or "-", act, dueno)
    L, mk, pw, act, dueno = vistos[(ch, t)]
    out.write("\t".join([r["hora_utc"], ch, t, r["sym"], r["estado"], r["usd20"] or "", str(L), mk, pw, act, dueno]) + "\n")
out.close()
for ch in RPC:
    rs = [l.rstrip("\n").split("\t") for l in open("datos/estudios/trampas_evm.tsv")][1:]
    rs = [x for x in rs if x[1] == ch]
    sin_codigo = sum(1 for x in rs if x[6] == "0")
    tr = [x for x in rs if x[7] != "-"]
    def s(xs):
        v = [float(x[5] or 0) for x in xs if x[4] == "medido"]; rug = sum(1 for x in xs if x[4] == "sin datos final")
        return f"n {len(v)} +{sum(a for a in v if a > 0):.1f} / {sum(a for a in v if a < 0):.1f} neto {sum(v):+.1f} sin top3 {sum(sorted(v, reverse=True)[3:]):+.1f} rugs {rug} con rugs {sum(v) - 20 * rug:+.1f}"
    print(f"{ch}: tokens {len(rs)} sin código leído {sin_codigo} | trampa {len(tr)}")
    print("  todas     ", s(rs)); print("  trampa    ", s(tr)); print("  sin trampa", s([x for x in rs if x[7] == "-"]))
    from collections import Counter
    print("  palabras  ", Counter(x[8] for x in rs).most_common(8))
    print("  actualizable/dueno", Counter((x[9], x[10]) for x in rs).most_common())
    lim = [x for x in rs if x[7] == "-"]
    for k in ("si", "no"): print(f"  limpias actualizable={k}", s([x for x in lim if x[9] == k]))
    for k in ("activo", "renunciado", "sin_funcion"): print(f"  limpias dueno={k}", s([x for x in lim if x[10] == k]))
    print("  limpias NO actualizable y dueno no activo", s([x for x in lim if x[9] == "no" and x[10] != "activo"]))
