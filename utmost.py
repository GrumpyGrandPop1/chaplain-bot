"""Light single fetch of utmost.org's daily page (Updated edition by default, Classic edition if asked). Nothing is stored; only the title, date label and ONE sentence are returned."""
import re, html, subprocess, datetime as dt
URL = "https://utmost.org/updated/today/"
CLASSIC_URL = "https://utmost.org/classic/today/"
UA = "Mozilla/5.0 (X11; Linux x86_64)"

def _text(h):
    h = re.sub(r"<br\s*/?>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()

def _widget(page, cls):
    m = re.search(r'<div class="elementor-element [^"]*\b%s\b[^"]*"[^>]*>' % cls, page)
    if not m: return None
    start = m.end()
    nxt = re.search(r'<div class="elementor-element ', page[start:])
    return page[start:start + (nxt.start() if nxt else 20000)]

def fetch(want_date, timeout=20, edition="updated_1992"):
    """Return dict(ok, title, page_date, quote, note, url). ok=True only if the page's own date matches want_date (month/day)."""
    url = CLASSIC_URL if edition == "classic" else URL
    res = {"ok": False, "title": None, "page_date": None, "quote": None, "note": "", "url": url}
    try:
        p = subprocess.run(["curl", "-sSL", "-m", str(timeout), "-A", UA, url], capture_output=True, timeout=timeout + 5)
        page = p.stdout.decode("utf-8", "replace")
    except Exception as e:
        res["note"] = "fetch failed (%s)" % type(e).__name__; return res
    if p.returncode != 0 or len(page) < 5000 or "Attention Required" in page[:3000]:
        res["note"] = "fetch failed (curl exit %s, %d bytes)" % (p.returncode, len(page)); return res
    dm = re.search(r'id="kg_filter-devotional-date"[^>]*value="([^"]*)"', page) or re.search(r'value="([A-Z][a-z]+ \d{1,2})"[^>]*id="kg_filter-devotional-date"', page)
    res["page_date"] = dm.group(1) if dm else None
    tw = _widget(page, "print-title")
    title = _text(tw) if tw else None
    if title: title = title.strip("“”\" ")
    bw = _widget(page, "print-body")
    body = _text(bw) if bw else ""
    if not title or not res["page_date"]:
        res["note"] = "page layout not recognized (title/date not found)"; return res
    want = "%s %d" % (want_date.strftime("%B"), want_date.day)
    if res["page_date"].strip() != want:
        res["note"] = "utmost.org's daily page showed %r, not %r, so no title or quote was taken" % (res["page_date"], want); return res
    res["ok"] = True; res["title"] = title
    # one whole sentence, 50-200 chars, verbatim, first suitable one in the body
    sents = re.split(r"(?<=[.!?])[\"”’]?\s+(?=[A-Z“\"])", body)
    for s in sents:
        s = s.strip()
        if 50 <= len(s) <= 200 and re.search(r"[.!?][\"”’]?$", s) and not re.search(r"https?://|©", s):
            res["quote"] = s; break
    if not res["quote"]: res["note"] = "title read; no suitable one-sentence quote found"
    return res

if __name__ == "__main__":
    import sys
    d = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()
    r = fetch(d); print({k: v for k, v in r.items()})
