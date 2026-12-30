"""30-dic: ¿por qué 5 tokens 7777 de RH no dejan vender al bot y 62 sí? Compara bytecode (hash, tamaño, selectores PUSH4)
y trae el código verificado del explorador si existe. Solo lectura. Salida: datos/estudios/fran23/rh_codigo_7777.txt"""
import json, csv, hashlib, urllib.request, collections
RPC = "https://rpc.mainnet.chain.robinhood.com"
def rpc(m, p):
    q = urllib.request.Request(RPC, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
    return json.load(urllib.request.urlopen(q, timeout=60)).get("result")
def sels(c):
    b = bytes.fromhex(c[2:]); s = set(); i = 0
    while i < len(b):
        op = b[i]
        if op == 0x63: s.add(b[i + 1:i + 5].hex())
        i += 1 + (op - 0x5f if 0x60 <= op <= 0x7f else 0)
    return s
R = [f for f in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t") if f.get("bot_sim") in ("ok", "venta_falla") and f["contrato"].lower().endswith("7777")]
out = []; S = {}; G = collections.defaultdict(list)
for f in R:
    c = rpc("eth_getCode", [f["contrato"], "latest"]) or "0x"
    h = hashlib.sha256(c.encode()).hexdigest()[:10]; S[f["contrato"]] = sels(c); G[(f["bot_sim"], h, len(c) // 2)].append(f["contrato"])
out.append("grupos (resultado bot, hash código, bytes): n")
for k, v in sorted(G.items(), key=lambda x: -len(x[1])): out.append(f"  {k}: {len(v)}  ej {v[0]}")
F = [f["contrato"] for f in R if f["bot_sim"] == "venta_falla"]; O = [f["contrato"] for f in R if f["bot_sim"] == "ok"]
if F and O:
    sf = set.intersection(*[S[x] for x in F]); so = set.union(*[S[x] for x in O])
    out.append(f"selectores en TODAS las falla y en NINGUNA ok: {sorted(sf - so)}")
    out.append(f"selectores en todas las ok y en ninguna falla: {sorted(set.intersection(*[S[x] for x in O]) - set.union(*[S[x] for x in F]))}")
for x in F[:5] + O[:2]:
    for base in ("https://explorer.mainnet.chain.robinhood.com", "https://robinhood.blockscout.com"):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(f"{base}/api/v2/smart-contracts/{x}", headers={"User-Agent": "desk-estudio"}), timeout=30))
            src = j.get("source_code") or ""
            out.append(f"{x} ({'falla' if x in F else 'ok'}) verificado={j.get('is_verified')} nombre={j.get('name')} lineas={src.count(chr(10))}")
            if src:
                open(f"datos/estudios/fran23/rh7777_{x[:10]}.sol", "w").write(src)
            break
        except Exception as e:
            out.append(f"{x} {base} sin dato: {str(e)[:80]}")
open("datos/estudios/fran23/rh_codigo_7777.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
