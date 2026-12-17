---
name: e2e-watch
description: Use when asked about an app's e2e CI runs — "how did the nightly e2e go", "morning e2e report", "triage run <id/url>", "what failed in e2e yesterday / since Monday / this week / today from 10 to 18", "which tests are flaky", "check the new e2e runs", "что с ночными e2e", "разбери прогон", or a scheduled morning digest / hourly sweep. Reads the runs from GitHub Actions (not a chat channel), sorts every failure into product bug / test or harness / stand or infra / stale account / noise with evidence, and keeps a fingerprint → Jira/PR map and a per-scenario pass-rate history. Drafts Jira bugs and test fixes only — filing, PRs and quarantine each wait for a tester's "yes". The app's facts come from its qa-3000 profile (.claude/qa-3000/profile.md in the app repo), section "E2E CI".
argument-hint: "digest | sweep | range <from> [<to>] | triage <run-id|url> [--repo-dir <checkout>] [--app <name>]"
---

# e2e-watch

## Overview

Triage of an app's e2e runs in GitHub Actions. Four modes, one script, one
report shape:

| Mode | What | Cursor |
|---|---|---|
| `digest` | the latest run of each nightly workflow, plus what else went red since | reads history |
| `sweep` | every e2e run completed since the last sweep (hourly, working day) | **moves it** |
| `range <from> [<to>]` | every e2e run completed in a window, with an aggregate | never touches it |
| `triage <run-id>` | one run, in full | no |

**Data comes from the GitHub API through `gh`**, with the user's own login.
If the CI posts its own per-run messages to a chat channel, this skill never
reads them and never posts there: the bot token stays in CI.

**Autonomy.** The report is automatic. Everything that writes somewhere else
waits for an explicit "yes" on a draft the tester has seen: a Jira bug, a
known-fingerprint link, a draft PR with a test fix, a quarantine. See
§ Actions.

`<skill>` is this skill's base directory. `<qa-3000>` is `<skill>/../qa-3000`.
`<scratchpad>` is the session's scratchpad directory.

## The app

