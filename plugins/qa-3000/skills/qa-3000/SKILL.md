---
name: qa-3000
description: Use when asked to QA or test an app feature or a bug fix end to end — a Jira story, epic or bug, a PR or a branch — "test <KEY>", "QA this PR", "full test cycle", "impact analysis and checklist", "are there tests for this", "file bugs from the test run", "протестируй <KEY>", "сделай QA", or when a teammate wants a QA report with screenshots. Works in any app repo; the app's facts come from its profile, .claude/qa-3000/profile.md in that repo.
---

# qa-3000

## Overview

One QA cycle for one feature of a Flutter app with a web build (another
stack needs its own driving notes in its profile).
**Documentation first, then evidence:** nothing
is tested before it is written down as a checklist and atomic cases, and
nothing goes to a shared system — Jira, TestRail, a pushed branch, a PR comment
— without an explicit "yes" (the report is published as a private Artifact,
which needs none; the status move that takes a ticket into testing, phase 0
step 5, needs none either — the request to test is its yes). **A bug is filed
only after it has been reproduced in the app**, and a bug the user can see
carries the screenshot or video that shows it.
**No verdict from the code alone:** every claim about what users see — that
they are hit, that they are not, how many, that a fix holds — rests on a run
on the platform it is about (§ Evidence: a run, not the code).
Everything the web build can show, you test yourself; the rest becomes
precise steps for a human.

`<skill>` below is this skill's base directory, the path Claude Code gives
when the skill loads (it ships in the `qa-3000` plugin). Call its scripts by
that path from any worktree; every other path (`.claude/qa-3000/`,
`docs/qa/`, the specs, the e2e scripts) is in the app's repo. `reference/…`, `prompts/…`
and `templates/…` below are under `<skill>`.

## The app profile

Everything specific to one app lives in its profile,
`.claude/qa-3000/profile.md` in the app's repo, committed so the whole team
shares it (a local draft not yet committed: `docs/qa/profile.md`). Read it
before phase 0; "profile → <heading>" means one of its sections: Repo and
specs · Jira · TestRail · Stand · Accounts · Network and analytics · Language ·
E2E · E2E CI (read by the `e2e-watch` skill) · Extra checks · Known — do not
file. `.claude/qa-3000/nav/` beside it is the app's **navigation map** —
screens, the routes between them by visible label, and the dead ends, one file
per journey stage.
Read every file `scripts/nav_graph.py read-set` lists, in full, before your
first navigation action: the plugin's hook refuses navigation in the app until
this agent has, and again after a compaction (`reference/navigation.md`; no map
yet → start one in the app repo's `docs/qa/nav/pending.md`, from
`<skill>/templates/nav/`). Other companions the profile links
(`.claude/qa-3000/native.md`, `.claude/qa-3000/billing.md`) are read when the
cycle reaches their subject.

A section that says "none" turns its step off: no e2e suite → no e2e line in
§ Verification, and e2e gaps stay recommendations; no TestRail → the ★ cases stay
in the md; no web stand → the live run is native or goes to the Needs a human
table, decided at Stop 1. A profile changes one of this file's defaults —
where the live run happens (Stand), how Jira is written (Jira) — only in a
line that starts with **Overrides:** and gives the reason. Name each one in
the Stop 1 round with what it costs the user (a device to keep connected,
their hands for native taps), so they can turn it down. The cycle runs the
whole e2e suite only on an unmerged branch and only after the user's yes at
Stop 1 (3a); single scenarios run where a step says so — the ones CI's run
skipped (3a, after a yes), a regression test (3d), an autotest (phase 5).
No override changes that. A profile that differs from this file without that
marker is wrong: follow this file and fix the profile at Stop 2.

No profile for this repo → draft one into the app repo's
`docs/qa/profile.md` as the comment atop `<skill>/templates/profile.md` says,
and offer it at Stop 2 as a draft PR to the app's repo at
`.claude/qa-3000/profile.md`. Never guess a Jira field, a TestRail project or
a stand.

## Report language

The report — `<KEY>.md`, `<KEY>-tests.md` and the HTML page — is in one
language for the whole cycle: **English by default, another language when
the requester asks** ("report in Russian", "на русском", "auf Deutsch" in the
arguments or a Stop 1 answer, or profile → Language names a report language
for the team; otherwise Stop 1 names the default in one line). Another
language takes its headings and fixed phrases from `reference/test-docs.md` →
Report language (Russian is there ready; any other is translated from the
English column the same way); a delta keeps its cycle's language unless asked.
Jira, TestRail and the test cases stay in English.

## The cycle

