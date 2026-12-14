"""Τα 500 μεγαλύτερα crypto από το CoinGecko -> Firestore (site/crypto), crypto.json, cspark.json.

Αντικατέστησε το fetch_cmc.py (Δεκ. 2026), όταν έληξε η συνδρομή του κλειδιού CoinMarketCap.
Το CoinGecko δίνει τα ίδια δεδομένα χωρίς κλειδί και χωρίς λήξη — με αυστηρό όμως όριο
κλήσεων: από τον runner του GitHub περνούν περίπου 4 κλήσεις ανά 30 δευτερόλεπτα και μετά
απαντά 429. Γι' αυτό:
  - κάθε κύκλος κάνει μόνο 2 κλήσεις (οι δύο σελίδες των 250), με 12 δευτ. ανάμεσα
  - τα ωριαία (παγκόσμια, φόβος & απληστία, κατηγορίες) μπαίνουν ένα ανά κύκλο, όχι μαζί
  - σε 429 κρατάμε τα προηγούμενα δεδομένα της σελίδας και ξαναπροσπαθούμε στον επόμενο κύκλο

Το έγγραφο βγαίνει στην ίδια μορφή που περίμενε το site από το CoinMarketCap, με δύο
διαφορές: το "id" είναι πλέον το αναγνωριστικό του CoinGecko (κείμενο, όχι αριθμός) και
υπάρχει στήλη "img" με τη διαδρομή της εικόνας.

CoinGecko (χωρίς κλειδί, https://api.coingecko.com/api/v3):
  GET /coins/markets?vs_currency=usd&order=market_cap_desc&per_page=250&page=1|2
  GET /coins/markets?...&category=stablecoins|meme-token          (σημαίες, ανά ώρα)
  GET /coins/markets?...&sparkline=true                           (διαγράμματα 7ημ., ανά 4 ώρες)
  GET /global                                                     (ανά ώρα)
Φόβος & απληστία: GET https://api.alternative.me/fng/?limit=31    (ανά ώρα)
Αν υπάρχει CG_API_KEY (δωρεάν Demo κλειδί), στέλνεται ως x-cg-demo-api-key.
"""
import json, math, os, sys, time
from datetime import datetime, timezone
import requests

import safe

KEY = os.environ.get("CG_API_KEY", "").strip()
CG = "https://api.coingecko.com/api/v3"
H = {"Accept": "application/json", "User-Agent": "axiogram.eu"}
if KEY:
    H["x-cg-demo-api-key"] = KEY

RUN_MIN = float(os.environ.get("CG_RUN_MIN", "13.5"))   # πόσο μένει ανοιχτή κάθε εκτέλεση
EVERY = int(os.environ.get("CG_EVERY", "120"))          # δευτερόλεπτα ανάμεσα στους κύκλους
GAP = int(os.environ.get("CG_GAP", "12"))               # ανάμεσα σε δύο κλήσεις του ίδιου κύκλου
PAGES = 2
PER = 250
SPARK_STEP = 4 * 3600
SPARK_N = 42
IMG_PRE = "https://coin-images.coingecko.com/coins/images/"
SEEN_FILE = "cseen.json"
NEW_DAYS = 21                                            # πόσο μένει «νέο» ένα νόμισμα
# Tokenized μετοχές και ομόλογα: εμπορεύονται σαν crypto αλλά δεν είναι, και μπαίνουν
# ψηλά στη λίστα με πλασματική κεφαλαιοποίηση.
SKIP_SUFFIX = ("-xstocks",)
calls = 0


def api(path, **params):
    """Μία κλήση. Επιστρέφει None σε κάθε αποτυχία — ο καλών κρατά τα προηγούμενα."""
    global calls
    calls += 1
    try:
        r = requests.get(CG + path, params=params, headers=H, timeout=30)
        if r.status_code == 200:
            return r.json()
        print("CoinGecko", path, params.get("page") or params.get("category") or "", r.status_code, r.text[:120])
    except Exception as e:
        print("CoinGecko", path, "σφάλμα", e)
    return None


def sig(v, n=6):
    if v is None: return None
    try: v = float(v)
    except Exception: return None
    if v == 0 or not math.isfinite(v): return 0
    return round(v, max(0, n - 1 - int(math.floor(math.log10(abs(v))))))


