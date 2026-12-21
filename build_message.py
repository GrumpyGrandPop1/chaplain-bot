#!/usr/bin/env python3
"""Chaplain: build the owner's morning chat message in Markdown.
  python3 build_message.py                      # today, real run (updates state.json)
  python3 build_message.py --date 2027-01-03 --dry-run   # any date, state untouched
Options: --last-day N (pretend N plan days were already delivered; dry-run testing), --no-fetch (skip utmost.org), --state PATH, --config PATH.
Owner settings (display name, time zone, plan start, extras) come from config.json; plan_start in state.json wins if set.
If config.json is missing, setup_confirmed is not true, or no plan start is set, the script prints a plain
"setup isn't finished" message plus a CONTEXT block with setup_finished: no, and exits 0.
Link versions: config "link_versions" (BibleGateway codes, e.g. ["NIV", "KJV"]); legacy "niv_links": true means ["NIV"].
Everything is read from local files except ONE light curl of utmost.org (only when the date is today)."""
import argparse, datetime as dt, json, os, re, sys, urllib.parse
import refs, utmost
from build_seasonal import season_of

HERE = os.path.dirname(os.path.abspath(__file__))
SETUP_MSG = "Chaplain setup isn't finished yet, so there's no reading today. Say 'set me up' to finish setup."
DEFAULT_CONFIG = {   # used for any key missing from a confirmed config.json (no owner name, no links)
    "display_name": "", "timezone": "America/Los_Angeles", "plan_start": "2027-01-01",
    "before_plan": "utmost_seasonal", "niv_links": False, "service_start": "2026-12-16",
    "extras": {"seasonal": True, "prayer_prompt": True, "sunday_recap": True},
}
PLAN_START = dt.date(2027, 1, 1)   # set from state.json / config.json in main()
PLAN_LEN = 365
PLANS = {   # config "plan" -> (data file, short name in status lines, name in plan-day headers, name in countdown/completion lines)
    "chronological": ("data/chronological-plan.json", "Chronological", "Chronological plan", "Chronological one-year plan"),
    "straight_through": ("data/straight-through-plan.json", "Straight through", "Straight through plan", "Straight through one-year plan"),
    "mcheyne": ("data/mcheyne-plan.json", "M'Cheyne", "M'Cheyne plan", "M'Cheyne one-year plan"),
    "navigators": ("data/navigators-plan.json", "Navigators", "Navigators plan", "Navigators Bible Reading Plan"),
}
PLAN_ALIASES = {"mccheyne": "mcheyne", "m_cheyne": "mcheyne", "navigator": "navigators", "navigators_bible_reading_plan": "navigators"}
NAV_PLAN = None                   # loaded Navigators plan, for calendar lookups
NAV_SOURCE = "https://www.navigators.org/resource/bible-reading-plans/"

def nav_view(plan):
    """Navigators entries follow the calendar month: plan day n is looked up by the month and day of its date
    (PLAN_START + n - 1). Feb 29 is always a catch-up day. Returns a plan dict whose day n matches that date."""
    if not plan: return plan
    idx = {(x["month"], x["day_of_month"]): x for x in plan["days"]}
    out = []
    for n in range(1, PLAN_LEN + 1):
        dd = PLAN_START + dt.timedelta(days=n - 1)
        src = idx.get((dd.month, dd.day))
        e = {"day": n, "month": dd.month, "day_of_month": dd.day}
        if src is None or src.get("catch_up_day") or dd.day > 25:
            e.update({"catch_up_day": True, "refs": ""})
        else:
            e.update({"reading_day": src["reading_day"], "readings": src["readings"], "refs": src["refs"]})
        out.append(e)
    q = dict(plan); q["days"] = out
    return q

def nav_date(n):
    return PLAN_START + dt.timedelta(days=n - 1)
