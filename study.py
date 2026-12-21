#!/usr/bin/env python3
"""Chaplain study tools: local concordance, Strong's lexicons, Easton's Bible Dictionary,
cross-references, and study links. Standard library only; fully offline except nothing is fetched.

Data folder: $CHAPLAIN_DIR if set, otherwise the folder containing this script.
  concordance <query> [--version webu|kjv] [--book BOOK] [--limit N]   (whole-word match; matched words shown in **bold**)
  lexicon <query> [--lang hebrew|greek] [--limit N] [--full]
  dict <term> [--limit N] [--full]
  xref <ref> [--limit N] [--text]
  links <passage> [--version kjv|web|niv|esv]

Every result is read from the stored sources (WEB Update / KJV text, Strong's Hebrew and Greek dictionaries,
Easton's 1897, OpenBible.info cross-references). If nothing matches, the tool says so.
"""
import argparse, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("CHAPLAIN_DIR") or HERE
STUDY = os.path.join(BASE, "data", "study")
TEXT_DIRS = {"webu": os.path.join(BASE, "data", "webu", "json"), "kjv": os.path.join(BASE, "data", "kjv", "json")}
TEXT_NAMES = {"webu": "WEB Update", "kjv": "KJV"}

# 66-book Protestant canon in canonical order (codes as stored in data/webu and data/kjv)
CANON = ["GEN", "EXO", "LEV", "NUM", "DEU", "JOS", "JDG", "RUT", "1SA", "2SA", "1KI", "2KI", "1CH", "2CH",
         "EZR", "NEH", "EST", "JOB", "PSA", "PRO", "ECC", "SNG", "ISA", "JER", "LAM", "EZK", "DAN", "HOS",
         "JOL", "AMO", "OBA", "JON", "MIC", "NAM", "HAB", "ZEP", "HAG", "ZEC", "MAL", "MAT", "MRK", "LUK",
         "JHN", "ACT", "ROM", "1CO", "2CO", "GAL", "EPH", "PHP", "COL", "1TH", "2TH", "1TI", "2TI", "TIT",
         "PHM", "HEB", "JAS", "1PE", "2PE", "1JN", "2JN", "3JN", "JUD", "REV"]
SINGLE = {"OBA", "PHM", "2JN", "3JN", "JUD"}

# OpenBible.info abbreviations -> stored book codes
OB_CODES = {"Gen": "GEN", "Exod": "EXO", "Lev": "LEV", "Num": "NUM", "Deut": "DEU", "Josh": "JOS", "Judg": "JDG",
            "Ruth": "RUT", "1Sam": "1SA", "2Sam": "2SA", "1Kgs": "1KI", "2Kgs": "2KI", "1Chr": "1CH", "2Chr": "2CH",
            "Ezra": "EZR", "Neh": "NEH", "Esth": "EST", "Job": "JOB", "Ps": "PSA", "Prov": "PRO", "Eccl": "ECC",
            "Song": "SNG", "Isa": "ISA", "Jer": "JER", "Lam": "LAM", "Ezek": "EZK", "Dan": "DAN", "Hos": "HOS",
            "Joel": "JOL", "Amos": "AMO", "Obad": "OBA", "Jonah": "JON", "Mic": "MIC", "Nah": "NAM", "Hab": "HAB",
            "Zeph": "ZEP", "Hag": "HAG", "Zech": "ZEC", "Mal": "MAL", "Matt": "MAT", "Mark": "MRK", "Luke": "LUK",
            "John": "JHN", "Acts": "ACT", "Rom": "ROM", "1Cor": "1CO", "2Cor": "2CO", "Gal": "GAL", "Eph": "EPH",
            "Phil": "PHP", "Col": "COL", "1Thess": "1TH", "2Thess": "2TH", "1Tim": "1TI", "2Tim": "2TI",
            "Titus": "TIT", "Phlm": "PHM", "Heb": "HEB", "Jas": "JAS", "1Pet": "1PE", "2Pet": "2PE",
            "1John": "1JN", "2John": "2JN", "3John": "3JN", "Jude": "JUD", "Rev": "REV"}
CODE_OB = {v: k for k, v in OB_CODES.items()}