def r2(v):
    return None if v is None else round(float(v), 2)


def i0(v):
    try: return int(v) if v else None
    except Exception: return None


def img_of(url):
    u = str(url or "")
    return u[len(IMG_PRE):] if u.startswith(IMG_PRE) else u


def row(x, fl):
    """Μία γραμμή στη μορφή που διαβάζει το site."""
    cid = x.get("id")
    p = x.get("current_price")
    if not cid or p is None or any(cid.endswith(s) for s in SKIP_SUFFIX):
        return None
    return [cid, cid, x.get("symbol"), x.get("name"), x.get("market_cap_rank"), sig(p),
            r2(x.get("price_change_percentage_1h_in_currency")),
            r2(x.get("price_change_percentage_24h_in_currency")),
            r2(x.get("price_change_percentage_7d_in_currency")),
            i0(x.get("market_cap")), i0(x.get("total_volume")), i0(x.get("circulating_supply")),
            fl.get(cid, ""), img_of(x.get("image"))]


def markets(page, spark=False):
    return api("/coins/markets", vs_currency="usd", order="market_cap_desc", per_page=PER, page=page,
               price_change_percentage="1h,24h,7d", sparkline="true" if spark else "false", locale="en")


def category(name):
    """Τα αναγνωριστικά μιας κατηγορίας (για τις σημαίες stablecoin / meme)."""
    j = api("/coins/markets", vs_currency="usd", category=name, order="market_cap_desc",
            per_page=PER, page=1, sparkline="false", locale="en")
    return {x["id"] for x in j if x.get("id")} if isinstance(j, list) else None


def bogus(rows):
    """Λάθη δεδομένων: κεφαλαιοποίηση πάνω από του #1, ή μεταβολή πάνω από 100.000%."""
    top = max([r[9] for r in rows if r[4] == 1 and r[9]] or [0])
    def bad(r):
        if top and r[4] and r[4] > 1 and r[9] and r[9] > top:
            return True
        return any(v is not None and abs(v) > 100000 for v in (r[6], r[7], r[8]))
    out = [r for r in rows if not bad(r)]
    drop = [r[2] for r in rows if bad(r)]
    if drop:
        print("Αγνοούνται λόγω λάθους δεδομένων:", ", ".join(map(str, drop)))
    return out


def glob():
    j = api("/global")
    d = (j or {}).get("data") or {}
    if not d.get("total_market_cap"):
        return None
    mcp = d.get("market_cap_percentage") or {}
    return {"mc": i0((d.get("total_market_cap") or {}).get("usd")),
            "vol": i0((d.get("total_volume") or {}).get("usd")),
            "mcch": r2(d.get("market_cap_change_percentage_24h_usd")),
            "btc": r2(mcp.get("btc")), "eth": r2(mcp.get("eth")),
            "n": d.get("active_cryptocurrencies")}


def fng():
    """Δείκτης φόβου & απληστίας — από το alternative.me, την αρχική πηγή του δείκτη."""
    global calls
    calls += 1
    try:
        r = requests.get("https://api.alternative.me/fng/", params={"limit": 31},
                         headers={"Accept": "application/json", "User-Agent": "axiogram.eu"}, timeout=30)
        d = (r.json() or {}).get("data") or []
    except Exception as e:
        print("alternative.me σφάλμα", e)
        return None
    out = []
    for x in d:
        try:
            # σε δευτερόλεπτα, όπως έδινε και το CoinMarketCap: το site κάνει μόνο του ×1000
            out.append({"v": int(x["value"]), "c": x.get("value_classification"),
                        "t": int(x.get("timestamp") or 0)})
        except Exception:
            pass
    return out or None


def seen_update(ids):
    """Πότε πρωτοεμφανίστηκε κάθε νόμισμα στα 500. Στο πρώτο τρέξιμο κανένα δεν είναι «νέο»."""
    s = safe.read_json(SEEN_FILE, None) or {}
    first = not s.get("d")
    now = int(time.time())
    d = s.get("d") or {}
    for i in ids:
        d.setdefault(i, now)
    for i in list(d):                       # όσα έφυγαν από τα 500 τα ξεχνάμε
        if i not in ids:
            del d[i]
    s = {"base": s.get("base") or now, "d": d}
    if first:
        print("cseen.json: αρχική καταγραφή", len(d), "νομισμάτων (κανένα δεν μετράει ως νέο)")
    return s


