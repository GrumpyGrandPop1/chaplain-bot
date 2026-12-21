
#!/usr/bin/env python3
"""Build data/mcheyne-plan.json and data/navigators-plan.json from saved source copies
in /workspace/chaplain-private/plan-sources/. References only; no publisher text is stored."""
import json, re, sys, os, datetime as dt, collections
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = "/workspace/chaplain-private/plan-sources/"
sys.path.insert(0, HERE)
import refs

SINGLE = {"Obadiah", "Philemon", "2 John", "3 John", "Jude"}

def norm_mc(x):
    x = re.sub(r"\s+", " ", x.replace("\u2013", "-")).strip()
    x = re.sub(r"^(\d)([A-Z])", r"\1 \2", x)
    x = re.sub(r"^(\d )?Thes\b", lambda m: (m.group(1) or "") + "Thessalonians", x)
    x = x.replace("Psalm ", "Psalms ").replace("SongOfSongs", "Song of Solomon")
    m = re.fullmatch(r"(.+?) 1", x)
    if m and m.group(1) in SINGLE: x = m.group(1)
    return x

def build_mcheyne():
    A = json.load(open(SRC + "readingplans-mcheyne.json"))["data2"]
    assert len(A) == 365
    days = []
    for i, row in enumerate(A):
        d = dt.date(2025, 1, 1) + dt.timedelta(days=i)
        r = [norm_mc(x) for x in row]
        assert len(r) == 4
        days.append({"day": i + 1, "date": d.strftime("%B ") + str(d.day),
                     "family": r[:2], "private": r[2:], "refs": "; ".join(r)})
    return {
        "name": "M'Cheyne one-year plan (Robert Murray M'Cheyne, 1842)",
        "source_url": "https://www.netministries.org/resources/resource-mcheyne-reading-plan",
        "source_note": ("M'Cheyne Bible reading calendar (1842, public domain), 365 days, four readings a day: "
                        "two family readings and two private readings. Day 1 = January 1 ... day 365 = December 31. "
                        "Taken from github.com/khornberg/readingplans mcheyne.json and checked against the NetMinistries "
                        "calendar (all 365 days identical apart from book-name spelling). Built 2026-12-16 by build_plans.py."),
        "days": days,
    }

def conv_nav(x):
    m = re.fullmatch(r"(.+?) (\d+)(?:, (\d+)(?: to (\d+))?)?(?: to (\d+))?", x)
    b, c, v, v2, c2 = m.groups()
    if b in SINGLE:
        if v is None and c2: return "%s %s-%s" % (b, c, c2)
        return b if c == "1" and v is None else "%s %s" % (b, c)
    if v is None and c2 is None: return "%s %s" % (b, c)
    if v is None: return "%s %s-%s" % (b, c, c2)
    if v2 is None: return "%s %s:%s" % (b, c, v)
    return "%s %s:%s-%s" % (b, c, v, v2)

def build_navigators():
    E = json.load(open(SRC + "nav-screenreader-parsed.json"))
    days = []; n = 0
    base = dt.date(2027, 1, 1)
    for i in range(365):
        d = base + dt.timedelta(days=i)
        e = {"day": i + 1, "month": d.month, "day_of_month": d.day}
        if d.day <= 25:
            n += 1
            r = [conv_nav(x) for x in E["%d-%d" % (d.month, d.day)]]
            assert len(r) == 4
            e.update({"reading_day": d.day, "readings": r, "refs": "; ".join(r)})
        else:
            e.update({"catch_up_day": True, "refs": ""})
        days.append(e)
    assert n == 300
    return {
        "name": "Navigators Bible Reading Plan (25 reading days a month)",
        "source_url": "https://www.navigators.org/resource/bible-reading-plans/",
        "source_note": ("Schedule references only, from The Navigators' own screen-reader edition "
                        "(downloads.navigators.org/resources/navigators_bible_reading_plan-screen_reader_version.txt), "
                        "cross-checked against the Navigators plan PDF. Month N = calendar month N; reading days 1-25 of each month; "
                        "days 26 to the end of the month are catch-up days. 300 reading days. The script looks up each plan day by the calendar month and day of its date. "
                        "Built 2026-12-16 by build_plans.py."),
        "days": days,
    }

if __name__ == "__main__":
    for fn, obj in (("data/mcheyne-plan.json", build_mcheyne()), ("data/navigators-plan.json", build_navigators())):
        json.dump(obj, open(os.path.join(HERE, fn), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print("wrote", fn, len(obj["days"]))
