---
name: backlog-refresh
description: Use when asked to refresh, re-check or groom a bug backlog — "refresh the backlog", "re-check these bugs", "which bugs still reproduce", "are the priorities still right", "go through the old bugs", "актуализируй беклог", "перепроверь баги в беклоге", or a Jira filter or JQL of bugs to re-test. Re-checks every bug in the selection on the stand, devices and prod telemetry, gives each a verdict with evidence, finds where the ticket no longer matches reality, proposes priorities, writes one report and, after a "yes", updates Jira. Works in any app repo that has a qa-3000 profile (.claude/qa-3000/profile.md). Not for testing one new feature or fix — that is qa-3000.
---

# backlog-refresh

## Overview

One pass over many existing bugs: **does each one still reproduce, does the
ticket still describe it, and is its priority right.** The output is one
report the team can read in a minute (a short summary, one table by priority,
a card per ticket under a spoiler) and, after an explicit "yes", the same
facts in Jira: a re-check paragraph in each ticket, new priorities, links,
closings.

### Paths

Paths in this file are written with four placeholders. Resolve them once, as
absolute paths, before phase 0, and hand only absolute paths to subagents:

- `<skill>` — this skill's base directory (the folder holding this SKILL.md);
- `<qa-3000>` — `<skill>/../qa-3000`, the sibling skill this one reuses;
- `<scratchpad>` — the session's scratchpad directory;
- `<main checkout>` — the app repo's main checkout (its `docs/qa/` holds the
  report).

### What this reuses from qa-3000

Read these before phase 0 — they are not repeated here:

- `<qa-3000>/SKILL.md` → **The app profile** (the app repo's
  `.claude/qa-3000/profile.md`, the `docs/qa/profile.md` draft when it is not
  committed yet, how to read "profile → <heading>", **Overrides:** lines) and
  **Report language** (English by default).
- `<qa-3000>/reference/cleanup.md` → **Baseline** (what already runs and
  which files exist) and **Cleanup** — this pass uses both as they are.
- `<qa-3000>/reference/live-web.md` — driving the web stand, both views,
  forced conditions, `net.js`.
- `<qa-3000>/reference/jira.md` → **Priority** (the rule every proposal
  follows) and **Attachments**. When profile → Jira turns on the
  dev-process-toolkit module (its **Overrides:** line), also
  `<qa-3000>/reference/jira-dev-process-toolkit.md` → **Writing to an
  existing ticket** (ownership before any write).
- The app's navigation map: the files `<qa-3000>/scripts/nav_graph.py read-set`
  prints from the app repo (the folder `.claude/qa-3000/nav/` and the repo's
  `docs/qa/nav/pending.md`). Each recheck agent reads them in full before its
  first click — the plugin's hook refuses navigation until it has.

Nothing goes to Jira, a chat channel or a PR without a "yes" on a draft the
user has seen. Reading Jira and the crash, error and analytics tools the
profile names (Sentry, Crashlytics, an analytics source) is free.

## The pass

| # | Phase | Output | Stops? |
|---|---|---|---|
| 0 | Scope | the ticket list, frozen; the qa-3000 baselines | **Stop 1** — one question round |
| 1 | Pull and triage | `<scratchpad>/tickets/<KEY>.md` per ticket, a route per ticket, fix commits found | no |
| 2 | Re-check | evidence per ticket in `<main checkout>/docs/qa/shots/backlog-<date>/` | no |
| 3 | Verdicts and mismatches | verdict + mismatches per ticket | no |
| 4 | Priorities | proposal + reason per ticket | no |
| 5 | Report | `<main checkout>/docs/qa/backlog-<date>.md` from `<skill>/reference/report-template.md` | no |
| 6 | Jira | one draft → "yes" → paragraph, comment, files, priority per ticket → all verified → local evidence deleted | **Stop 2** — before writes |
| 7 | Cleanup | devices and browsers restored, the pass's own files deleted, test users listed | no |