NAV_CATCHUP_LINE = "Catch-up day: no new reading today."
PLAN_KEY = "chronological"
PLAN_FILE, PLAN_SHORT, PLAN_HEAD, PLAN_LONG = PLANS["chronological"]
SERVICE_START = dt.date(2026, 12, 16)   # first morning message; week_refs never reach before this (config service_start)
NIV_LINKS = True
LINK_VERSIONS = ["NIV"]   # BibleGateway version codes to link, in order; [] = no links
BEFORE_PLAN = "utmost_seasonal"   # utmost_seasonal | utmost_only | nothing
SEASONAL_ON = True
BIBLE_TEXT = "webu"               # webu (default) | kjv (config bible_text)
SEASONAL_FULL_TEXT = "one_short"  # one_short (default: full text of one short passage) | all (full text of every seasonal reading)
SEASONAL_LINKS = True             # config seasonal_links: false = no BibleGateway version links in the seasonal section (plan readings keep theirs)
TEXT_LABEL = {"webu": "WEB Update", "kjv": "KJV"}
MAX_DAYS_PER_MESSAGE = 3          # catch-up: at most this many plan days in one message (backlog carries to the next day)
CATCH_UP = "double_up"            # double_up | skip_ahead | resume_no_double (config/state catch_up)
UTMOST_EDITION = "updated_1992"   # updated_1992 | classic (config utmost_edition)
SEASONS_ON = {"advent": "Advent", "lent": "Lent", "holy_week": "Holy Week", "easter": "Easter season"}
PRE_PLAN_ONLY = {"christmas": "Christmas season"}   # shown only before the Bible plan starts
LIMITS = {"gospel": 22, "psalm": 16, "other": 14}   # verses allowed for the ONE full seasonal passage
MAX_WORDS = 450
GOSPELS = {"Matthew", "Mark", "Luke", "John"}
WD = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

def longdate(d): return "%s, %s %d, %d" % (WD[d.weekday()], d.strftime("%B"), d.day, d.year)
def shortdate(d): return "%s %s %d" % (WD[d.weekday()][:3], d.strftime("%b"), d.day)

def jload(name, default=None):
    p = os.path.join(HERE, name)
    if not os.path.exists(p): return default
    return json.load(open(p, encoding="utf-8"))

def disp(t):
    """Reference as published (keeps optional-verse parentheses and a/b letters); only whitespace/dash tidied."""
    return re.sub(r"\s+", " ", t.replace("\u2013", "-")).strip()

def bg_link(ref, version):
    """BibleGateway link for a version code. NIV keeps refs.niv_link unchanged."""
    if version == "NIV": return refs.niv_link(ref)
    return re.sub(r"version=NIV$", "version=" + urllib.parse.quote(version), refs.niv_link(ref))

def links_inline(ref):
    """'([NIV](...) · [KJV](...))' for the chosen versions, or '' if none."""
    if not LINK_VERSIONS: return ""
    return "(" + " \u00b7 ".join("[%s](%s)" % (v, bg_link(ref, v)) for v in LINK_VERSIONS) + ")"

def links_footer():
    vs = LINK_VERSIONS
    if not vs: return ""
    if vs == ["NIV"]: return "NIV links go to BibleGateway; NIV text isn't reproduced here. "
    names = vs[0] if len(vs) == 1 else ", ".join(vs[:-1]) + " and " + vs[-1]
    return "%s links go to BibleGateway; their text isn't reproduced here. " % names

def passage_block(ref):
    """'**Ref** · one BibleGateway link per chosen version' then full WEBU text, or a plain note if the text can't be produced."""
    if not LINK_VERSIONS or LINK_VERSIONS == ["NIV"]:
        head = "**%s** · [NIV on BibleGateway](%s)" % (disp(ref), refs.niv_link(ref)) if LINK_VERSIONS else "**%s**" % disp(ref)
    else:
        # one link per chosen version: "**Ref** · [KJV on BibleGateway](...)" or "**Ref** · [NIV on BibleGateway](...) · [KJV](...) · [ESV](...)"
        parts = ["[%s on BibleGateway](%s)" % (LINK_VERSIONS[0], bg_link(ref, LINK_VERSIONS[0]))]
        parts += ["[%s](%s)" % (v, bg_link(ref, v)) for v in LINK_VERSIONS[1:]]
        head = "**%s** · %s" % (disp(ref), " \u00b7 ".join(parts))
    try:
        body = refs.render(ref)
        if not body.strip(): raise ValueError("no verses found")
    except Exception as e:
        body = "_%s text isn't available on this computer for this passage (%s).%s_" % (TEXT_LABEL[BIBLE_TEXT], e, (" Use the NIV link above." if LINK_VERSIONS == ["NIV"] else " Use the link above." if len(LINK_VERSIONS) == 1 else " Use the links above.") if LINK_VERSIONS else "")
    return head + "\n\n" + body