The app is the one whose checkout you run in (`--repo-dir <checkout>`
otherwise — always pass it from a scheduled task that may start elsewhere).
Its qa-3000 profile, `.claude/qa-3000/profile.md` in that checkout
(`<qa-3000>/SKILL.md` → The app profile; a draft not committed yet:
`docs/qa/profile.md`), carries a section **`## E2E CI`** with prose for you
and a ```` ```json e2e-watch ```` block for the script: the repo, the e2e
workflows with their kind (`nightly` / `merge` / `manual`) and platform, the
artifact names, the suite step names and the app's classification rules.
Read that section before the first report of a session. `--app <name>` only
names the local state (default: the checkout's remote name, else its folder).

No such section → e2e-watch is not set up for that app: say so, and offer to
draft the section (the shape below, the values read from the app's
`.github/workflows/`) as a draft PR to the app's repo. Never guess a workflow
name.

````markdown
## E2E CI

What e2e-watch reads to triage this app's e2e runs. Prose for the agent: which
workflow calls which (a reusable workflow's job is `<caller> / <job>`), where
per-test verdicts come from and since when, where the app's own e2e triage
and parking rules live, known long-running failures to report as one line.

```json e2e-watch
{
  "repo": "<owner>/<repo>",
  "workflows": {
    "nightly_e2e_web.yaml": {"kind": "nightly", "platform": "web"},
    "merge_e2e_web.yaml": {"kind": "merge", "platform": "web"},
    "manual_e2e_web.yaml": {"kind": "manual", "platform": "web"}
  },
  "summary_artifact": "e2e-summary",
  "report_artifacts": ["web-*-e2e"],
  "suite_steps": ["Run e2e"],
  "negative_control_scenario": "s99_negative_control_test",
  "max_run_hours": 4,
  "signatures": [
    {"class": "account", "pattern": "single-use|already claimed",
     "why": "the fixture account is spent: re-provision it, do not touch the test"}
  ]
}
```
````

| Key | Meaning |
|---|---|
| `repo` | `owner/name` on GitHub |
| `workflows` | workflow file → `kind` (`nightly` · `merge` · `manual`) and `platform` |
| `summary_artifact` | the artifact holding `summary.json` (`{"cases": [{"name", "scenario", "leg", "status", "seconds", "detail"}], "negative_control": bool}`, `status` one of `passed` · `failed` · `skipped`), written by a step of the app's CI; default `e2e-summary` |
| `report_artifacts` | glob(s) of the report artifact: JUnit `results.xml` per leg, or an `.xcresult`, plus videos and screenshots |
| `suite_steps` | the job step names that run the suite (their job log is read) |
| `negative_control_scenario` | the scenario a NEGATIVE_CONTROL dispatch runs; optional |
| `max_run_hours` | how long a run may take (a run created that long before a window can still end inside it); default 6 |
| `rerun_lookback_hours` | how old a run may be and still be re-run into a window (a re-run keeps its run's creation time); default 168 |
| `signatures` | the app's classification rules, tried before the generic ones: `class`, `pattern` (regex), `why`, optional `scenario` (regex) and `ref` |

Also read, once per session, the app's own e2e triage knowledge that the
section points to (its e2e skill or docs: how to read a failure, how to park
a scenario). The rules in the JSON are its machine form, not a replacement.

## The script

```bash
python3 <skill>/scripts/e2e_watch.py [--repo-dir <checkout>] [--app <name>] <command> …
```

| Command | Prints |
|---|---|
| `config` | the profile's block as the script reads it (a quick check of the setup) |
| `triage <run-id>` | one full run record (below), with the pass-rate history of its failing scenarios |
| `digest [--hours 30]` | per nightly workflow: the latest run (full record) or `missing`, its streak; `other_runs` — merge/manual runs in the same window, compact |
| `sweep [--dry-run] [--since T]` | every new run since the cursor (red ones in full, green compact); moves the cursor unless `--dry-run` |
| `range FROM [TO] [--evidence]` | `aggregate` (runs, by conclusion and workflow, tests, top failing scenarios, flaky candidates, fingerprints) + compact runs |
| `history [--days 14] [--scenario s17]` | per-scenario pass rates from the local history |
| `known list\|add\|rm` | fingerprint → Jira/PR map |
| `quarantine list\|add\|rm` | scenarios parked on purpose |

Times: `2026-11-05`, `2026-11-05T10:00` (local zone), `today`, `yesterday`,
`7d`, `36h` (that long ago), `now`. A bare date as `TO` means the end of that day.
Translate the user's words yourself and **say the window you used** in the
report's first line:

| Said | Call |
|---|---|
| "yesterday" | `range yesterday today` |
| "today" | `range today` |
| "since Monday" | `range <this Monday's date>` |
| "today from 10 to 18" | `range <date>T10:00 <date>T18:00` |
| "this week", "the last 7 days" | `range 7d` |
| "in November" | `range 2026-11-01 2026-11-30` |

It writes progress to stderr and JSON to stdout: redirect stdout to
`<scratchpad>/e2e-<mode>.json` and read that, not the terminal.

**Skipped runs and runs cancelled while still queued** (no step ran — a newer
merge superseded them) come back under `ignored` and are not reported. A run
cancelled after it started is reported, as cancelled.

### The run record

- `source` — where the per-test verdicts came from: `summary` (the
  `e2e-summary` artifact, the normal case) or a fallback: `junit` / `xcresult`
  (the report artifact), `log` (the runner's PASS/FAIL rows in the job log),
  `none` (run level only). **Any source but `summary` is named in the
  report** — "per-test detail from the report artifact's JUnit (the run has no
  `e2e-summary`)".
- `tally`, `scenarios` (status per scenario file and leg), `failed_steps`.
- `failures[]` — per failed test: `scenario`, `leg`, `headline`, `signature`
  (the normalised error), `fingerprint` (scenario + signature), `trail` (the
  last steps from the job log, every ❌ step kept), `hint` (the first matching
  rule — a lead, not a verdict), `known` (a linked Jira/PR), `quarantined`,
  `evidence` (local paths: `video`, `screenshots`, `html_report`).