## Phase 0 — scope

Ask once, in one AskUserQuestion round, only what the request leaves open:

- **Which bugs.** A JQL or filter URL, or "the backlog" → the profile's
  project, `type = Bug AND status = Backlog`. If the request names statuses
  that include closed ones, ask whether closed bugs are in (usually not).
- **How many.** All, or a sample (e.g. the N oldest plus the top M by
  priority). When the user corrects the count, take the new count literally
  and re-run the selection; say which tickets it added.
- **What output.** The report always; Jira drafts — yes by default. The report
  stays a file in `docs/qa/`; publish it as an Artifact only when asked.

Then:

- Write the qa-3000 baselines (`<qa-3000>/reference/cleanup.md` →
  Baseline) — what already runs and which files exist — and keep
  `<scratchpad>/written.txt` from here on, as that section describes. Phase 7
  depends on both.
- Freeze the list: save key, status, priority, assignee and `updated` of every
  ticket to `<scratchpad>/tickets-baseline.json`. Phase 5 compares against it,
  because tickets move while you work (someone closes one, another goes to
  Ready for Dev) and the report has to say so.

## Phase 1 — pull and triage

For every ticket save the text the checks need to
`<scratchpad>/tickets/<KEY>.md`: summary, priority, labels, components, the
profile's actual / expected / steps fields (bug fields are usually custom rich-text
fields, not the description — profile → Jira), comments, links, attachments'
names. Images are not readable; note which claims live only in a screenshot.

Then, per ticket, before any live run:

1. **Look for a fix.** `git log --all --oneline -i --grep '<KEY>'` in the app
   repo and in every repository the profile lists (backend, platform library);
   look at linked tickets and their status. A fix on the trunk changes what
   "reproduces" means: re-check on a build that contains it, and read the
   diff — a fix can be environment-specific (a hard-coded id table built for
   prod data does nothing on stage).
2. **Pick the route** — where the bug can be seen at all:

   | Route | When | Evidence |
   |---|---|---|
   | Web stand | UI, analytics and network on web | screenshot per view, request bodies |
   | Native device | native-only UI, deep links, purchases, permissions | device screenshot, logcat / console |
   | API | backend behaviour a script can trigger | request + response, saved as text and rendered |
   | Prod telemetry | crashes, backend errors, "N users on prod" claims | numbers from the crash, error or analytics tool the profile names, for a dated window |
   | Code | CI and tooling bugs, races you cannot force | file:line on the current trunk, plus what live runs showed |
   | Human | needs an account, money or hands you do not have | precise steps and what is missing |

3. **Group** tickets by area (home, auth, profile, payments, backend, …) so
   one agent takes one area with one logged-in user.

## Phase 2 — re-check

Run the web areas as parallel subagents with `<skill>/prompts/recheck-agent.md`
(fill every `<…>` with an absolute path or a concrete value). Take device,
API and telemetry checks yourself — they need state (a connected device, a
token, an MCP) that a fresh agent does not have.

What makes a check count:

- **Replay the ticket's own steps first**, on the current build, from a fresh
  state. Then force the ticket's condition (offline, slow request, large
  text, narrow viewport, a doubled message) and say how.
- **A control for every "not reproduced" and every forced condition** — the
  same path without the fault. A defect seen without its control is still 🟥,
  but its card says "no control", so the reader knows the harness could be
  the cause.
- **Both views** on web (desktop and the mobile view) unless the ticket is
  about one.
- **One screenshot per verdict at least.** For logs, API, analytics and
  telemetry render the payload to a dark page with a caption (where, when,
  build) and screenshot it, so every ticket has an image to show.
- **A video when the defect is a sequence** — something that happens over
  time or across steps (a loader that never ends, a toast that stays after
  leaving, a double tap, a back that closes the app). Web: chrome-devtools
  `screencast_start` before the steps, `screencast_stop` after. Android:
  `adb shell screenrecord --time-limit 60 /sdcard/<KEY>.mp4`, then `adb pull`.
  Keep it under a minute and 10 MB; name it like the screenshots,
  `<KEY>-NN-<what>.mp4`. The video goes to Jira in phase 6 with the images.
