"""Ανιχνευτής πηγών: τι δίνει κάθε site και αν επιτρέπεται η άντληση.

Τρέχει μόνο χειροκίνητα, από το workflow «probe». Δεν γράφει τίποτα στο repo,
απλώς τυπώνει ό,τι βρει στα logs.
"""
import re
import sys
import urllib.request
import urllib.error

UA = "Mozilla/5.0 (compatible; AxiogramBot/1.0; +https://axiogram.eu)"


def get(url, limit=400000):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml,application/atom+xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "el-GR,el;q=0.9,en;q=0.8",
    })
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            raw = r.read(limit)
            return r.status, r.headers.get("Content-Type", ""), r.geturl(), raw
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", "") if e.headers else "", url, b""
    except Exception as e:
        return 0, "err:" + e.__class__.__name__ + ":" + str(e)[:120], url, b""


def text(raw):
    for enc in ("utf-8", "windows-1253", "iso-8859-7"):
        try:
            return raw.decode(enc)
        except Exception:
            pass
    return raw.decode("utf-8", "replace")


def head(url, note=""):
    st, ct, final, raw = get(url)
    print("\n" + "=" * 78)
    print("URL   :", url, ("  <<" + note if note else ""))
    print("status:", st, "| type:", ct[:60], "| bytes:", len(raw))
    if final != url:
        print("final :", final)
    return st, ct, final, text(raw) if raw else ""


def links(html, pat, cap=40):
    out, seen = [], set()
    for m in re.finditer(r'(?:href|src)\s*=\s*["\']([^"\']+)["\']', html, re.I):
        u = m.group(1)
        if re.search(pat, u, re.I) and u not in seen:
            seen.add(u)
            out.append(u)
            if len(out) >= cap:
                break
    return out


def feed_links(html):
    out = []
    for m in re.finditer(r'<link[^>]+>', html, re.I):
        tag = m.group(0)
        if re.search(r'atom\+xml|rss\+xml', tag, re.I):
            out.append(" ".join(tag.split()))
    return out


def titles(html, cap=12):
    out = []
    for m in re.finditer(r'<(h[1-4]|td|a)[^>]*>(.{3,140}?)</\1>', html, re.I | re.S):
        t = re.sub(r'<[^>]+>', ' ', m.group(2))
        t = " ".join(t.split())
        if len(t) > 12 and not re.match(r'^(Skip|Main|Back|Log|Search|Menu)', t):
            out.append(t)
            if len(out) >= cap:
                break
    return out


def robots(host):
    st, ct, final, html = head(host.rstrip("/") + "/robots.txt", "robots")
    if html:
        keep = [l for l in html.splitlines() if l.strip() and not l.strip().startswith("#")]
        print("robots (πρώτες 40 γραμμές):")
        for l in keep[:40]:
            print("   ", l.strip()[:110])


# ---------------------------------------------------------------- ΑΘΕΞ / Euronext Athens
def probe_athex():
    print("\n\n##################### ΑΘΕΞ / EURONEXT ATHENS #####################")
    robots("https://www.athexgroup.gr")
    robots("https://athens.euronext.com")

    for u in ["https://www.athexgroup.gr/rss-feeds",
              "https://athens.euronext.com/en/rss",
              "https://athens.euronext.com/el/rss"]:
        st, ct, final, html = head(u, "σελίδα με τα feeds")
        if not html:
            continue
        print("link rel=alternate:", feed_links(html) or "—")
        ls = links(html, r'(rss|atom|feed)')
        print("σύνδεσμοι feed:")
        for l in ls[:25]:
            print("   ", l[:160])

    for u in ["https://athens.euronext.com/el/more-options/announcements",
              "https://athens.euronext.com/en/more-options/announcements",
              "https://www.athexgroup.gr/el/market-data/announcements"]:
        st, ct, final, html = head(u, "λίστα ανακοινώσεων")
        if not html:
            continue
        print("έχει markup λίστας:", "ναι" if re.search(r'<t(able|body)', html, re.I) else "όχι (ίσως JS)")
        print("δείγμα τίτλων:")
        for t in titles(html):
            print("   -", t[:120])
        print("σύνδεσμοι ανακοινώσεων:")
        for l in links(html, r'announcement|anakoinos|/el/.*/\d{4,}', 12):
            print("   ", l[:150])
        for kw, lab in [(r'ιδίων μετοχών|own shares', "ΙΔΙΕΣ ΜΕΤΟΧΕΣ"),
                        (r'υπόχρεων|managers.?\s*transactions|art(icle)?\.?\s*19', "ΥΠΟΧΡΕΑ ΠΡΟΣΩΠΑ")]:
            print(lab, "στη σελίδα:", "ΝΑΙ" if re.search(kw, html, re.I) else "όχι")


