#!/usr/bin/env python3
"""Build data/straight-through-plan.json: Genesis to Revelation in canonical Protestant order,
1,189 whole chapters over 365 days, balanced by verses per day.
Method: dynamic programming picks the 364 cut points that minimise the sum over days of
(verses in the day - average verses per day)^2. Chapters are never split. Ties prefer a cut at a book boundary.
Verse counts come from the stored KJV (same chapter/verse layout as WEB Update except Romans 14/16 numbering,
which doesn't change whole-chapter counts)."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
idx = json.load(open(os.path.join(HERE, "data/kjv/json/_index.json")))
chapters = []   # (book, chapter, verses, words, ends_book)
for name, code in idx.items():
    ch = json.load(open(os.path.join(HERE, "data/kjv/json/%s.json" % code)))["chapters"]
    keys = sorted(ch, key=int)
    for i, c in enumerate(keys):
        vs = ch[c]["verses"]
        chapters.append((name, int(c), len(vs), sum(len(t.split()) for s in vs.values() for m, t in s), i == len(keys) - 1))
n = len(chapters); K = 365
assert n == 1189, n
pre = [0]
for c in chapters: pre.append(pre[-1] + c[2])
target = pre[-1] / K
INF = float("inf")
# dp[k][i]: min cost to split first i chapters into k days
dp = [[INF] * (n + 1) for _ in range(K + 1)]
bk = [[0] * (n + 1) for _ in range(K + 1)]
dp[0][0] = 0.0
for k in range(1, K + 1):
    for i in range(k, n - (K - k) + 1):
        best, arg = INF, 0
        for j in range(k - 1, i):
            if dp[k-1][j] == INF: continue
            cost = dp[k-1][j] + (pre[i] - pre[j] - target) ** 2
            if cost < best - 1e-9 or (abs(cost - best) <= 1e-9 and chapters[j-1][3]):
                best, arg = cost, j
        dp[k][i], bk[k][i] = best, arg
cuts = [n]; i = n
for k in range(K, 0, -1):
    i = bk[k][i]; cuts.append(i)
cuts = cuts[::-1]

SINGLE = {'Obadiah','Philemon','2 John','3 John','Jude'}
def label(book, c):
    return "%s %d" % ("Psalm" if book == "Psalms" else book, c)

def fmt(seg):
    parts = []; i = 0
    while i < len(seg):
        j = i
        while j + 1 < len(seg) and seg[j+1][0] == seg[i][0] and seg[j+1][1] == seg[j][1] + 1: j += 1
        b = seg[i][0]
        if i == j: parts.append(b if b in SINGLE else label(b, seg[i][1]))
        else: parts.append("%s-%d" % (label(b, seg[i][1]), seg[j][1]))
        i = j + 1
    return "; ".join(parts)

days = []
for d in range(K):
    seg = chapters[cuts[d]:cuts[d+1]]
    days.append({"day": d + 1, "refs": fmt(seg), "chapters": len(seg), "verses": sum(x[2] for x in seg), "words": sum(x[3] for x in seg)})
out = {"name": "Straight through one-year plan (Genesis to Revelation)",
       "source_note": "Generated 2026-12-16 by build_straight.py from the stored KJV chapter list: 1,189 whole chapters in canonical Protestant order, 365 days, balanced by verses per day (dynamic programming).",
       "days": days}
json.dump(out, open(os.path.join(HERE, "data/straight-through-plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
vs = [d["verses"] for d in days]
print("days", len(days), "verses min/max", min(vs), max(vs), "chapters min/max", min(d["chapters"] for d in days), max(d["chapters"] for d in days))