- Evidence files live in `<main checkout>/docs/qa/shots/backlog-<date>/` until
  phase 6 has uploaded and verified them; never `cd` into that folder — a
  shell whose working directory is the folder cannot delete it later.
- **Prod telemetry gives numbers, not adjectives**: events / users for a stated
  window and versions, the last-seen date, and what the event's context says
  (a `version = None` in Sentry locals is a lead the ticket may not have).

Before calling an endpoint you have not used before, check in the code and
the profile whether it writes: some read-looking calls create records (a GET
that creates a profile). Never point a call you are unsure of at prod; if one
already created records there, say so in the report.

Device settings you change (density, locale, airplane mode, stay-awake,
proxy) go into `<scratchpad>/device-before.txt` first and are restored in
phase 7.

## Phase 3 — verdicts and mismatches

One verdict per ticket, with its emoji (the report legend uses the same):

| Verdict | When | Agent reply word |
|---|---|---|
| 🟥 reproduces | the defect is seen on the current build or in current prod telemetry | REPRODUCES |
| 🟨 partly | part of the ticket is fixed, or one case of several reproduces | PARTLY |
| 🟩 does not reproduce | the ticket's steps and the forced condition both pass, with a control | DOES NOT REPRODUCE |
| 🟧 code only | the code still has the defect, no live run could show it | — |
| ⬜ not checked | the route needs something you do not have — name it | NEEDS DEVICE, CANNOT CHECK |
| 🟦 closed / obsolete | the ticket was closed during the pass, or a fix is in the build and the bug no longer shows, or the feature is gone | OBSOLETE |

A fix in the build that did **not** remove the bug is 🟥, and the card says
which fix and why it does not help — never 🟦.

Rules that kept going wrong:

- **A ticket with no text (only images) is ⬜, not 🟩.** You cannot fail a
  check you could not read; ask for the steps.
- **"Closed but reproduces" is a claim about someone's work** — before writing
  it, find the fix commit and check whether it applies to the environment you
  tested. Report what you saw and what the fix does; let the user judge.
- **Two tickets are duplicates only after you read which screen each is
  about.** Same words on different screens are two bugs.

Then, for every ticket, **mismatches**: compare each claim of the ticket
with what you saw — steps that no longer lead there, a case that moved to
another screen, numbers that changed (more events than the ticket says), a
scope wider than written, an expected result that contradicts the current
design or a later decision in the comments, a platform the ticket did not
name. "Matches" is a valid answer; most tickets have one.

## Phase 4 — priorities

Follow `<qa-3000>/reference/jira.md` → Priority and profile → Jira → priority
paths: what a prod user loses and on which path. Use phase 2's numbers.
Propose a change only with a reason in one line; mark the debatable ones as
debatable. A ticket that did not reproduce does not go up on the strength of
its own analytics claim — re-check the claim first.

## Phase 5 — report

Write `<main checkout>/docs/qa/backlog-<date>.md` from
`<skill>/reference/report-template.md`, in the report language (qa-3000 →
Report language). Compare the tickets with `tickets-baseline.json` and fold
what moved into the table and the cards. Cards name their evidence files;
after phase 6 those files are Jira attachments, and the card says so. A local
zip of the shots only when the user asks for one.

The template's order is the point: what the reader must decide comes first,
one table sorted by the new priority with emoji columns, then each ticket's
card under a `<details>` spoiler, then appendices. Do not keep the pass's
history (batch 1, batch 2, "changed since") as sections — rebuild the file.

Links: to a file in the repo — relative to the repo root; to a ticket — the
full Jira URL.

## Phase 6 — Jira

**Which writes this pass makes, for every ticket it re-checked** — the pass is
not done until each of them carries its result in Jira, not only in the
report:

| Write | Which tickets |
|---|---|
| re-check paragraph appended to the field | every checked ticket (🟥 🟨 🟩 🟧) |
| comment with the verdict | every 🟥; 🟨 and 🟩 too unless the user says otherwise |
| attachments — 1–3 screenshots and the video, if any | every ticket that has evidence files |
| priority change | where phase 4 proposed one |
| `Relates` link | where phase 3 found a shared cause |
| closing | only where the user said so |

That differs from a qa-3000 cycle, which writes new bugs: say so in the
draft. If the profile's Jira section carries an
**Overrides:** line that limits writes (for example "Jira gets the bug and
nothing else"), do not work around it — the whole phase becomes drafts the
user applies or explicitly approves past the override.

**One draft message**, in the user's language, covering every write; one
"yes" covers it (the writes themselves go in the Jira project's language —
profile → Jira or Language). Per ticket the draft says which field gets which
paragraph, the comment text, which files are attached, which priority
changes, which link or closing. Group it as a table when there are many. Do
not split the writes into several rounds of offers — one draft, one "yes",
all of it; a write you leave out of the draft is a write you owe the user
later. With the dev-process-toolkit module on, the ownership questions are
separate and come first (below), because its hook accepts only a click on the
exact option.

**Before the writes:**

1. **dev-process-toolkit module on only** (profile → Jira **Overrides:**) —
   `<qa-3000>/reference/jira-dev-process-toolkit.md`: the toolkit floor, `bun`
   on the PATH (without it the hooks pass everything silently), writes from
   the main checkout only.
2. **Ownership per ticket, same module only** —
   `<qa-3000>/reference/jira-dev-process-toolkit.md` → Writing to an existing
   ticket. `owned` → confirm; `unowned` → its own AskUserQuestion with the
   option `Adopt <KEY>` (one per key — a single "yes" does not count);
   `foreign-repo` / `foreign-project` / `container` → no write from here: the
   ticket's paragraph and priority go to the user as a draft. Without the
   module, skip steps 1 and 2.
3. **Fresh HTML.** Search the tickets again, with `responseContentFormat: html`,
   the target field and `priority` (a ticket that already has the proposed
   priority gets no priority write), right before writing — never the phase 1 dump: a
   field someone edited in the meantime would be overwritten with the old
   text.

**How to write:**

- **A re-check goes into the field, as a paragraph appended to the end** of the
  actual-result field (or the steps field when the steps changed):
  `Re-checked on <YYYY-MM-DD>, <build>, <where>: <still reproduces / partly /
  does not reproduce> — <evidence>.` It is what the next reader of the ticket
  sees first.
- **The comment** says the verdict and points to that paragraph:
  `Re-checked (<where>, <date>): **still reproduces**. Details are in the
  "Re-checked on …" paragraph at the end of "<field>".` A ticket whose
  re-check sits elsewhere (steps, How should be) names that field; a ticket
  with no paragraph carries the evidence in the comment itself. Send one
  comment first and continue only if it went through; a comment refused by
  the classifier goes to the user as text.
- **Never rewrite a rich field from markdown** — it drops images, tables and
  mentions. Build the payloads with `<skill>/scripts/jira_append.py <fresh
  search pages…> --notes <notes.json> --field <profile → Jira field id>
  --out <dir>`; it refuses a mismatch between notes and tickets, a page whose
  `appliedContentFormat` is not `html` and a ticket whose page lacks the
  field — exit 1 means fix the search, never write the payloads it did make.
  It skips a ticket whose field already ends with the same paragraph, so a
  re-run after a partial failure does not append twice. Each `<dir>/<KEY>.json` goes to
  `editJiraIssue` as `fields`, with `contentFormat: "html"`; after the first
  one, read its field back as HTML — tags shown as text mean the field took
  the HTML literally. Stop the field writes there: another one would be the
  same call that just failed. Name the ticket and the field to the user,
  whose fix it is in Jira, and write no other ticket's field until they answer.
- **Attachments** — `<qa-3000>/reference/jira.md` → Attachments, one file
  per call: the ticket key is the prefix of each file name (`<KEY>-NN-…`), so
  the name says which ticket a file goes to and stays its name in Jira.
  Pick 1–3 files per ticket that show the defect (not the control), plus the
  video. Every upload command must print a `data.id` (curl exits 0 on an
  HTTP error too) and every attach call must return an `attachmentId`.
- **After the writes, verify — all of them**: re-query every ticket and
  compare with what you sent: status and priority, the paragraph at the end
  of the field, your comment, and the attachments you posted (count files
  whose name starts with `<KEY>-` and were created today — older ones are
  someone else's). Report mismatches by key.
- **Then the completion check** — the pass ends only when every ticket the
  report lists has each of its writes from the table above done, or the
  final message names the ticket, the missing write and why (refused,
  needs the user's answer, out of scope by the user's word). "I can also
  attach / comment / …" offered after the fact means the check was skipped.
- Mark the report: the "Done in Jira" column and each card's line
  (✅ description · 💬 comment · 📎 attachments · ⬆️ / ⬇️ / ➖ priority ·
  🔗 link · 🔒 closed · ⏸️ not checked · ❓ waiting for an answer).
- **Delete the local evidence** once the attachment check passed: the shots
  folder and any zip, from the repo root (`rm -rf <main checkout>/docs/qa/shots/backlog-<date>`),
  never from inside the folder. The report stays; its cards now point to the
  Jira attachments.

What you cannot write (refused by a hook or the classifier) goes into the final
message with the text, so the user can post it — never a workaround.

## Phase 7 — cleanup

Restore every device setting from `device-before.txt` and remove proxies.
Then run `<qa-3000>/reference/cleanup.md` → Cleanup as written, against the
phase 0 baselines: close the browser pages and emulators this pass started,
delete only the files `written.txt` names (secrets first), name — never
delete — a new path you did not write, and list the test users you created
and any prod records a call created. Keep the report; the shots folder is
gone after phase 6, or — when the user declined the uploads — kept and
named. Leave the app installs the user needs; ask about the rest.

## Common mistakes

| Mistake | Instead |
|---|---|
| "Does not reproduce" for a ticket whose steps are only in images | ⬜ not checked — ask for the steps |
| «Closed wrongly» before reading the fix commit | find the fix, check it applies to the tested environment |
| 🟦 for a bug whose fix is in the build but still shows | 🟥, and the card names the fix and why it does not help |
| Two tickets called duplicates by keywords | read which screen each one is about |
| Forced condition without a control | run the same path without the fault, or mark the card "no control" |
| A new count from the user treated as "about" | take it literally, re-run the selection |
| Priority raised from the ticket's own analytics while it did not reproduce | re-check the claim first |
| A relative path handed to a subagent | resolve `<skill>`, `<qa-3000>`, `<scratchpad>` to absolute paths first |
| A file link relative to the working directory | relative to the repo root |
| Payloads built from the phase 1 dump | search again with HTML right before writing |
| Markdown rewrite of a rich field | append HTML with `jira_append.py` |
| One "yes" taken as adoption of unowned tickets (toolkit module) | one `Adopt <KEY>` click per ticket |
| Report grown by appended sections per batch | one table, cards, appendices — rebuild, not append |
| A count in a draft (e.g. "32 tickets") not checked | count from the list you will send |
| Results only in the report; screenshots only on disk | every checked ticket gets its paragraph, comment and files in Jira |
| Writes offered one by one after the pass ("can also attach…") | one draft with every write, then the completion check |
| Uploads reported from the upload calls alone | re-read each ticket's attachments and count yours |
| `cd` into the shots folder, then trying to delete it | work from the repo root |
| An unfamiliar endpoint called on prod | check in the code whether it writes first |