| # | Phase | Required output | Stops? |
|---|---|---|---|
| 0 | Scope | answers to the scope questions · the tickets moved into testing (step 5) | **Stop 1** — one question round |
| 1 | Impact | `docs/qa/<KEY>.md` § Impact | no |
| 2 | Test documentation | checklist and 3–5 charters in `<KEY>.md` + `docs/qa/<KEY>-test-cases.md` with the ★ smoke set | **no — go straight to 3** |
| 3a | In the background: tests audit and diff review (subagents) · e2e: merged → CI's run, read; unmerged → the suite, only after a yes at Stop 1 (a herdr tab the user watches, else a background run) | `docs/qa/<KEY>-tests.md` · review candidates · the e2e result | no |
| 3b | Live run on the web stand, with the charters exploring beside it and, when the cycle tests on devices, a native run per platform checking its items at the same time (all in parallel with 3a) | checklist statuses per view and platform, `docs/qa/shots/<KEY>/NN-*.jpg`, charter findings, native leads | no |
| 3c | Sort every lead — from 3b, the charters, the native runs, the review, the audit, a human — then reproduce each candidate | each defect: reproduced (where, ref) or not + its screenshots or video; each rejected lead with its reason | no |
| 3d | Bug only: a regression test for every case of the bug — the fix's own, or one you write | each test, red on the pre-fix ref and green on the fix; a local branch if you wrote any | no |
| 4 | Report | release verdict with its blockers + final `<KEY>.md` + HTML published as an Artifact → link | no |
| 5 | External writes: Jira bugs · TestRail smoke · e2e and regression-test branches · the navigation map and profile PRs to the app's repo · PR comments | keys, `C…` ids, draft PRs | **Stop 2** — every draft in one message, one "yes"; asked again until each is written or declined |
| 6 | Cleanup | what the cycle started closed, its worktrees and own files removed, test users listed | no |

Formats of every file: `reference/test-docs.md`. There is no stop between
writing the documentation and testing it — do not ask for a review of the
cases.

## Phase 0 — scope

Two requests narrow the cycle. **"Just test the fix" / "recheck the bug"**
is not a cycle: replay the bug's own steps once on a build that has the fix
and answer fixed / not fixed with one piece of evidence, in the medium the 3c
video test gives; with no `<KEY>.md`, its `Capture:` line goes into the
answer. It is an exception the request makes: it skips the
second instance
`reference/delta.md` asks of a fixed bug, the regression test of 3d and the
rest of `reference/bug-fix.md`, and the answer says so in one line. Widen only
when asked. **An analytics story** tests only its events
(`reference/test-docs.md` → An analytics story).

1. **Resolve the input.** Story (or each story of an epic) → its children,
   whether subtasks or linked FE / BE issues → PRs (dev panel, description,
   `gh pr list --search <KEY>`) → diff. PR → commits and the keys they cite.
   Branch → diff against `origin/main`. `<KEY>` is the story the teammate
   named; for a PR, the story its FE task belongs to (two stories: the form in
   profile → Repo and specs). Read the spec (profile → Repo and specs), the
   acceptance criteria and the **design**: the Figma link in the story's
   Design field (profile → Jira) or else its description, comments and spec,
   for every screen, state and generated file (PDF, image, email) the change
   shows. A story with no design gets a flag in the report, not a guessed
   frame. A **bug** — a Bug ticket, or a PR that fixes one —
   also needs the fix ref, the pre-fix ref and the rollback between them:
   read `reference/bug-fix.md` now.
   `gh` not logged in but git can push over HTTPS: prefix calls with
   `GH_TOKEN=$(printf 'protocol=https\nhost=github.com\n\n' | git credential fill | sed -n 's/^password=//p')`.
   A token without `read:org` makes `gh pr edit` fail — change a PR with
   `gh api -X PATCH` instead (profile → Repo and specs).
2. **Look for prior QA** — files in `docs/qa/` whose *name* carries the key's
   number (a two-story file counts for both); bugs linked to the story and to
   each child (`issuetype = Bug AND (issue in linkedIssues(<story>) OR issue in linkedIssues(<child>))`)
   plus a text search for the area (profile → Jira);
   branches not yet merged (`git branch -r --no-merged origin/main | grep -iE 'e2e|<KEY>'`);
   TestRail sections whose name carries the key (profile → TestRail).
   A prior cycle → this one is a **delta**: read `reference/delta.md` now.
   The prior report's known / not-filed block extends the profile's list.
3. **Note what already runs and which files exist**, before you launch
   anything — the user's own emulator, simulator or browser tabs must outlive
   the cycle: write the two baselines and start the `written.txt` log as
   `reference/cleanup.md` → Baseline says. Check here too whether herdr is
   here (`reference/workers.md` → Is herdr here; it is optional); without it, the Stop 1
   round says in one line that the backend is read in this session and, when
   it offers an e2e run, that the run goes in the background.
4. **Ask once** — one question round, ≤ 4 questions: scope (merged only, or
   branches too) with the e2e runs it allows (3a) — for each PR not merged
   into `main`, whether to run the e2e suite on its branch, since CI runs it
   only on merge; for merged code, whether to run locally the scenarios CI's
   merge run skipped when the change touches their flow; each names its
   minutes and test-card cost from profile → E2E and has no default; spec vs
   story acceptance criteria when they disagree (default: test what shipped,
   list each divergence); platform (default: the web stand,
   in both the desktop and the mobile view, + a hand-over table, or what the
   profile overrides it with — the two views are not a question); when the
   answer or the profile adds Android or iOS, the device for each, and one
   line that each device runs beside the web walk in a run of its own
   (`reference/workers.md` → A native run beside the web run — or, where a
   person taps and there is no worker, after it); the report
   language when the arguments do not name it; accounts and access — a test
   user, one more per charter (up to five; `reference/charters.md` →
   Accounts) and per device platform, and an e2e run on an unmerged branch
   may each cost a test-card subscription (profile → Accounts, E2E);
   the chrome-devtools browser when step 3 found another
   session holding it (it blocks the live run and the charters until freed);
   what later steps need — a Jira login in that browser, `gh`, the TestRail
   credentials `scripts/testrail.py` reads, the profile's secrets file, and,
   when profile → Jira turns on the dev-process-toolkit module, the toolkit
   checks of `reference/jira-dev-process-toolkit.md` → Before Stop 1. Running
   as a subagent: return the questions — and later the Stop 2 drafts — to the
   caller and stop; Stop 2 writes happen only in the main session after the
   user's "yes". After the answers, no further questions until Stop 2.
   The round also names, in one line, the tickets step 5 will move (or
   "none" with the reason); an answer of "don't move" keeps them where they
   are.
