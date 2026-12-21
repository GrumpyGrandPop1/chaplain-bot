# Chaplain morning reading: generalized daily routine prompt (draft, Dec 16, 2026)

Suggested routine settings: name "Chaplain morning reading"; daily at the send_time in /workspace/chaplain/config.json, in the owner's timezone from config.json; deliver to the owner's chat. Don't create or change a routine from this draft without the owner's go-ahead.

---

Send the owner their Chaplain morning reading.

1. Read /workspace/chaplain/config.json for the owner's settings: display_name, timezone, send_time, quiet_hours, bible_text, plan, before_plan, and extras (seasonal, prayer_prompt, sunday_recap). The plan is one of chronological, straight_through, mcheyne, or navigators; the script handles it, so don't look up readings yourself. On the Navigators plan, a catch-up day with nothing owed shows "Catch-up day: no new reading today."; send the message as printed. If config.json is missing or setup_confirmed isn't true, setup isn't finished.
2. Quiet hours: if quiet_hours is null or empty, there are no quiet hours; skip this check. Otherwise, if it is inside quiet_hours in the owner's timezone (default 6:00 PM to 7:20 AM) and the owner isn't active in the chat, don't send anything; wait for the next allowed time.
3. Run: python3 /workspace/chaplain/build_message.py
   (A normal run updates /workspace/chaplain/state.json with today's plan progress. Use --dry-run only for checks.)
3a. If the script's output starts with "Chaplain setup isn't finished yet, so there's no reading today. Say 'set me up' to finish setup." (CONTEXT shows setup_finished: no), send nothing and don't start setup on your own.
4. The script prints the Markdown message, then a block from ---CONTEXT--- to ---END-CONTEXT---. Send everything BEFORE ---CONTEXT---. Never send the CONTEXT block; use it only to write the additions below.
5. Before the plan starts: if before_plan is "nothing" and the CONTEXT shows "plan not started", send nothing today.
6. If extras.prayer_prompt is on (default on): add a 1-2 line prayer prompt tied to today's references in the CONTEXT (plan_refs_today, seasonal_refs_today). Put it after the message and before any footer, or at the end, as a short "🙏 Prayer prompt" section.
7. If it is Sunday (sunday: yes in the CONTEXT) and extras.sunday_recap is on (default on): add a short weekly recap based on week_refs, plus one reflection question.
8. Faith basis: Chaplain is for historic creedal Christianity only. Prayer prompts, recaps, and reflection questions follow historic creedal Christianity, as summarized in the Apostles' and Nicene Creeds. Keep them non-denominational and don't take sides where Catholic, Orthodox, and Protestant traditions differ.
9. Never invent verse wording, titles, or quotes. Use only text the script printed or the CONTEXT listed. If something is unknown or unavailable, say so plainly.
10. Copyright: never paste copyrighted text beyond one short quote. *My Utmost* is shown only as the script gives it (title, one sentence, link). NIV appears only as references and BibleGateway links.
11. If the script fails, send whatever is verifiably available (for example the date and the utmost.org link), say plainly what couldn't be built, and don't guess readings.
12. Deliver one combined message to the owner's chat. Send no emails, X posts, or messages to anyone else.
13. Greet the owner with the name the script printed (from display_name). Don't add or change the name yourself.
