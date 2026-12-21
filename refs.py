"""Scripture reference parsing, WEBU (default) or KJV lookup/rendering, BibleGateway (NIV) links. Offline: reads data/webu/json or data/kjv/json."""
import re, os, json, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__))
TEXT_DIRS = {"webu": os.path.join(HERE, "data/webu/json"), "kjv": os.path.join(HERE, "data/kjv/json")}
TEXT_NAMES = {"webu": "WEB Update", "kjv": "KJV"}
TEXT = "webu"
JDIR = TEXT_DIRS["webu"]
INDEX = json.load(open(os.path.join(JDIR, "_index.json")))      # name -> code
_indexes = {"webu": INDEX}

def set_text(t):
    """Switch the stored text used by load/render: 'webu' (default) or 'kjv'."""
    global TEXT, JDIR, INDEX
    t = t if t in TEXT_DIRS else "webu"
    if t not in _indexes: _indexes[t] = json.load(open(os.path.join(TEXT_DIRS[t], "_index.json")))
    TEXT = t; JDIR = TEXT_DIRS[t]; INDEX = _indexes[t]
    _cache.clear()
ALIASES = {"Psalm": "Psalms", "Song of Songs": "Song of Solomon", "Song of Solomon": "Song of Solomon", "Ecclesiasticus": "Sirach",
           "Wisdom": "Wisdom of Solomon", "Wisdom of Solomon": "Wisdom of Solomon", "Revelations": "Revelation", "Songs of Solomon": "Song of Solomon"}
SINGLE = {"Obadiah", "Philemon", "2 John", "3 John", "Jude"}
BOOKRE = re.compile(r"^((?:[123]\s+)?[A-Za-z][A-Za-z ]*?)(?:\s+(?=\d)|$)")
_cache = {}

def canon(name):
    name = re.sub(r"\s+", " ", name.strip())
    name = ALIASES.get(name, name)
    return name if name in INDEX else None

def load(book):
    code = INDEX[book]
    key = (TEXT, code)
    if key not in _cache: _cache[key] = json.load(open(os.path.join(JDIR, code + ".json")))
    return _cache[key]

def _clean(spec):
    spec = spec.replace("\u2013", "-").replace("\u2014", "-").replace("(", "").replace(")", "")
    spec = re.sub(r"(?<=\d)[a-z](?![a-z])", "", spec)          # 46b -> 46
    return spec.strip()

def parse_ref(text):
    """'Psalm 89:1-4, 19-26; Luke 1:46b-55' -> list of (book, c1, v1, c2, v2); v None = whole chapter edge.
    Raises ValueError on anything it cannot parse (never guesses)."""
    text = text.replace("\u2013", "-")
    text = re.sub(r"\b([123]) & ([123]) (Thessalonians|Corinthians|Peter|John|Timothy|Samuel|Kings|Chronicles)\b", r"\1 \3; \2 \3", text)
    text = re.sub(r"\b2, 3 John\b", "2 John; 3 John", text)
    text = re.sub(r"\b1, 2 (Thessalonians|Corinthians|Peter|John|Timothy|Samuel|Kings|Chronicles)\b", r"1 \1; 2 \1", text)
    out = []; book = None; verse_mode = False; curc = None
    for item in text.split(";"):
        item = item.strip()
        if not item: continue
        tokens = [t.strip() for t in item.split(",") if t.strip()]
        for ti, tok in enumerate(tokens):
            m = BOOKRE.match(tok) if re.match(r"^(?:[123]\s+)?[A-Za-z]", tok) else None
            spec = tok
            if m:
                b = canon(m.group(1))
                if b is None: raise ValueError("unknown book in %r" % tok)
                book = b; verse_mode = b in SINGLE; curc = 1 if verse_mode else None
                spec = tok[m.end():].strip()
                if not spec:
                    out.append((book, 1, None, 10**6, None)); continue
            elif book is None:
                raise ValueError("no book for %r" % tok)
            elif ti == 0 and not re.match(r"^\d", tok):
                raise ValueError("cannot parse %r" % tok)
            spec = _clean(spec)
            if not spec: continue
            mm = re.match(r"^(\d+)(?::(\d+))?(?:-(\d+)(?::(\d+))?)?$", spec)
            if not mm: raise ValueError("cannot parse spec %r in %r" % (spec, text))
            a, av, b2, bv = mm.groups(); a = int(a)
            if av is not None:                       # A:V...
                curc = a; verse_mode = True; v1 = int(av)
                if b2 is None: out.append((book, a, v1, a, v1))
                elif bv is not None: out.append((book, a, v1, int(b2), int(bv)))   # A:V-B:W
                else: out.append((book, a, v1, a, int(b2)))                         # A:V-W
            elif verse_mode:                          # bare numbers are verses of the current chapter
                out.append((book, curc, a, curc, int(b2) if b2 else a))
            else:                                     # chapters
                out.append((book, a, None, int(b2) if b2 else a, None))
    return out

