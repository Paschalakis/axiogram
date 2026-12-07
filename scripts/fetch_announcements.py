"""Ανακοινώσεις εισηγμένων από το Euronext Athens (πρώην ΑΘΕΞ).

Κρατάμε μόνο τίτλο, ημερομηνία, σύμβολο και σύνδεσμο προς την πηγή — ποτέ το
κείμενο της ανακοίνωσης. Από τους τίτλους ξεχωρίζουμε δύο κατηγορίες που δεν
τις συγκεντρώνει κανείς: τις αγορές ιδίων μετοχών και τις γνωστοποιήσεις
συναλλαγών υπόχρεων προσώπων (άρθρο 19 Καν. 596/2014).

Γράφει announcements.json:
  {"updated": ..., "a": [[ts, "ΣΥΜΒΟΛΟ", "own|insider|news", "τίτλος", "url"], ...]}
"""
import html
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safe  # noqa: E402

FEED = "https://athens.euronext.com/el/rss/issuer-announcements"
UA = {"User-Agent": "Mozilla/5.0 (compatible; AxiogramBot/1.0; +https://axiogram.eu)",
      "Accept": "application/rss+xml,application/xml;q=0.9,*/*;q=0.8"}
OUT = "announcements.json"
BASE = "https://athens.euronext.com/el/more-options/announcements/"
KEEP_DAYS = 400
MAX_ITEMS = 4000

RX_OWN = re.compile(
    r"ιδ[ίι]ων\s+μετοχ|ιδιων\s+μετοχ|own\s+shares|treasury\s+shares|"
    r"αγορ[άα]\s+μετοχ[ώω]ν\s+τη[ςσ]\s+ιδ", re.I)
RX_INS = re.compile(
    r"[άα]ρθρ(ο|ου)\s*19|596\s*/\s*2014|γνωστοπο[ίι]ηση\s+συναλλαγ|"
    r"managers?[’'`\s]*\s*transactions|υπ[όο]χρε", re.I)


def txt(x):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", x or "")).split())


def tag(item, name):
    m = re.search(r"<" + name + r"[^>]*>(.*?)</" + name + ">", item, re.S)
    return txt(m.group(1)) if m else ""


def kind(title):
    if RX_OWN.search(title):
        return "own"
    if RX_INS.search(title):
        return "insider"
    return "news"


def parse(body):
    out = []
    for it in re.findall(r"<item>(.*?)</item>", body, re.S):
        title = tag(it, "title")
        link = tag(it, "link")
        if not title or not link:
            continue
        sym = tag(it, "hlxcd:company-ticker-symbol")
        when = tag(it, "pubDate")
        ts = None
        for f in ("%Y-%m-%dT%H:%M:%SZ", "%a, %d %b %Y %H:%M:%S %z"):
            try:
                d = datetime.strptime(when, f)
                ts = int(d.replace(tzinfo=d.tzinfo or timezone.utc).timestamp())
                break
            except Exception:
                pass
        if ts is None:
            continue
        short = link[len(BASE):] if link.startswith(BASE) else link
        out.append([ts, sym, kind(title), title[:150], short])
    return out


def get(url, params=None):
    for attempt in range(3):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=40)
            if r.status_code == 200 and "<item>" in r.text:
                return r.text
            print("απάντηση", r.status_code, "μέγεθος", len(r.content))
        except Exception as e:
            print("σφάλμα", e)
        time.sleep(4 * (attempt + 1))
    return ""


def main():
    back = int(sys.argv[1]) if len(sys.argv) > 1 else 0   # πόσες σελίδες πίσω
    old = safe.read_json(OUT, {}) or {}
    items = {}
    for a in old.get("a", []):
        if a[4].startswith(BASE):          # παλιά μορφή με πλήρες URL
            a = a[:4] + [a[4][len(BASE):]]
        items[a[4]] = a

    body = get(FEED)
    if not body:
        print("δεν ήρθε το feed", file=sys.stderr)
        return 1
    fresh = parse(body)
    print("νέα από το feed:", len(fresh))
    for a in fresh:
        items[a[4]] = a

    # Πρώτη φορά ή με όρισμα: γυρνάμε πίσω στον χρόνο με την παράμετρο date.
    if back:
        cur = min(a[0] for a in fresh) if fresh else int(time.time())
        for i in range(back):
            when = datetime.fromtimestamp(cur - 1, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            b = get(FEED, {"date": when})
            if not b:
                break
            page = parse(b)
            if not page:
                break
            for a in page:
                items[a[4]] = a
            nxt = min(a[0] for a in page)
            if nxt >= cur:
                break
            cur = nxt
            print("  πίσω ως", datetime.fromtimestamp(cur, timezone.utc).date(), "· σύνολο", len(items))
            time.sleep(1.2)

    cutoff = int(time.time()) - KEEP_DAYS * 86400
    all_items = sorted([a for a in items.values() if a[0] >= cutoff], key=lambda a: -a[0])[:MAX_ITEMS]
    if len(all_items) < len(old.get("a", [])) * 0.8 and old.get("a"):
        print("τα νέα δεδομένα είναι πολύ λιγότερα από τα προηγούμενα· δεν γράφω", file=sys.stderr)
        return 1

    n_own = sum(1 for a in all_items if a[2] == "own")
    n_ins = sum(1 for a in all_items if a[2] == "insider")
    safe.write_json(OUT, {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                          "src": "Euronext Athens", "base": BASE, "a": all_items})
    print("σύνολο:", len(all_items), "· ίδιες μετοχές:", n_own, "· υπόχρεα πρόσωπα:", n_ins)
    if all_items:
        print("παλαιότερη:", datetime.fromtimestamp(all_items[-1][0], timezone.utc).date())
    return 0


if __name__ == "__main__":
    sys.exit(main())
