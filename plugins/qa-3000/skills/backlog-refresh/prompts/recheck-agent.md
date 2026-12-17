# Re-check brief for one area agent

Fill every `<…>` with an absolute path or a concrete value — the agent does not
know where this skill lives — and pass the whole text as the agent's prompt. One agent takes
one area (5–10 tickets) with one logged-in user.

---

Goal: for each bug below, decide whether it **still reproduces** on today's
build, with evidence. Do not fix anything, do not write to Jira, do not write
specs or checklists. Report back only.

## Stand and build

- Stand: <url> — read the build from <version endpoint>; expect <build>.
  Backend: <stage/prod>.
- Ticket texts (actual / expected / steps, comments): `<scratchpad>/tickets/<KEY>.md`.
  Images in tickets are not available — use the text. For more, read the ticket
  with the Atlassian MCP (read only).
- App repo (read only — no edits, no checkout): <path>; libraries at the pinned
  versions: <paths>. Use code only to find how to force a condition, never as
  proof.

## Browser rules

- chrome-devtools MCP only. First call: `new_page` with the stand URL and
  `isolatedContext: "<slug>"`. Pass the returned `pageId` on every call. Never
  `select_page`, never touch another page, never close someone else's page.
  Close your own page at the end.
- Read `<qa-3000>/reference/live-web.md` (driving, semantics placeholder,
  mobile view with the platform initScript, `net.js`, forced conditions) and,
  in full, every file of the navigation map before driving: the paths
  `python3 <qa-3000>/scripts/nav_graph.py read-set` prints, run from the app
  repo (the map folder `.claude/qa-3000/nav/` and the repo's
  `docs/qa/nav/pending.md`). The plugin's hook refuses your first click until
  you have.
- Inject `<qa-3000>/scripts/net.js` after each load (`window.__qa.log`,
  `.amp`, `.block`, `.delay`).
- Close the cookie banner before screenshots.
- Log in as <user> (<how>). No other accounts; never sign in to a personal
  account (Google, Apple) unless the brief says so.
- **No click loops.** If two attempts at the same element fail, stop, record
  what you saw and move on. Hard limit: <40> minutes for the whole area.

## Standard

- Replay the ticket's steps from a fresh state, then force its condition
  (blocked or delayed request, large root font, narrow viewport, doubled
  message) and say how.
- Before "not reproduced": the plain path **and** the forced condition, each
  with a control.
- Both views (desktop 1440×900, mobile 390×844 with the platform override)
  unless the ticket is about one.
- Feature gone or redesigned so the ticket no longer applies → "obsolete" with
  what you saw. Web cannot show it → "needs device" and why.
- A ticket with only images and no text → "cannot check: no steps", not
  "not reproduced".
- Write nothing outside the shots folder except into `<scratchpad>/agents/<slug>/`,
  and list every file you created there in your reply.
- Screenshots: `take_screenshot` to
  `<app repo>/docs/qa/shots/backlog-<date>/<KEY>-NN-<what>-<desktop|mobile>.jpeg`,
  jpeg, quality 70. At least one per verdict. Analytics and network: copy the
  payloads verbatim.
- A defect that is a sequence (a loader that never ends, a toast that stays,
  a double tap): record it — `screencast_start` before the steps,
  `screencast_stop` after, saved as `<KEY>-NN-<what>.mp4` in the same folder,
  under a minute.
- About 10 minutes and 40 browser actions per ticket.

## Reply (in <report language>), one block per ticket

```
<KEY> — REPRODUCES | PARTLY | DOES NOT REPRODUCE | OBSOLETE | NEEDS DEVICE | CANNOT CHECK
Control: yes / no
View: desktop / mobile / both
What I did: steps, forced condition, control
What I saw: 1–3 lines; payloads verbatim
Mismatch with the ticket: claims that no longer match, or "matches"
Screenshots and videos: full paths
For Jira (<Jira language>, 1–3 lines): "Re-checked on <date>, <build>, <where>: <still reproduces / …> — <evidence>."
```

Tickets: <KEY list with one-line summaries>
