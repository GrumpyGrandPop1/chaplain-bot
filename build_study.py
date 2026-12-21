#!/usr/bin/env python3
"""Build Chaplain's local Bible study reference pack under data/study/.

Sources (downloaded fresh on every build; raw copies are kept in --src, outside the pack):
  * OpenScriptures Strong's Hebrew and Greek dictionaries, XML editions (public domain)
  * Easton's Bible Dictionary, 1897 (CCEL ThML edition; public domain)
  * OpenBible.info cross-references (mostly Treasury of Scripture Knowledge; CC BY)
Only the Python standard library is used. Nothing is invented: every stored field is
taken from the downloaded source, with markup removed and whitespace normalised.

Usage: python3 build_study.py [--src DIR] [--offline]
  CHAPLAIN_DIR  base folder (default: the folder containing this script)
  --offline     reuse files already in --src instead of downloading
"""
import datetime, hashlib, io, json, os, re, sys, urllib.request, zipfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("CHAPLAIN_DIR") or HERE
OUT = os.path.join(BASE, "data", "study")

OS_BASE = "https://raw.githubusercontent.com/openscriptures/strongs/master/"
SOURCES = {
    "strongs_heb": OS_BASE + "hebrew/StrongHebrewG.xml",
    "strongs_grk": OS_BASE + "greek/StrongsGreekDictionaryXML_1.4/strongsgreek.xml",
    "easton": "https://ccel.org/ccel/easton/ebd2.xml",
    "xref": "https://a.openbible.info/data/cross-references.zip",
}
FILES = {"strongs_heb": "openscriptures-StrongHebrewG.xml",
         "strongs_grk": "openscriptures-strongsgreek-1.4.xml",
         "easton": "ccel-easton-ebd2.xml", "xref": "openbible-cross-references.zip"}