def fresh(s, rows):
    """Όσα μπήκαν στα 500 τις τελευταίες NEW_DAYS ημέρες, τα νεότερα πρώτα."""
    d, base, now = s.get("d") or {}, s.get("base") or 0, int(time.time())
    by = {r[0]: r for r in rows}
    ids = [i for i, t in d.items() if t > base and now - t < NEW_DAYS * 86400 and i in by]
    ids.sort(key=lambda i: -d[i])
    out = []
    for i in ids[:30]:
        r = by[i]
        out.append([r[0], r[1], r[2], r[3], r[4], r[5], r[7], r[9], r[10],
                    datetime.fromtimestamp(d[i], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), r[13]])
    return out or None


def spark_load():
    try:
        s = safe.read_json("cspark.json")
    except Exception as e:
        print("ΠΡΟΣΟΧΗ: το cspark.json δεν διαβάζεται (%s)· ξαναχτίζεται." % e)
        s = None
    if s and s.get("step") == SPARK_STEP:
        return s
    return {"step": SPARK_STEP, "t": 0, "d": {}}


def spark_real(s, pages):
    """Πραγματικό διάγραμμα 7 ημερών από το CoinGecko, αραιωμένο στα SPARK_N σημεία."""
    d = {}
    for j in pages:
        for x in j or []:
            pr = ((x.get("sparkline_in_7d") or {}).get("price")) or []
            if len(pr) < 8 or not x.get("id"):
                continue
            step = len(pr) / float(SPARK_N)
            d[x["id"]] = [sig(pr[min(len(pr) - 1, int(k * step))], 5) for k in range(SPARK_N)]
    if not d:
        return False
    s["d"] = d
    s["t"] = int(time.time()) - int(time.time()) % SPARK_STEP
    return True


def spark_tick(s, rows):
    """Ανάμεσα στις πλήρεις λήψεις: ένα σημείο ανά 4 ώρες, για να μη μένει στάσιμο."""
    now = int(time.time()); bucket = now - now % SPARK_STEP
    if s["t"] >= bucket:
        return False
    d = s["d"]; keep = {}
    for c in rows:
        arr = d.get(c[0]) or []
        keep[c[0]] = (arr + [sig(c[5], 5)])[-SPARK_N:]
    s["d"] = keep; s["t"] = bucket
    return True


def firestore():
    raw = os.environ.get("FIREBASE_SA")
    if not raw:
        return None
    import firebase_admin
    from firebase_admin import credentials, firestore as fs
    firebase_admin.initialize_app(credentials.Certificate(json.loads(raw)))
    return fs.client()