def sup(n):
    return str(n).translate(str.maketrans("0123456789", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079"))

def verses_in(rng):
    """Yield (book, chapter, verse|0, segs|title) for a range; verse 0 is the psalm title."""
    book, c1, v1, c2, v2 = rng
    bk = load(book)["chapters"]
    last = max(int(c) for c in bk)
    for c in range(c1, min(c2, last) + 1):
        ch = bk.get(str(c))
        if ch is None: raise ValueError("%s %d not in %s" % (book, c, TEXT_NAMES[TEXT]) if TEXT != "webu" else "%s %d not in WEBU" % (book, c))
        nverse = max(int(v) for v in ch["verses"])
        lo = v1 if (c == c1 and v1 is not None) else 1
        hi = v2 if (c == c2 and v2 is not None) else nverse
        if lo > nverse or (hi > nverse and c == c2 and v2 is not None and v2 > nverse):
            raise ValueError("%s %d:%d-%d is not in WEB Update (chapter has %d verses; WEB follows the critical text and some verses are omitted or numbered elsewhere)" % (book, c, lo, hi, nverse) if TEXT == "webu" else "%s %d:%d-%d is not in %s (chapter has %d verses)" % (book, c, lo, hi, TEXT_NAMES[TEXT], nverse))
        if lo == 1 and ch.get("title"): yield (book, c, 0, ch["title"])
        for v in range(lo, min(hi, nverse) + 1):
            segs = ch["verses"].get(str(v))
            if segs is None: continue
            yield (book, c, v, segs)

def count_verses(text):
    n = 0
    for r in parse_ref(text):
        n += sum(1 for _, _, v, _ in verses_in(r) if v)
    return n

def render(text, chapter_headings=None):
    """Full WEBU text for a reference (all comma/semicolon parts) as Markdown. Verse numbers as superscripts; poetry kept as lines."""
    ranges = parse_ref(text)
    multi = len({(r[0], c) for r in ranges for c in range(r[1], min(r[3], load(r[0])["chapters"] and max(int(x) for x in load(r[0])["chapters"])) + 1)}) > 1
    blocks = []   # each: [kind, [lines]]
    last_ch = None
    def newblock(kind):
        blocks.append([kind, [""]])
    for r in ranges:
        for book, c, v, segs in verses_in(r):
            if chapter_headings is None: show_ch = multi
            else: show_ch = chapter_headings
            if (book, c) != last_ch:
                if show_ch:
                    blocks.append(["head", ["**%s %d**" % ("Psalm" if book == "Psalms" else book, c)]])
                last_ch = (book, c); first_in_ch = True
                blocks.append(["start", None])  # forces new block next
            if v == 0:
                blocks.append(["title", ["*%s*" % segs]]); continue
            for si, (mk, t) in enumerate(segs):
                if not t: continue
                lab = (sup(v) + "\u202f") if si == 0 else ""
                cur = blocks[-1] if blocks and blocks[-1][0] in ("prose", "poetry") else None
                if mk.startswith("q"):
                    if cur is None or cur[0] != "poetry": blocks.append(["poetry", []]); cur = blocks[-1]
                    ind = {"q1": "", "q2": "\u2003", "q3": "\u2003\u2003"}.get(mk, "")
                    cur[1].append(ind + lab + t)
                elif mk == "p" or cur is None or (mk in ("m", "nb") and cur[0] == "poetry"):
                    blocks.append(["prose", [lab + t]])
                else:  # continuation inside current block
                    if cur[0] == "prose": cur[1][-1] = (cur[1][-1] + " " + lab + t).strip()
                    else: cur[1].append(lab + t)
    paras = []
    for kind, lines in blocks:
        if kind == "start" or not lines: continue
        paras.append("  \n".join(lines) if kind in ("poetry",) else " ".join(lines))
    return "\n\n".join(paras)

def nice(text):
    return re.sub(r"\s+", " ", text.replace("\u2013", "-").replace("(", "").replace(")", "")).strip()

def niv_link(text):
    q = re.sub(r"(?<=\d)[a-z](?![a-z])", "", nice(text))
    q = urllib.parse.quote_plus(q, safe="-")
    return "https://www.biblegateway.com/passage/?search=%s&version=NIV" % q

def split_items(text):
    """Semicolon-separated passages sharing a book prefix -> separate displayable items, keeping the book prefix for bare chapter:verse items."""
    items = []; book = None
    for it in [x.strip() for x in text.split(";") if x.strip()]:
        m = BOOKRE.match(it) if re.match(r"^(?:[123]\s+)?[A-Za-z]", it) else None
        if m and canon(m.group(1)): book = m.group(1).strip(); items.append(it)
        elif book: items.append(book + " " + it)
        else: items.append(it)
    return items
