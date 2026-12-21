#!/usr/bin/env python3
"""Build data/chronological-plan.json from the Blue Letter Bible 'Daily Bible Reading Program - Chronological Plan' (1-year) PDF.
Source: https://www.blueletterbible.org/assets/pdf/dbrp/1Yr_ChronologicalPlan.pdf  (downloaded to data/plan_src/blb.pdf)
Day text is copied as published (365 numbered days). This script also checks every day parses and that every chapter of the 66-book Bible is covered exactly once."""
import re, os, json, subprocess, datetime as dt
import refs
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data/plan_src")
URL = "https://www.blueletterbible.org/assets/pdf/dbrp/1Yr_ChronologicalPlan.pdf"
pdf = os.path.join(SRC, "blb.pdf")
if not os.path.exists(pdf): subprocess.run(["curl", "-sSL", "-o", pdf, URL], check=True)
raw = subprocess.run(["pdftotext", "-raw", pdf, "-"], capture_output=True, text=True, check=True).stdout.splitlines()
days = {}; cur = None
for l in raw:
    m = re.match(r"^(\d+)\.\s+(.*)$", l)
    if m: cur = int(m.group(1)); days[cur] = m.group(2).strip()
    elif cur and l.strip(): days[cur] += " " + l.strip()
assert sorted(days) == list(range(1, 366)), "expected days 1..365"
# coverage check
canon66 = [n for n in refs.INDEX if refs.INDEX[n] in {"GEN","EXO","LEV","NUM","DEU","JOS","JDG","RUT","1SA","2SA","1KI","2KI","1CH","2CH","EZR","NEH","EST","JOB","PSA","PRO","ECC","SNG","ISA","JER","LAM","EZK","DAN","HOS","JOL","AMO","OBA","JON","MIC","NAM","HAB","ZEP","HAG","ZEC","MAL","MAT","MRK","LUK","JHN","ACT","ROM","1CO","2CO","GAL","EPH","PHP","COL","1TH","2TH","1TI","2TI","TIT","PHM","HEB","JAS","1PE","2PE","1JN","2JN","3JN","JUD","REV"}]
assert len(canon66) == 66
seen = {}
for d in range(1, 366):
    for (b, c1, v1, c2, v2) in refs.parse_ref(days[d]):
        last = max(int(c) for c in refs.load(b)["chapters"])
        for c in range(c1, min(c2, last) + 1): seen.setdefault((b, c), []).append(d)
want = {(b, int(c)) for b in canon66 for c in refs.load(b)["chapters"]}
missing = sorted(want - set(seen)); dup = {k: v for k, v in seen.items() if len(v) > 1}
print("days:", len(days), "| chapters expected:", len(want), "| covered:", len(set(seen) & want), "| missing:", missing[:10], "| read more than once:", len(dup), list(dup.items())[:5])
out = {"name": "Chronological one-year plan (Blue Letter Bible Daily Bible Reading Program)",
       "source_url": URL, "source_note": "Blue Letter Bible, Daily Bible Reading Program, Chronological Plan, 1-Year Plan (2-page PDF), downloaded %s. Day text copied as published; not edited." % dt.date.today().isoformat(),
       "days": [{"day": d, "refs": days[d]} for d in range(1, 366)]}
json.dump(out, open(os.path.join(HERE, "data/chronological-plan.json"), "w"), indent=1, ensure_ascii=False)