def fetch(key, src, offline):
    path = os.path.join(src, FILES[key])
    if offline and os.path.exists(path):
        return open(path, "rb").read()
    req = urllib.request.Request(SOURCES[key], headers={"User-Agent": "chaplain-build-study/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    with open(path, "wb") as f:
        f.write(data)
    return data


def sha(b):
    return hashlib.sha256(b).hexdigest()


def ws(s):
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()


# ---------------------------------------------------------------- Strong's Hebrew (OSIS XML)
OSIS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"


def heb_note_text(note):
    """Text of a Hebrew note; cross-reference <w src=N> becomes 'HN (lemma)', other <w> becomes its lemma."""
    out = note.text or ""
    for c in note:
        if c.tag == OSIS + "w":
            if c.get("src"):
                out += "H%d (%s)" % (int(c.get("src")), c.get("lemma") or "")
            else:
                out += c.get("lemma") or ""
        else:
            out += "".join(c.itertext())
        out += c.tail or ""
    return ws(out)


def build_strongs_hebrew(raw):
    root = ET.fromstring(raw)
    rights = [ws(x.text) for x in root.iter(OSIS + "rights")]
    entries = []
    for div in root.iter(OSIS + "div"):
        if div.get("type") != "entry":
            continue
        w = div.find(OSIS + "w")
        sid = "H%d" % int(w.get("ID")[1:])
        notes = {}
        for n in div.findall(OSIS + "note"):
            notes.setdefault(n.get("type"), n)
        # <list> items and w/@gloss are not Strong's text (gloss holds TWOT numbers, marked
        # copyright 1980 in the file header), so they are deliberately not stored.
        ent = {"id": sid, "word": w.get("lemma") or "", "translit": w.get("xlit") or "",
               "pron": w.get("POS") or "",
               "derivation": heb_note_text(notes["exegesis"]) if "exegesis" in notes else "",
               "def": heb_note_text(notes["explanation"]) if "explanation" in notes else "",
               "kjv": heb_note_text(notes["translation"]) if "translation" in notes else ""}
        entries.append(ent)
    entries.sort(key=lambda e: int(e["id"][1:]))
    return entries, rights


# ---------------------------------------------------------------- Strong's Greek (Ulrik Petersen XML)
def greek_inline(parent, start_text):
    out = start_text or ""
    for c in parent:
        tag = c.tag
        if tag == "strongsref":
            out += "%s%d" % ("H" if (c.get("language") or "").upper().startswith("HEB") else "G", int(c.get("strongs")))
        elif tag == "greek":
            out += c.get("unicode") or ""
        elif tag == "pronunciation":
            out += c.get("strongs") or ""
        else:
            out += "".join(c.itertext())
        out += c.tail or ""
    return out


def build_strongs_greek(raw):
    text = raw.decode("utf-8-sig")
    rights = "Public Domain" if "Public Domain" in text[:4000] else None
    # drop the internal DTD subset (not needed) and parse
    text = re.sub(r"<!DOCTYPE.*?\]>\s*", "", text, count=1, flags=re.S)
    root = ET.fromstring(text)
    entries = []
    unused = 0
    for e in root.iter("entry"):
        num = int(e.get("strongs"))
        body_text = "".join(e.itertext())
        g = e.find("greek")
        if g is None and "Not Used" in body_text:
            unused += 1
            continue
        deriv = e.find("strongs_derivation")
        sdef = e.find("strongs_def")
        kjv = e.find("kjv_def")
        pron = e.find("pronunciation")
        # notes written directly inside <entry>, outside the named parts (e.g. "Compare G2570.")
        parts = []
        seen_part = False
        kids = list(e)
        if (e.text or "").strip():
            parts.append(e.text)
        for c in kids:
            if c.tag in ("strongs_derivation", "strongs_def", "kjv_def"):
                seen_part = True
                if (c.tail or "").strip():
                    parts.append(c.tail)
            elif c.tag == "see":
                if (c.tail or "").strip():
                    parts.append(c.tail)
            elif c.tag in ("strongs", "greek", "pronunciation"):
                if seen_part:
                    own = (c.get("unicode") or "") if c.tag == "greek" else ((c.get("strongs") or "") if c.tag == "pronunciation" else "")
                    parts.append(own + (c.tail or ""))
            else:
                if c.tag == "strongsref":
                    piece = "%s%d" % ("H" if (c.get("language") or "").upper().startswith("HEB") else "G", int(c.get("strongs"))) + (c.tail or "")
                elif c.tag == "greek":
                    piece = (c.get("unicode") or "") + (c.tail or "")
                elif c.tag == "pronunciation":
                    piece = (c.get("strongs") or "") + (c.tail or "")
                else:
                    piece = greek_inline(c, c.text)
                parts.append(piece)
                if c.tag == "strongsref":
                    pass
        note = ws(" ".join(parts))
        kjv_text = ws(greek_inline(kjv, kjv.text)) if kjv is not None else ""
        kjv_text = re.sub(r"^:?--\s*", "", kjv_text)
        ent = {"id": "G%d" % num,
               "word": (g.get("unicode") if g is not None else "") or "",
               "translit": (g.get("translit") if g is not None else "") or "",
               "pron": (pron.get("strongs") if pron is not None else "") or "",
               "derivation": ws(greek_inline(deriv, deriv.text)) if deriv is not None else "",
               "def": ws(greek_inline(sdef, sdef.text)) if sdef is not None else "",
               "kjv": kjv_text}
        if note:
            ent["note"] = note
        entries.append(ent)
    entries.sort(key=lambda e: int(e["id"][1:]))
    return entries, rights, unused


def greek_inline_tail_only(c):
    return c.tail or ""


# ---------------------------------------------------------------- Easton's
def text_of(el):
    return "".join(el.itertext())


def build_easton(raw):
    root = ET.fromstring(raw)
    rights = [x.text for x in root.iter("DC.Rights")]
    entries = []
    for gloss in root.iter("glossary"):
        term = None
        for child in gloss:
            if child.tag == "term":
                term = re.sub(r"\s+", " ", text_of(child)).strip()
            elif child.tag == "def" and term is not None:
                paras = []
                ps = child.findall("p")
                for p in (ps or [child]):
                    t = text_of(p).replace("\xa0", " ")
                    t = re.sub(r"\s+", " ", t).strip()
                    if t:
                        paras.append(t)
                entries.append({"term": term, "text": "\n\n".join(paras)})
                term = None
    return entries, rights


# ---------------------------------------------------------------- cross-references
def build_xref(raw):
    z = zipfile.ZipFile(io.BytesIO(raw))
    txt = z.read("cross_references.txt").decode("utf-8")
    lines = txt.split("\n")
    header = lines[0]
    index = {}
    total = kept = dropped = 0
    for line in lines[1:]:
        if not line.strip():
            continue
        a, b, v = line.split("\t")[:3]
        total += 1
        v = int(v)
        if v <= 0:            # zero or negative = voted down by OpenBible readers
            dropped += 1
            continue
        kept += 1
        index.setdefault(a, []).append([b, v])
    for k in index:
        index[k].sort(key=lambda x: -x[1])
    return index, header, total, kept, dropped


def dump(name, obj):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    return os.path.getsize(path)


def main():
    args = sys.argv[1:]
    offline = "--offline" in args
    src = os.path.join(os.path.dirname(BASE.rstrip("/")), "chaplain-private", "study-src")
    if "--src" in args:
        src = args[args.index("--src") + 1]
    os.makedirs(src, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    today = datetime.date.today().isoformat()

    raw = {k: fetch(k, src, offline) for k in SOURCES}
    heb, heb_rights = build_strongs_hebrew(raw["strongs_heb"])
    grk, grk_rights, grk_unused = build_strongs_greek(raw["strongs_grk"])
    easton, rights = build_easton(raw["easton"])
    xref, xheader, xtotal, xkept, xdropped = build_xref(raw["xref"])

    if not (3900 <= len(easton) <= 4100):
        raise SystemExit("Easton entry count %d outside expected range" % len(easton))
    if not (8000 <= len(heb) <= 8700) or not (5000 <= len(grk) <= 5700):
        raise SystemExit("lexicon entry counts look wrong: %d / %d" % (len(heb), len(grk)))

    sizes = {}
    sizes["lexicon-hebrew.json"] = dump("lexicon-hebrew.json", {"source": "OpenScriptures Strong's Hebrew Dictionary (XML, public domain)", "lang": "hebrew", "entries": heb})
    sizes["lexicon-greek.json"] = dump("lexicon-greek.json", {"source": "OpenScriptures Strong's Greek Dictionary (XML 1.4, public domain)", "lang": "greek", "entries": grk})
    sizes["easton.json"] = dump("easton.json", {"source": "Easton's Bible Dictionary (1897), CCEL ThML", "entries": easton})
    sizes["xref.json"] = dump("xref.json", {"source": "OpenBible.info cross_references.txt", "header": xheader.strip(), "index": xref})

    cnt = {
        "hebrew_entries": len(heb), "greek_entries": len(grk), "greek_unused_numbers_skipped": grk_unused,
        "easton": len(easton), "easton_terms": len({e["term"] for e in easton}),
        "xref_rows_total": xtotal, "xref_rows_kept": xkept, "xref_rows_dropped_nonpositive": xdropped, "xref_from_verses": len(xref),
    }
    meta = {"built": today, "counts": cnt, "strongs_hebrew_rights": heb_rights, "strongs_greek_rights": grk_rights,
            "easton_rights": rights,
            "sources": {k: {"url": SOURCES[k], "sha256": sha(raw[k]), "bytes": len(raw[k])} for k in SOURCES}}
    sizes["build-meta.json"] = dump("build-meta.json", meta)
    print(json.dumps({"counts": cnt, "sizes": sizes, "strongs_hebrew_rights": heb_rights, "strongs_greek_rights": grk_rights,
                      "easton_rights": rights, "xref_header": xheader.strip()}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