def link_line(role, ref):
    parts = []
    for it in refs.split_items(ref):
        try:
            refs.parse_ref(it); parts.append(("%s %s" % (disp(it), links_inline(it))) if LINK_VERSIONS else disp(it))
        except ValueError:
            parts.append("%s (listed as published by the lectionary site, but I can't match it to a passage%s)" % (disp(it), ", so no link" if LINK_VERSIONS else ""))
    return ("%s: " % role if role else "") + "; ".join(parts)

def classify(role, ref):
    if role and "alternate" in role: return None
    try:
        b = refs.parse_ref(ref)[0][0]
    except Exception:
        return None
    if b in GOSPELS: return "gospel"
    if b == "Psalms": return "psalm"
    return "other"

def choose_passage(entries):
    """ONE short passage to quote in full. Gospel first, then psalm, then another short reading. Returns ref or None."""
    for kind in ("gospel", "psalm", "other"):
        for e in entries:
            for r in e["readings"]:
                if classify(r["role"], r["ref"]) != kind: continue
                try:
                    n = refs.count_verses(r["ref"]); words = len(refs.render(r["ref"]).split())
                except Exception:
                    continue
                if n <= LIMITS[kind] and words <= MAX_WORDS: return r["ref"]
    return None

def link_hint():
    if not LINK_VERSIONS: return ""
    return " Use the link above." if len(LINK_VERSIONS) == 1 else " Use the links above."

def passage_head(ref):
    """The heading line passage_block() prints above a passage (reference + chosen BibleGateway links)."""
    return passage_block(ref).split("\n\n", 1)[0]

def seasonal_all_blocks(rec, notes):
    """Full text of every seasonal reading of the day, in listed order, each unique reference once.
    A reading whose text isn't stored gets its heading plus a short italic note instead of crashing."""
    out = []; seen = set()
    for e in rec["entries"]:
        for r in e["readings"]:
            ref = r["ref"]; key = disp(ref)
            if key in seen: continue
            seen.add(key)
            out.append("")
            try:
                body = refs.render(ref)
                if not body.strip(): raise ValueError("no verses found")
                out.append(passage_block(ref))
            except Exception as ex:
                try: head = passage_head(ref)
                except Exception: head = "**%s**" % disp(ref)
                out.append(head + "\n\n" + "_Full text for %s isn't stored in %s.%s_" % (disp(key), TEXT_LABEL[BIBLE_TEXT], link_hint()))
                notes.append("Seasonal reading %s: full text isn't stored in %s, so only the reference%s shown." % (key, TEXT_LABEL[BIBLE_TEXT], " and link are" if LINK_VERSIONS else " is"))
    return out

def seasonal_section(d, seasonal, plan_started, notes):
    if not SEASONAL_ON: return None, [], None
    season = season_of(d)
    label = SEASONS_ON.get(season) or (PRE_PLAN_ONLY.get(season) if not plan_started else None)
    if not label: return None, [], None
    rec = (seasonal or {}).get("dates", {}).get(d.isoformat())
    if not rec:
        notes.append("Seasonal readings for %s (%s) aren't stored on this computer, so none are shown." % (d.isoformat(), label))
        return None, [], label
    global LINK_VERSIONS
    saved_links = LINK_VERSIONS
    if not SEASONAL_LINKS: LINK_VERSIONS = []   # seasonal readings without version links; restored below so plan readings keep theirs
    try:
        return _seasonal_section(d, rec, label, notes)
    finally:
        LINK_VERSIONS = saved_links

def _seasonal_section(d, rec, label, notes):
    out = ["### 🕯️ %s reading" % label]
    allrefs = []
    for e in rec["entries"]:
        title = e["label"] if e["label"] != "Daily readings" else "Daily reading, %s" % WD[d.weekday()]
        out.append("**%s**" % title)
        for r in e["readings"]:
            role = r["role"]
            out.append("- " + link_line((role.capitalize() if role else None), r["ref"]))
            allrefs.append(r["ref"])
    if SEASONAL_FULL_TEXT == "all":
        out.extend(seasonal_all_blocks(rec, notes))
        return "\n".join(out), allrefs, label
    pick = choose_passage(rec["entries"])
    if pick:
        out.append("")
        out.append("Full text of one short passage:")
        out.append("")
        out.append(passage_block(pick))
    else:
        out.append("")
        out.append("_No short passage today, so references and links only._" if LINK_VERSIONS else "_No short passage today, so references only._")
    return "\n".join(out), allrefs, label

