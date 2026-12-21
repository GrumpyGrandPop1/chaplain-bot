#!/usr/bin/env python3
"""Parse eBible.org eng-kjv_usfm.zip (King James Version; only the 66 Protestant canon books are stored, no Apocrypha) into data/kjv/json/<CODE>.json (one file per book).
Format: {"code","name","chapters":{"1":{"title":str|None,"verses":{"1":[[marker,text],...]}}}}
Markers: p (paragraph start), q1/q2/q3 (poetry line), m/nb (continuation, no new paragraph).
Footnotes, cross references, Strong's numbers and character markup are stripped; text itself is unchanged."""
import zipfile, re, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ZIP = os.path.join(HERE, "data/kjv/eng-kjv_usfm.zip")
OUT = os.path.join(HERE, "data/kjv/json")
os.makedirs(OUT, exist_ok=True)

def clean(s):
    s = re.sub(r"\\f\s.*?\\f\*", "", s)          # footnotes
    s = re.sub(r"\\x\s.*?\\x\*", "", s)          # cross refs
    s = re.sub(r"\\\+?wh\s.*?\\\+?wh\*", "", s)  # Hebrew word glosses
    s = re.sub(r"\\\+?w\s+([^|\\]*?)\|[^\\]*?\\\+?w\*", r"\1", s)  # \w word|strong="H1"\w* (also \+w nested)
    s = re.sub(r"\\\+?w\*", "", s)
    s = re.sub(r"\\\+?[a-z]+\d?\*", "", s)       # closing char markers
    s = re.sub(r"\\\+?(wj|qs|bk|k|add|nd|tl|sc|qt)\s", "", s)  # opening char markers
    s = s.replace("¶", "")                      # KJV paragraph mark, not verse text
    s = re.sub(r"\s+", " ", s).strip()
    return s

def parse(text):
    chapters = {}
    cur_c = None; cur_v = None; pending_d = None
    # join footnotes spanning lines is not needed: they are single-line in this release
    for raw in text.splitlines():
        m = re.match(r"^\\([a-z]+\d?)\s*(.*)$", raw)
        if not m: continue
        mk, rest = m.group(1), m.group(2)
        if mk == "c":
            cur_c = rest.strip().split()[0]; cur_v = None
            chapters[cur_c] = {"title": None, "verses": {}}
            continue
        if cur_c is None: continue
        if mk == "d":
            chapters[cur_c]["title"] = clean(rest); continue
        if mk == "v":
            vm = re.match(r"^(\d+)(?:-(\d+))?\s*(.*)$", rest)
            n = vm.group(1); cur_v = n
            body = clean(vm.group(3))
            mkr = getattr(parse, "last_para", "m")
            chapters[cur_c]["verses"].setdefault(n, []).append([mkr, body])
            parse.last_para = "m"
            if vm.group(2):  # bridged verse e.g. 3-4: register end too
                chapters[cur_c]["verses"].setdefault(vm.group(2), [])
            continue
        if mk in ("p","pi1","pc","mi","li1","ili"):
            parse.last_para = "p"
            if cur_v and rest.strip():
                chapters[cur_c]["verses"][cur_v].append(["p", clean(rest)])
                parse.last_para = "m"
            continue
        if mk in ("q1","q2","q3","m","nb"):
            mk2 = mk
            if cur_v is None:
                parse.last_para = mk2; continue
            if rest.strip():
                chapters[cur_c]["verses"][cur_v].append([mk2, clean(rest)])
                parse.last_para = "m"
            else:
                parse.last_para = mk2
            continue
        if mk == "b":
            parse.last_para = "p"; continue
    return chapters

APOCRYPHA = {"TOB","JDT","WIS","SIR","BAR","1MA","2MA","ESG","1ES","2ES","MAN","PS2","3MA","4MA","DAG","S3Y","SUS","BEL"}
CANON66 = None
BOOKNAMES = {"GEN":"Genesis","EXO":"Exodus","LEV":"Leviticus","NUM":"Numbers","DEU":"Deuteronomy","JOS":"Joshua","JDG":"Judges","RUT":"Ruth","1SA":"1 Samuel","2SA":"2 Samuel","1KI":"1 Kings","2KI":"2 Kings","1CH":"1 Chronicles","2CH":"2 Chronicles","EZR":"Ezra","NEH":"Nehemiah","EST":"Esther","JOB":"Job","PSA":"Psalms","PRO":"Proverbs","ECC":"Ecclesiastes","SNG":"Song of Solomon","ISA":"Isaiah","JER":"Jeremiah","LAM":"Lamentations","EZK":"Ezekiel","DAN":"Daniel","HOS":"Hosea","JOL":"Joel","AMO":"Amos","OBA":"Obadiah","JON":"Jonah","MIC":"Micah","NAM":"Nahum","HAB":"Habakkuk","ZEP":"Zephaniah","HAG":"Haggai","ZEC":"Zechariah","MAL":"Malachi","TOB":"Tobit","JDT":"Judith","WIS":"Wisdom of Solomon","SIR":"Sirach","BAR":"Baruch","MAT":"Matthew","MRK":"Mark","LUK":"Luke","JHN":"John","ACT":"Acts","ROM":"Romans","1CO":"1 Corinthians","2CO":"2 Corinthians","GAL":"Galatians","EPH":"Ephesians","PHP":"Philippians","COL":"Colossians","1TH":"1 Thessalonians","2TH":"2 Thessalonians","1TI":"1 Timothy","2TI":"2 Timothy","TIT":"Titus","PHM":"Philemon","HEB":"Hebrews","JAS":"James","1PE":"1 Peter","2PE":"2 Peter","1JN":"1 John","2JN":"2 John","3JN":"3 John","JUD":"Jude","REV":"Revelation","1MA":"1 Maccabees","2MA":"2 Maccabees","ESG":"Esther (Greek)","1ES":"1 Esdras","2ES":"2 Esdras","MAN":"Prayer of Manasseh","PS2":"Psalm 151","3MA":"3 Maccabees","4MA":"4 Maccabees","DAG":"Daniel (Greek)"}
if __name__ == "__main__":
    z = zipfile.ZipFile(ZIP)
    idx = {}
    for n in z.namelist():
        m = re.match(r"^\d+-([0-9A-Z]{3})eng-kjv\.usfm$", n)
        if not m or m.group(1) not in BOOKNAMES or m.group(1) in APOCRYPHA: continue
        code = m.group(1)
        parse.last_para = "m"
        ch = parse(z.read(n).decode("utf-8"))
        with open(os.path.join(OUT, code + ".json"), "w", encoding="utf-8") as f:
            json.dump({"code": code, "name": BOOKNAMES[code], "chapters": ch}, f, ensure_ascii=False, separators=(",",":"))
        idx[BOOKNAMES[code]] = code
        nv = sum(len(c["verses"]) for c in ch.values())
        print(code, BOOKNAMES[code], len(ch), "chapters", nv, "verses")
    json.dump(idx, open(os.path.join(OUT, "_index.json"), "w"), indent=1)