# ---------------------------------------------------------------- Επιτροπή Κεφαλαιαγοράς
def probe_hcmc():
    print("\n\n##################### ΕΠΙΤΡΟΠΗ ΚΕΦΑΛΑΙΑΓΟΡΑΣ #####################")
    robots("https://www.hcmc.gr")
    for u in ["https://www.hcmc.gr/el_GR/web/portal/home",
              "https://www.hcmc.gr/",
              "https://www.hcmc.gr/en_US/web/portal/home"]:
        st, ct, final, html = head(u, "αρχική")
        if not html:
            continue
        pat = r'short|αρνητικ|arnitik|net.?short|ssr'
        ls = links(html, pat, 30)
        print("υποψήφιοι σύνδεσμοι για short:")
        for l in ls:
            print("   ", l[:170])
        if ls:
            break
    # αρχεία που συνήθως δημοσιεύονται
    for u in ["https://www.hcmc.gr/el_GR/web/portal/shortselling",
              "https://www.hcmc.gr/el_GR/web/portal/netshortpositions"]:
        head(u, "πιθανή σελίδα short")


def probe_feeds():
    print("\n\n##################### RSS FEEDS #####################")
    base = "https://athens.euronext.com/el/rss/"
    for f in ["issuer-announcements", "corporate-actions", "full-feed", "financial-data"]:
        st, ct, final, body = head(base + f, "feed")
        if not body:
            continue
        print("πρώτα 1200 chars:")
        print(body[:1200])
        items = re.findall(r"<item>(.*?)</item>", body, re.S) or re.findall(r"<entry>(.*?)</entry>", body, re.S)
        print("πλήθος items:", len(items))
        for it in items[:6]:
            def tag(n):
                m = re.search(r"<" + n + r"[^>]*>(.*?)</" + n + ">", it, re.S)
                return " ".join(re.sub(r"<[^>]+>", " ", m.group(1)).split())[:170] if m else ""
            print("  ----")
            for n in ("title", "link", "pubDate", "updated", "description", "category", "guid"):
                v = tag(n)
                if v:
                    print("   ", n, ":", v)
        for kw, lab in [(r"ιδίων μετοχών|ιδιων μετοχων", "ΙΔΙΕΣ ΜΕΤΟΧΕΣ"),
                        (r"υπόχρεων|υποχρεων|Γνωστοποίηση συναλλαγ", "ΥΠΟΧΡΕΑ ΠΡΟΣΩΠΑ")]:
            n = len(re.findall(kw, body, re.I))
            print(lab, "εμφανίσεις στο feed:", n)


def probe_hcmc2():
    print("\n\n##################### HCMC ΞΑΝΑ #####################")
    for u in ["http://www.hcmc.gr/", "https://hcmc.gr/", "https://www.hcmc.gr/el_GR/web/portal/shortselling2",
              "https://www.hcmc.gr/vdrupal/", "https://www.hcmc.gr/el_GR/"]:
        head(u, "εναλλακτικό")


def probe_feeds2():
    print("\n\n##################### RSS: ΑΝΑΛΥΤΙΚΑ #####################")
    u = "https://athens.euronext.com/el/rss/issuer-announcements"
    st, ct, final, body = head(u, "issuer-announcements")
    items = re.findall(r"<item>(.*?)</item>", body, re.S)
    print("\n--- ΠΛΗΡΕΣ XML 2 ITEMS ---")
    for it in items[:2]:
        print(it[:1500])
        print("  ......")
    withtick = 0
    for it in items:
        m = re.search(r"<hlxcd:company-ticker-symbol[^>]*>([^<]*)</hlxcd:company-ticker-symbol>", it)
        if m and m.group(1).strip():
            withtick += 1
    print("\nitems:", len(items), "| με σύμβολο:", withtick)
    print("ονόματα/σύμβολα:")
    for it in items:
        n = re.search(r"<hlxcd:company-name[^>]*>([^<]*)</hlxcd:company-name>", it)
        t = re.search(r"<hlxcd:company-ticker-symbol[^>]*>([^<]*)</hlxcd:company-ticker-symbol>", it)
        ti = re.search(r"<title>(.*?)</title>", it, re.S)
        print("   [%s] %s | %s" % ((t.group(1) if t else "").strip(),
                                   (n.group(1) if n else "—").strip()[:52],
                                   " ".join((ti.group(1) if ti else "").split())[:70]))
    print("\n--- ΔΟΚΙΜΗ ΠΑΛΑΙΟΤΕΡΩΝ (παράμετρος date) ---")
    for q in ["?date=2026-11-20T00:00:00Z", "?page=1", "?items=100"]:
        st2, ct2, fin2, b2 = head(u + q, "paging")
        n2 = len(re.findall(r"<item>", b2))
        f1 = re.search(r"<pubDate>([^<]+)</pubDate>", b2)
        print("items:", n2, "| πρώτο pubDate:", f1.group(1) if f1 else "—")


