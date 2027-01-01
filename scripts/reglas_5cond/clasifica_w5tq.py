# Clasifica con filtro_rug (mismo código, conteo causal) los tokens W5/TRANQUILOS leídos en cadena (w5tq_cadena_*).
# Uso (desde una copia del árbol del repo): python3 clasifica_w5tq.py <salida.tsv>
import sys, os, json, csv
sys.path.insert(0, "scripts")
import filtro_rug_hist as H
S = H.senales()
Q = H.Q
for cad in ("bsc", "robinhood"):
    base = Q + f"w5tq_cadena_{cad}"
    if not os.path.exists(base + ".jsonl"): print("falta", base); continue
    meta = {r["token"].lower(): r for r in csv.DictReader(open(base + ".tsv"), delimiter="\t")}
    vistos = set()
    for l in open(base + ".jsonl"):
        j = json.loads(l); tk = j["tok"].lower(); r = meta.get(tk)
        if not r or tk in vistos: continue
        vistos.add(tk); off = H.OFF_ENTRADA[cad]
        S.append(dict(conj="W5TQ " + cad, cad=cad, t=int(float(r["t_entrada"])), tok=tk, usd=0.0,
                      compras=[w for b, k, w in j["ev"] if k == "B" and b <= off],
                      ventas=[w for b, k, w in j["ev"] if k == "S" and b <= off], regla=r["regla"], con_ventas=True))
S = H.filtrar(S)
import collections
print(collections.Counter((s["conj"], s["motivo"]) for s in S))
with open(sys.argv[1], "w") as o:
    o.write("conjunto\tregla\tt_utc\ttoken\tusd20\tmotivo_filtro\tgrupo_frac\texternos\tventas_externas_previas\n")
    for s in S:
        if not s["conj"].startswith("W5TQ"): continue
        o.write(f"{'RH W/W-R' if s['cad'] == 'robinhood' else 'BSC W/W-R'}\t{s['regla']}\t\t{s['tok']}\t0\t{s['motivo']}\t"
                f"{s.get('grupo_frac', '')}\t{s.get('externos', '')}\t{'' if s.get('venta_ext') is None else s['venta_ext']}\n")