# STEPBible reference abbreviations (as used in stepbible.org links)
STEP_ABBR = {"GEN": "Gen", "EXO": "Exo", "LEV": "Lev", "NUM": "Num", "DEU": "Deu", "JOS": "Jos", "JDG": "Jdg",
             "RUT": "Rut", "1SA": "1Sa", "2SA": "2Sa", "1KI": "1Ki", "2KI": "2Ki", "1CH": "1Ch", "2CH": "2Ch",
             "EZR": "Ezr", "NEH": "Neh", "EST": "Est", "JOB": "Job", "PSA": "Psa", "PRO": "Pro", "ECC": "Ecc",
             "SNG": "Sng", "ISA": "Isa", "JER": "Jer", "LAM": "Lam", "EZK": "Ezk", "DAN": "Dan", "HOS": "Hos",
             "JOL": "Joe", "AMO": "Amo", "OBA": "Oba", "JON": "Jon", "MIC": "Mic", "NAM": "Nam", "HAB": "Hab",
             "ZEP": "Zep", "HAG": "Hag", "ZEC": "Zec", "MAL": "Mal", "MAT": "Mat", "MRK": "Mrk", "LUK": "Luk",
             "JHN": "Jhn", "ACT": "Act", "ROM": "Rom", "1CO": "1Co", "2CO": "2Co", "GAL": "Gal", "EPH": "Eph",
             "PHP": "Php", "COL": "Col", "1TH": "1Th", "2TH": "2Th", "1TI": "1Ti", "2TI": "2Ti", "TIT": "Tit",
             "PHM": "Phm", "HEB": "Heb", "JAS": "Jas", "1PE": "1Pe", "2PE": "2Pe", "1JN": "1Jn", "2JN": "2Jn",
             "3JN": "3Jn", "JUD": "Jud", "REV": "Rev"}

# Blue Letter Bible chapter URL codes (checked Dec 21, 2026)
BLB_CODES = dict(STEP_ABBR)
BLB_CODES = {k: v.lower() for k, v in STEP_ABBR.items()}
BLB_CODES.update({"JDG": "jdg", "EZK": "eze", "JOL": "joe", "NAM": "nah", "SNG": "sng", "JUD": "jud", "MRK": "mrk"})


def die(msg, code=2):
    print("Error: " + msg, file=sys.stderr)
    sys.exit(code)