5. **Take the tickets into testing** — right after the Stop 1 answers, when
   the cycle will test the app (a live run, on the web or a device), not for
   an impact analysis and checklist only or a tests audit only. Each ticket
   the cycle tests — `<KEY>`, each story of an epic, each child from step 1 —
   that stands in the profile's ready-for-testing status moves to its testing
   status by the path in profile → Jira → Start of testing, without asking;
   a delta moves a ticket that came back to that status after a fix the same
   way. How, and what a failure does: `reference/jira.md` → Start of testing.
   A ticket in any other status stays: § Impact shows it, and one still in
   development is flagged there as tested before hand-over. The profile says
   none → nothing moves. Running as a subagent, the session that gets the
   Stop 1 answers makes the move. The move never asks a question: a ticket
   the agent may not write to stays where it is, with a line in § Impact.

## Phase 1 — impact

`§ Impact`: what changes for the user; the ticket breakdown with statuses and
the moves phase 0 made; the acceptance criteria that no longer match what
shipped; verification numbers (filled in after phase 3).

## Phase 2 — test documentation

Checklist (~25 lines, each naming the failure it hunts) and atomic cases (one
assertion, ≤ 3 steps, stable ids `<PREFIX>-NN`, ★ on the release-blocking
smoke set). Cover: happy path; for a gated feature, entitlement on / off and
its boundary (a user without it, another user after logout → login in the same
tab, another pack's content with this user's session); empty / one / many;
loading and error states; offline; slow network; back navigation; locales —
one representative non-English locale unless the behaviour differs per locale
(an image with a variant per locale does: check every locale's own),
checking in it every image on the screen as well as every string, scrolled to
the end of the screen, since words drawn into a picture reach neither the
semantics tree nor a string test — on web as `reference/live-web.md` →
Screenshots says, on a device from its own screenshots (profile → Stand);
analytics events — in every vendor the profile names, by the vendor's answer,
not only by the request; errors on open — the console and the error reporter
on every screen, sheet and dialog the change adds, even when it looks right
(`reference/live-web.md` → Errors on open); design: when a Figma frame
exists, one "matches Figma frame `<node-id>`" item for each screen, state and
generated file the change shows, in each view the design has
(`reference/live-web.md` → Compare with Figma); and what the change touched
outside its own screen. Add the profile's extra checks when the change is of
their kind, even if no criterion names them (profile → Extra checks). A case
the stage data cannot reach is kept and marked N/A with the reason.

**Both views, always.** Every checklist item and every case with something on
screen is checked in the desktop view **and** in the mobile view
(`reference/live-web.md` → Desktop and mobile view) — a change that touched
only one layout still gets both, because the other one is where it breaks
unnoticed. A case for something only one view shows says so in its title,
and in the other view checks what stands there instead — the element is
absent, or its counterpart for that view is shown and works; a check with
nothing on screen (an analytics payload, a request) runs once and says which
view.

Then the **charters**: three to five, each one area, one posture and one
sentence, chosen where the change is and where the checklist is thin
(`reference/charters.md` → Write them). The checklist tests what you
thought of; the charters hunt for what you did not.

## Phase 3 — background tracks and the live run, then reproduce

**3a. Background tracks and the e2e result**, all started as soon as the
documentation exists. The audit and an e2e run each get their own worktree:
codegen, the test run and the e2e suite collide with a running app and with
each other. The review only reads git.

- **Tests audit** — Agent tool, `run_in_background: true`, brief =
  `prompts/tests-audit.md` with the slots filled: its own worktree, the
  absolute output path, the unmerged e2e branches from phase 0, the profile's
  build and e2e facts and its locale-test rule (profile → Language), and for
  a bug its bug slots (`reference/bug-fix.md`).
  It maps every case and criterion to a unit / widget / e2e test or a gap,
  says whether new copy has a test in every locale, judges the tests the
  change added, runs the repo's tests and analyzer, and
  writes `docs/qa/<KEY>-tests.md`. You do not audit yourself; read its file
  when it reports back. Send it the scratchpad paths of payloads you capture
  in the live run (SendMessage).
- **Diff review** — Agent tool, `run_in_background: true`, brief =
  `prompts/diff-review.md` with the slots filled. It replies with at most 15
  checked candidates (`R-NN`, what the user would see, how to show it on the
  web stand) — leads for 3c, not results: none goes into the report or Jira
  until you reproduce it.
- **E2E — CI's run for merged code, the cycle's only where CI has none.**
  CI runs the suite on every merge to `main` and every night (profile → E2E
  names the workflows), so merged code never gets a whole-suite run of its
  own, and the cycle never dispatches a workflow. Each PR of the change
  gets its own e2e line in § Verification, by its own rule:
  - **merged** → its merge run. It is a `pull_request` run: it carries the
    PR's head branch and head commit, while the suite checks out the PR's
    merge commit. A branch can carry another PR's runs too — one closed
    without a merge ends `skipped` — so list by branch and pick by commit:
    `gh run list --workflow <merge workflow> --branch <head branch> --json databaseId,headSha,status,conclusion,url`,
    the run whose `headSha` is the PR's `headRefOid` and whose conclusion is
    not `skipped`. § Verification names the PR's merge commit
    (`mergeCommit.oid`) as the code the run tested.
    - Queued or running → read it again before the report, never wait on it
      or rerun it; still running then → "e2e running — <run link>", and the
      verdict lists the result as a condition.
    - No run, and the PR changed only paths the workflow ignores (profile →
      E2E) → "e2e not needed — no app code changed".
    - No run otherwise, or `cancelled` (superseded in the queue) → the first
      merge run or nightly started after the merge, named as such; none yet
      → "e2e: no run yet — <when the next one is due>", and a verdict
      condition.
    - The run skipped a scenario whose flow the change touches (its
      per-test verdicts — profile → E2E CI, else its log) → on the Stop 1
      yes, run that scenario file alone, as profile → E2E says for one
      scenario; no → § Verification names it: "not covered by e2e".
  - **not merged** → the Stop 1 answer decides. Yes → the app's whole e2e
    suite once, in its own worktree `<scratchpad>/wt-e2e` at the branch's
    head, prepared and started as profile → E2E says: in a herdr tab the
    user can watch when herdr is here, else as a background Bash run
    (`reference/workers.md` → An e2e run in a tab). Do not edit the runner
    while it runs (bash reads the script as it goes). No → "e2e not run — CI
    runs it on merge".

  Red → triage before you decide whether it is this change, a flake or the
  environment: a CI run by the `e2e-watch` skill (`triage <run-id>`) when
  profile → E2E CI is set up, else by its log and artifacts; your own run by
  its log first — in both, the first failure, its step trace, what the
  network answered (the app's e2e skill or runner, if the profile names one).
  A red scenario is a lead for 3c. § Verification gets the result: for CI's run the workflow,
  the run link and the merge commit; for yours the ref, the files and the
  minutes; for both passed / failed / skipped.

**3b. Live run** — first dispatch the charters, all in one message
(`reference/charters.md` → Dispatch; a deployed stand only — on a local debug
build skip them and say so): each explores in an isolated context of your
browser and an account of its own while you work. **Devices go at the same
time, not after the web walk:** when the cycle tests Android or iOS, start one
native run per platform right after the charters, each with its device, its
build, an account of its own and its items — the native-only ones and those
checked on web and on that platform (`reference/workers.md` → A native run
beside the web run; brief `prompts/native-run.md`). You walk web meanwhile;
the device is the run's until it replies. `reference/live-web.md`
has the driver, the network harness (`<skill>/scripts/net.js`) and the
gotchas; the stand and the accounts come from the profile. Walk the checklist
in order, in the desktop view and then in the mobile view; after each item
write its status per view (`desktop ✅ · mobile ❌ …`) and one result line into
`<KEY>.md`, and save a screenshot per view (`NN-what-desktop.jpg`,
`NN-what-mobile.jpg`). An item with one view unchecked is not done; one a
native run also checks takes that run's status beside the views
(`desktop ✅ · mobile ✅ · android ❌ · ios ✅`) and is done when each
platform has one. A screen
with a Figma frame is compared with that frame side by side, not only checked
for the right data; every difference is a lead for 3c. Before
concluding "does not work", run a control on something known to work. Reach
each screen by its route in the navigation map (`nav_graph.py path` chains them), tapping
by label and marking the way with `nav_mark.sh` (`reference/navigation.md`);
search only for what the map lacks.

**3c. Sort every lead, then reproduce each candidate** — the leads are the
ones you hit in 3b, the charters' findings (read each reply as it arrives;
before the sort is final and the report is written every charter has
replied — one past its budget by five minutes is stopped with TaskStop and
recorded as "no reply"), the native runs' leads (the sort waits for every
run's reply or its ceiling: `reference/workers.md` → A native run beside
the web run → Its time), the diff-review candidates, gaps the audit or your
code reading suggests, a red scenario in CI's e2e run, and the ones a human
reported:

