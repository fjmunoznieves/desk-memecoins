"""30-dic (Fran: "¿un solo lanzador qué es?"): para una muestra de señales BSC min1 (7777 y otras) busca la transacción que
creó el par (PairCreated) y anota quién la envió (from) y a qué contrato (to). Solo lectura."""
import csv, json, time, urllib.request, collections, random
U = ["https://bsc.blockrazor.xyz", "https://rpc-bsc.48.club", "https://bsc-dataseed.bnbchain.org"]
def rpc(m, p):
    for i in range(6):
        u = U[i % 3] if m == "eth_getLogs" else U[2]
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=20))
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(0.5)
    return None
FAB = "0xca143ce32fe78f1f7019d7d551a6402fc5350c73"; PCRE = "0x0d3648bd0f6ba80134a33ba9275ac585d9d315f0ad8355cddefde31afa28d0e9"
b = int(rpc("eth_blockNumber", []), 16); tb = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
R = [r for r in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t") if r["sombra_filtro"] == "si"]
random.seed(1)
A = [r for r in R if r["contrato"].lower().endswith("7777")]; O = [r for r in R if not r["contrato"].lower().endswith("7777")]
M = A[-15:] + random.sample(A[:-15], 10) + O[-15:] + random.sample(O[:-15], 10)
out = []; cnt = collections.Counter()
for r in M:
    t = time.mktime(time.strptime(r["t_senal_utc"], "%Y-%m-%d %H:%M:%S")) - time.timezone - 60
    est = b - int((tb - t) / 0.45); tok = "0x" + r["contrato"].lower()[2:].rjust(64, "0"); hal = None
    for a in range(est - 1500, est + 600, 20):
        L = rpc("eth_getLogs", [{"address": FAB, "fromBlock": hex(a), "toBlock": hex(a + 19), "topics": [PCRE]}]) or []
        x = [l for l in L if tok in l["topics"]]
        if x: hal = x[0]; break
    if not hal: out.append((r["contrato"], "no_hallado")); continue
    tx = rpc("eth_getTransactionByHash", [hal["transactionHash"]])
    g = "7777" if r["contrato"].lower().endswith("7777") else "otro"
    cnt[(g, tx["to"])] += 1
    out.append((g, r["contrato"], r["t_senal_utc"], tx["from"], tx["to"], tx["input"][:10], r["s6_motivo"]))
    print(*out[-1], flush=True)
print("\nRESUMEN (grupo, contrato destino de la tx que creó el par): n")
for k, v in cnt.most_common(): print(*k, v)
