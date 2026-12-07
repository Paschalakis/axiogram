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
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}


def sig(v):
    return round(v, 2)


def fetch_stooq():
    """Το Stooq δίνει όλο το ιστορικό σε CSV, χωρίς cookies και κλειδιά."""
    r = requests.get("https://stooq.com/q/d/l/", params={"s": "^ath", "i": "d"},
                     headers=UA, timeout=40)
    print("stooq:", r.status_code, len(r.content), repr(r.text[:60]))
    if r.status_code != 200 or "Date,Open" not in r.text[:200]:
        return None
    days, vals = [], []
    for line in r.text.splitlines()[1:]:
        p = line.split(",")
        if len(p) < 5:
            continue
        try:
            d = datetime.strptime(p[0], "%Y-%m-%d").date()
            v = float(p[4])
        except Exception:
            continue
        if v > 0:
            days.append(d)
            vals.append(sig(v))
    return (days, vals) if len(days) > 200 else None


SESS = requests.Session()
SESS.headers.update(UA)


def warm():
    """Μια κλήση-μάρτυρας: αν περάσει, η σύνδεση με το Yahoo είναι καθαρή."""
    try:
        r = SESS.get("https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC",
                     params={"range": "5d", "interval": "1d"}, timeout=30)
        print("έλεγχος Yahoo (^GSPC):", r.status_code)
        return r.status_code == 200
    except Exception as e:
        print("έλεγχος Yahoo απέτυχε:", e)
        return False


def fetch(sym, crumb=""):
    r = SESS.get("https://query1.finance.yahoo.com/v8/finance/chart/" + sym,
                 params={"period1": 0, "period2": int(time.time()) + 86400,
                         "interval": "1d", "events": "split"}, timeout=30)
    print("yahoo", sym + ":", r.status_code, repr(r.text[:80]))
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
    warm()
    for sym in [] if got else CAND:
        for attempt in range(3):
            try:
                got = fetch(sym)
            except Exception as e:
                print("σφάλμα", sym, e)
                got = None
            if got:
                break
            time.sleep(5 * (attempt + 1))
        if got:
            print("βρέθηκε ως", sym, "·", len(got[0]), "ημέρες,",
                  got[0][0].isoformat(), "→", got[0][-1].isoformat())
            break
        time.sleep(1)
    if not got:
        try:
            got = fetch_stooq()
        except Exception as e:
            print("σφάλμα stooq", e)
        if got:
            print("βρέθηκε στο stooq ·", len(got[0]), "ημέρες")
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