0. Sort them before you write a single step (`reference/charters.md` → Merge
   and sort): merge duplicates; a tool artifact, an environment limit, a
   design decision or a data gap is rejected with its reason; only the
   candidates go on. A raw error or a dead end an environment cause leaves
   on screen is a candidate: force the same failure on web; only one web
   cannot produce becomes a production-risks line.
1. Write the steps first, as the ticket will say them, in English: precondition,
   numbered steps from a user's entry point (a UI label quoted as the app shows
   it, its English meaning in parentheses — `reference/jira.md`), actual,
   expected. A backend defect's steps carry the exact request and the wrong
   answer, with the token as a placeholder. While you go on, a worker in a
   worktree of the backend's clone looks for its cause (`reference/workers.md` → A backend
   lead in a worker).
2. **Pick the medium by the video test below and write it down now — from
   the steps, actual and expected of step 1, before any replay.** The pick
   is one line under the defect in `<KEY>.md`, with its reason, never left
   to judgment alone:
   - `Capture: video — <what has to be watched>`
   - `Capture: screenshots — <what stands on screen>`
   - `Capture: text — <the payload or the log lines>`
   - a mixed pick names both parts:
     `Capture: video (+ screenshot: <what the video misses>) — …`,
     `Capture: video (+ text: <the payload>) — …`,
     `Capture: screenshots (+ console: <the error>) — …`

   **The video test** — every later check of the medium points here. Count
   the states the defect passes through in the steps, not the screens on
   the way to its start (a login, navigation, the reload that applies
   `emulate`); a load or a reload counts when the defect happens during it
   or survives it. A condition set before a step — offline, a stubbed 5xx,
   a delayed endpoint, a large font — is named in that step and is not a
   state of its own. Ask in this order; the first yes decides:
   1. *Is the defect only in data the user never sees* — an analytics event,
      a request or response body, a field of an error report, a console or
      logcat line? → `text`, however many steps it takes: a payload
      verbatim in Steps; log lines verbatim in *additional details* where
      the profile maps it (else Steps) and, on web, also as an image
      (`reference/live-web.md` → Console). When the same defect also shows
      on screen, that part goes on to 2–4 and the text still goes in —
      except in an analytics story, which stops here
      (`reference/test-docs.md` → An analytics story).
   2. *Must the viewer watch it happen?* → `video`, when the proof is any of:
      - what a still frame cannot hold: a flash, a flicker, a jump, text that
        bounces back, a wrong transition or animation, a scroll that jumps
        or resets;
      - an order or a count: a double request or submit, a race, a tap that
        lands twice, a button with no busy state;
      - a duration in seconds that is itself the defect: a loader that never
        ends, an answer far too slow, a timeout that fires too early — with
        a clock in the HUD. A wait of minutes that only separates two still
        states is question 3;
      - a cause that lands mid-steps and must be seen with its effect: a
        request that fails, stalls or repeats while the screen changes,
        logged in the HUD. A condition set before a step is not one;
      - three or more states of one replay: before → after → after a reload
        or a relaunch, where what carries over is the defect.
   3. *Two states split by one condition* — normal and defect, before and
      after a wait, a reload, a setting, a forced failure? → a screenshot
      pair, the condition named in the step between them.
   4. Otherwise it stands still on screen → screenshots; with an exception
      or a log line behind it, `screenshots (+ console: …)`. Feedback that
      should appear and does not (no toast, no error) is screenshots too,
      but a shot alone does not prove an absence: take it within a second of
      the action and say in Steps that the toast watcher
      (`reference/live-web.md` → Toasts) logged nothing for N seconds.

   In doubt between questions 2 and 3, record the video: it costs one
   replay, and a missing one costs a second replay, a re-upload and a ticket
   edit. Three or more screenshots of successive states of one replay — not
   parts of one scrolled screen, not a pair and its console image — are the
   test's own alarm: they are frames of a video that was not recorded.
