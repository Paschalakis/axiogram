"""Ανοιχτές θέσεις short στο Χ.Α., από το δημόσιο μητρώο της Επιτροπής Κεφαλαιαγοράς.

Η Επιτροπή δημοσιεύει αρχείο .xls με τις καθαρές αρνητικές θέσεις που έχουν
γνωστοποιηθεί (άνω του ορίου δημοσιοποίησης). Εδώ το κατεβάζουμε, το διαβάζουμε
και το αντιστοιχίζουμε με τα σύμβολα του site.

Γράφει short.json:
  {"updated": ..., "asof": "2026-12-04",
   "cur": [[σύμβολο ή "", επωνυμία εκδότη, κάτοχος θέσης, ποσοστό, ημερομηνία]],
   "hist": [...]}
"""
import io
import json
import os
import re
import sys
import unicodedata
import urllib.parse
from datetime import datetime, timezone

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safe  # noqa: E402

PAGE = "http://www.hcmc.gr/el/shortselling1"
HOST = "http://www.hcmc.gr/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
OUT = "short.json"

# Όσα ονόματα δεν ταιριάζουν αυτόματα· συμπληρώνονται όποτε εμφανιστεί νέο.
OVERRIDES = {
    "ANONYMI ETAIREIA ADMIE SYMMETOCHON": "ΑΔΜΗΕ",
    "ΑΝΩΝΥΜΗ ΕΤΑΙΡΕΙΑ ΑΔΜΗΕ ΣΥΜΜΕΤΟΧΩΝ": "ΑΔΜΗΕ",
    "ΑΝΩΝΥΜΗ ΕΤΑΙΡΕΙΑ ΑΔΜΗΕ ΣΥΜΜΕ": "ΑΔΜΗΕ",
    "BALLYS INTRALOT": "BYLOT",
    "METLEN ENERGY METALS PLC": "MTLN",
    "LAMDA DEVELOPMENT": "ΛΑΜΔΑ",
    "CREDIABANK ΑΝΩΝΥΜΗ ΤΡΑΠΕΖΙΚΗ": "ΚΡΕΔΙΑ",
    "CREDIABANK": "ΚΡΕΔΙΑ",
    "AKTOR ΣΥΜ ΧΩΝ ΤΕΧΝΙΚΩΝ ΚΑΙ ΕΝΕΡΓΕΙΑΚΩΝ ΕΡΓΩΝ": "AKTR",
    "AKTOR": "AKTR",
    "ALPHA BANK": "ΑΛΦΑ",
    "ALPHA SERVICES AND": "ΑΛΦΑ",
    "TERNA ENERGY": "ΤΕΝΕΡΓ",
    "ΤΕΡΝΑ ΕΝΕΡΓΕΙΑΚΗ": "ΤΕΝΕΡΓ",
    "ΙΝΤΡΑΛΟΤ ΟΛΟΚΛΗΡΩΜΕΝΑ ΠΛΗΡΟΦΟΡΙΑΚΑ ΣΥΣΤΗΜΑΤΑ ΥΠΗΡΕΣΙΕΣ ΤΥΧΕΡΩΝ ΠΑΙΧΝΙΔΙΩΝ": "BYLOT",
    "ΙΝΤΡΑΛΟΤ": "BYLOT",
}

STOP = re.compile(r"\b(Α\.?Ε\.?Ε?|ΑΕ|S\.?A\.?|PLC|LTD|HOLDINGS?|ΣΥΜΜΕΤΟΧΩΝ|ΑΝΩΝΥΜ\w*|"
                  r"ΕΤΑΙΡ\w*|ΟΜΙΛΟΣ|GROUP|ΤΡΑΠΕΖΙΚΗ|ΒΙΟΜΗΧΑΝ\w*|ΕΜΠΟΡΙΚ\w*)\b", re.I)


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "").upper())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.replace("’", "").replace("'", "").replace("΄", "")
    s = re.sub(r"[^A-ZΑ-Ω0-9 ]+", " ", s)
    return " ".join(s.split())


def key(s):
    return " ".join(STOP.sub(" ", norm(s)).split())


def load_symbols():
    """σύμβολο → σύνολο από κλειδιά ονομάτων"""
    out = {}
    try:
        with open("data.json", encoding="utf-8") as f:
            for st in json.load(f).get("stocks", []):
                if st.get("sym"):
                    out.setdefault(st["sym"], set()).add(key(st.get("name") or st["sym"]))
    except Exception:
        pass
    try:
        with open("screener.json", encoding="utf-8") as f:
            j = json.load(f)
            cols = j.get("cols") or []
            ik, ino = cols.index("k"), cols.index("n")
            for row in j.get("gr", []):
                if row[ik]:
                    out.setdefault(row[ik], set()).add(key(row[ino]))
    except Exception:
        pass
    return out