def probe_yahoo():
    import time as _t
    try:
        import requests
    except Exception:
        print("χωρίς requests")
        return
    UAH = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
    s2 = requests.Session(); s2.headers.update(UAH)
    try:
        s2.get("https://fc.yahoo.com", timeout=15)
    except Exception:
        pass
    print("\n\n##################### YAHOO ΔΕΙΚΤΗΣ #####################")
    for sym in ["^GSPC", "GD.AT", "ATG.AT", "^ATG", "^ATH", "GD.ATH", "ETE.AT"]:
        try:
            r = s2.get("https://query1.finance.yahoo.com/v8/finance/chart/" + sym,
                       params={"period1": 0, "period2": int(_t.time()) + 86400, "interval": "1d"},
                       timeout=30)
            body = r.text[:140].replace("\n", " ")
            n = 0
            try:
                res = (r.json().get("chart", {}).get("result") or [None])[0]
                n = len(res["timestamp"]) if res and res.get("timestamp") else 0
            except Exception:
                pass
            print("%-8s %s | ημέρες: %s | %s" % (sym, r.status_code, n, body[:90]))
        except Exception as e:
            print("%-8s σφάλμα %s" % (sym, e))
        _t.sleep(1.5)


def probe_hcmc3():
    print("\n\n##################### HCMC: ΑΝΟΙΚΤΕΣ ΠΩΛΗΣΕΙΣ #####################")
    for u in ["http://www.hcmc.gr/el/shortselling1",
              "https://www.hcmc.gr/el/shortselling1",
              "http://www.hcmc.gr/en/shortselling1",
              "http://www.hcmc.gr/el/"]:
        st, ct, final, html = head(u, "ανοικτές πωλήσεις")
        if not html:
            continue
        print("μήκος κειμένου:", len(html))
        for pat, lab in [(r'\.xlsx?|\.csv|\.pdf', "αρχεία"),
                         (r'short|arnitik|αρνητικ|position', "σύνδεσμοι short")]:
            ls = links(html, pat, 25)
            print(lab + ":")
            for l in ls:
                print("   ", l[:170])
        print("πίνακας:", "ναι" if re.search(r'<table', html, re.I) else "όχι")
        for t in titles(html, 14):
            print("   -", t[:120])
        break


def probe_short_file():
    print("\n\n##################### HCMC: ΤΟ ΑΡΧΕΙΟ #####################")
    st, ct, final, html = head("http://www.hcmc.gr/el/shortselling1", "σελίδα")
    m = re.findall(r'href="([^"]*short_positions[^"]*)"', html, re.I)
    print("υποψήφια αρχεία:", m)
    if not m:
        return
    import urllib.parse
    url = urllib.parse.urljoin("http://www.hcmc.gr/", m[0].replace("&amp;", "&"))
    url = urllib.parse.quote(url, safe=":/?&=%")
    st2, ct2, fin2, raw = get(url)
    print("αρχείο:", url)
    print("status:", st2, "| type:", ct2, "| bytes:", len(raw))
    print("πρώτα bytes:", raw[:60])
    open("/tmp/short.bin", "wb").write(raw)
    try:
        import xlrd
        bk = xlrd.open_workbook(file_contents=raw)
        sh = bk.sheet_by_index(0)
        print("xlrd: φύλλα", bk.nsheets, "| γραμμές", sh.nrows, "| στήλες", sh.ncols)
        for r in range(min(12, sh.nrows)):
            print("  ", [str(sh.cell_value(r, c))[:28] for c in range(min(8, sh.ncols))])
        return
    except Exception as e:
        print("xlrd:", e)
    try:
        import openpyxl, io
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True)
        ws = wb[wb.sheetnames[0]]
        print("openpyxl: φύλλα", wb.sheetnames)
        for i, row in enumerate(ws.iter_rows(max_row=12, max_col=8, values_only=True)):
            print("  ", [str(x)[:28] for x in row])
        return
    except Exception as e:
        print("openpyxl:", e)
    t = text(raw)
    print("ως κείμενο, πρώτα 800:", t[:800])