def load_json(path):
    if not os.path.exists(path):
        die("missing data file %s (run build_study.py?)" % path)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fold(s):
    """Lowercase, strip accents and punctuation-like marks, for matching."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.lower()


# ------------------------------------------------------------------ references
_books_cache = {}

def book_index(version="webu"):
    if version not in _books_cache:
        idx = load_json(os.path.join(TEXT_DIRS[version], "_index.json"))
        _books_cache[version] = idx
    return _books_cache[version]


ALIASES = {"psalm": "Psalms", "ps": "Psalms", "song of songs": "Song of Solomon", "canticles": "Song of Solomon",
           "revelations": "Revelation", "gospel of john": "John", "gospel of luke": "Luke",
           "gospel of matthew": "Matthew", "gospel of mark": "Mark"}
ABBR = {"gen": "Genesis", "ge": "Genesis", "ex": "Exodus", "exo": "Exodus", "exod": "Exodus", "lev": "Leviticus",
        "num": "Numbers", "deut": "Deuteronomy", "deu": "Deuteronomy", "josh": "Joshua", "jos": "Joshua",
        "judg": "Judges", "jdg": "Judges", "rut": "Ruth", "sam": "Samuel", "kgs": "Kings", "ki": "Kings",
        "chr": "Chronicles", "ezr": "Ezra", "neh": "Nehemiah", "est": "Esther", "esth": "Esther",
        "psa": "Psalms", "psalm": "Psalms", "prov": "Proverbs", "pro": "Proverbs", "eccl": "Ecclesiastes",
        "ecc": "Ecclesiastes", "song": "Song of Solomon", "isa": "Isaiah", "jer": "Jeremiah", "lam": "Lamentations",
        "ezek": "Ezekiel", "eze": "Ezekiel", "ezk": "Ezekiel", "dan": "Daniel", "hos": "Hosea", "joel": "Joel",
        "joe": "Joel", "jol": "Joel", "amo": "Amos", "obad": "Obadiah", "oba": "Obadiah", "jon": "Jonah",
        "mic": "Micah", "nah": "Nahum", "nam": "Nahum", "hab": "Habakkuk", "zeph": "Zephaniah", "zep": "Zephaniah",
        "hag": "Haggai", "zech": "Zechariah", "zec": "Zechariah", "mal": "Malachi", "matt": "Matthew",
        "mat": "Matthew", "mt": "Matthew", "mk": "Mark", "mrk": "Mark", "luk": "Luke", "lk": "Luke",
        "jhn": "John", "jn": "John", "act": "Acts", "rom": "Romans", "ro": "Romans", "cor": "Corinthians",
        "gal": "Galatians", "eph": "Ephesians", "phil": "Philippians", "php": "Philippians", "col": "Colossians",
        "thess": "Thessalonians", "thes": "Thessalonians", "tim": "Timothy", "tit": "Titus", "phlm": "Philemon",
        "phm": "Philemon", "heb": "Hebrews", "jas": "James", "pet": "Peter", "jn1": "John", "jud": "Jude",
        "rev": "Revelation"}


def canon_book(name, version="webu"):
    idx = book_index(version)
    n = re.sub(r"\s+", " ", name.strip()).rstrip(".")
    # numbered books: "1 John", "1John", "I John", "II Cor" (Roman numerals only when followed by a space,
    # so "Isaiah" is not read as "I saiah")
    n = re.sub(r"^([123])\s*(?=[A-Za-z])", r"\1 ", n)
    n = re.sub(r"^(I{1,3}|i{1,3})\s+", lambda m: str(len(m.group(1))) + " ", n)
    n = re.sub(r"^(\d)(?=[A-Za-z])", r"\1 ", n)
    low = n.lower()
    if low in ALIASES:
        return ALIASES[low]
    for b in idx:
        if b.lower() == low:
            return b
    m = re.match(r"^([123] )?(.+)$", low)
    prefix, rest = (m.group(1) or ""), m.group(2).rstrip(".")
    if rest in ABBR:
        cand = prefix + ABBR[rest]
        for b in idx:
            if b.lower() == cand.lower():
                return b
    if len(low) >= 3:
        hits = [b for b in idx if b.lower().startswith(low)]
        if len(hits) == 1:
            return hits[0]
    return None


def code_of(book, version="webu"):
    return book_index(version)[book]


REF_RE = re.compile(r"^\s*((?:[123]\s*|(?:I{1,3}|i{1,3})\s+)?[A-Za-z][A-Za-z .]*?)\.?\s*(\d+)(?:\s*[:.]\s*(\d+)\s*[a-d]?)?"
                    r"(?:\s*[-\u2013\u2014]\s*(?:(\d+)\s*[:.]\s*)?(\d+)\s*[a-d]?)?\s*$")


def parse_passage(text, version="webu"):
    """Return (book, code, c1, v1, c2, v2). v1/v2 None = whole chapter. Raises ValueError."""
    t = text.strip()
    m = REF_RE.match(t)
    if not m:
        # single-chapter books: "Jude 3", "Obadiah 1-5"
        m2 = re.match(r"^\s*((?:[123]\s*)?[A-Za-z][A-Za-z ]*?)\s+(\d+)(?:\s*[-\u2013]\s*(\d+))?\s*$", t)
        if m2:
            b = canon_book(m2.group(1), version)
            if b and code_of(b, version) in SINGLE:
                v1 = int(m2.group(2)); v2 = int(m2.group(3)) if m2.group(3) else v1
                return b, code_of(b, version), 1, v1, 1, v2
        if re.match(r"^\s*(?:[123]\s*)?[A-Za-z][A-Za-z .]*\s*$", t):
            b = canon_book(t, version)
            if b:
                return b, code_of(b, version), 1, None, None, None
        raise ValueError("cannot parse reference %r" % text)
    book = canon_book(m.group(1), version)
    if not book:
        raise ValueError("unknown book in %r" % text)
    code = code_of(book, version)
    a, av, b2, bv = int(m.group(2)), m.group(3), m.group(4), m.group(5)
    if code in SINGLE and av is None:
        return book, code, 1, a, 1, int(bv) if bv else a
    if av is None:
        if bv is None:
            return book, code, a, None, a, None          # whole chapter
        return book, code, a, None, int(bv), None        # chapter range
    v1 = int(av)
    if bv is None:
        return book, code, a, v1, a, v1
    if b2 is not None:
        return book, code, a, v1, int(b2), int(bv)
    return book, code, a, v1, a, int(bv)


def load_book(code, version="webu"):
    return load_json(os.path.join(TEXT_DIRS[version], code + ".json"))


def verse_text(segs):
    if isinstance(segs, str):
        return segs
    return " ".join(s[1] for s in segs).strip()


def get_verse(code, c, v, version="webu"):
    ch = load_book(code, version)["chapters"].get(str(c))
    if not ch:
        return None
    segs = ch["verses"].get(str(v))
    return verse_text(segs) if segs else None


def ref_label(book, code, c, v):
    if code in SINGLE:
        return "%s %d" % (book, v)
    return "%s %d:%d" % (book, c, v)


# ------------------------------------------------------------------ concordance
APOS = "'\u2019\u02bc"

def norm_text(s):
    """Accent-folded lowercase text with punctuation turned into single spaces (apostrophes dropped),
    plus an index map from each normalised character back to the original string."""
    out, idx = [], []
    prev_space = True
    for i, ch in enumerate(s):
        if ch in APOS:
            continue
        f = fold(ch)
        if not f or not all(c.isalnum() for c in f):
            if not prev_space:
                out.append(" "); idx.append(i); prev_space = True
            continue
        for c in f:
            out.append(c); idx.append(i)
        prev_space = False
    if out and out[-1] == " ":
        out.pop(); idx.pop()
    return "".join(out), idx


def norm_words(s):
    return norm_text(s)[0].split()


def highlight(text, spans):
    if not spans:
        return text
    res, last = [], 0
    for a, b in spans:
        if a < last:
            continue
        res.append(text[last:a]); res.append("**" + text[a:b] + "**"); last = b
    res.append(text[last:])
    return "".join(res)


def cmd_concordance(a):
    version = a.version
    q = norm_words(a.query)
    if not q:
        die("empty concordance query")
    idx = book_index(version)
    codes = [c for c in CANON if os.path.exists(os.path.join(TEXT_DIRS[version], c + ".json"))]
    extra = []
    if a.book:
        b = canon_book(a.book, version)
        if not b:
            die("unknown book %r" % a.book)
        codes = [code_of(b, version)]
    code_name = {v: k for k, v in idx.items()}
    pat = r"(?<!\w)" + r"\s+".join(re.escape(w) for w in q) + r"(?!\w)"
    rx = re.compile(pat)
    hits = []
    total = 0
    for code in codes:
        bk = load_book(code, version)
        name = bk.get("name") or code_name.get(code, code)
        for c in sorted(bk["chapters"], key=int):
            ch = bk["chapters"][c]
            for v in sorted(ch["verses"], key=int):
                text = verse_text(ch["verses"][v])
                words, imap = norm_text(text)
                ms = list(rx.finditer(words))
                if ms:
                    total += len(ms)
                    spans = [(imap[m.start()], imap[m.end() - 1] + 1) for m in ms]
                    hits.append((name, code, int(c), int(v), highlight(text, spans), len(ms)))
    scope = (" in " + a.book) if a.book else ""
    print('Concordance: "%s" (%s%s)' % (a.query, TEXT_NAMES[version], scope))
    if not hits:
        print("No matches found.")
        return
    print("%d occurrence%s in %d verse%s%s" % (total, "" if total == 1 else "s", len(hits), "" if len(hits) == 1 else "s",
                                             "" if len(hits) <= a.limit else "; showing first %d" % a.limit))
    for name, code, c, v, text, n in hits[:a.limit]:
        print("- %s  %s" % (ref_label(name, code, c, v), text))


# ------------------------------------------------------------------ lexicon
def norm_strong(q):
    m = re.match(r"^\s*([HGhg])\s*0*(\d+)\s*([A-Za-z]?)\s*$", q)
    if not m:
        return None
    return m.group(1).upper() + str(int(m.group(2))) + m.group(3).upper()


def fold_translit(s):
    s = fold(s).replace(".", "").replace("-", "").replace("'", "").replace("\u02be", "").replace("\u02bf", "")
    return re.sub(r"[^a-z]", "", s)


def script_key(s):
    """Normalize Greek or Hebrew script for matching: decompose, drop accents, vowel points and
    cantillation marks (combining marks), casefold, treat final sigma as sigma, and drop spaces,
    maqaf and punctuation."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = unicodedata.normalize("NFC", s).casefold().replace("ς", "σ")
    return "".join(ch for ch in s if ch.isalnum())


