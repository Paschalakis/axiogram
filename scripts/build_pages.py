"""Παράγει μία στατική σελίδα ανά μετοχή του Χ.Α., για να τις βρίσκει η αναζήτηση.

Η λογική: στο HTML μπαίνει μόνο ό,τι αλλάζει σπάνια (όνομα, κλάδος, μετοχές σε
κυκλοφορία, ιστορικό μερισμάτων, εύρος 52 εβδομάδων). Ό,τι αλλάζει με την τιμή
(τιμή, μεταβολή, κεφαλαιοποίηση, P/E, μερισματική απόδοση) το γεμίζει ο browser
από τα data.json / screener.json που ήδη ενημερώνονται. Έτσι οι σελίδες δεν
ξαναγράφονται κάθε 15 λεπτά και το repo δεν φουσκώνει.
"""
import json
import os
import re
import sys
from datetime import date, datetime, timezone

D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(D, "metoxes")
SITE = "https://axiogram.eu"

GR2LAT = {
    "Α": "A", "Β": "V", "Γ": "G", "Δ": "D", "Ε": "E", "Ζ": "Z", "Η": "I", "Θ": "TH",
    "Ι": "I", "Κ": "K", "Λ": "L", "Μ": "M", "Ν": "N", "Ξ": "X", "Ο": "O", "Π": "P",
    "Ρ": "R", "Σ": "S", "Τ": "T", "Υ": "Y", "Φ": "F", "Χ": "CH", "Ψ": "PS", "Ω": "O",
    "Ά": "A", "Έ": "E", "Ή": "I", "Ί": "I", "Ό": "O", "Ύ": "Y", "Ώ": "O", "Ϊ": "I", "Ϋ": "Y",
}

SEC_EL = {
    "Electronic Technology": "Ηλεκτρονική τεχνολογία", "Technology Services": "Υπηρεσίες τεχνολογίας",
    "Finance": "Χρηματοοικονομικά", "Retail Trade": "Λιανεμπόριο", "Health Technology": "Τεχνολογία υγείας",
    "Consumer Non-Durables": "Καταναλωτικά μη διαρκή", "Energy Minerals": "Ενέργεια",
    "Consumer Durables": "Καταναλωτικά διαρκή", "Producer Manufacturing": "Βιομηχανία",
    "Communications": "Επικοινωνίες", "Utilities": "Κοινή ωφέλεια", "Health Services": "Υπηρεσίες υγείας",
    "Consumer Services": "Καταναλωτικές υπηρεσίες", "Transportation": "Μεταφορές",
    "Commercial Services": "Επιχειρηματικές υπηρεσίες", "Process Industries": "Χημικά & υλικά",
    "Non-Energy Minerals": "Μέταλλα & ορυχεία", "Industrial Services": "Βιομηχανικές υπηρεσίες",
    "Distribution Services": "Διανομή", "Miscellaneous": "Διάφορα",
}


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def slug(sym):
    s = "".join(GR2LAT.get(c, c) for c in str(sym).upper())
    s = re.sub(r"[^A-Z0-9]+", "-", s).strip("-").lower()
    return s or "x"


def num(v, dec=2):
    """Αριθμός σε ελληνική μορφή: 1.234,56"""
    if v is None:
        return "—"
    try:
        s = f"{float(v):,.{dec}f}"
    except Exception:
        return "—"
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def money(v):
    if not v:
        return "—"
    v = float(v)
    for lim, lab, dv in ((1e9, " δισ. €", 1e9), (1e6, " εκατ. €", 1e6)):
        if v >= lim:
            return num(v / dv, 2) + lab
    return num(v, 0) + " €"


def gdate(s):
    try:
        y, m, d = str(s)[:10].split("-")
        return f"{int(d)}/{int(m)}/{y}"
    except Exception:
        return str(s or "")