def plan_section(days_to_send, plan, d, notes):
    out = []; allrefs = []
    for n in days_to_send:
        entry = next((x for x in (plan or {}).get("days", []) if x["day"] == n), None)
        dd = PLAN_START + dt.timedelta(days=n - 1)
        tag = "" if dd == d else " (catching up from %s)" % shortdate(dd)
        if PLAN_KEY == "navigators" and entry:
            sd = nav_date(n)
            tag = "" if sd == d else " (catching up from %s)" % shortdate(sd)
            out.append("### 📖 %s, Month %d, day %d%s" % (PLAN_HEAD, sd.month, sd.day, tag))
        else:
            out.append("### 📖 %s, day %d of %d%s" % (PLAN_HEAD, n, PLAN_LEN, tag))
        if not entry:
            out.append("_Day %d's reading list isn't available on this computer._" % n); notes.append("plan day %d missing from %s" % (n, PLAN_FILE)); continue
        for item in refs.split_items(entry["refs"]):
            out.append(passage_block(item)); out.append("")
            allrefs.append(item)
        if out and out[-1] == "": out.pop()
    return "\n\n".join(out), allrefs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--last-day", type=int); ap.add_argument("--no-fetch", action="store_true"); ap.add_argument("--force-fetch", action="store_true", help="fetch utmost.org even if --date is not today (the page date check will then reject it)")
    ap.add_argument("--state", default=os.path.join(HERE, "state.json"))
    ap.add_argument("--config", default=os.path.join(HERE, "config.json"))
    a = ap.parse_args()
    global PLAN_START, SERVICE_START, NIV_LINKS, LINK_VERSIONS, BEFORE_PLAN, SEASONAL_ON
    loaded = None
    if os.path.exists(a.config):
        try:
            loaded = json.load(open(a.config, encoding="utf-8"))
        except Exception:
            loaded = None
    st_peek = None
    if os.path.exists(a.state):
        try: st_peek = json.load(open(a.state, encoding="utf-8"))
        except Exception: st_peek = None
    unfinished = (not isinstance(loaded, dict)) or loaded.get("setup_confirmed") is not True
    reason = "config.json missing or unreadable" if not isinstance(loaded, dict) else "setup_confirmed is not true"
    if not unfinished:
        ps = (st_peek or {}).get("plan_start") or loaded.get("plan_start")
        try: dt.date.fromisoformat(ps)
        except Exception: unfinished = True; reason = "no plan start set"
    if not unfinished:
        tz = loaded.get("timezone")
        try:
            from zoneinfo import ZoneInfo
            if not isinstance(tz, str) or not tz.strip(): raise ValueError("no timezone")
            tz = tz.strip()
            if "/" not in tz and tz != "UTC": raise ValueError("abbreviations such as EST are not accepted; use an IANA zone")
            ZoneInfo(tz)
        except Exception:
            unfinished = True; reason = "no valid time zone set"
    if unfinished:
        print(SETUP_MSG)
        print()
        print("---CONTEXT---")
        print("setup_finished: no")
        print("reason: %s" % reason)
        print("bot_to_add: nothing. Do NOT send the CONTEXT block itself. Do not add a prayer prompt or recap.")
        print("---END-CONTEXT---")
        sys.stderr.write("[setup not finished; nothing built; state untouched]\n")
        return
    cfg = dict(DEFAULT_CONFIG)
    extras = dict(DEFAULT_CONFIG["extras"]); extras.update(loaded.get("extras") or {})
    cfg.update(loaded); cfg["extras"] = extras
    try:
        from zoneinfo import ZoneInfo
        real_today = dt.datetime.now(ZoneInfo(cfg["timezone"])).date()
    except Exception:
        real_today = dt.date.today()
    d = dt.date.fromisoformat(a.date) if a.date else real_today
    state = json.load(open(a.state)) if os.path.exists(a.state) else {"plan": "chronological", "plan_start": cfg["plan_start"], "last_plan_day": 0, "last_date": None, "history": []}
    PLAN_START = dt.date.fromisoformat(state.get("plan_start") or cfg["plan_start"])
    SERVICE_START = dt.date.fromisoformat(cfg.get("service_start") or PLAN_START.isoformat())
    global CATCH_UP, UTMOST_EDITION, BIBLE_TEXT, SEASONAL_FULL_TEXT, SEASONAL_LINKS
    SEASONAL_LINKS = cfg.get("seasonal_links") is not False   # default true when omitted
    sft = str(cfg.get("seasonal_full_text") or "one_short").strip().lower()
    SEASONAL_FULL_TEXT = "all" if sft == "all" else "one_short"
    bt = str(cfg.get("bible_text") or "webu").strip().lower()
    BIBLE_TEXT = "kjv" if bt in ("kjv", "king james", "king james version") else "webu"
    refs.set_text(BIBLE_TEXT)
    NIV_LINKS = bool(cfg.get("niv_links", True))
    if "link_versions" in loaded and loaded.get("link_versions") is not None:
        lv = loaded.get("link_versions")
        if isinstance(lv, str): lv = [lv]
        LINK_VERSIONS = []
        for v in (lv or []):
            v = str(v).strip().upper()
            if v and v not in LINK_VERSIONS and re.fullmatch(r"[A-Z0-9]{2,12}", v): LINK_VERSIONS.append(v)
    else:
        LINK_VERSIONS = ["NIV"] if NIV_LINKS else []   # backward compatibility
    if BIBLE_TEXT == "kjv":
        LINK_VERSIONS = [v for v in LINK_VERSIONS if v != "KJV"]   # KJV is the main text, so no KJV link beside it
    BEFORE_PLAN = cfg.get("before_plan") or "utmost_seasonal"
    SEASONAL_ON = bool(cfg["extras"].get("seasonal", True))
    name = (cfg.get("display_name") or "").strip()
    global PLAN_KEY, PLAN_FILE, PLAN_SHORT, PLAN_HEAD, PLAN_LONG
    pk = str(loaded.get("plan") or "chronological").strip().lower().replace(" ", "_").replace("-", "_").replace("'", "").replace("\u2019", "")
    pk = PLAN_ALIASES.get(pk, pk)
    unknown_plan = pk if pk not in PLANS else None
    PLAN_KEY = pk if pk in PLANS else "chronological"
    PLAN_FILE, PLAN_SHORT, PLAN_HEAD, PLAN_LONG = PLANS[PLAN_KEY]
    plan = jload(PLAN_FILE); seasonal = jload("data/seasonal.json")
    global NAV_PLAN
    NAV_PLAN = plan if PLAN_KEY == "navigators" else None
    cu = str(cfg.get("catch_up") or state.get("catch_up") or "double_up").strip().lower()
    CATCH_UP = cu if cu in ("double_up", "skip_ahead", "resume_no_double") else "double_up"
    if cu != CATCH_UP: notes_unknown_catchup = cu
    else: notes_unknown_catchup = None
    ed = str(cfg.get("utmost_edition") or "updated_1992").strip().lower()
    UTMOST_EDITION = "classic" if ed == "classic" else "updated_1992"
    notes = []
    if notes_unknown_catchup: notes.append("catch_up %r isn't a known mode, so double up is used." % notes_unknown_catchup)
    if unknown_plan: notes.append("plan %r isn't a built plan, so the Chronological plan is used." % unknown_plan)
    if plan is None: notes.append("%s is missing; no plan readings can be shown." % PLAN_FILE)
    if seasonal is None: notes.append("data/seasonal.json is missing; no seasonal readings can be shown.")
    last = a.last_day if a.last_day is not None else state.get("last_plan_day", 0)

    # ---- which plan days go in this message (double-up catch-up) ----
    N = (d - PLAN_START).days + 1
    days_to_send = []; backlog_note = None
    if 1 <= N <= PLAN_LEN:
        if state.get("last_date") == d.isoformat() and a.last_day is None:
            hist = next((h for h in state.get("history", []) if h["date"] == d.isoformat()), None)
            days_to_send = hist["plan_days"] if hist and hist.get("plan_days") else [N]      # already built today: same message again
        else:
            pending = list(range(last + 1, N + 1)) or [N]
            days_to_send = pending[:MAX_DAYS_PER_MESSAGE]
            if len(pending) > MAX_DAYS_PER_MESSAGE and CATCH_UP == "double_up":
                backlog_note = "You're %d plan days behind. I'm sending days %d-%d today and the rest over the next mornings (double-up) until you're caught up." % (len(pending), days_to_send[0], days_to_send[-1])
    elif CATCH_UP == "resume_no_double" and N > PLAN_LEN and last < PLAN_LEN and last >= 1:
        # resume mode: keep going one plan day per morning after the calendar year ends, until day 365 is read
        if state.get("last_date") == d.isoformat() and a.last_day is None:
            hist = next((h for h in state.get("history", []) if h["date"] == d.isoformat()), None)
            days_to_send = hist["plan_days"] if hist and hist.get("plan_days") else []
        else:
            days_to_send = [last + 1]
    nav_catchup_today = False
    if PLAN_KEY == "navigators" and plan:
        # Navigators: plan day n is a reading day when its calendar day-of-month is 1-25 (looked up by calendar month and day).
        # Days 26 to the end of each month are catch-up days. Progress (last_plan_day) counts only reading days.
        by_day = {x["day"]: x for x in nav_view(plan).get("days", [])}
        def nav_reading(n): return bool(by_day.get(n)) and not by_day[n].get("catch_up_day")
        nav_catchup_today = 1 <= N <= PLAN_LEN and not nav_reading(N)
        days_to_send = []; backlog_note = None; skipped_note = None
        again = state.get("last_date") == d.isoformat() and a.last_day is None
        if 1 <= N <= PLAN_LEN or (CATCH_UP == "resume_no_double" and N > PLAN_LEN):
            if again:
                hist = next((h for h in state.get("history", []) if h["date"] == d.isoformat()), None)
                days_to_send = hist["plan_days"] if hist and hist.get("plan_days") else []
            else:
                upto = min(N, PLAN_LEN)
                due = [n for n in range(1, upto + 1) if nav_reading(n)]          # reading days scheduled through today
                pending = [n for n in due if n > last]
                if CATCH_UP == "skip_ahead":
                    days_to_send = [N] if nav_reading(N) else []
                    missed = [n for n in pending if n != N]
                    if missed:
                        skipped_note = "Missed reading %s %s skipped, as you chose to stay on the calendar." % ("day" if len(missed) == 1 else "days", ", ".join(map(str, missed)) if len(missed) <= 6 else "%d-%d" % (missed[0], missed[-1]))
                elif CATCH_UP == "resume_no_double":
                    if pending:
                        days_to_send = [pending[0]]
                        behind = len(pending) - 1
                        if behind > 0:
                            skipped_note = "Picking up where you left off: reading day %d today. You're %d reading %s behind the calendar, and you'll read one reading day each morning." % (pending[0], behind, "day" if behind == 1 else "days")
                else:
                    days_to_send = pending[:MAX_DAYS_PER_MESSAGE]
                    if len(pending) > MAX_DAYS_PER_MESSAGE:
                        backlog_note = "You're %d reading days behind. I'm sending reading days %d-%d today and the rest over the next mornings (double-up) until you're caught up." % (len(pending), days_to_send[0], days_to_send[-1])
    skipped_note = skipped_note if PLAN_KEY == "navigators" and plan else None
    if PLAN_KEY == "navigators" and plan:
        if PLAN_START.day != 1:
            notes.append("The Navigators plan has 25 reading days at the start of each month; this plan starts on day %d of the month, so the first and last months are partial." % PLAN_START.day)
    elif CATCH_UP in ("skip_ahead", "resume_no_double") and 1 <= N <= PLAN_LEN and not (state.get("last_date") == d.isoformat() and a.last_day is None):
        pending = list(range(last + 1, N + 1))
        if CATCH_UP == "skip_ahead":
            days_to_send = [N]
            missed = [x for x in pending if x < N]
            if missed:
                skipped_note = "Missed plan %s %s skipped, as you chose to stay on the calendar." % ("day" if len(missed) == 1 else "days", ", ".join(map(str, missed)) if len(missed) <= 6 else "%d-%d" % (missed[0], missed[-1]))
        elif pending:
            days_to_send = [pending[0]]
            behind = N - pending[0]
            if behind > 0:
                skipped_note = "Picking up where you left off: plan day %d today. You're %d plan %s behind the calendar, and you'll read one plan day each morning." % (pending[0], behind, "day" if behind == 1 else "days")
        else:
            days_to_send = []   # already read today's plan day (or later) on an earlier date
    plan_started = N >= 1
    pre_start_silent = (not plan_started) and BEFORE_PLAN == "nothing"
    show_seasonal_now = not ((not plan_started) and BEFORE_PLAN in ("utmost_only", "nothing"))

    L = []
    L.append("# Good morning%s ☀️" % (", " + name if name else ""))
    L.append("**%s**" % longdate(d))
    # plan status line
    if N < 1:
        until = {"utmost_seasonal": "*My Utmost* and the day's seasonal readings", "utmost_only": "*My Utmost* only"}.get(BEFORE_PLAN, "nothing is sent")
        L.append("**Bible plan:** your %s starts %s (%d %s to go). Until then: %s." % (PLAN_LONG, longdate(PLAN_START), -N + 1, "day" if -N + 1 == 1 else "days", until))
    elif N > PLAN_LEN and not days_to_send:
        L.append("**Bible plan:** the %s is complete (it ran %d days from %s %d, %d). Congratulations! Tell me if you'd like another plan." % (PLAN_LONG, PLAN_LEN, PLAN_START.strftime("%B"), PLAN_START.day, PLAN_START.year))
    elif CATCH_UP == "resume_no_double" and N > PLAN_LEN:
        L.append("**Bible plan:** %s, continuing with day %d of %d (picking up where you left off)." % (PLAN_SHORT, days_to_send[0], PLAN_LEN))
    else:
        extra = ""
        if days_to_send and (len(days_to_send) > 1 or days_to_send[0] != N):
            extra = " Catching up: days %s." % ", ".join(str(x) for x in days_to_send)
        if not days_to_send and CATCH_UP == "resume_no_double" and not nav_catchup_today:
            extra = " Today's plan day was already read."
        L.append("**Bible plan:** %s, day %d of %d.%s" % (PLAN_SHORT, N, PLAN_LEN, extra))
    if backlog_note: L.append("_%s_" % backlog_note)
    if skipped_note: L.append("_%s_" % skipped_note)
    L.append("")

    plan_refs = []
    if days_to_send:
        txt, plan_refs = plan_section(days_to_send, nav_view(plan) if PLAN_KEY == "navigators" else plan, d, notes)
        L.append(txt); L.append("")
    elif nav_catchup_today:
        L.append("### 📖 %s" % PLAN_HEAD)
        L.append("")
        L.append(NAV_CATCHUP_LINE)
        L.append("")

    if show_seasonal_now:
        sec, seasonal_refs, season_label = seasonal_section(d, seasonal, plan_started, notes)
    else:
        sec, seasonal_refs, season_label = None, [], None
    if sec: L.append(sec); L.append("")

    # ---- My Utmost ----
    um_url = utmost.CLASSIC_URL if UTMOST_EDITION == "classic" else utmost.URL
    um = {"ok": False, "title": None, "quote": None, "note": "", "url": um_url}
    if pre_start_silent:
        L.append("_No reading is scheduled until the Bible plan starts (%s)._" % longdate(PLAN_START))
        L.append("")
    if pre_start_silent: um["note"] = "not scheduled before the plan starts (before_plan = nothing)"
    elif a.no_fetch: um["note"] = "fetch skipped (--no-fetch)"
    elif d != real_today and not a.force_fetch: um["note"] = "utmost.org's page only shows the current day, so no title was read for %s" % d.isoformat()
    else: um = utmost.fetch(d, edition=UTMOST_EDITION)
    if not pre_start_silent:
        L.append("### 📚 *My Utmost for His Highest*%s — %s %d" % (" (Classic)" if UTMOST_EDITION == "classic" else "", d.strftime("%B"), d.day))
        if um["ok"]:
            L.append("**“%s”** — Oswald Chambers" % um["title"])
            if um["quote"]: L.append("> %s" % um["quote"])
            L.append("\n[Read today's entry on utmost.org](%s)" % um["url"])
        else:
            L.append("Today's title isn't available (%s)." % (um["note"] or "unknown reason"))
            L.append("\n[Read today's entry on utmost.org](%s)" % um["url"])
        L.append("")

    for n in notes: L.append("_Note: %s_" % n)
    # Day 1 only: a new owner's first morning message (no earlier message recorded in state.json)
    first_morning = not state.get("last_date")
    if first_morning and not pre_start_silent:
        L.append("_Questions about a word or passage? Just ask._")
        L.append("")
    if not pre_start_silent:
        L.append("---")
        L.append(("Scripture: King James Version, public domain in the US. " if BIBLE_TEXT == "kjv" else "Scripture: World English Bible Update, public domain. ") + (links_footer() if (LINK_VERSIONS and (SEASONAL_LINKS or not sec or plan_refs)) else "") + ("Seasonal readings: Revised Common Lectionary (Vanderbilt Divinity Library). " if sec else "") + (("Schedule: [Navigators Bible Reading Plan](%s). " % NAV_SOURCE) if PLAN_KEY == "navigators" else "") + "*My Utmost* is © Our Daily Bread Ministries; only the title and one sentence are shown, with a link.")

    # ---- machine-readable context for the bot ----
    sunday = d.weekday() == 6
    ctx = ["---CONTEXT---",
           "date: %s (%s)" % (d.isoformat(), WD[d.weekday()]),
           "sunday: %s" % ("yes" if sunday else "no"),
           "plan_day_today: %s" % (N if 1 <= N <= PLAN_LEN else "none (%s)" % ("plan not started" if N < 1 else "plan complete")),
           "plan_days_in_message: %s" % (", ".join(map(str, days_to_send)) or "none"),
           "plan_refs_today: %s" % (" | ".join(disp(x) for x in plan_refs) or "none"),
           "season: %s" % (season_label or "none"),
           "seasonal_refs_today: %s" % (" | ".join(disp(x) for x in seasonal_refs) or "none"),
           "utmost: %s" % (("title=%s; date verified on page; link=%s" % (um["title"], um["url"])) if um["ok"] else "title unavailable; link=%s" % um["url"])]
    if sunday:
        ctx.append("week_refs (past 7 days, oldest first):")
        hist = {h["date"]: h for h in state.get("history", [])}
        for k in range(7, 0, -1):
            pd = d - dt.timedelta(days=k); iso = pd.isoformat()
            if pd < SERVICE_START: continue
            if iso in hist:
                h = hist[iso]; src = "sent"
                pr = h.get("plan_refs", []); sr = h.get("seasonal_refs", []); ut = h.get("utmost_title")
            else:
                src = "calendar-derived (no record of a send)"
                pn = (pd - PLAN_START).days + 1; pr = []; sr = []; ut = None
                if 1 <= pn <= PLAN_LEN and plan:
                    e = next((x for x in (nav_view(plan) if PLAN_KEY == "navigators" else plan)["days"] if x["day"] == pn), None)
                    pr = refs.split_items(e["refs"]) if e else []
                if seasonal:
                    rec = seasonal["dates"].get(iso)
                    s2 = season_of(pd)
                    if rec and (s2 in SEASONS_ON or (s2 in PRE_PLAN_ONLY and pd < PLAN_START)):
                        sr = [r["ref"] for e in rec["entries"] for r in e["readings"]]
            ctx.append("  - %s [%s]: plan=%s; seasonal=%s; utmost_title=%s" % (iso + " " + WD[pd.weekday()][:3], src, " | ".join(disp(x) for x in pr) or "none", " | ".join(disp(x) for x in sr) or "none", ut or "unknown"))
    ctx.append("bot_to_add (not written by this script): a 1-2 line prayer prompt tied to today's references above%s. Do NOT send the CONTEXT block itself." % ("; and, because it is Sunday, a short weekly recap with one reflection question based on week_refs" if sunday else ""))
    ctx.append("---END-CONTEXT---")
    msg = "\n".join(L) + "\n\n" + "\n".join(ctx)
    print(msg)
    sys.stderr.write("[message: %d chars, ~%d words; %s]\n" % (len(msg), len(msg.split()), "dry-run, state untouched" if a.dry_run else "state updated"))

    # ---- state ----
    if not a.dry_run:
        if days_to_send and state.get("last_date") != d.isoformat():
            state["last_plan_day"] = max(state.get("last_plan_day", 0), days_to_send[-1])
        if CATCH_UP == "skip_ahead" and 1 <= N <= PLAN_LEN and state.get("last_date") != d.isoformat():
            if PLAN_KEY == "navigators" and plan:
                due = [x["day"] for x in nav_view(plan).get("days", []) if x["day"] <= N and not x.get("catch_up_day")]
                if due: state["last_plan_day"] = max(state.get("last_plan_day", 0), due[-1])
            else:
                state["last_plan_day"] = max(state.get("last_plan_day", 0), N)
        state["last_date"] = d.isoformat()
        state["history"] = [h for h in state.get("history", []) if h["date"] != d.isoformat()]
        state["history"].append({"date": d.isoformat(), "plan_days": days_to_send, "plan_refs": plan_refs, "seasonal_refs": seasonal_refs, "utmost_title": um["title"] if um["ok"] else None})
        state["history"] = state["history"][-30:]
        tmp = a.state + ".tmp"; json.dump(state, open(tmp, "w"), indent=1); os.replace(tmp, a.state)

if __name__ == "__main__":
    main()