def is_greek_or_hebrew(s):
    return any("Ͱ" <= ch <= "Ͽ" or "ἀ" <= ch <= "῿" or "֐" <= ch <= "׿" for ch in s)


def cmd_lexicon(a):
    langs = [a.lang] if a.lang else ["hebrew", "greek"]
    data = {l: load_json(os.path.join(STUDY, "lexicon-%s.json" % l))["entries"] for l in langs}
    sn = norm_strong(a.query)
    results = []
    if sn:
        lang = "hebrew" if sn[0] == "H" else "greek"
        if lang not in data:
            print("No %s entry for %s (language filter is %s)." % (lang, sn, a.lang))
            return
        results = [(lang, e) for e in data[lang] if e["id"] == sn]
        title = "Strong's %s" % sn
        if not results and sn[-1].isalpha():
            base = sn[:-1]
            results = [(lang, e) for e in data[lang] if e["id"] == base]
            if results:
                print("Note: Strong's numbers here have no letter suffixes, so %s is shown as %s." % (sn, base))
                title = "Strong's %s" % base
    else:
        q = a.query.strip()
        sq = script_key(q) if is_greek_or_hebrew(q) else ""
        fq = fold(q)
        tq = fold_translit(q)
        qw = norm_words(q)
        scored = []
        for l in langs:
            for e in data[l]:
                if e["word"] == q:
                    scored.append((0, l, e)); continue
                if sq and sq in [script_key(part) for part in re.split(r"[,;]", e["word"])] + [script_key(e["word"])]:
                    scored.append((0, l, e)); continue
                tt = fold_translit(e["translit"])
                ts = tt.replace("c", "s")          # Strong's Hebrew transliteration writes samekh as c-cedilla
                if tq and (tt == tq or ts == tq or ts == tq.replace("c", "s")):
                    scored.append((1, l, e)); continue
                dw = norm_words(e["def"])
                if qw and dw[:len(qw)] == qw:
                    scored.append((2, l, e)); continue
                if len(fq) >= 3 and re.search(r"(?<!\w)" + re.escape(fq) + r"(?!\w)", " ".join(dw)):
                    scored.append((3, l, e)); continue
                if tq and len(tq) >= 3 and (tt.startswith(tq) or ts.startswith(tq.replace("c", "s"))):
                    scored.append((4, l, e)); continue
                kw = norm_words(e.get("kjv", ""))
                if len(fq) >= 3 and fq in kw:
                    scored.append((5, l, e)); continue
                if tq and len(tq) >= 4 and (tq in tt or tq.replace("c", "s") in ts):
                    scored.append((6, l, e)); continue
        scored.sort(key=lambda x: (x[0], x[1] != "hebrew", int(x[2]["id"][1:])))
        results = [(l, e) for _, l, e in scored]
        title = 'Strong\'s dictionary search: "%s"' % a.query
    print(title + (" (%s)" % a.lang if a.lang else ""))
    if not results:
        print("No lexicon entry found.")
        return
    print("%d entr%s%s" % (len(results), "y" if len(results) == 1 else "ies",
                           "" if len(results) <= a.limit else "; showing first %d" % a.limit))
    for l, e in results[:a.limit]:
        pron = ("  [%s]" % e["pron"]) if e.get("pron") else ""
        print("- %s  %s  %s%s" % (e["id"], e["word"], e["translit"], pron))
        lines = []
        if e.get("def"):
            lines.append(e["def"])
        if e.get("derivation"):
            lines.append("Derivation: " + e["derivation"])
        if e.get("kjv"):
            lines.append("KJV rendering: " + e["kjv"])
        if e.get("note"):
            lines.append("Note: " + e["note"])
        d = "\n".join(lines)
        if not a.full and len(d) > 900:
            cut = d[:900]
            cut = cut[:cut.rfind(" ")] if " " in cut else cut
            d = cut + " ... [shortened; use --full for the complete entry]"
        for ln in d.split("\n"):
            print("    " + ln)