def match(issuer, syms):
    k = key(issuer)
    if not k:
        return ""
    if k in OVERRIDES:
        return OVERRIDES[k]
    for ok, ov in OVERRIDES.items():
        if k.startswith(ok) or ok.startswith(k):
            return ov
    for sym, keys in syms.items():
        if k in keys:
            return sym
    # Μερική ταύτιση: το ένα όνομα αρχίζει με το άλλο (π.χ. κομμένα ονόματα στο αρχείο)
    best, blen = "", 0
    for sym, keys in syms.items():
        for kk in keys:
            if not kk or len(kk) < 5:
                continue
            if (k.startswith(kk) or kk.startswith(k)) and len(kk) > blen:
                best, blen = sym, len(kk)
    return best


def find_file(html):
    cands = re.findall(r'href="([^"]*short_positions[^"]*\.xlsx?)"', html, re.I)
    if not cands:
        return ""
    cands.sort(key=lambda u: re.sub(r"\D", "", u.split("/")[-1])[:8], reverse=True)
    u = urllib.parse.urljoin(HOST, cands[0].replace("&amp;", "&"))
    return urllib.parse.quote(u, safe=":/?&=%")


def sheet_rows(sh, kind):
    """Βρίσκει τη γραμμή τίτλων και επιστρέφει τις εγγραφές από κάτω."""
    hdr = -1
    for r in range(min(25, sh.nrows)):
        vals = [str(sh.cell_value(r, c)).upper() for c in range(sh.ncols)]
        if any("POSITION HOLDER" in v for v in vals):
            hdr = r
            break
    if hdr < 0:
        return []
    cols = [str(sh.cell_value(hdr, c)).upper().replace("\n", " ") for c in range(sh.ncols)]

    def col(*words):
        for i, c in enumerate(cols):
            if all(w in c for w in words):
                return i
        return -1

    ih, ii, ip, idt = col("POSITION", "HOLDER"), col("ISSUER"), col("NET", "SHORT"), col("POSITION", "DATE")
    if min(ih, ii, ip) < 0:
        return []
    out = []
    for r in range(hdr + 1, sh.nrows):
        holder = str(sh.cell_value(r, ih)).strip()
        issuer = str(sh.cell_value(r, ii)).strip()
        if not holder or not issuer:
            continue
        try:
            pct = round(float(str(sh.cell_value(r, ip)).replace(",", ".")), 4)
        except Exception:
            continue
        d = str(sh.cell_value(r, idt)).strip() if idt >= 0 else ""
        m = re.search(r"(\d{4})\D(\d{1,2})\D(\d{1,2})", d)
        d = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else d[:10]
        out.append([issuer, holder, pct, d])
    return out


def main():
    try:
        r = requests.get(PAGE, headers=UA, timeout=60)
        html = r.text
    except Exception as e:
        print("δεν άνοιξε η σελίδα:", e, file=sys.stderr)
        return 1
    url = find_file(html)
    if not url:
        print("δεν βρέθηκε το αρχείο στη σελίδα", file=sys.stderr)
        return 1
    print("αρχείο:", url)
    asof = ""
    m = re.search(r"(\d{4})[_-](\d{2})[_-](\d{2})", url.split("/")[-1])
    if m:
        asof = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

    raw = requests.get(url, headers=UA, timeout=90).content
    print("μέγεθος:", len(raw), "bytes · ημερομηνία αρχείου:", asof or "άγνωστη")

    rows_cur, rows_hist = [], []
    try:
        import xlrd
        bk = xlrd.open_workbook(file_contents=raw)
        for i in range(bk.nsheets):
            sh = bk.sheet_by_index(i)
            rows = sheet_rows(sh, i)
            print("  φύλλο", i, repr(sh.name)[:40], "·", len(rows), "εγγραφές")
            (rows_cur if i == 0 else rows_hist).extend(rows)
    except Exception as e:
        print("δεν διαβάστηκε το αρχείο:", e, file=sys.stderr)
        return 1

    if not rows_cur and not rows_hist:
        print("κανένα στοιχείο στο αρχείο", file=sys.stderr)
        return 1

    syms = load_symbols()
    unknown = set()

    def tag(rows):
        out = []
        for issuer, holder, pct, d in rows:
            sym = match(issuer, syms)
            if not sym:
                unknown.add(issuer)
            out.append([sym, issuer, holder, pct, d])
        return out

    cur = sorted(tag(rows_cur), key=lambda x: -x[3])
    hist = sorted(tag(rows_hist), key=lambda x: (x[4] or ""), reverse=True)[:800]

    old = safe.read_json(OUT, {}) or {}
    if old.get("cur") and len(cur) < len(old["cur"]) * 0.5 and len(old["cur"]) > 4:
        print("πολύ λιγότερες θέσεις από πριν· δεν γράφω", file=sys.stderr)
        return 1

    safe.write_json(OUT, {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                          "asof": asof, "src": "Επιτροπή Κεφαλαιαγοράς", "url": PAGE,
                          "cur": cur, "hist": hist})
    print("τρέχουσες θέσεις:", len(cur), "· ιστορικό:", len(hist))
    if unknown:
        print("χωρίς αντιστοίχιση:", sorted(unknown)[:12])
    return 0


if __name__ == "__main__":
    sys.exit(main())