3. **Replay exactly those steps from a fresh state, capturing in the picked
   medium from the first step** — new page load or new login, no leftovers
   from the run that found it — in both views; the ticket names the view it
   fails in ("mobile view only", "both views"). Force the path when it needs
   a condition (`reference/live-web.md` → Conditions; a failure branch
   through a stubbed browser API,
   `navigator.clipboard.writeText = () => Promise.reject(new Error('qa'))`).
   A forced condition still counts as reproduced on web; the precondition
   names it ("Clipboard write forced to fail from DevTools"). Before calling
   it not reproduced, try at least the plain path and the forced condition
   the code points at (timing, order, failure), each with a control. A try
   that does not reproduce is dropped with its capture. When the replay
   shows the defect otherwise than the steps say — it does unfold in time,
   or it holds still — correct the steps, run the test again and capture
   again in the new medium.

   A video is one replay with the proving requests or events in an on-page
   HUD (`reference/live-web.md` → Video), **instead of** screenshots of the
   same replay; add a screenshot only for what it does not show — a second
   path, another account's state. One per view the defect fails in, each its
   own replay. On a device a native run still holds, that run replays it:
   send it these steps and the medium (`reference/workers.md` → A native run
   beside the web run). On a device, its own screen recording: Android
   `adb shell screenrecord` (≤ 180 s a file), the iOS simulator
   `xcrun simctl io booted recordVideo`, a real iPhone the person's own
   recording; with no HUD there, the cause goes into Steps as logcat or
   proxy lines. A defect handed to a person carries the medium in its Needs
   a human row ("screen recording" when the test says video). One who sends
   a photo where the test says video is asked once for a recording; none
   comes → the line reads `Capture: video requested — photo sent`, and Stop 2
   lets that row through.
4. Record the result next to the defect in `<KEY>.md`: **reproduced on web ·
   <desktop | mobile | both views> @ `<ref>`**, **reproduced by <person> on
   <device>** (their photo or video is the first attachment), or **not
   reproduced** — with what you tried.