- `run_failure` — when the run is red with no failed test: the failed step,
  a hint, and the tail of the log before `##[error]`.
- `negative_control` — a NEGATIVE_CONTROL dispatch: its
  `negative_control_scenario` failing is the PASS condition (hint
  `expected`); that scenario passing means the harness does not catch
  failures (`run_failure`, class test, top of the report).

## Classifying a failure

Every red test and every red run without a test gets **exactly one class**,
and the report shows the evidence it rests on. The `hint` is where you start,
not what you write.

| Class | Report label | Typical evidence |
|---|---|---|
| `product` | 🐞 product bug | the app does the wrong thing on the video or screenshot: an assertion on app behaviour, a screen that never loads while the backend answered, a regression on the PR under test |
| `test` | 🧪 test / harness | a finder for a widget that was renamed or moved, a wait that races the UI, a step that ran in the wrong order, the negative-control scenario passing |
| `infra` | 🏗 stand / infrastructure | 5xx, CDN or backend down (the app's error screen), runner or disk, codegen, a step before the suite failed, a timed-out job |
| `account` | 👤 stale account | a fixture account spent, lapsed or logged out: a single-use item already claimed, a sign-in link spent, a subscription gone |
| `noise` | 🌫 noise | a known flake that stayed intermittent (green before and after, history above ~80%), a run cancelled after it started |

Evidence, in this order — stop when it is conclusive:

1. **The error and the trail** (`detail`, `trail`): which step, which finder,
   which assertion.
2. **The video or screenshot** at that step. `evidence.video` is a local
   `.webm`. Serve its folder and seek in the built-in browser:
   `python3 -m http.server <free port> --bind 127.0.0.1` (background), open
   the video URL, `javascript_tool`: `v=document.querySelector('video');
   v.currentTime=<s>` and screenshot or zoom. Look at the last frames and at
   the moment the failing step began (`seconds` from the end of the video).
   Files outside the project render only as static snapshots, so the server
   is needed. This needs no ffmpeg.
3. **The history**: the scenario's pass rate over 14 days, whether the same
   fingerprint failed before, whether the run before and after was green on
   the same commit.
4. **The change under test**: for a merge run, the PR (`pr`) — does its diff
   touch the failing flow? A red scenario on exactly the flow the PR changed
   is a product-bug candidate first.

Rules that keep the classes honest:

- **Never from the hint alone.** A finder timeout is `test` only when the
  video shows the app in the right state and the finder missing it; a
  finder timeout over an endless loader is not a test problem.
- `product` is a **candidate** until reproduced. The report says
  "bug candidate" and what would confirm it (a live run on the stand, the
  qa-3000 way). A Jira draft needs that reproduction or the video showing
  the wrong behaviour unambiguously.
- `noise` needs history. One red run with no history is not noise; say
  "first failure, no history".
- Many scenarios red at once (more than ~8, or a whole leg) → look for one
  cause first (stand, login, leg setup) and report it once.
- A failure whose fingerprint is in `known` is reported in one line with its
  link — no re-triage unless its class looks different now.
- The app's "Known — do not file" list (profile) is not a bug either.

## Reports

In the report language (qa-3000 → Report language: English by default), in
the session. One line per run when
it is green; a card per failure when it is red. Templates and the exact
labels: `reference/report.md`.

- **digest** — the first line answers "can last night's run be trusted":
  each nightly with its verdict, tally and streak (a nightly red many
  nights running is one line with the streak, not a fresh alarm). Then a card
  per failure, then "what else went red since yesterday" (merge/manual runs),
  then "proposed" (drafts awaiting a yes).
- **sweep** — only what is new. No new runs → one line "no new runs since
  HH:MM". New green runs → one line each. Red → cards.
- **range** — the window first, then the aggregate: runs (by conclusion and
  workflow), tests passed/failed/skipped, **top failing scenarios with
  counts**, **flaky candidates** (passed and failed in the window), red runs
  with no per-test detail, the sources used; then a card per distinct
  fingerprint, not per run.
- **triage** — the run, its context (PR, branch, commit), the tally, a card
  per failure with the evidence you looked at, and the proposed action.

## Actions — each one after a "yes"

The report ends with "Proposed" — numbered actions, each with its draft
inline or under a spoiler. Nothing below runs before the tester answers.

1. **Jira bug** (`product`, reproduced or unambiguous on video). Draft it in
   the app's Jira format: profile → Jira (the issue type, the fields it names
   for what is wrong, how it should be, the steps and the details — none
   empty — plus components; `<qa-3000>/reference/jira.md` for the shape,
   priority and attachments; when profile → Jira turns on the
   dev-process-toolkit module, `<qa-3000>/reference/jira-dev-process-toolkit.md`
   decides who files it). Steps: the user steps the scenario performs, not
   the test code; details: run URL, scenario, leg, commit, fingerprint, the
   trail, the evidence. Search for an existing ticket first
   (`text ~ "<area>"`) — a duplicate gets a comment draft instead. After it
   is filed: `known add <fingerprint> <KEY> --class product`.