def main():
    db = firestore()
    print("CoinGecko · ανανέωση κάθε", EVERY, "δευτ.", "(με Demo κλειδί)" if KEY else "(χωρίς κλειδί)")
    ge = os.environ.get("GITHUB_ENV")
    if ge:
        try:
            with open(ge, "a", encoding="utf-8") as f:
                f.write("CG_EVERY=%d\n" % EVERY)
        except Exception as e:
            print("GITHUB_ENV:", e)

    end = time.time() + RUN_MIN * 60
    page = [None] * (PAGES + 1)          # τελευταία καλή απάντηση ανά σελίδα
    FL = {}                              # σημαίες: id -> "s" / "m"
    G = F = N = None
    gAt = flAt = spAt = 0
    spark = spark_load(); spark_ch = False
    spAt = spark.get("t") or 0
    seen = None
    n = 0; extra = 0

    # Κάθε εκτέλεση ξεκινά από το μηδέν· χωρίς αυτό θα ξανακατέβαζε παγκόσμια, σημαίες
    # και διαγράμματα κάθε 13 λεπτά και θα έτρωγε 429. Τα παίρνουμε από το προηγούμενο αρχείο.
    try:
        prev = safe.read_json("crypto.json", None)
    except Exception:
        prev = None
    if prev and prev.get("c"):
        age = time.time() - (datetime.strptime(prev.get("updated", ""), "%Y-%m-%dT%H:%M:%SZ")
                             .replace(tzinfo=timezone.utc).timestamp() if prev.get("updated") else 0)
        if age < 6 * 3600:
            G, F, N = prev.get("g"), prev.get("fng"), prev.get("new")
            FL = {r[0]: r[12] for r in prev["c"] if len(r) > 12 and r[12]}
            gAt = flAt = time.time() - age
            print("από το προηγούμενο crypto.json: ηλικία", round(age / 60), "λεπτά ·",
                  len(FL), "σημαίες ·", "παγκόσμια ναι" if G else "παγκόσμια όχι")

    while True:
        t0 = time.time()
        for p in range(1, PAGES + 1):
            if p > 1:
                time.sleep(GAP)
            j = markets(p)
            if isinstance(j, list) and j:
                page[p] = j
        if not page[1]:
            if time.time() + EVERY > end:
                break
            time.sleep(EVERY)
            continue

        rows = []
        for p in range(1, PAGES + 1):
            for x in page[p] or []:
                r = row(x, FL)
                if r:
                    rows.append(r)
        rows = bogus(rows)
        rows.sort(key=lambda r: r[4] if r[4] else 10 ** 9)

        if seen is None:
            seen = seen_update({r[0] for r in rows})
            N = fresh(seen, rows)
        doc = {"src": "CoinGecko", "cur": "USD",
               "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "every": EVERY,
               "cols": ["id", "slug", "sym", "name", "rank", "p", "h1", "h24", "d7", "mc", "vol", "circ", "fl", "img"],
               "ncols": ["id", "slug", "sym", "name", "rank", "p", "h24", "mc", "vol", "added", "img"],
               "c": rows, "g": G, "fng": F, "new": N}
        body = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
        if db:
            db.collection("site").document("crypto").set({"c": body, "at": int(t0 * 1000)})
        safe.write_text("crypto.json", body)
        spark_ch = spark_tick(spark, rows) or spark_ch
        n += 1
        print(datetime.now(timezone.utc).strftime("%H:%M:%S"), "→", len(rows), "νομίσματα,",
              round(len(body) / 1024), "KB · BTC", rows[0][5], "$ · κλήσεις", calls)

        # Τα ωριαία, ένα ανά κύκλο: μαζί θα έτρωγαν 429.
        if time.time() + EVERY <= end:
            time.sleep(max(5, EVERY - (time.time() - t0) - GAP))
            job = None
            if not G or time.time() - gAt > 3600:
                job = "g"
            elif not FL or time.time() - flAt > 3600:
                job = "fl"
            elif time.time() - spAt > SPARK_STEP:
                job = "sp"
            if job == "g":
                G = glob() or G
                if G: gAt = time.time()
                F = fng() or F
            elif job == "fl":
                st = category("stablecoins")
                if st is not None:
                    time.sleep(GAP)
                    me = category("meme-token")
                    if me is not None:
                        FL = {}
                        for i in st: FL[i] = "s"
                        for i in me: FL[i] = FL.get(i, "") + "m"
                        flAt = time.time()
                        print("σημαίες:", len(st), "stablecoins ·", len(me), "memecoins")
            elif job == "sp":
                ps = []
                for p in range(1, PAGES + 1):
                    if p > 1: time.sleep(GAP)
                    ps.append(markets(p, spark=True))
                if spark_real(spark, ps):
                    spark_ch = True
                    spAt = time.time()
                    print("διαγράμματα 7 ημερών:", len(spark["d"]), "νομίσματα")
            if job:
                extra += 1
        if time.time() + EVERY > end:
            break

    if seen:
        safe.write_json(SEEN_FILE, seen, ensure_ascii=True)
    if spark_ch and safe.enough("cspark.json", len(spark.get("d") or {}), "d", label="cspark.json"):
        safe.write_json("cspark.json", spark, ensure_ascii=True)
        print("cspark.json ενημερώθηκε")
    print("Λήψεις:", n, "· πρόσθετες εργασίες:", extra, "· κλήσεις:", calls)
    if not n:
        sys.exit(1)


if __name__ == "__main__":
    main()
