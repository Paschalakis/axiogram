"""Ιστορικό του Γενικού Δείκτη, για τη σύγκριση του χαρτοφυλακίου μαζί του.

Γράφει hist/GD.json στην ίδια μορφή με τις μετοχές: d0 = πρώτη ημέρα,
dd = αποστάσεις ημερών, c = κλεισίματα.
"""
import os
import sys
import time
from datetime import datetime, timezone

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safe  # noqa: E402

CAND = ["GD.AT", "^ATG", "ATG.AT", "^GD.AT"]
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}


def sig(v):
    return round(v, 2)


def fetch(sym):
    r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/" + sym,
                     params={"period1": 0, "period2": int(time.time()) + 86400, "interval": "1d"},
                     headers=UA, timeout=30)
    res = (r.json().get("chart", {}).get("result") or [None])[0]
    if not res or not res.get("timestamp"):
        return None
    ts = res["timestamp"]
    cl = res["indicators"]["quote"][0].get("close") or []
    days, vals, last = [], [], None
    for t, v in zip(ts, cl):
        if v is None or v <= 0:
            continue
        d = datetime.fromtimestamp(t + 3 * 3600, timezone.utc).date()
        if d == last:
            vals[-1] = sig(v)
            continue
        days.append(d)
        vals.append(sig(v))
        last = d
    if len(days) < 200:
        return None
    return days, vals


def main():
    got = None
    for sym in CAND:
        try:
            got = fetch(sym)
        except Exception as e:
            print("σφάλμα", sym, e)
            got = None
        if got:
            print("βρέθηκε ως", sym, "·", len(got[0]), "ημέρες,",
                  got[0][0].isoformat(), "→", got[0][-1].isoformat())
            break
        time.sleep(1)
    if not got:
        print("δεν βρέθηκε ιστορικό Γενικού Δείκτη", file=sys.stderr)
        return 1
    days, vals = got
    old = safe.read_json("hist/GD.json", {})
    if old.get("c") and len(old["c"]) > len(vals) * 1.2:
        print("τα νέα δεδομένα είναι πολύ λιγότερα από τα προηγούμενα· δεν γράφω", file=sys.stderr)
        return 1
    dd = [(days[i] - days[i - 1]).days for i in range(1, len(days))]
    safe.write_json("hist/GD.json", {"s": "GD", "n": "Γενικός Δείκτης",
                                     "d0": days[0].isoformat(), "dd": dd, "c": vals})
    print("γράφτηκαν", len(vals), "κλεισίματα· τελευταίο", vals[-1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