def load(name, default=None):
    try:
        with open(os.path.join(D, name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


# --------------------------------------------------------------------------- πρότυπο
CSS = """:root{color-scheme:dark;--bg:#0b0c1c;--fg:#e9ebff;--mut:#a0a6c8;--acc:#7c84ff;--line:rgba(130,142,255,.22);--card:rgba(24,28,62,.66);--up:#2ed573;--dn:#ff5f6d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15.5px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;padding:env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left)}
body::before{content:"";position:fixed;inset:0;z-index:-1;background:radial-gradient(1000px 520px at 15% -10%,rgba(70,80,200,.35),transparent 60%),radial-gradient(900px 500px at 95% 5%,rgba(130,70,200,.2),transparent 60%)}
.wrap{max-width:820px;margin:0 auto;padding:22px 18px 60px}
.brand{display:inline-flex;align-items:center;gap:9px;text-decoration:none;color:var(--fg);font-weight:650}
.brand .dot{width:9px;height:9px;border-radius:50%;background:var(--acc);box-shadow:0 0 14px var(--acc)}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:18px}
.crumb{color:var(--mut);font-size:13px;margin:0 0 10px}.crumb a{color:var(--mut)}
h1{font-size:27px;line-height:1.2;margin:0 0 4px}
h2{font-size:18px;margin:30px 0 10px}
.tick{color:var(--mut);font-size:14px;margin:0 0 16px}
p,ul{margin:0 0 12px}
a{color:var(--acc)}
.live{border:1px solid var(--line);background:var(--card);border-radius:16px;padding:14px 16px;margin:0 0 16px;display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}
.live .px{font-size:30px;font-weight:700;letter-spacing:-.5px}
.live .ch{font-size:16px;font-weight:650}.up{color:var(--up)}.dn{color:var(--dn)}
.live .as{color:var(--mut);font-size:12.5px;flex:1 1 100%}
table{width:100%;border-collapse:collapse;font-size:14.5px}
th,td{text-align:right;padding:8px 6px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
th{color:var(--mut);font-weight:600;font-size:13px}
.kv{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.kv div{border:1px solid var(--line);background:var(--card);border-radius:12px;padding:10px 12px}
.kv b{display:block;font-size:17px;font-weight:650}
.kv span{color:var(--mut);font-size:12.5px}
.go{display:inline-block;margin:8px 0;padding:11px 18px;border-radius:12px;background:var(--acc);color:#0b0d2a;font-weight:650;text-decoration:none}
.rel{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}
.rel a{border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:13.5px;text-decoration:none;color:var(--fg)}
footer{margin-top:38px;padding-top:16px;border-top:1px solid var(--line);color:var(--mut);font-size:12.5px}
"""

JS = """(function(){
 var me=document.currentScript||document.querySelector("script[data-sym]");
 var SYM=me.getAttribute("data-sym"), dec=+me.getAttribute("data-dec")||2;
 function nf(v,d){try{return v==null||isNaN(v)?"—":v.toLocaleString("el-GR",{minimumFractionDigits:d,maximumFractionDigits:d})}catch(e){return String(v)}}
 function cap(v){if(!v)return "—";return v>=1e9?nf(v/1e9,2)+" δισ. €":v>=1e6?nf(v/1e6,2)+" εκατ. €":nf(v,0)+" €"}
 function set(id,t,cls){var e=document.getElementById(id);if(!e)return;e.textContent=t;if(cls)e.className=cls}
 fetch("../../data.json?t="+Math.floor(Date.now()/6e5)).then(function(r){return r.json()}).then(function(j){
  var s=(j.stocks||[]).filter(function(x){return x.sym===SYM})[0];
  if(!s)return;
  set("px",nf(s.price,dec)+" €");
  var c=s.chg;
  set("ch",(c>0?"+":"")+nf(c,2)+"%",c>0?"ch up":c<0?"ch dn":"ch");
  if(s.mcap)set("mcap",cap(s.mcap));
  var d=new Date(j.updated);
  set("asof","Τελευταία ενημέρωση: "+(isNaN(d)?"—":d.toLocaleString("el-GR",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit",timeZone:"Europe/Athens"}))+" · τιμές με καθυστέρηση έως 15 λεπτά");
 }).catch(function(){});
 fetch("../../screener.json?t="+Math.floor(Date.now()/36e5)).then(function(r){return r.json()}).then(function(j){
  var i=j.cols.indexOf("k"),row=null,k;
  for(k=0;k<j.gr.length;k++)if(j.gr[k][i]===SYM){row=j.gr[k];break}
  if(!row)return;
  var o={};j.cols.forEach(function(c,n){o[c]=row[n]});
  [["pe",2,""],["pb",2,""],["dy",2,"%"],["roe",1,"%"],["beta",2,""],["ytd",1,"%"],["y",1,"%"]].forEach(function(f){
   var e=document.getElementById("f_"+f[0]);if(e)e.textContent=o[f[0]]==null?"—":nf(o[f[0]],f[1])+f[2];
  });
 }).catch(function(){});
})();"""


def page(st, scr, ext, bysec, upd, shorts=None):
    sym = st["sym"]
    name = st.get("name") or sym
    sg = slug(sym)
    sc = scr.get(sym, {})
    ex = ext.get(sym, {})
    sec_en = sc.get("sec") or ""
    sec = SEC_EL.get(sec_en, sec_en)
    ind = sc.get("ind") or ""
    full = sc.get("n") or ""
    px = st.get("price") or 0
    dec = 4 if px and px < 1 else 2

    title = f"{name} ({sym}) — τιμή μετοχής, μεγέθη και μερίσματα | Axiogram"
    bits = [f"Τιμή της μετοχής {sym} στο Χρηματιστήριο Αθηνών"]
    if sec:
        bits.append(f"κλάδος {sec.lower()}")
    if ex.get("divs"):
        bits.append("ιστορικό μερισμάτων")
    desc = ", ".join(bits) + ", κεφαλαιοποίηση, P/E και βασικά μεγέθη της " + name + "."

    # εισαγωγική παράγραφος: μόνο σταθερά στοιχεία
    intro = [f"Η <strong>{esc(name)}</strong> διαπραγματεύεται στο Χρηματιστήριο Αθηνών με το σύμβολο <strong>{esc(sym)}</strong>"]
    if full and full.upper() != name.upper():
        intro.append(f" (επωνυμία: {esc(full)})")
    if sec:
        intro.append(f" και ανήκει στον κλάδο «{esc(sec)}»")
    intro.append(".")
    if ex.get("sh"):
        intro.append(f" Έχει {num(ex['sh'], 0)} μετοχές σε κυκλοφορία")
        if ex.get("fl"):
            intro.append(f", από τις οποίες {num(ex['fl'], 0)} σε ελεύθερη διασπορά")
        intro.append(".")
    divs = ex.get("divs") or []
    if divs:
        d0 = divs[0]
        intro.append(f" Η τελευταία αποκοπή μερίσματος ήταν στις {gdate(d0[0])}, με {num(d0[1], 4)} € ανά μετοχή.")

    h = []
    a = h.append
    a('<!doctype html>\n<html lang="el">\n<head>\n<meta charset="utf-8">')
    a('<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">')
    a(f"<title>{esc(title)}</title>")
    a(f'<meta name="description" content="{esc(desc)}">')
    a(f'<link rel="canonical" href="{SITE}/metoxes/{sg}/">')
    a('<meta name="theme-color" content="#1a1a35">')
    a('<link rel="icon" type="image/png" sizes="32x32" href="../../icons/favicon-32.png">')
    a(f'<meta property="og:title" content="{esc(name)} ({esc(sym)}) — τιμή μετοχής">')
    a(f'<meta property="og:description" content="{esc(desc)}">')
    a(f'<meta property="og:url" content="{SITE}/metoxes/{sg}/">')
    a('<meta property="og:type" content="website">')
    a('<meta property="og:site_name" content="Axiogram">')
    a('<link rel="stylesheet" href="../p.css">')
    ld = {
        "@context": "https://schema.org", "@type": "Corporation",
        "name": full or name, "alternateName": name,
        "tickerSymbol": sym, "url": f"{SITE}/metoxes/{sg}/",
    }
    a('<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>")
    a("</head>\n<body>\n<div class=\"wrap\">")
    a('<div class="top"><a class="brand" href="../../"><span class="dot"></span>Axiogram</a>'
      '<a href="../">Όλες οι μετοχές του Χ.Α.</a></div>')
    a('<p class="crumb"><a href="../../">Αρχική</a> › <a href="../">Μετοχές Χ.Α.</a> › ' + esc(sym) + "</p>")
    a(f"<h1>{esc(name)}</h1>")
    a(f'<p class="tick">{esc(sym)} · Χρηματιστήριο Αθηνών' + (f" · {esc(sec)}" if sec else "") + "</p>")
    a('<div class="live"><span class="px" id="px">—</span><span class="ch" id="ch"></span>'
      '<span class="as" id="asof">Φόρτωση τρέχουσας τιμής…</span></div>')
    a("<p>" + "".join(intro) + "</p>")
    a(f'<a class="go" href="../../#m={esc(sym)}">Διάγραμμα και προσθήκη στο χαρτοφυλάκιο</a>')

    a("<h2>Βασικά μεγέθη</h2>")
    a('<div class="kv">')
    a('<div><b id="mcap">—</b><span>Κεφαλαιοποίηση</span></div>')
    a('<div><b id="f_pe">—</b><span>P/E</span></div>')
    a('<div><b id="f_pb">—</b><span>P/BV</span></div>')
    a('<div><b id="f_dy">—</b><span>Μερισματική απόδοση</span></div>')
    a('<div><b id="f_roe">—</b><span>Απόδοση ιδίων κεφαλαίων</span></div>')
    a('<div><b id="f_beta">—</b><span>Beta</span></div>')
    a('<div><b id="f_ytd">—</b><span>Από αρχή έτους</span></div>')
    a('<div><b id="f_y">—</b><span>12 μήνες</span></div>')
    if ex.get("h52") and ex.get("l52"):
        a(f'<div><b>{num(ex["l52"], dec)} – {num(ex["h52"], dec)} €</b><span>Εύρος 52 εβδομάδων</span></div>')
    if ex.get("eps"):
        a(f'<div><b>{num(ex["eps"], 3)} €</b><span>Κέρδη ανά μετοχή</span></div>')
    if ex.get("sh"):
        a(f'<div><b>{num(ex["sh"], 0)}</b><span>Μετοχές σε κυκλοφορία</span></div>')
    a("</div>")
    a('<p style="color:var(--mut);font-size:12.5px;margin-top:8px">Τα μεγέθη που εξαρτώνται από την τιμή '
      "ενημερώνονται ζωντανά· τα υπόλοιπα είναι τα τελευταία δημοσιευμένα.</p>")

    if divs:
        a("<h2>Ιστορικό μερισμάτων</h2>")
        a("<table><thead><tr><th>Ημερομηνία αποκοπής</th><th>Ποσό ανά μετοχή</th></tr></thead><tbody>")
        for d in divs[:12]:
            a(f"<tr><td>{gdate(d[0])}</td><td>{num(d[1], 4)} €</td></tr>")
        a("</tbody></table>")
        if ex.get("pay"):
            a(f'<p style="margin-top:8px">Ποσοστό διανομής κερδών: {num(ex["pay"] * 100, 1)}%.</p>')

    shs = (shorts or {}).get(sym) or []
    if shs:
        a("<h2>Ανοιχτές θέσεις short</h2>")
        a("<p>Θέσεις πάνω από το όριο δημοσιοποίησης που έχουν γνωστοποιηθεί στην "
          "Επιτροπή Κεφαλαιαγοράς και παραμένουν ανοιχτές.</p>")
        a("<table><thead><tr><th>Ποιος</th><th>Ποσοστό</th><th>Από</th></tr></thead><tbody>")
        for _sy, _is, holder, pct, dd in shs:
            a(f"<tr><td>{esc(holder)}</td><td>{num(pct, 2)}%</td><td>{gdate(dd)}</td></tr>")
        a("</tbody></table>")
        a('<p style="color:var(--mut);font-size:12.5px"><a href="../../anakoinoseis/short/">'
          "Όλες οι ανοιχτές θέσεις short στο Χ.Α.</a></p>")

    rel = [x for x in bysec.get(sec_en, []) if x["sym"] != sym][:8]
    if rel:
        a(f"<h2>Άλλες μετοχές στον ίδιο κλάδο</h2>")
        a('<div class="rel">')
        for r in rel:
            a(f'<a href="../{slug(r["sym"])}/">{esc(r.get("name") or r["sym"])}</a>')
        a("</div>")

    a("<footer>")
    a("<p>Πηγές: τιμές Χ.Α. από το capital.gr, κεφαλαιοποιήσεις από το euro2day, "
      "θεμελιώδη μεγέθη από δημόσια διαθέσιμα δεδομένα αγοράς.</p>")
    a("<p>Οι τιμές έχουν καθυστέρηση έως 15 λεπτά και δίνονται μόνο για ενημέρωση. "
      "Δεν αποτελούν επενδυτική συμβουλή ούτε πρόταση αγοράς ή πώλησης.</p>")
    a(f'<p><a href="../../">Axiogram</a> · <a href="../../privacy.html">Πολιτική απορρήτου</a></p>')
    a("</footer></div>")
    a('<script src="../p.js" data-sym="%s" data-dec="%d" defer></script>' % (esc(sym), dec))
    a("</body>\n</html>\n")
    return "\n".join(h)


def index_page(rows, bysec):
    h = []
    a = h.append
    a('<!doctype html>\n<html lang="el">\n<head>\n<meta charset="utf-8">')
    a('<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">')
    a("<title>Μετοχές Χρηματιστηρίου Αθηνών — τιμές και στοιχεία | Axiogram</title>")
    a('<meta name="description" content="Κατάλογος με όλες τις μετοχές του Χρηματιστηρίου Αθηνών: '
      'τιμή, κεφαλαιοποίηση, P/E, μερίσματα και βασικά μεγέθη ανά εταιρεία.">')
    a(f'<link rel="canonical" href="{SITE}/metoxes/">')
    a('<meta name="theme-color" content="#1a1a35">')
    a('<link rel="icon" type="image/png" sizes="32x32" href="../icons/favicon-32.png">')
    a('<link rel="stylesheet" href="p.css">')
    a('</head>\n<body>\n<div class="wrap">')
    a('<div class="top"><a class="brand" href="../"><span class="dot"></span>Axiogram</a></div>')
    a("<h1>Μετοχές Χρηματιστηρίου Αθηνών</h1>")
    a(f"<p>Και οι {len(rows)} εισηγμένες, ανά κλάδο. Κάθε εταιρεία έχει τη δική της σελίδα με τιμή, "
      "βασικά μεγέθη και ιστορικό μερισμάτων. Για ζωντανά διαγράμματα και χαρτοφυλάκιο, "
      '<a href="../">άνοιξε την εφαρμογή</a>.</p>')
    other = [r for r in rows if not (r.get("_sec"))]
    for sec_en in sorted(bysec, key=lambda s: -len(bysec[s])):
        if not sec_en:
            continue
        a(f"<h2>{esc(SEC_EL.get(sec_en, sec_en))}</h2>")
        a('<div class="rel">')
        for r in sorted(bysec[sec_en], key=lambda x: -(x.get("mcap") or 0)):
            a(f'<a href="{slug(r["sym"])}/">{esc(r.get("name") or r["sym"])} <span style="color:var(--mut)">{esc(r["sym"])}</span></a>')
        a("</div>")
    if other:
        a("<h2>Υπόλοιπες εισηγμένες</h2>")
        a('<div class="rel">')
        for r in sorted(other, key=lambda x: (x.get("name") or x["sym"])):
            a(f'<a href="{slug(r["sym"])}/">{esc(r.get("name") or r["sym"])} <span style="color:var(--mut)">{esc(r["sym"])}</span></a>')
        a("</div>")
    a("<footer><p>Οι τιμές έχουν καθυστέρηση έως 15 λεπτά και δίνονται μόνο για ενημέρωση. "
      "Δεν αποτελούν επενδυτική συμβουλή.</p></footer></div>\n</body>\n</html>\n")
    return "\n".join(h)


# --------------------------------------------------------------------- ανακοινώσεις
ANN_KINDS = {
    "own": ("idies-metoches", "Αγορές ιδίων μετοχών",
            "Ποιες εισηγμένες του Χρηματιστηρίου Αθηνών αγοράζουν δικές τους μετοχές, "
            "μέρα με τη μέρα, από τις επίσημες ανακοινώσεις τους.",
            "Όταν μια εταιρεία αγοράζει δικές της μετοχές, το ανακοινώνει υποχρεωτικά. "
            "Οι ανακοινώσεις αυτές δημοσιεύονται μία-μία και δεν τις βλέπει κανείς συγκεντρωμένες. "
            "Εδώ είναι όλες μαζί, με σύνδεσμο στην πηγή."),
    "insider": ("ypochrea-prosopa", "Συναλλαγές υπόχρεων προσώπων",
                "Τι μετοχές αγοράζουν και πουλάνε διοικητικά στελέχη και βασικοί μέτοχοι "
                "εισηγμένων του Χ.Α., από τις γνωστοποιήσεις του άρθρου 19.",
                "Διοικητικά στελέχη και πρόσωπα που συνδέονται μαζί τους είναι υποχρεωμένα "
                "να γνωστοποιούν τις συναλλαγές τους στις μετοχές της εταιρείας τους "
                "(άρθρο 19 του Κανονισμού ΕΕ 596/2014). Εδώ είναι μαζεμένες."),
}


def upd_gr(s):
    try:
        d = datetime.strptime(s, "%Y-%m-%dT%H:%MZ")
        return f"{d.day}/{d.month}/{d.year}, {d.hour:02d}:{d.minute:02d} UTC"
    except Exception:
        return s


def ann_date(ts):
    try:
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%d/%m/%Y")
    except Exception:
        return ""


def ann_pages(stocks, ann, final):
    """Μία σελίδα ανά κατηγορία ανακοινώσεων, συν τη σελίδα-κατάλογο."""
    if not ann or not ann.get("a"):
        return 0
    base = ann.get("base", "")
    names = {}
    for st in stocks:
        names[st["sym"]] = st.get("name") or st["sym"]
    changed = 0
    for k, (sl, title, desc, intro) in ANN_KINDS.items():
        rows = [a for a in ann["a"] if a[2] == k][:400]
        if not rows:
            continue
        h = []
        a = h.append
        a('<!doctype html>\n<html lang="el">\n<head>\n<meta charset="utf-8">')
        a('<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">')
        a(f"<title>{esc(title)} — Χρηματιστήριο Αθηνών | Axiogram</title>")
        a(f'<meta name="description" content="{esc(desc)}">')
        a(f'<link rel="canonical" href="{SITE}/anakoinoseis/{sl}/">')
        a('<meta name="theme-color" content="#1a1a35">')
        a('<link rel="icon" type="image/png" sizes="32x32" href="../../icons/favicon-32.png">')
        a(f'<meta property="og:title" content="{esc(title)} — Χρηματιστήριο Αθηνών">')
        a(f'<meta property="og:description" content="{esc(desc)}">')
        a('<link rel="stylesheet" href="../a.css">')
        a("</head>\n<body>\n<div class=\"wrap\">")
        a('<div class="top"><a class="brand" href="../../"><span class="dot"></span>Axiogram</a>'
          '<a href="../">Όλες οι ανακοινώσεις</a></div>')
        a(f"<h1>{esc(title)}</h1>")
        a(f"<p>{esc(intro)}</p>")
        a(f'<p class="upd">Τελευταία ενημέρωση: {esc(upd_gr(ann.get("updated", "")))} · πηγή: Euronext Athens</p>')
        a("<table><thead><tr><th>Ημερομηνία</th><th>Εταιρεία</th><th>Ανακοίνωση</th></tr></thead><tbody>")
        for ts, sym, _k, ttl, slg in rows:
            nm = names.get(sym, sym or "—")
            cell = esc(nm)
            if sym and sym in final:
                cell = f'<a href="../../metoxes/{final[sym]}/">{esc(nm)}</a>'
            url = slg if slg.startswith("http") else base + slg
            a(f'<tr><td class="dt">{ann_date(ts)}</td><td class="co">{cell}</td>'
              f'<td class="ti"><a href="{esc(url)}" target="_blank" rel="noopener nofollow">{esc(ttl)}</a></td></tr>')
        a("</tbody></table>")
        a('<p class="note">Οι τίτλοι και οι σύνδεσμοι προέρχονται από τις επίσημες ανακοινώσεις '
          "των εισηγμένων στο Euronext Athens. Πάτα τον τίτλο για να διαβάσεις την ανακοίνωση στην πηγή.</p>")
        a('<p><a class="go" href="../../">Δες τη ζωντανή αγορά</a></p>')
        a("<footer><p>Ενημερωτικό περιεχόμενο. Δεν αποτελεί επενδυτική συμβουλή "
          "ούτε πρόταση αγοράς ή πώλησης.</p></footer></div>\n</body>\n</html>\n")
        if write_if_changed(os.path.join(D, "anakoinoseis", sl, "index.html"), "\n".join(h)):
            changed += 1

    # σελίδα-κατάλογος
    h = []
    a = h.append
    a('<!doctype html>\n<html lang="el">\n<head>\n<meta charset="utf-8">')
    a('<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">')
    a("<title>Ανακοινώσεις εισηγμένων Χ.Α. | Axiogram</title>")
    a('<meta name="description" content="Αγορές ιδίων μετοχών και συναλλαγές υπόχρεων προσώπων '
      'στο Χρηματιστήριο Αθηνών, συγκεντρωμένες από τις επίσημες ανακοινώσεις.">')
    a(f'<link rel="canonical" href="{SITE}/anakoinoseis/">')
    a('<meta name="theme-color" content="#1a1a35">')
    a('<link rel="icon" type="image/png" sizes="32x32" href="../icons/favicon-32.png">')
    a('<link rel="stylesheet" href="a.css">')
    a('</head>\n<body>\n<div class="wrap">')
    a('<div class="top"><a class="brand" href="../"><span class="dot"></span>Axiogram</a></div>')
    a("<h1>Ανακοινώσεις εισηγμένων</h1>")
    a("<p>Πράγματα που ανακοινώνονται υποχρεωτικά αλλά δεν τα συγκεντρώνει κανείς: "
      "πότε μια εταιρεία αγοράζει δικές της μετοχές, πότε αγοράζουν ή πουλάνε "
      "οι άνθρωποι που τη διοικούν, και ποιος ποντάρει στην πτώση της.</p>")
    a('<div class="rel">')
    for k, (sl, title, desc, _i) in ANN_KINDS.items():
        n = sum(1 for x in ann["a"] if x[2] == k)
        a(f'<a href="{sl}/">{esc(title)} <span>({n})</span></a>')
    if os.path.isfile(os.path.join(D, "anakoinoseis", "short", "index.html")):
        a('<a href="short/">Ανοιχτές θέσεις short</a>')
    a("</div>")
    a("<footer><p>Πηγή: Euronext Athens. Ενημερωτικό περιεχόμενο· δεν αποτελεί επενδυτική συμβουλή.</p></footer>"
      "</div>\n</body>\n</html>\n")
    if write_if_changed(os.path.join(D, "anakoinoseis", "index.html"), "\n".join(h)):
        changed += 1
    write_if_changed(os.path.join(D, "anakoinoseis", "a.css"), CSS + ANN_CSS)
    return changed


ANN_CSS = """
.upd{color:var(--mut);font-size:12.5px;margin:0 0 14px}
table{font-size:14px}
th,td{text-align:left;vertical-align:top;padding:9px 8px 9px 0}
td.dt{white-space:nowrap;color:var(--mut);font-size:12.5px;width:1%}
td.co{white-space:nowrap;width:1%}
td a{text-decoration:none}
.rel a span{color:var(--mut)}
.note{color:var(--mut);font-size:12.5px}
@media (max-width:620px){
 table,thead,tbody,tr,td{display:block}
 thead{display:none}
 tr{border-bottom:1px solid var(--line);padding:10px 0}
 td{border:0;padding:1px 0}
 td.dt{display:inline;font-size:12px}
 td.co{display:inline;white-space:normal}
 td.co::before{content:" · "}
 td.ti{margin-top:4px;font-size:14.5px}
}
"""


def short_page(stocks, sh, final):
    """Δημόσια σελίδα με τις ανοιχτές θέσεις short."""
    cur = (sh or {}).get("cur") or []
    if not cur:
        return 0
    names = {st["sym"]: (st.get("name") or st["sym"]) for st in stocks}
    h = []
    a = h.append
    desc = ("Ποια funds έχουν ανοιχτές θέσεις short σε μετοχές του Χρηματιστηρίου Αθηνών, "
            "με ποσοστό και ημερομηνία, από το δημόσιο μητρώο της Επιτροπής Κεφαλαιαγοράς.")
    a('<!doctype html>\n<html lang="el">\n<head>\n<meta charset="utf-8">')
    a('<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">')
    a("<title>Ανοιχτές θέσεις short στο Χρηματιστήριο Αθηνών | Axiogram</title>")
    a(f'<meta name="description" content="{esc(desc)}">')
    a(f'<link rel="canonical" href="{SITE}/anakoinoseis/short/">')
    a('<meta name="theme-color" content="#1a1a35">')
    a('<link rel="icon" type="image/png" sizes="32x32" href="../../icons/favicon-32.png">')
    a('<meta property="og:title" content="Ανοιχτές θέσεις short στο Χ.Α.">')
    a(f'<meta property="og:description" content="{esc(desc)}">')
    a('<link rel="stylesheet" href="../a.css">')
    a("</head>\n<body>\n<div class=\"wrap\">")
    a('<div class="top"><a class="brand" href="../../"><span class="dot"></span>Axiogram</a>'
      '<a href="../">Όλες οι ανακοινώσεις</a></div>')
    a("<h1>Ανοιχτές θέσεις short</h1>")
    a("<p>Όποιος ποντάρει στην πτώση μιας μετοχής πάνω από ένα όριο είναι υποχρεωμένος να το "
      "δηλώσει, και η θέση του δημοσιοποιείται. Εδώ είναι όσες είναι ανοιχτές αυτή τη στιγμή "
      "σε μετοχές του Χρηματιστηρίου Αθηνών.</p>")
    a(f'<p class="upd">Στοιχεία {esc(gdate(sh.get("asof", "")))} · πηγή: '
      f'<a href="{esc(sh.get("url", ""))}" target="_blank" rel="noopener nofollow">Επιτροπή Κεφαλαιαγοράς</a></p>')
    a("<table><thead><tr><th>Μετοχή</th><th>Ποιος</th><th>Ποσοστό</th><th>Από</th></tr></thead><tbody>")
    for sym, issuer, holder, pct, d in cur:
        nm = names.get(sym, issuer)
        cell = esc(nm)
        if sym and sym in final:
            cell = f'<a href="../../metoxes/{final[sym]}/">{esc(nm)}</a>'
        a(f'<tr><td class="co">{cell}</td><td class="ti">{esc(holder)}</td>'
          f'<td class="dt">{num(pct, 2)}%</td><td class="dt">{gdate(d)}</td></tr>')
    a("</tbody></table>")
    hist = (sh or {}).get("hist") or []
    if hist:
        a("<h2>Πρόσφατο ιστορικό</h2>")
        a("<p>Θέσεις που έχουν δηλωθεί και έκτοτε έκλεισαν ή μειώθηκαν κάτω από το όριο δημοσιοποίησης.</p>")
        a("<table><thead><tr><th>Μετοχή</th><th>Ποιος</th><th>Ποσοστό</th><th>Ημερομηνία</th></tr></thead><tbody>")
        for sym, issuer, holder, pct, d in hist[:120]:
            nm = names.get(sym, issuer)
            cell = esc(nm)
            if sym and sym in final:
                cell = f'<a href="../../metoxes/{final[sym]}/">{esc(nm)}</a>'
            a(f'<tr><td class="co">{cell}</td><td class="ti">{esc(holder)}</td>'
              f'<td class="dt">{num(pct, 2)}%</td><td class="dt">{gdate(d)}</td></tr>')
        a("</tbody></table>")
    a('<p class="note">Δημοσιοποιούνται μόνο οι θέσεις πάνω από το όριο που ορίζει ο ευρωπαϊκός '
      "κανονισμός για τις ανοικτές πωλήσεις. Μικρότερες θέσεις υπάρχουν αλλά δεν δημοσιεύονται.</p>")
    a('<p><a class="go" href="../../">Δες τη ζωντανή αγορά</a></p>')
    a("<footer><p>Πηγή: Επιτροπή Κεφαλαιαγοράς. Ενημερωτικό περιεχόμενο· δεν αποτελεί "
      "επενδυτική συμβουλή.</p></footer></div>\n</body>\n</html>\n")
    return 1 if write_if_changed(os.path.join(D, "anakoinoseis", "short", "index.html"), "\n".join(h)) else 0


def write_if_changed(path, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == body:
                return False
    except Exception:
        pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(body)
    os.replace(tmp, path)
    return True


def main():
    data = load("data.json")
    if not data or not data.get("stocks"):
        print("δεν βρέθηκε data.json", file=sys.stderr)
        return 1
    stocks = [s for s in data["stocks"] if s.get("sym")]
    scr_raw = load("screener.json", {}) or {}
    cols = scr_raw.get("cols") or []
    scr = {}
    for row in scr_raw.get("gr", []):
        o = dict(zip(cols, row))
        if o.get("k"):
            scr[o["k"]] = o
    ext = (load("extras.json", {}) or {}).get("stocks", {})

    # έλεγχος συγκρούσεων στα slugs
    seen, final = {}, {}
    for s in stocks:
        sg = slug(s["sym"])
        if sg in seen:
            sg = sg + "-" + slug(str(len(seen)))
        seen[sg] = s["sym"]
        final[s["sym"]] = sg

    bysec = {}
    for s in stocks:
        sec = (scr.get(s["sym"], {}) or {}).get("sec") or ""
        s["_sec"] = sec
        bysec.setdefault(sec, []).append(s)

    upd = data.get("updated", "")
    shorts = {}
    for row in (load("short.json", {}) or {}).get("cur", []):
        if row[0]:
            shorts.setdefault(row[0], []).append(row)
    changed = 0
    for s in stocks:
        body = page(s, scr, ext, bysec, upd, shorts)
        if write_if_changed(os.path.join(OUT, final[s["sym"]], "index.html"), body):
            changed += 1
    if write_if_changed(os.path.join(OUT, "index.html"), index_page(stocks, bysec)):
        changed += 1
    changed += short_page(stocks, load("short.json", {}) or {}, final)
    ann = load("announcements.json", {}) or {}
    changed += ann_pages(stocks, ann, final)

    # sitemap
    today = date.today().isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemap.org/schemas/sitemap/0.9">'.replace("sitemap.org", "sitemaps.org")]
    for loc, pri in [(SITE + "/", "1.0"), (SITE + "/metoxes/", "0.9")]:
        sm.append(f"<url><loc>{loc}</loc><lastmod>{today}</lastmod><priority>{pri}</priority></url>")
    for s in stocks:
        sm.append(f"<url><loc>{SITE}/metoxes/{final[s['sym']]}/</loc><lastmod>{today}</lastmod>"
                  "<changefreq>daily</changefreq><priority>0.7</priority></url>")
    if (load("announcements.json", {}) or {}).get("a"):
        for sl in [v[0] for v in ANN_KINDS.values()] + ["short", ""]:
            sm.append(f"<url><loc>{SITE}/anakoinoseis/{sl + '/' if sl else ''}</loc>"
                      f"<lastmod>{today}</lastmod><changefreq>daily</changefreq><priority>0.8</priority></url>")
    # ημερήσια δελτία
    dd = os.path.join(D, "deltio")
    if os.path.isdir(dd):
        days = sorted([x for x in os.listdir(dd) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)], reverse=True)
        if days:
            sm.append(f"<url><loc>{SITE}/deltio/</loc><lastmod>{days[0]}</lastmod>"
                      "<changefreq>daily</changefreq><priority>0.8</priority></url>")
        for x in days[:200]:
            sm.append(f"<url><loc>{SITE}/deltio/{x}/</loc><lastmod>{x}</lastmod><priority>0.5</priority></url>")
    sm.append("</urlset>")
    write_if_changed(os.path.join(D, "sitemap.xml"), "\n".join(sm) + "\n")

    write_if_changed(os.path.join(OUT, "p.css"), CSS)
    write_if_changed(os.path.join(OUT, "p.js"), JS)

    write_if_changed(os.path.join(D, "robots.txt"),
                     "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE)

    print(f"σελίδες: {len(stocks)} · άλλαξαν: {changed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
