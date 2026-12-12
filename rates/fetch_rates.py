"""Prints pixlet args with BYN rates for USD, EUR and CNY and the change since the previous day.

Tries the National Bank (api.nbrb.by) first; it is often unreachable from outside Belarus,
so falls back to the daily market rates from the fawazahmed0 currency API.
The change is against the previous different rate (NBRB does not change rates on weekends).
Usage: python3 fetch_rates.py   -> lines like "usd=3.0295", "usd_d=-0.0040", "src=nbrb"
"""
import datetime as dt
import json
import urllib.request

CURS = ["USD", "EUR", "CNY"]

def get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 tidbyt-rates"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def nbrb():
    today = {r["Cur_Abbreviation"]: r for r in get("https://api.nbrb.by/exrates/rates?periodicity=0")}
    day = dt.date.fromisoformat(today["USD"]["Date"][:10])
    # weekend and Monday rates repeat Friday's: compare with the last day the rates were different
    prev = today
    for back in range(1, 6):
        prev = {r["Cur_Abbreviation"]: r for r in get("https://api.nbrb.by/exrates/rates?periodicity=0&ondate=%s" % (day - dt.timedelta(days=back)))}
        if any(prev[c]["Cur_OfficialRate"] != today[c]["Cur_OfficialRate"] for c in CURS):
            break
    out = {}
    for c in CURS:
        now = today[c]["Cur_OfficialRate"] / today[c]["Cur_Scale"]
        was = prev[c]["Cur_OfficialRate"] / prev[c]["Cur_Scale"]
        out[c] = (now, now - was)
    return out, "nbrb", day

def market():
    base = "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@%s/v1/currencies/byn.min.json"
    latest = get(base % "latest")
    day = dt.date.fromisoformat(latest["date"])
    prev = get(base % (day - dt.timedelta(days=1)).isoformat())
    out = {}
    for c in CURS:
        now = 1 / latest["byn"][c.lower()]
        was = 1 / prev["byn"][c.lower()]
        out[c] = (now, now - was)
    return out, "market", day

def main():
    for source in (nbrb, market):
        try:
            rates, src, day = source()
            break
        except Exception as e:  # noqa: BLE001 - any failure means: try the next source
            print("# %s failed: %s" % (source.__name__, e))
    else:
        return
    for c, (now, delta) in rates.items():
        print("%s=%.4f" % (c.lower(), now))
        print("%s_d=%.4f" % (c.lower(), delta))
    print("src=%s" % src)
    print("date=%s" % day.strftime("%d.%m"))

main()
