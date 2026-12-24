import json, time, urllib.request, urllib.error
GT = "https://api.geckoterminal.com/api/v2"
def gt(path):
    for i in range(8):
        try:
            q = urllib.request.Request(GT + path, headers={"User-Agent": "desk-estudio", "Accept": "application/json"})
            r = json.load(urllib.request.urlopen(q, timeout=40)); time.sleep(2.1); return r
        except urllib.error.HTTPError as e:
            if e.code == 404: time.sleep(2.1); return None
            time.sleep(15 * (i + 1))
        except Exception: time.sleep(5 * (i + 1))
    return None
def velas_hora(red, pool, t0, horas=168):
    """velas de 1 h desde t0 hasta t0+horas (USD, token base): [[ts, o, h, l, c, vol], ...]"""
    r = gt(f"/networks/{red}/pools/{pool}/ohlcv/hour?aggregate=1&limit={horas}&currency=usd&token=base&before_timestamp={t0 + horas * 3600}")
    if not r: return None
    v = r.get("data", {}).get("attributes", {}).get("ohlcv_list") or []
    return sorted([x for x in v if x[0] >= t0 - 3600])
