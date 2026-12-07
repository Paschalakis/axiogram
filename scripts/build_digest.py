"""Ημερήσιο δελτίο: «Το Χ.Α. σήμερα», παραγόμενο από τα ίδια τα δεδομένα.

Τρέχει μετά το κλείσιμο. Γράφει /deltio/<ημερομηνία>/index.html, ανανεώνει τη
/deltio/ (τελευταίο δελτίο + αρχείο) και το /deltio/rss.xml.
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_pages import (D, SITE, CSS, esc, num, money, gdate, slug, load,
                         write_if_changed, SEC_EL)  # noqa: E402

OUT = os.path.join(D, "deltio")
MONTHS = ["Ιανουαρίου", "Φεβρουαρίου", "Μαρτίου", "Απριλίου", "Μαΐου", "Ιουνίου",
          "Ιουλίου", "Αυγούστου", "Σεπτεμβρίου", "Οκτωβρίου", "Νοεμβρίου", "Δεκεμβρίου"]
WDAYS = ["Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη", "Παρασκευή", "Σάββατο", "Κυριακή"]


def gr_long(d):
    return f"{WDAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]} {d.year}"


def pct(v, dec=2):
    if v is None:
        return "—"
    return ("+" if v > 0 else "") + num(v, dec) + "%"


def cls(v):
    return "up" if (v or 0) > 0 else "dn" if (v or 0) < 0 else ""


def athens_today(data):
    s = (data.get("updated") or "")[:10]
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception:
        return datetime.now(timezone(timedelta(hours=2))).date()


def collect(data, hist, ext, scr):
    stocks = [s for s in data.get("stocks", []) if s.get("sym")]
    traded = [s for s in stocks if (s.get("vol") or 0) > 0]
    up = [s for s in traded if (s.get("chg") or 0) > 0]
    dn = [s for s in traded if (s.get("chg") or 0) < 0]
    flat = [s for s in traded if (s.get("chg") or 0) == 0]

    # ρευστές μετοχές: τζίρος πάνω από 20.000 €, ώστε να μη βγαίνουν «πρωταθλητές»
    # μετοχές με δύο κομμάτια συναλλαγών
    def tv(s):
        return (s.get("price") or 0) * (s.get("vol") or 0)

    liquid = [s for s in traded if tv(s) >= 20000]
    gain = sorted(liquid, key=lambda s: -(s.get("chg") or 0))[:5]
    lose = sorted(liquid, key=lambda s: (s.get("chg") or 0))[:5]
    busy = sorted(traded, key=lambda s: -tv(s))[:5]

    # υψηλά/χαμηλά 52 εβδομάδων
    hi, lo = [], []
    for s in traded:
        e = ext.get(s["sym"]) or {}
        p = s.get("price") or 0
        if e.get("h52") and p >= e["h52"] * 0.999:
            hi.append(s)
        if e.get("l52") and p <= e["l52"] * 1.001:
            lo.append(s)

    # δείκτης: πορεία εβδομάδας και μήνα από το ιστορικό
    idx = data.get("index") or {}
    days = hist.get("days") or []
    gd = (hist.get("px") or {}).get("__GD__") or []

    # επερχόμενες αποκοπές μερίσματος
    today = athens_today(data)
    soon = []
    for sym, e in (ext or {}).items():
        d = e.get("exd")
        if not d:
            continue
        try:
            dd = datetime.strptime(d[:10], "%Y-%m-%d").date()
        except Exception:
            continue
        if today <= dd <= today + timedelta(days=10):
            nm = next((x.get("name") for x in stocks if x["sym"] == sym), sym)
            amt = (e.get("divs") or [[None, None]])[0][1] if e.get("divs") else None
            soon.append((dd, sym, nm, e.get("dy"), amt))
    soon.sort()

    return dict(stocks=stocks, traded=traded, up=up, dn=dn, flat=flat,
                gain=gain, lose=lose, busy=busy, hi=hi, lo=lo, idx=idx, soon=soon,
                today=today, days=days, gd=gd)


def row_list(items, extra=None):
    h = ["<table><tbody>"]
    for s in items:
        nm = esc(s.get("name") or s["sym"])
        h.append(f'<tr><td><a href="../../metoxes/{slug(s["sym"])}/">{nm}</a> '
                 f'<span class="sy">{esc(s["sym"])}</span></td>'
                 f'<td>{num(s.get("price"), 4 if (s.get("price") or 1) < 1 else 2)} €</td>'
                 f'<td class="{cls(s.get("chg"))}">{pct(s.get("chg"))}</td>'
                 + (f"<td>{extra(s)}</td>" if extra else "") + "</tr>")
    h.append("</tbody></table>")
    return "\n".join(h)


def digest_html(c, data, archive):
    d = c["today"]
    idx = c["idx"]
    ip = idx.get("pct")
    title = f"Το Χ.Α. σήμερα, {gr_long(d)} — Γενικός Δείκτης {pct(ip)}"
    nup, ndn = len(c["up"]), len(c["dn"])
    lead = (f"Ο Γενικός Δείκτης έκλεισε στις {num(idx.get('value'), 2)} μονάδες, "
            f"{'ανεβασμένος' if (ip or 0) > 0 else 'χαμηλότερα' if (ip or 0) < 0 else 'αμετάβλητος'} "
            f"κατά {num(abs(ip or 0), 2)}%, με τζίρο {money(idx.get('turnover'))}. "
            f"Από τις {len(c['traded'])} μετοχές που άλλαξαν χέρια, "
            f"{nup} έκλεισαν ανοδικά και {ndn} πτωτικά.")
    desc = re.sub(r"\s+", " ", lead)[:300]

    h = []
    a = h.append
    a('<!doctype html>\n<html lang="el">\n<head>\n<meta charset="utf-8">')
    a('<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">')
    a(f"<title>{esc(title)} | Axiogram</title>")
    a(f'<meta name="description" content="{esc(desc)}">')
    a(f'<link rel="canonical" href="{SITE}/deltio/{d.isoformat()}/">')
    a('<meta name="theme-color" content="#1a1a35">')
    a('<link rel="icon" type="image/png" sizes="32x32" href="../../icons/favicon-32.png">')
    a(f'<meta property="og:title" content="{esc(title)}">')
    a(f'<meta property="og:description" content="{esc(desc)}">')
    a('<meta property="og:type" content="article">')
    a(f'<link rel="alternate" type="application/rss+xml" title="Ημερήσιο δελτίο Axiogram" href="{SITE}/deltio/rss.xml">')
    a('<link rel="stylesheet" href="../d.css">')
    a("</head>\n<body>\n<div class=\"wrap\">")
    a('<div class="top"><a class="brand" href="../../"><span class="dot"></span>Axiogram</a>'
      '<a href="../">Όλα τα δελτία</a></div>')
    a(f"<h1>Το Χ.Α. {gr_long(d)}</h1>")
    a('<div class="live">'
      f'<span class="px">{num(idx.get("value"), 2)}</span>'
      f'<span class="ch {cls(ip)}">{pct(ip)}</span>'
      f'<span class="as">Γενικός Δείκτης · τζίρος {money(idx.get("turnover"))}'
      + (f' · μεταβολή {num(idx.get("chg"), 2)} μονάδες' if idx.get("chg") is not None else "") + "</span></div>")
    a(f"<p>{lead}</p>")

    a("<h2>Μεγαλύτερα κέρδη</h2>")
    a(row_list(c["gain"]))
    a("<h2>Μεγαλύτερες απώλειες</h2>")
    a(row_list(c["lose"]))
    a("<h2>Μεγαλύτερος τζίρος</h2>")
    a(row_list(c["busy"], extra=lambda s: money((s.get("price") or 0) * (s.get("vol") or 0))))

    if c["hi"] or c["lo"]:
        a("<h2>Στα άκρα του δωδεκαμήνου</h2>")
        if c["hi"]:
            a("<p><strong>Σε υψηλό 52 εβδομάδων:</strong> " + ", ".join(
                f'<a href="../../metoxes/{slug(s["sym"])}/">{esc(s.get("name") or s["sym"])}</a>' for s in c["hi"][:12]) + ".</p>")
        if c["lo"]:
            a("<p><strong>Σε χαμηλό 52 εβδομάδων:</strong> " + ", ".join(
                f'<a href="../../metoxes/{slug(s["sym"])}/">{esc(s.get("name") or s["sym"])}</a>' for s in c["lo"][:12]) + ".</p>")

    if c["soon"]:
        a("<h2>Αποκοπές μερίσματος τις επόμενες μέρες</h2>")
        a("<table><thead><tr><th>Ημερομηνία</th><th>Μετοχή</th><th>Μέρισμα</th></tr></thead><tbody>")
        for dd, sym, nm, dy, amt in c["soon"][:10]:
            a(f'<tr><td>{gdate(dd.isoformat())}</td>'
              f'<td><a href="../../metoxes/{slug(sym)}/">{esc(nm)}</a></td>'
              f'<td>{(num(amt, 4) + " €") if amt else "—"}</td></tr>')
        a("</tbody></table>")

    a('<p style="margin-top:24px"><a class="go" href="../../">Δες τη ζωντανή αγορά και το χαρτοφυλάκιό σου</a></p>')

    if archive:
        a("<h2>Προηγούμενα δελτία</h2><div class=\"rel\">")
        for x in archive[:14]:
            if x != d.isoformat():
                a(f'<a href="../{x}/">{gdate(x)}</a>')
        a("</div>")

    a("<footer><p>Παράγεται αυτόματα από τα δεδομένα του Axiogram μετά το κλείσιμο της συνεδρίασης. "
      "Πηγές: capital.gr (τιμές), euro2day.gr (κεφαλαιοποιήσεις).</p>"
      "<p>Οι τιμές έχουν καθυστέρηση έως 15 λεπτά και δίνονται μόνο για ενημέρωση. "
      "Δεν αποτελούν επενδυτική συμβουλή ούτε πρόταση αγοράς ή πώλησης.</p></footer></div>\n</body>\n</html>\n")
    return "\n".join(h), title, desc


def index_html(archive, latest_title):
    h = []
    a = h.append
    a('<!doctype html>\n<html lang="el">\n<head>\n<meta charset="utf-8">')
    a('<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">')
    a("<title>Ημερήσιο δελτίο Χρηματιστηρίου Αθηνών | Axiogram</title>")
    a('<meta name="description" content="Τι έκανε το Χ.Α. κάθε μέρα: Γενικός Δείκτης, τζίρος, '
      'μεγαλύτερα κέρδη και απώλειες, αποκοπές μερισμάτων. Αυτόματο δελτίο μετά το κλείσιμο.">')
    a(f'<link rel="canonical" href="{SITE}/deltio/">')
    a('<meta name="theme-color" content="#1a1a35">')
    a('<link rel="icon" type="image/png" sizes="32x32" href="../icons/favicon-32.png">')
    a(f'<link rel="alternate" type="application/rss+xml" title="Ημερήσιο δελτίο Axiogram" href="{SITE}/deltio/rss.xml">')
    a('<link rel="stylesheet" href="d.css">')
    a('</head>\n<body>\n<div class="wrap">')
    a('<div class="top"><a class="brand" href="../"><span class="dot"></span>Axiogram</a>'
      '<a href="rss.xml">RSS</a></div>')
    a("<h1>Ημερήσιο δελτίο</h1>")
    a("<p>Κάθε μέρα μετά το κλείσιμο, τι έκανε το Χρηματιστήριο Αθηνών σε λίγες γραμμές: "
      "Γενικός Δείκτης, τζίρος, πόσες μετοχές ανέβηκαν και πόσες έπεσαν, τα μεγαλύτερα κέρδη "
      "και οι μεγαλύτερες απώλειες, και οι αποκοπές μερισμάτων που έρχονται. "
      "Παράγεται αυτόματα από τα δεδομένα, χωρίς σχόλια και χωρίς προβλέψεις.</p>")
    if archive:
        a(f'<p><a class="go" href="{archive[0]}/">{esc(latest_title)}</a></p>')
    a("<h2>Αρχείο</h2><div class=\"rel\">")
    for x in archive:
        a(f'<a href="{x}/">{gdate(x)}</a>')
    a("</div>")
    a("<footer><p>Οι τιμές έχουν καθυστέρηση έως 15 λεπτά και δίνονται μόνο για ενημέρωση. "
      "Δεν αποτελούν επενδυτική συμβουλή.</p></footer></div>\n</body>\n</html>\n")
    return "\n".join(h)


def rss(items):
    h = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<rss version="2.0"><channel>',
         "<title>Axiogram — ημερήσιο δελτίο Χ.Α.</title>",
         f"<link>{SITE}/deltio/</link>",
         "<description>Τι έκανε το Χρηματιστήριο Αθηνών κάθε μέρα, αυτόματα μετά το κλείσιμο.</description>",
         "<language>el</language>"]
    for day, title, desc in items[:40]:
        h.append("<item>"
                 f"<title>{esc(title)}</title>"
                 f"<link>{SITE}/deltio/{day}/</link>"
                 f"<guid isPermaLink=\"true\">{SITE}/deltio/{day}/</guid>"
                 f"<description>{esc(desc)}</description>"
                 f"<pubDate>{datetime.strptime(day, '%Y-%m-%d').strftime('%a, %d %b %Y 18:00:00 +0200')}</pubDate>"
                 "</item>")
    h.append("</channel></rss>")
    return "\n".join(h) + "\n"


DCSS = CSS + """
.sy{color:var(--mut);font-size:12.5px;margin-left:6px}
.live .px{font-size:28px}
td a{text-decoration:none}
"""


def main():
    data = load("data.json")
    if not data or not data.get("stocks"):
        print("δεν βρέθηκε data.json", file=sys.stderr)
        return 1
    hist = load("history.json", {}) or {}
    ext = (load("extras.json", {}) or {}).get("stocks", {})
    scr = load("screener.json", {}) or {}

    c = collect(data, hist, ext, scr)
    if not c["traded"]:
        print("καμία συναλλαγή σήμερα — δεν βγαίνει δελτίο")
        return 0
    day = c["today"].isoformat()

    os.makedirs(OUT, exist_ok=True)
    archive = sorted([x for x in os.listdir(OUT)
                      if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)], reverse=True)
    if day not in archive:
        archive = sorted(archive + [day], reverse=True)

    body, title, desc = digest_html(c, data, archive)
    write_if_changed(os.path.join(OUT, day, "index.html"), body)

    # τίτλοι/περιλήψεις για το RSS: κρατιούνται σε ένα μικρό αρχείο
    meta_path = os.path.join(OUT, "meta.json")
    meta = load(os.path.join("deltio", "meta.json"), {}) or {}
    meta[day] = {"t": title, "d": desc}
    for k in list(meta):
        if k not in archive:
            meta.pop(k, None)
    write_if_changed(meta_path, json.dumps(meta, ensure_ascii=False, indent=0, sort_keys=True))

    items = [(x, meta.get(x, {}).get("t", "Το Χ.Α. " + gdate(x)), meta.get(x, {}).get("d", ""))
             for x in archive]
    write_if_changed(os.path.join(OUT, "rss.xml"), rss(items))
    write_if_changed(os.path.join(OUT, "index.html"), index_html(archive, title))
    write_if_changed(os.path.join(OUT, "d.css"), DCSS)
    print("δελτίο:", day, "·", title)
    return 0


if __name__ == "__main__":
    sys.exit(main())