A reproduced defect is filed without a test: the developer who takes the bug
writes its regression test with the fix — with the dev-process-toolkit module
on, from the spec's `Regression:` criterion
(`reference/jira-dev-process-toolkit.md` → The bug's spec in the repository);
e2e gaps (phase 5 → Autotests) and a bug fix under test (3d) still get theirs. A defect that is
not reproduced is not drafted as a bug: only a device or access you lack could
show it (native state, disk cache, safe area) → the Needs a human table with
the device and the steps; tried on web and it did not happen → open questions,
"by code, not reproduced — tried: …".

### Evidence: a run, not the code

Code reading finds leads, picks the condition to force and explains the cause
(`file:line`). It never settles what happens to users. Every claim the report
makes about users carries its evidence — the defect itself, its reach ("only
on Android", "only embedded widgets that send `end` twice"), the absence of impact ("no
user is hit today"), a fix that holds:

- **A run** — `run: <platform> · <stand or device, OS> · <build or ref>`,
  with the screenshot, video or log that shows it. The run is on the platform
  the claim is about: the web stand proves web only. A claim about Android or
  iOS users — native screens, WebView content, purchases, push,
  safe area, the disk cache — needs a real device of that platform with a
  build that carries the change (profile → Stand); an emulator or simulator is
  labelled as one and does not close a claim about purchases, push, WebView,
  performance or safe area.
- **By code** — `by code, not confirmed by a run: <what was read or
  searched>`. Such a claim decides nothing: it does not reject a lead, lower
  a priority (reach included), close a defect, clear a blocker or make the
  verdict 🟢. The item keeps its riskier reading — the priority without the
  reach downgrade, a possible blocker in the verdict's conditions — and gets
  a Needs a human row: the device, the build, ≤ 3 steps, where to look and
  what to send.
  When the run comes back, the claim takes its result and its label.
- **A claim over a set** ("no enabled widget sends `end` twice", "every locale")
  names the set and what ran: `run: 4 of 11 enabled widgets — <names>`. A
  code search may order the set — run first what it flags — but the members
  that did not run stay "by code", and so does the claim.

**Bug cycles: prove the fix is what fixed it.** The app behaving today proves
the bug is gone, not that the change did it — data, configuration or another
deploy may have moved under it. So, besides the ticket's own case:

- trace the value that actually reaches the changed code from the user's
  entry point (the funnel, the request), not the one the fix assumes — a
  lookup keyed by id never matches a name;
- add one case the change does **not** cover (an input missing from the fix's
  table, a branch it does not touch) that would have failed the same way
  before. Still failing → the change is what fixed the others. Passing too →
  the cause is elsewhere: the report says "fixed on the stand, not by
  `<PR>`", names what changed instead when you can see it (a content or data
  version, a config value), and lists the production risk — production gets
  the code, not the stand's data;
- when the pre-fix build cannot be run (a backend already deployed), compare
  with the ticket's own evidence and record what differs between then and now
  (the content version the app loaded, the build, the account's data).

**3d. Regression test — bug cycles only.** A bug counts as fixed only when an
automated test fails on the pre-fix ref and passes on the fix — for every bug
case, not only the one the fix's test happens to drive. Per the audit's
§ Regression test verdict: **catches the bug** → name it in § Verification;
**missing**, **cannot fail** or **does not compile on pre-fix** → write it
yourself, whatever its layer, as `reference/bug-fix.md` → Regression test
says — a worktree at the fix ref, the lowest layer, red at the assertion on
the rolled-back code, then a local branch for Stop 2.

## Phase 4 — report

Finish `<KEY>.md` — every section and table of `reference/test-docs.md`, from
the statuses to the **Needs a human** and **owners** tables and the open
questions.

- **Release verdict first.** Run every reproduced defect through the four
  gates of `reference/release-verdict.md` and open the report with the
  verdict — 🔴 do not release / 🟡 release with conditions / 🟢 ready to release — its
  blockers, each with the evidence for every gate, and its conditions. A
  defect missing the evidence for one gate is a possible blocker among the
  conditions, never a blocker on a guess.
- **Every acceptance criterion closed on its own surface.** Before the
  verdict, map each AC to the checked item that closes it. An AC whose subject
  the web stand cannot show — an in-app browser, a WebView, a native screen —
  is not closed by the web build or a desktop or mobile browser standing in
  for it: it closes on a real device, by that platform's native run
  (`reference/workers.md` → A native run beside the web run) or, when no run
  checked it, by you on that device now (profile → Stand; `adb` on Android,
  WebDriverAgent on iOS). When only the user can connect the device or open
  the screen, ask them for that at once — not a scope question, it does not
  wait for Stop 2. Only what no device here can reach goes to Needs a human;
  a checklist or a "with conditions" verdict that leaves out the change's own
  subject is not a finished report.
- **Curate, never paste.** Agent output — review candidates, charter
  findings, audit tables, logs — is material, not the report. Defects by
  priority (`reference/jira.md` → Priority) — this is the one layout the md
  and the HTML refer to: Highest and High in detail
  (what the user sees, why with a file, how it was reproduced, screenshots or
  video); Medium one line each with its key and a link to its screenshot or
  video; Low and
  Lowest one line each too. In the one-line groups the link's label names the
  medium (video / screenshot / text) and stands for the `Capture:` line.
  Only reproduced defects are listed as defects; a candidate that did not
  reproduce is an open question, not a rejected lead.
- **Needs a human** — each row says **where to look**: the screen and
  element, or the request and field (profile → Accounts names where
  entitlements show) — and **what to send**: the medium the 3c video test
  gives for that check ("screen recording" when it says video). Before handing
  a check over, confirm that build contains the change: find the first build
  with the merge commit and compare it with the build the person has
  (profile → Stand). Older → say so and wait for a deploy instead of sending
  the check.
- **Autotests and qa-3000 updates — two blocks of their own.** In `<KEY>.md`,
  the HTML and every reply that reports on the cycle (the report, Stop 2, the
  final reply), **Autotests** and **qa-3000 updates** each stand under their
  own heading, never as a line inside another section
  (`reference/test-docs.md`): what — every e2e gap of `<KEY>-tests.md` and
  every 3d test; the navigation map from `pending.md`, a profile change, a
  skill fix the cycle found — its status (proposed · in progress (agent) · PR
  · declined) and the link. Unit and widget gaps are one row: recommendations
  for the developer. A block with nothing in it says "none" and why.
- **Results a person reports** go into the checklist at the item they close:
  `[x] ✅` or `[x] ❌` plus "checked by hand — <who>, <date>" and what they saw
  — in the md only: a Jira comment never says who checked it.

Build `docs/qa/<KEY>.html` from `templates/report.html` and publish it with
the Artifact tool as the template's top comment says. Reply with the verdict
and its blockers first, then a short summary, the link, what needs the human,
and the **Autotests** and **qa-3000 updates** blocks. Artifacts are private —
say the owner has to share it. No Artifact tool in the session → keep the page
at `docs/qa/<KEY>.html` with its shots beside it and give its path instead.
Credentials go to the chat, never into these files.

## Phase 5 — external writes, after a "yes"

Stop 2 is one message with every write below that applies — the bug drafts
and, beside them, the TestRail ★ cases, the autotests (the e2e gaps of
`<KEY>-tests.md`, the 3d tests), the navigation map and profile PRs, the PR
comments — each with what it writes and where. One "yes" covers the message;
the user may name a subset. Never ask "one more yes each" for the rest or
leave them as a line under the bug table: the answer then covers the bugs
alone, and the cycle ends with its autotests and map unwritten.

An item the answer leaves out is still open. Nothing else closes it — not the
story moved to Closed, not a posted checklist comment, not the user's next
topic. While one is open, every reply that wraps up a step ends with one
`AskUserQuestion` call, never a closing "still unanswered" line, until each
item is written or declined: a `multiSelect` question per kind (autotests ·
qa-3000 updates · TestRail and PR comments · Jira), an option per open item.
The tool takes two to four options a question: a kind with one open item asks
it as "yes" / "not now", one with more than four asks the rest next round.

**A separate agent per autotest branch and per qa-3000 update.** On "yes"
they do not wait their turn in the main session: each starts at once while
the main session goes on with the other writes. Autotests go one agent per
branch they land on — the area's open e2e branch or `test/<KEY>-<slug>` takes
every e2e gap of that area, a bug's 3d tests take one — to a Claude Code
worker in a herdr tab (a `spawn-agent`-style skill) where herdr is here, so
its e2e runs stay on the user's screen; else to a subagent. Two agents never
run e2e at once on one stage account or one device. The kickoff carries what
the "yes" approved — the branch, the runs, the accounts it may create — and
what it may not do. A qa-3000 update goes to a subagent per PR, which prepares
it in its own worktree and stops before the commit — the navigation map and
the profile in a worktree of the app's repo (`.claude/qa-3000/`), a skill fix
in a clone of the plugin's repo (an issue there instead when you cannot push);
the main session reads the diff, commits and opens the PR.
Each agent's result goes into its block — status and link — and the HTML is
republished.

- **Jira bugs** — only reproduced defects. Drafts in chat first, in the report
  language; the English text goes only into the write: a table of priority with its reason (`reference/jira.md` →
  Priority) · summary · story · reproduced (where, ref) · the 3c `Capture:`
  line with its reason · attachments (file names, or "payload in steps"),
  plus each one's first sentence of *what's wrong*, checked against the
  prior-QA bugs and the known list. Before the draft goes out, run every row
  through the 3c video test: a row the test calls video with no video in its
  attachments goes back to 3c (a double tap: replay it as
  `reference/live-web.md` → Driving says), and so does a row with no medium
  line; `video requested — photo sent` goes out with the photo. A visible
  static defect without its screenshots is not a finished draft either. On
  "yes", file them as
  `reference/jira.md` says with profile → Jira's fields (with the
  dev-process-toolkit module on, `reference/jira-dev-process-toolkit.md` also
  decides who creates the ticket and, when the profile asks, adds each bug's
  spec and its PR). A defect in an unmerged
  product PR gets no ticket when the user prefers a PR comment. Verify, write
  the keys (and the spec PRs) into the md and the HTML — a priority changed at
  Stop 2 moves the defect to its group and recomputes the verdict — and
  republish. Re-checks on existing
  bugs are comments, drafts first (with the toolkit module, after its
  ownership step). No other transitions (the start of testing is phase 0's) and no
  story comments unless asked.
- **Jira checklist comment** — only when asked: on the story, draft first,
  with the toolkit module after its ownership step; form and HTML:
  `reference/jira.md` → Checklist comment.
- **TestRail** — the ★ cases only, into `<Feature> (<KEY>)` under the
  feature's section (profile → TestRail; payload and push in
  `reference/test-docs.md` → TestRail).
- **Autotests** — propose the e2e gaps from `<KEY>-tests.md`; on "yes" write
  them by the app's e2e skill (profile → E2E). The area has an unmerged e2e
  branch → continue it and its PR; else a worktree on `test/<KEY>-<slug>` (or
  the app's CLAUDE.md branch template) from `origin/main` and a draft PR
  (`gh pr create --draft`). Run only the changed scenario files; the PR says
  what changes, why and how it was verified — no "not in this PR" or
  future-work block. After the push, only an Impact comment, draft first: a
  tests-only PR gets no QA test plan.
  The 3d regression tests go the same way, whatever their layer: one draft PR
  for the bug unless the area's open e2e PR fits them, naming per bug case the
  test that catches it, red on the pre-fix ref and green on the fix. Other
  unit and widget gaps stay recommendations for the developer.
- **PR comments** — for a product PR that is still open: the Impact and QA test
  plan comments the app's CLAUDE.md describes (none described: Impact = what
  changes for the user, why, how it was verified; QA test plan = the ★ cases as
  a checklist), as drafts first.
- **The navigation map** — `docs/qa/nav/pending.md` merged into the app
  repo's `.claude/qa-3000/nav/` (each entry into its stage's file, then
  `nav_graph.py picture --write`) as a draft PR to the app's repo, once
  `nav_graph.py check` passes; its description carries the map's changes as
  `nav_graph.py diff` prints them (`reference/navigation.md`); after the merge
  `nav_graph.py prune --write` drops from `pending.md` what the map now holds as
  it is (an entry that differs stays, and prune names it).
