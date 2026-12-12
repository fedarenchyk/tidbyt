"""Prints pixlet args with BYN rates for USD, EUR and CNY, the change and a 30-day history.

Tries the National Bank (api.nbrb.by) first; it is often unreachable from outside Belarus,
so falls back to the daily market rates from the fawazahmed0 currency API.
The change is against the previous different rate (NBRB does not change rates on weekends).
Results are cached for an hour in the file given as the first argument, if any.
Usage: python3 fetch_rates.py [CACHE]  -> lines "usd=3.0295", "usd_d=-0.0040", "hist={...}", "src=nbrb", "date=13.12"
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.request

CURS = ["USD", "EUR", "CNY"]
DAYS = 30
CACHE_MAX_AGE = 3600


def get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 tidbyt-rates"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def nbrb():
    api = "https://api.nbrb.by/exrates/rates"
    today = {r["Cur_Abbreviation"]: r for r in get(api + "?periodicity=0")}
    day = dt.date.fromisoformat(today["USD"]["Date"][:10])
    prev = today
    for back in range(1, 6):
        prev = {r["Cur_Abbreviation"]: r for r in get(api + "?periodicity=0&ondate=%s" % (day - dt.timedelta(days=back)))}
        if any(prev[c]["Cur_OfficialRate"] != today[c]["Cur_OfficialRate"] for c in CURS):
            break
    out = {}
    for c in CURS:
        scale = today[c]["Cur_Scale"]
        now = today[c]["Cur_OfficialRate"] / scale
        was = prev[c]["Cur_OfficialRate"] / prev[c]["Cur_Scale"]
        series = get(api + "/dynamics/%d?startdate=%s&enddate=%s" % (today[c]["Cur_ID"], day - dt.timedelta(days=DAYS), day))
        hist = [round(p["Cur_OfficialRate"] / scale, 4) for p in series] or [now]
        out[c] = {"rate": now, "delta": now - was, "hist": hist}
    return out, "nbrb", day


def market():
    base = "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@%s/v1/currencies/byn.min.json"
    latest = get(base % "latest")
    day = dt.date.fromisoformat(latest["date"])
    hist = {c: [] for c in CURS}
    for back in range(DAYS, 0, -3):  # every third day is enough for a 64 px chart
        try:
            d = get(base % (day - dt.timedelta(days=back)).isoformat())
        except Exception:  # noqa: BLE001 - a missing day just leaves a gap
            continue
        for c in CURS:
            hist[c].append(round(1 / d["byn"][c.lower()], 4))
    prev = get(base % (day - dt.timedelta(days=1)).isoformat())
    out = {}
    for c in CURS:
        now = 1 / latest["byn"][c.lower()]
        was = 1 / prev["byn"][c.lower()]
        out[c] = {"rate": now, "delta": now - was, "hist": hist[c] + [round(now, 4)]}
    return out, "market", day


def fetch():
    for source in (nbrb, market):
        try:
            rates, src, day = source()
            return {"rates": rates, "src": src, "date": day.strftime("%d.%m")}
        except Exception as e:  # noqa: BLE001 - any failure means: try the next source
            print("# %s failed: %s" % (source.__name__, e))
    return None


def main():
    cache = sys.argv[1] if len(sys.argv) > 1 else None
    data = None
    if cache and os.path.exists(cache) and time.time() - os.path.getmtime(cache) < CACHE_MAX_AGE:
        with open(cache) as f:
            data = json.load(f)
        print("# from cache")
    if data is None:
        data = fetch()
        if data and cache:
            with open(cache, "w") as f:
                json.dump(data, f)
    if data is None and cache and os.path.exists(cache):
        with open(cache) as f:
            data = json.load(f)
        print("# stale cache")
    if data is None:
        return
    for c, r in data["rates"].items():
        print("%s=%.4f" % (c.lower(), r["rate"]))
        print("%s_d=%.4f" % (c.lower(), r["delta"]))
    print("hist=%s" % json.dumps({c.lower(): r["hist"] for c, r in data["rates"].items()}, separators=(",", ":")))
    print("src=%s" % data["src"])
    print("date=%s" % data["date"])


main()
