"""Revisión de contrato (trampas) para una LISTA de tokens BSC (24-dic, Fran: separar honestos en el histórico).
Mismas marcas que trampas_evm.py (29/29 trampas conocidas). Entrada: tokens de datos/estudios/bsc180/base_out_*.jsonl.gz
(o LISTA=archivo con un token por línea). Salida: datos/estudios/trampas_bsc180.tsv (reanuda). Solo lectura."""
import json, re, os, glob, gzip, time, urllib.request
RPCS = ["https://bsc-dataseed.bnbchain.org", "https://bsc-dataseed1.binance.org", "https://bsc-dataseed2.defibit.io"]
MARCAS = {"congela": b"Token is frozen", "bloquea_dex": b"Blocked DEX", "sel_16503bfe": bytes.fromhex("6316503bfe")}
PALABRAS = (b"frozen", b"freeze", b"blacklist", b"blocked", b"not allowed", b"whitelist", b"paused", b"antibot", b"cooldown")
OUT = os.environ.get("OUT", "datos/estudios/trampas_bsc180.tsv"); FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
def rpc(m, p):
    for i in range(6):
        u = RPCS[i % len(RPCS)]
        try:
            req = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            j = json.load(urllib.request.urlopen(req, timeout=20))
            if "result" in j: return j["result"]
        except Exception: pass
        time.sleep(0.5 * (i + 1))
    return None
if os.environ.get("LISTA"): toks = [l.strip() for l in open(os.environ["LISTA"]) if l.strip()]
else:
    toks = []
    for f in sorted(glob.glob("datos/estudios/bsc180/base_out_*.jsonl.gz")):
        try:
            for l in gzip.open(f, "rt"): toks.append(json.loads(l)["tok"])
        except (EOFError, OSError): pass
hechos = set()
if os.path.exists(OUT): hechos = {l.split("\t")[0] for l in open(OUT)}
else: open(OUT, "w").write("token\tbytes\tmarcas\tpalabras\tactualizable\tdueno\n")
f = open(OUT, "a"); n = 0
for t in toks:
    if time.time() > FIN: break
    if t in hechos: continue
    c = rpc("eth_getCode", [t, "latest"])
    if c is None: continue
    m = re.match(r"0x363d3d373d3d3d363d73([0-9a-fA-F]{40})5af4", c)
    if m: c = rpc("eth_getCode", ["0x" + m.group(1), "latest"]) or "0x"
    b = bytes.fromhex(c[2:]) if len(c) > 2 else b""
    imp = rpc("eth_getStorageAt", [t, "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc", "latest"]) or "0x0"
    bea = rpc("eth_getStorageAt", [t, "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50", "latest"]) or "0x0"
    act = "si" if int(imp, 16) or int(bea, 16) else "no"
    o = rpc("eth_call", [{"to": t, "data": "0x8da5cb5b"}, "latest"])
    dueno = "sin_funcion" if not o or len(o) < 66 else ("renunciado" if int(o[-40:], 16) in (0, 0xdead) else "activo")
    f.write("\t".join([t, str(len(b)), ",".join(k for k, v in MARCAS.items() if v in b) or "-", ",".join(p.decode() for p in PALABRAS if p in b.lower()) or "-", act, dueno]) + "\n"); n += 1
    hechos.add(t)
    if n % 100 == 0: f.flush(); print("revisados", n, flush=True)
f.close(); print("revisados", n, "total", len(hechos), "de", len(set(toks)))