- **The profile** — a new one (`docs/qa/profile.md` →
  `.claude/qa-3000/profile.md`), or a line for Known — do not file after the
  team rules a finding "by design": a draft PR to the app's repo. The map and
  the profile may share one PR.

## Phase 6 — cleanup

When the report is out and each Stop 2 write is done, declined or still
waiting for an answer — or, as a
subagent, before you return the Stop 2 drafts — run `reference/cleanup.md` →
Cleanup as written: it closes what the cycle started, deletes only what
`written.txt` names, and with Stop 2 answers pending keeps what those writes
need. An item still waiting is asked about again (Phase 5); cleanup does not
answer it.

## Common mistakes

| Mistake | Instead |
|---|---|
| "Test the fix" turned into a cycle over every AC screen | Replay the bug's own steps on a build with the fix; fixed / not fixed with one piece of evidence (Phase 0) |
| An analytics story's report padded with UI defects, screenshots, video and their bug drafts | Events only; anything else is one "blocker: … → owner" line where it blocked an event check (`reference/test-docs.md` → An analytics story) |
| An AC unmet because the requirement never designed it, marked ❌ or filed as a bug | "AC against what shipped" and open questions for product, never Jira (`reference/charters.md` → Merge and sort) |
| "Mobile view" by `resize_page` or a user agent alone | Width, touch, a mobile user agent and the `navigator.platform` override together, then reload (`reference/live-web.md`) |
| "Not tappable" from a synthetic `PointerEvent` | Dispatched on `flutter-view` with `bubbles: true` they reach Flutter; elsewhere they may not — prove it with a control first (one pointer tap that does what a click does) |
| A double tap or double click replayed with `click dblClick` or two `.click()` on a semantics node | Pointer events on `flutter-view` with a human interval (`reference/live-web.md` → Driving); the same-frame semantics double is a tool artifact, not a bug |
| The whole e2e suite run on merged code, run on an unmerged branch without a yes at Stop 1, or a manual e2e workflow dispatched | Merged → read CI's merge run, and run alone only the scenarios it skipped, on a yes (3a); unmerged → ask at Stop 1 and run the suite only on a yes |
| "Users are not affected" or "only X is hit" from a search of the sources | A run on the platform it is about — a real device for Android and iOS; by code it is labelled and decides nothing (§ Evidence: a run, not the code) |
| Android and iOS checked after the web walk, one after the other, or by the main session between web items, on the main session's account | One native run per platform, started with the charters, each with its own agent, device and account, while you walk web (3b, `reference/workers.md` → A native run beside the web run) |
| Every `High` called a release blocker, or a list of defects with no verdict | The four gates of `reference/release-verdict.md`: reproduced, brought by this release, reaches production, its level — each with evidence |
| Reloading the page to "go offline" | Wipes in-memory caches — use `window.__qa.block` |
| A locale cleared by the semantics text alone, or by a screenshot read only where its own check looks or only above the fold | Read every screenshot whole, the screen scrolled to its end, in that locale: words drawn into an image never reach the semantics tree (`reference/live-web.md` → Screenshots) |
| A screen or generated PDF checked only for the right data while the story has a Figma frame | Compare it with the frame side by side: layout, copy, logo, colours, assets (`reference/live-web.md` → Compare with Figma) |
| Three or more screenshots of successive states of one replay (before → after → after a reload) filed for a defect that has to be watched | One video per view of the replay, picked by the 3c video test and written as the `Capture:` line before the first frame |
| Steps in the ticket written from memory | Replay the drafted steps from a fresh state; if they do not reproduce it, the steps are wrong |
| A regression test "red" on a finder timeout, a boot failure or a compile error | Anything before the bug's assertion is a wrong test (`reference/bug-fix.md`) |
| Autotests, the nav map or TestRail offered under the bug drafts with "one more yes each", then left as a "still unanswered" line while the story is closed | One Stop 2 message under one "yes"; an item the answer left out is asked again as a question until it is written or declined (Phase 5) |
| Autotests or a qa-3000 update mentioned as a line inside another section, or done by the main session after everything else | Blocks **Autotests** and **qa-3000 updates** of their own in the report and every reply (Phase 4); on "yes" an agent per autotest branch and per qa-3000 PR, started at once (Phase 5) |
| Toolkit module on: a create without the toolkit's decision (`createJiraIssue` alone, or REST) | `create_idempotency_probe.ts decide` first, or the user files it (`reference/jira-dev-process-toolkit.md`); REST slips past the hook, not the rule |
