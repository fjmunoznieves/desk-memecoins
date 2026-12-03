"""Foto de DexScreener Metas en cada escaneo (3-dic, Fran OK). Gratis, solo lectura, solo guarda datos (no es regla).
Una fila por categoría: hora, slug, nombre, tokens, mc, liq, volumen y cambio de mc 5m/1h/6h/24h.
Nunca tumba el escaneo."""
import csv, json, os, sys, time, urllib.request
OUT = "datos/metas_dexscreener.tsv"
CAMPOS = ["ts", "hora_utc", "slug", "nombre", "tokens", "mc", "liq", "vol", "m5", "h1", "h6", "h24"]
try:
    req = urllib.request.Request("https://api.dexscreener.com/metas/trending/v1", headers={"User-Agent": "desk/1.0"})
    d = json.load(urllib.request.urlopen(req, timeout=20))
    ts = int(time.time()); hora = time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts))
    nuevo = not os.path.exists(OUT)
    with open(OUT, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, delimiter="\t", lineterminator="\n")
        if nuevo: w.writeheader()
        for m in d:
            c = m.get("marketCapChange") or {}
            w.writerow(dict(ts=ts, hora_utc=hora, slug=m.get("slug"), nombre=m.get("name"), tokens=m.get("tokenCount"),
                            mc=round(m.get("marketCap") or 0), liq=round(m.get("liquidity") or 0), vol=round(m.get("volume") or 0),
                            **{k: round(c.get(k) or 0, 2) for k in ("m5", "h1", "h6", "h24")}))
    top = sorted(d, key=lambda m: -((m.get("marketCapChange") or {}).get("h24") or 0))[:5]
    print("METAS", hora, len(d), "categorías; top 24h:", ", ".join(f"{m['name']} {(m.get('marketCapChange') or {}).get('h24', 0):+.1f}%" for m in top))
except Exception as e:
    print("METAS error", e, file=sys.stderr)