# ------------------------------------------------------------------ Easton's
def cmd_dict(a):
    E = load_json(os.path.join(STUDY, "easton.json"))["entries"]
    def dk(s):
        return re.sub(r"\s+", " ", re.sub(r"[-‐-―]", " ", fold(s))).strip()
    q = dk(a.term)
    if not q:
        print('Easton\'s Bible Dictionary (1897): "%s"' % a.term)
        print("No dictionary entry found.")
        return
    exact = [e for e in E if dk(e["term"]) == q]
    prefix = [e for e in E if e not in exact and dk(e["term"]).startswith(q)]
    substr = [e for e in E if e not in exact and e not in prefix and q in dk(e["term"])]
    body = []
    if not (exact or prefix or substr) and len(q) >= 3:
        body = [e for e in E if re.search(r"(?<!\w)" + re.escape(q) + r"(?!\w)", fold(e["text"]))]
    print('Easton\'s Bible Dictionary (1897): "%s"' % a.term)
    groups = [("exact", exact), ("starts with", prefix), ("contains in headword", substr), ("mentioned in entry text", body)]
    shown = 0
    total = sum(len(g) for _, g in groups)
    if not total:
        print("No entry found.")
        return
    for label, g in groups:
        if not g:
            continue
        print("%s: %d" % (label, len(g)))
        for e in g:
            if shown >= a.limit:
                print("(more entries not shown; raise --limit)")
                return
            shown += 1
            print("- %s" % e["term"])
            t = e["text"]
            if not a.full and len(t) > 1500:
                t = t[:1500]
                t = t[:t.rfind(" ")] + " ... [shortened; use --full for the complete entry]"
            for p in t.split("\n\n"):
                print("    " + p)


