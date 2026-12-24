# Chaplain: morning-reading builder

> [!IMPORTANT]
> **[Add Chaplain to Grok Bot](https://x.ai/bot/sYo44RMk0AaRI7EwStcpv)**
>
> This link opens Chaplain's public Grok Bot template directly, so you can install Chaplain in Grok Bot with one click.

Builds the owner's one daily chat message: WEB Update plan text, optional BibleGateway links to other versions, seasonal lectionary add-on, a *My Utmost* block, and a machine-readable CONTEXT block for the bot. Built Dec 15, 2026. Design background: `chaplain-bot-design.md`.

## Run
```
python3 build_message.py                       # today, real run: prints the message and UPDATES state.json
python3 build_message.py --dry-run             # same, state untouched
python3 build_message.py --date 2027-01-03 --dry-run
# test helpers: --last-day N (pretend N plan days already sent), --no-fetch (skip utmost.org), --force-fetch, --state PATH, --config PATH
```
Needs only Python 3 and curl. stdout = the message; stderr = one stats line. The bot should send everything **before** `---CONTEXT---`, then add its own 1-2 line prayer prompt (and, on Sundays, the recap + one reflection question from `week_refs`). **Never send the CONTEXT block.** Run once per morning at the send time in config.json. If setup isn't finished, it prints a plain "setup isn't finished" line instead (see below).

## Owner settings: config.json (added Dec 16, 2026)
`config.json` holds the owner's settings so the script and routine aren't tied to one person: `display_name` (greeting; "" = "Good morning" with no name), `timezone` (IANA; decides "today" when no --date is given), `send_time`, `quiet_hours`, `bible_text`, `link_versions`, `plan`, `plan_start`, `catch_up`, `before_plan`, `utmost_edition`, `utmost_delivery`, `extras` (seasonal, prayer_prompt, sunday_recap), `delivery`, `service_start`, `setup_confirmed`. Install-specific values for this install are in `INSTALL-NOTES.md`.
- Greeting: "# Good morning, <display_name> ☀️".
- Plan start: `state.json` `plan_start` if set, otherwise `config.json` `plan_start`. The countdown line and the completion note use that date.
- `before_plan` (only before the plan starts): `utmost_seasonal` (*My Utmost* + seasonal readings), `utmost_only` (*My Utmost* only; seasonal readings are hidden until the plan starts, even if `extras.seasonal` is true), or `nothing` (the message says no reading is scheduled; the routine should not send it).
- `link_versions`: list of BibleGateway version codes to link on each reading, e.g. `["NIV", "KJV"]`, shown as `Psalm 125 ([NIV](...) · [KJV](...))`. `[]` = no links. Full-passage headers (plan readings and the one full seasonal passage) link every listed version, e.g. `**Genesis 1-3** · [NIV on BibleGateway](...) · [KJV](...) · [ESV](...)`; with NIV only the header keeps `[NIV on BibleGateway](...)`, and the footer names the chosen versions. The legacy `niv_links` is still read when `link_versions` is absent: true = `["NIV"]`, false = `[]`. Links only; no other version's text is stored or reproduced, KJV included.
- `extras.seasonal: false` drops the seasonal add-on. The prayer prompt and Sunday recap are added by the bot, which reads `extras` itself.
- If config.json is missing or unreadable, `setup_confirmed` isn't true, no plan start is set, or `timezone` is missing or not a valid IANA zone (it must contain "/", except `UTC`), the script prints `Chaplain setup isn't finished yet, so there's no reading today. Say 'set me up' to finish setup.` plus a CONTEXT block with `setup_finished: no`, leaves state.json alone, and exits 0. It never falls back to another owner's settings.
- New-user setup writes config.json (see template/chaplain-getting-started/SKILL.md).

## Behavior
- Dec 16-31, 2026: no Bible plan. Seasonal readings (Advent to Dec 24, Christmas season Dec 25-31) + *My Utmost*.
- From the plan start (from `plan_start` in state.json, else config.json): Chronological plan day = days since the plan start + 1 (day 365 falls 364 days after the start). After that: "plan complete" note.
- Double-up: `state.json` keeps `last_plan_day`. If days were missed, the message includes every unsent day up to today, at most 3 plan days per message (`MAX_DAYS_PER_MESSAGE`); any larger backlog carries over and a note says so. Re-running on the same date repeats the same days (no double counting).
- Seasonal add-on (Advent, Lent, Holy Week, Easter season through Pentecost; Christmas season only before the plan starts): lists the lectionary references with NIV links, plus the full WEB Update text of ONE short passage (gospel if short, else psalm, else another short reading; limits in the script). Outside those seasons nothing is added.
- *My Utmost*: one light `curl` of https://utmost.org/updated/today/ (only when the date is today). The title and ONE verbatim sentence are used only if the page's own date matches today's date; nothing is stored. If the fetch fails or the date differs, the message says the title is unavailable and gives the link. Nothing is invented.
- Partial verses (46b, 4a) are shown as whole verses. Lectionary references are shown as published (optional parentheses kept).
- Other versions (NIV, KJV, etc.): only references and BibleGateway links, never their text.

## Files
| File | What |
| --- | --- |
| build_message.py | the daily script |
| refs.py | reference parser, WEBU renderer, BibleGateway link maker (offline) |
| utmost.py | utmost.org fetch (title, date check, one sentence) |
| config.json | owner settings: display name, time zone, send time, plan start, before-plan choice, link versions, extras (added Dec 16, 2026) |
| state.json | `plan_start`, `last_plan_day`, `last_date`, last 30 days of what was sent (used for the Sunday recap) |
| data/webu/engwebu_usfm.zip | WEB Update USFM, downloaded once from eBible.org (public domain) |
| data/webu/json/*.json | one file per book (all 66 books + deuterocanon), parsed: chapter > verse > text segments |
| data/chronological-plan.json | 365-day plan, copied as published |
| data/straight-through-plan.json | Straight through plan, 365 days (added Dec 16, 2026) |
| data/mcheyne-plan.json | M'Cheyne plan, 365 days, 4 readings a day (added Dec 16, 2026 evening) |
| data/navigators-plan.json | Navigators plan, 365 calendar days: 300 reading days and 65 catch-up days (added Dec 16, 2026 evening) |
| build_plans.py | builds the M'Cheyne and Navigators plan files from saved sources |
| data/seasonal.json | date > lectionary references (Dec 16, 2026 to Jan 5, 2027; Feb 10 to May 16, 2027; Nov 28 to Dec 31, 2027) |
| data/plan_src, data/lect_src | cached source files (PDF, HTML) so the builders can be re-run offline |
| template/ | template-import files (the getting-started skill is installed at /home/box/agent-data/workflows/chaplain-getting-started/): chaplain-getting-started/SKILL.md, routine-prompt.md, profile-description.md; config.default.json, state.default.json |
| template/config.default.json | default settings for a new owner: blank name, no owner details, setup_confirmed false, recommended defaults (added Dec 16, 2026) |
| template/state.default.json | fresh plan progress for a new owner (added Dec 16, 2026) |
| INSTALL-NOTES.md | install-specific notes for this install; not part of a shared copy |
| /workspace/chaplain-private/verify/ | pre-change backups and dry-run outputs; outside template/ so a shared copy leaves it out |
| build_webu.py, build_plan.py, build_seasonal.py, verify_webu.py | one-time builders / checks (re-run only to refresh data) |

## Sources
- **Bible text:** World English Bible Update (engwebu, "LORD"): https://ebible.org/Scriptures/engwebu_usfm.zip ; copyright/public-domain statement https://ebible.org/engwebu/copyright.htm . "World English Bible" is a trademark of eBible.org: don't alter the text and still call it WEB. Footnotes, cross references and Strong's numbers are stripped; wording is untouched. `python3 verify_webu.py` compares 12 chapters to eBible.org's HTML.
- **Plan:** Blue Letter Bible, Daily Bible Reading Program, Chronological Plan (1-year): https://www.blueletterbible.org/assets/pdf/dbrp/1Yr_ChronologicalPlan.pdf . Every one of the 1,189 chapters of the 66 books appears exactly once (checked by `build_plan.py`).
- **Seasonal readings:** Revised Common Lectionary as published by the Vanderbilt Divinity Library: daily readings https://lectionary.library.vanderbilt.edu/daily-readings/?y=18921 (Year B) and ?y=19342 (Year C); Sunday/feast pages https://lectionary.library.vanderbilt.edu/texts/?y=18921&z=<season>&d=<n> (URL stored with each entry). The site's NRSV text is not used.
- **Dates (computed and matching Vanderbilt):** Easter 2027 = Mar 28; Ash Wednesday = Feb 10; Pentecost = May 16; Advent 2026 starts Nov 29; Advent 2027 starts Nov 28.
- **My Utmost:** https://utmost.org/updated/today/ (the site's "Updated" edition page; the 1992 edition label comes from utmost.org/compare/, not re-verified per day).

## Known gaps
- WEB follows the critical text: some verses are omitted or numbered elsewhere (e.g. Romans 16:25-27 appears at Romans 14:24-26). The message then says the WEBU text isn't available for that passage and gives the NIV link.
- Three Dec 2027 lectionary entries (Dec 21, 23, 30, 2027) have typos on the Vanderbilt page (e.g. "Romans:18-30"); they are shown as published with no link. Re-run `build_seasonal.py` later in 2027 in case the site fixes them.
- The chronological plan has long days (median about 11,700 characters, up to about 23,700); plan text is always full.
- Vanderbilt only publishes readings through Nov 2028 for now; seasonal data after Dec 31, 2027 isn't stored (the message says so if a season date has no data).

## Dec 16, 2026: template readiness
`build_message.py` reads the greeting name, time zone, and plan start from `config.json` / `state.json` instead of hard-coding the greeting name and plan start. Dry runs before and after the change were identical for Dec 17 and 20, 2026; Jan 1, 3, 4, Feb 14, Mar 28, Dec 31, 2027; and Jan 2, 2028. state.json was not changed. New-user setup files are in `template/`; the skill is installed as `chaplain-getting-started`.

## Dec 16, 2026, 12:24 PM: reset for shared copies
When Chaplain is shared, the getting-started skill copies `template/config.default.json` over `config.json` and `template/state.default.json` over `state.json` before Card 1, but only on a fresh import: when `config.json` is missing or `setup_confirmed` is not true. Memory isn't used for this check. It never resets an install whose `setup_confirmed` is true, unless the owner explicitly asks to start over and confirms first. This keeps a new owner from being greeted with the previous owner's name. The live config.json and state.json are unchanged.

## Dec 16, 2026, 12:27 PM: link versions, setup check, generic README
- `build_message.py` reads `link_versions` (BibleGateway codes) and still accepts legacy `niv_links`.
- If setup isn't finished (config missing, `setup_confirmed` not true, no plan start, or no valid time zone), the script prints the "setup isn't finished" line and exits 0.
- README made generic; install-specific notes moved to `INSTALL-NOTES.md`. Backups moved from `template/verify/` to `/workspace/chaplain-private/verify/`.
- `template/config.default.json` now has `link_versions: []` (niv_links dropped).

## Dec 16, 2026, 12:32 PM: final-check fixes
- Full-passage headers now link every chosen `link_versions` entry; NIV-only headers are unchanged.
- Built-in defaults for missing keys: blank `display_name` (greeting "Good morning ☀️") and no links. This install's config.json sets display_name and its link choice (legacy niv_links: true) explicitly and was not changed.
- Reset note corrected: reset only when config.json is missing or `setup_confirmed` is not true.

## Dec 16, 2026, 12:39 PM: new-user test fixes
- `build_message.py` treats a confirmed config whose `timezone` is missing, invalid, or an abbreviation without "/" (such as EST; `UTC` is allowed) as unfinished setup.
- `before_plan: utmost_only` hides seasonal readings only before the plan starts; after that, `extras.seasonal` decides.

## Dec 16, 2026, 1:08 PM round
- `catch_up` (config.json, or state.json if config has none): `double_up` (default; up to 3 plan days per message), `skip_ahead` (only today's plan day; missed days are skipped and a note lists them), `resume_no_double` (the next unread plan day only, one per morning; continues past the calendar end until day 365). Unknown values use double_up.
- `utmost_edition`: `updated_1992` (default) or `classic` (https://utmost.org/classic/today/; title, one sentence, link; heading "*My Utmost for His Highest* (Classic)").
- `timezone` accepts any valid IANA zone; "today" is computed in that zone.

## Dec 16, 2026, 1:22 PM round
- `bible_text`: `webu` (default) or `kjv`. `kjv` prints the readings in full from the King James Version, stored in `data/kjv/` (source zip `eng-kjv_usfm.zip` from eBible.org, parsed by `build_kjv.py` into `data/kjv/json/`, same layout as `data/webu/json/`). Only the 66 canon books are stored; no Apocrypha. If `bible_text` is `kjv` and `link_versions` includes `KJV`, the KJV link is dropped. Footer: "Scripture: King James Version, public domain in the US."
- Seasonal step in setup is now "Add seasonal readings to my daily reading (Advent, Lent, Easter to Pentecost)" / "No, thanks". No pause-plan mode was added.
- Quiet hours can be none: `quiet_hours: null`. `template/routine-prompt.md` says to skip the quiet-hours check when `quiet_hours` is null or empty. The script itself doesn't read quiet_hours.

## Dec 16, 2026, 1:42 PM round
- New plan `straight_through` (config `plan`): Genesis to Revelation, 1,189 whole chapters over 365 days, balanced by verses per day. Data: `data/straight-through-plan.json`, built by `build_straight.py`. `plan` defaults to `chronological`; an unknown value uses Chronological.

## Dec 16, 2026 evening round
- New plans (config `plan`): `mcheyne` and `navigators`, beside `chronological` (default) and `straight_through`.
- M'Cheyne: day N = days since plan_start + 1, four readings (family, family, private, private). Catch-up modes work as for Chronological.
- Navigators: Month = calendar month, reading days are days 1-25 of each month, days 26 to month end are catch-up days. A catch-up day with nothing owed shows "Catch-up day: no new reading today." Missed reading days are caught up per `catch_up`. `last_plan_day` counts reading days. Readings follow the calendar month and day of each date, for any start date; Feb 29 is a catch-up day. The footer links the Navigators plan page as attribution.
