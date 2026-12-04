"""Ασφαλής ανάγνωση και εγγραφή των αρχείων δεδομένων.

Τρία προβλήματα λύνει:

1. Μισογραμμένο αρχείο. Η εγγραφή γίνεται σε προσωρινό αρχείο και μετά
   μετονομάζεται, που είναι ατομική πράξη: μια διακοπή αφήνει το παλιό αρχείο
   ανέπαφο αντί για μισό καινούργιο.
2. Χαλασμένο αρχείο που γίνεται κενό. Το `read_json` ξεχωρίζει το αρχείο που
   λείπει (επιστρέφει την προεπιλογή) από το αρχείο που δεν διαβάζεται (σκάει),
   ώστε το script να μη χτίσει πάνω σε κενό και να σβήσει καλά δεδομένα.
3. Ελλιπής λήψη που σκεπάζει μια καλή. Το `enough` συγκρίνει με το προηγούμενο
   αρχείο και λέει όχι όταν τα νέα δεδομένα είναι πολύ λιγότερα.
"""
import json, os, tempfile


def read_json(path, default=None):
    """Αρχείο που λείπει → default. Αρχείο που δεν διαβάζεται → σφάλμα."""
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, data, **kw):
    """Γράφει ατομικά: προσωρινό αρχείο δίπλα στο κανονικό και μετονομασία."""
    kw.setdefault("ensure_ascii", False)
    kw.setdefault("separators", (",", ":"))
    _atomic(path, lambda f: json.dump(data, f, **kw))


def write_text(path, text):
    _atomic(path, lambda f: f.write(text))


def _atomic(path, fill):
    d = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            fill(f)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def count_before(path, key=None):
    """Πόσα στοιχεία είχε το αρχείο πριν. 0 αν λείπει ή δεν διαβάζεται."""
    try:
        d = read_json(path)
    except Exception:
        return 0
    if key and isinstance(d, dict):
        d = d.get(key)
    try:
        return len(d)
    except TypeError:
        return 0


def enough(path, n, key=None, ratio=0.8, label=""):
    """True αν τα νέα δεδομένα δεν είναι ύποπτα λιγότερα από τα προηγούμενα."""
    was = count_before(path, key)
    if was and n < was * ratio:
        print("ΔΕΝ ΓΡΑΦΕΤΑΙ το %s: %d στοιχεία αντί για %d που είχε. Κρατιούνται τα παλιά."
              % (label or path, n, was))
        return False
    return True