2. **Link to a known issue** — `known add <fingerprint> <KEY or PR>` when the
   tester names one.
3. **Test fix as a draft PR** (`test`). Only when all hold: the root cause is
   named (which wait races what, which finder broke and why); the failure is
   **reproduced locally first** with the app's e2e skill or runner (the one
   profile → E2E names, in its own worktree); the fix is green **N = 3 times
   in a row** on that scenario, and the whole leg once. When the app has its
   own e2e authoring or review agents, they write and review it. A branch
   from the trunk, PR `--draft`, the repo's commit convention, with the root
   cause, the red reproduction and the green runs in the description.
   **Forbidden:** longer timeouts, retries or repeated user actions without a
   root cause; loosening an assertion.
4. **Quarantine** — a separate, explicit action, never a side effect of 3:
   parking the scenario the app's way (its e2e docs say how — e.g. `skip:
   true` with a dated reason, what it waits on and the line to restore), in
   its own draft PR that names the ticket it waits on. After the PR:
   `quarantine add <scenario> <PR or KEY>`.
5. **Stale account** — re-provisioning is the app's recipe (the fixture's
   provisioning step in the workflow, or the local test-user recipe the
   profile names); propose it, do not run a purchase unasked.

## Scheduling (v1: local)

Two local scheduled tasks per app (the `scheduled-tasks` tools), created only
when the user asks to set them up:

| Task | When | Prompt |
|---|---|---|
| `e2e-watch digest <app>` | weekdays, 30 min after the last nightly usually finishes (e.g. 10:00 local) | `/qa-3000:e2e-watch digest --repo-dir <checkout>` |
| `e2e-watch sweep <app>` | hourly, weekdays, working hours (e.g. 11:00–19:00) | `/qa-3000:e2e-watch sweep --repo-dir <checkout>` |

Each runs in a checkout of the app (any branch with the profile committed;
the runs themselves come from GitHub, not the tree) so that the profile, `gh`
and the app's skills are there. Results land in that
Claude session. The first sweep reports the last 24 hours and sets the
cursor; on setup, run `range 14d` once to seed the history the pass rates
read.

## State

`~/.local/state/qa-e2e-watch/<app>/` (`$E2E_WATCH_STATE` overrides; `<app>`
is `--app`, else the checkout's remote name):
`state.json` (sweep cursor: last run id, last completion time, seen runs;
`known`; `quarantine`), `history.jsonl` (one row per run × scenario — `range`
and `digest` read it), `runs/` (cached records), `art/` (artifacts and logs,
deleted after 15 days). It is per machine; `known` and `quarantine` are small
JSON and can be copied between testers.

## Common mistakes

- Reporting a class from the `hint` without looking at the evidence.
- Calling a finder timeout a test bug when the video shows the app stuck.
- Filing, linking, opening a PR or quarantining on your own — every one
  waits for a "yes".
- "Stabilising" a test with a longer timeout or a retry.
- Forgetting to say the per-test detail came from a fallback source.
- Running `range` to answer "since the last check" — that is `sweep`; `range`
  must not move the cursor, and does not.
- Re-alarming every morning on a failure that is already `known`.