# ------------------------------------------------------------------ cross-references
def ob_point(code, c, v):
    return "%s.%d.%d" % (CODE_OB[code], c, v)


def ob_to_label(p):
    m = re.match(r"^(\w+)\.(\d+)\.(\d+)$", p)
    if not m:
        return p
    code = OB_CODES.get(m.group(1))
    if not code:
        return p
    name = {v: k for k, v in book_index("webu").items()}.get(code, code)
    if code in SINGLE:
        return "%s %s" % (name, m.group(3))
    return "%s %s:%s" % (name, m.group(2), m.group(3))


def ob_target_label(t):
    if "-" in t:
        a, b = t.split("-", 1)
        la, lb = ob_to_label(a), ob_to_label(b)
        ma, mb = re.match(r"^(\w+)\.", a), re.match(r"^(\w+)\.", b)
        if ma and mb and ma.group(1) == mb.group(1):
            # same book: drop repeated book name
            name = lb.split(" ")[0] if not lb[0].isdigit() else " ".join(lb.split(" ")[:2])
            if lb.startswith(name + " "):
                lb = lb[len(name) + 1:]
        return "%s-%s" % (la, lb)
    return ob_to_label(t)


def ob_target_verses(t):
    """Yield (code, c, v) for verses in an OpenBible target (single or range)."""
    def pt(p):
        m = re.match(r"^(\w+)\.(\d+)\.(\d+)$", p)
        return (OB_CODES.get(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None
    if "-" not in t:
        p = pt(t)
        if p and p[0]:
            yield p
        return
    a, b = t.split("-", 1)
    pa, pb = pt(a), pt(b)
    if not pa or not pb or not pa[0] or pa[0] != pb[0]:
        if pa and pa[0]:
            yield pa
        return
    code = pa[0]
    if pa[1] == pb[1]:
        for v in range(pa[2], pb[2] + 1):
            yield (code, pa[1], v)
    else:
        yield pa   # multi-chapter range: show the first verse only


def cmd_xref(a):
    X = load_json(os.path.join(STUDY, "xref.json"))["index"]
    try:
        book, code, c1, v1, c2, v2 = parse_passage(a.ref)
    except ValueError as ex:
        die(str(ex))
    if code not in CODE_OB:
        die("%s is not covered by the cross-reference data (66-book canon only)" % book)
    if v1 is None:
        die("give a verse, e.g. \"%s %d:1\"" % (book, c1))
    keys = []
    if c1 == c2:
        keys = [ob_point(code, c1, v) for v in range(v1, v2 + 1)]
    else:
        keys = [ob_point(code, c1, v1)]
        print("Note: range spans chapters; showing cross-references for the first verse only.")
    label = ref_label(book, code, c1, v1) + ("" if (c1, v1) == (c2, v2) else "-%s" % (v2 if c1 == c2 else "%d:%d" % (c2, v2)))
    print("Cross-references for %s (OpenBible.info, mostly Treasury of Scripture Knowledge)" % label)
    merged = {}
    for k in keys:
        for tgt, votes in X.get(k, []):
            if tgt not in merged or votes > merged[tgt]:
                merged[tgt] = votes
    ranked = sorted(merged.items(), key=lambda x: -x[1])
    if not ranked:
        print("No cross-references found.")
        return
    print("%d related passage%s%s" % (len(ranked), "" if len(ranked) == 1 else "s",
                                      "" if len(ranked) <= a.limit else "; showing top %d" % a.limit))
    for tgt, votes in ranked[:a.limit]:
        print("- %s  (votes %d)" % (ob_target_label(tgt), votes))
        if a.text:
            vs = list(ob_target_verses(tgt))
            for i, (tc, c, v) in enumerate(vs[:6]):
                t = get_verse(tc, c, v, "webu")
                if t:
                    nm = {vv: kk for kk, vv in book_index("webu").items()}.get(tc, tc)
                    print("    %s  %s" % (ref_label(nm, tc, c, v), t))
            if len(vs) > 6:
                print("    ... (%d more verses in this range)" % (len(vs) - 6))


# ------------------------------------------------------------------ links
def cmd_links(a):
    try:
        book, code, c1, v1, c2, v2 = parse_passage(a.passage)
    except ValueError as ex:
        die(str(ex))
    if code not in STEP_ABBR:
        die("%s is outside the 66-book canon used for these links" % book)
    sb = STEP_ABBR[code]
    if v1 is None:
        step_ref = "%s.%d" % (sb, c1) if (c2 in (None, c1)) else "%s.%d-%s.%d" % (sb, c1, sb, c2)
    elif (c1, v1) == (c2, v2):
        step_ref = "%s.%d.%d" % (sb, c1, v1)
    elif c1 == c2:
        step_ref = "%s.%d.%d-%s.%d.%d" % (sb, c1, v1, sb, c2, v2)
    else:
        step_ref = "%s.%d.%d-%s.%d.%d" % (sb, c1, v1, sb, c2, v2)
    step = "https://www.stepbible.org/?q=reference=" + step_ref
    blb_code = BLB_CODES[code]
    ver = a.version
    if v1 is None:
        tail = "%d/" % c1
    elif c1 != c2:
        tail = "%d/%d/" % (c1, v1)
    elif v1 == v2:
        tail = "%d/%d/" % (c1, v1)
    else:
        tail = "%d/%d-%d/" % (c1, v1, v2)
    blb = "https://www.blueletterbible.org/%s/%s/%s" % (ver, blb_code, tail)
    label = book + " " + (("%d" % c1) if v1 is None else ref_label("", code, c1, v1).strip())
    if (c2, v2) != (c1, v1) and c2 is not None:
        label += "-" + (("%d:%d" % (c2, v2)) if (c1 != c2 and v2 is not None) else ("%d" % (v2 if v2 is not None else c2)))
    print("Study links for %s" % label.strip())
    print("- STEPBible: " + step)
    print("- Blue Letter Bible: " + blb)
    if c1 != c2 and v1 is not None:
        print("  (Blue Letter Bible link opens the first chapter of the range.)")


def main():
    p = argparse.ArgumentParser(description="Chaplain local Bible study tools")
    sp = p.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("concordance"); c.add_argument("query")
    c.add_argument("--version", choices=["webu", "kjv"], default="webu")
    c.add_argument("--book"); c.add_argument("--limit", type=int, default=20)
    l = sp.add_parser("lexicon"); l.add_argument("query")
    l.add_argument("--lang", choices=["hebrew", "greek"]); l.add_argument("--limit", type=int, default=10)
    l.add_argument("--full", action="store_true")
    d = sp.add_parser("dict"); d.add_argument("term"); d.add_argument("--limit", type=int, default=5)
    d.add_argument("--full", action="store_true")
    x = sp.add_parser("xref"); x.add_argument("ref"); x.add_argument("--limit", type=int, default=10)
    x.add_argument("--text", action="store_true", help="show WEB Update text of the related passages")
    k = sp.add_parser("links"); k.add_argument("passage")
    k.add_argument("--version", choices=["kjv", "web", "niv", "esv"], default="kjv")
    a = p.parse_args()
    {"concordance": cmd_concordance, "lexicon": cmd_lexicon, "dict": cmd_dict, "xref": cmd_xref, "links": cmd_links}[a.cmd](a)


if __name__ == "__main__":
    main()
