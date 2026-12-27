"""Sonda SOLO LECTURA: ¿qué contrato define el error 0x4713c18b? Busca el selector en el código de tokens, router, PoolManager y Permit2,
y mira liquidez del pool (extsload) para los pools de sonda_vivo.json."""
import json, sys
sys.path.insert(0, "scripts")
import rh_swap as S
from eth_abi import encode
from Crypto.Hash import keccak
def k(b): h = keccak.new(digest_bits=256); h.update(b); return h.digest()
d = json.load(open("datos/estudios/rh_bot/sonda_vivo.json"))
out = {}
for nombre, a in [("router", S.ROUTER), ("pm", S.PM), ("permit2", S.PERMIT2)]:
    c, _ = S.rpc("eth_getCode", [a, "latest"]); out[nombre] = "4713c18b" in (c or "")
vis = set()
for x in d:
    if x["token"] in vis: continue
    vis.add(x["token"])
    c, _ = S.rpc("eth_getCode", [x["token"], "latest"])
    slot = k(bytes.fromhex(x["pool"][2:]) + (6).to_bytes(32, "big"))
    liq_slot = (int.from_bytes(slot, "big") + 3).to_bytes(32, "big")
    s0, _ = S.rpc("eth_call", [{"to": S.PM, "data": "0x1e2eaeaf" + slot.hex()}, "latest"])
    lq, _ = S.rpc("eth_call", [{"to": S.PM, "data": "0x1e2eaeaf" + liq_slot.hex()}, "latest"])
    out[x["token"]] = {"sel_en_token": "4713c18b" in (c or ""), "largo": len(c or "") // 2, "estados": [y["estado"] for y in d if y["token"] == x["token"]],
                       "liq": int(lq, 16) if lq else None, "slot0": s0}
print(json.dumps(out, indent=1))
json.dump(out, open("datos/estudios/rh_bot/sonda_err.json", "w"), indent=1)