def probe_cg():
    """CoinGecko χωρίς κλειδί, από runner του GitHub: αντέχει τις κλήσεις που χρειαζόμαστε;"""
    import time
    import requests
    CG = "https://api.coingecko.com/api/v3"
    calls = [
        ("markets σελ.1", "/coins/markets", {"vs_currency": "usd", "order": "market_cap_desc", "per_page": 250,
                                             "page": 1, "price_change_percentage": "1h,24h,7d", "sparkline": "false"}),
        ("markets σελ.2", "/coins/markets", {"vs_currency": "usd", "order": "market_cap_desc", "per_page": 250,
                                             "page": 2, "price_change_percentage": "1h,24h,7d", "sparkline": "false"}),
        ("global", "/global", {}),
        ("stablecoins", "/coins/markets", {"vs_currency": "usd", "category": "stablecoins", "per_page": 250, "page": 1, "sparkline": "false"}),
        ("memes", "/coins/markets", {"vs_currency": "usd", "category": "meme-token", "per_page": 250, "page": 1, "sparkline": "false"}),
    ]
    for rnd in (1, 2):
        print("\n--- γύρος %d ---" % rnd)
        for name, path, prm in calls:
            t0 = time.time()
            try:
                r = requests.get(CG + path, params=prm, headers={"Accept": "application/json", "User-Agent": "axiogram.eu"}, timeout=30)
                dt = round(time.time() - t0, 1)
                if r.status_code != 200:
                    print("  %-14s %s (%ss) %s" % (name, r.status_code, dt, r.text[:160]))
                    continue
                j = r.json()
                if isinstance(j, list):
                    print("  %-14s 200 (%ss) %d γραμμές · πρώτο: %s" % (name, dt, len(j), (j[0] or {}).get("id")))
                    if name == "markets σελ.1" and j:
                        x = j[0]
                        print("     κλειδιά:", ", ".join(sorted(x.keys()))[:300])
                        print("     εικόνα:", x.get("image"))
                        print("     τελευταίο σελ.1:", j[-1].get("id"), j[-1].get("market_cap_rank"))
                else:
                    d = j.get("data") or {}
                    print("  %-14s 200 (%ss) ενεργά %s · mc %s" % (name, dt, d.get("active_cryptocurrencies"),
                          round((d.get("total_market_cap") or {}).get("usd") or 0)))
            except Exception as e:
                print("  %-14s σφάλμα %s" % (name, e))
            time.sleep(2)
        if rnd == 1:
            print("  (παύση 30 δευτ.)"); time.sleep(30)
    print("\n--- fear & greed (alternative.me) ---")
    try:
        import requests
        r = requests.get("https://api.alternative.me/fng/", params={"limit": 31}, timeout=30)
        j = r.json()
        d = (j or {}).get("data") or []
        print("  ", r.status_code, len(d), "σημεία · τελευταίο:", d[0] if d else None)
    except Exception as e:
        print("   σφάλμα", e)


def probe_yq():
    """Τι επιστρέφει το Yahoo v7/quote: υπάρχει marketCap;"""
    import requests, time
    ss = requests.Session()
    ss.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    crumb = ""
    try:
        ss.get("https://fc.yahoo.com", timeout=10)
        crumb = ss.get("https://query1.finance.yahoo.com/v1/test/getcrumb", timeout=10).text.strip()
    except Exception as e:
        print("crumb:", e)
    print("crumb:", repr(crumb[:20]))
    for prm in ({"symbols": "RDW,AAPL", "crumb": crumb},
                {"symbols": "RDW,AAPL", "crumb": crumb,
                 "fields": "symbol,regularMarketPrice,regularMarketChangePercent,currency,longName,shortName,fullExchangeName,exchange,marketCap,sharesOutstanding"}):
        has_fields = "fields" in prm
        try:
            r = ss.get("https://query1.finance.yahoo.com/v7/finance/quote", params=prm, timeout=30)
            res = r.json().get("quoteResponse", {}).get("result", [])
            print("\n--- με fields:", has_fields, "· κωδικός", r.status_code, "· γραμμές", len(res))
            for q in res:
                print("  ", q.get("symbol"), "marketCap =", q.get("marketCap"),
                      "· sharesOutstanding =", q.get("sharesOutstanding"), "· τιμή", q.get("regularMarketPrice"))
                if q.get("symbol") == "RDW":
                    print("   όλα τα κλειδιά:", ", ".join(sorted(q.keys())))
        except Exception as e:
            print("σφάλμα:", e)
        time.sleep(1)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("all", "athex"):
        probe_athex()
    if what in ("all", "hcmc"):
        probe_hcmc()
    if what in ("all", "feeds"):
        probe_feeds()
    if what in ("all", "hcmc2"):
        probe_hcmc2()
    if what in ("all", "feeds2"):
        probe_feeds2()
    if what in ("all", "yahoo"):
        probe_yahoo()
    if what in ("all", "hcmc3"):
        probe_hcmc3()
    if what in ("all", "shortfile"):
        probe_short_file()
    if what in ("all", "cg"):
        probe_cg()
    if what in ("all", "yq"):
        probe_yq()
    print("\n\n— τέλος ανίχνευσης —")

