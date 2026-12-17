# e2e-watch report templates

In the report language (qa-3000 → Report language: English by default; another
language translates the headings and labels the same way and keeps the icons),
Markdown, in the session. Copy the headings and labels; fill the `<…>`. Links:
the run (`url`), the PR, the commit (`https://github.com/<repo>/commit/<sha>`).
Times in the local zone.

## Labels

| Thing | Write |
|---|---|
| verdicts | ✅ green · ❌ red · ⏹️ cancelled · ⏱️ timed out |
| classes | 🐞 product bug (candidate / confirmed) · 🧪 test / harness · 🏗 stand / infrastructure · 👤 stale account · 🌫 noise |
| known | 🔗 known: <KEY or PR> |
| quarantine | 🅿️ quarantined: <PR> since <date> |
| source note | "per-test detail from <the report artifact's JUnit / the xcresult / the job log>, the run has no `e2e-summary`" |

## A failure card

```markdown
### <icon> <scenario> · leg <leg> · <class label>
**What failed:** `<headline>`
**Step:** <the ❌ step from the trail, e.g. "24. wait for the Home screen">
**Evidence:** <what you looked at and what it shows — "video 2:38–3:15: the app
shell is there, Home spins its loader until the test ends">; [run](<url>)
**History:** <"passed 9 of 10 in 14 days, this fingerprint is new" / "no history">
**Why this class:** <one sentence; for a candidate — what would confirm it>
**Fingerprint:** `<fingerprint>`
```

A failure with `known` set: one line —
`🔗 <scenario> — <headline, short> — known: <ref>`.

## digest

```markdown
## Nightly e2e · <app> · <date>

<one line per nightly: "✅ Web: 39 tests, 0 failed · 52 min" /
"❌ iOS: failed before the tests (`Dart codegen`) · 11th night in a row">

<cards for every failure of the nightlies>

### What else went red since yesterday
<merge/manual runs: one line each — "❌ Web e2e after merge #123 (author, merged by) · s17 · 🐞 candidate"; none → "nothing">

### Proposed
1. <action + draft, see SKILL.md § Actions>
```

## sweep

```markdown
## New e2e runs · <app> · <from>–<to>
<"no new runs since HH:MM" — and nothing else>
<green: "✅ <workflow> · <branch or PR> · <tally> · <duration>">
<red: cards>
### Proposed …
```

## range

```markdown
## e2e <window as the user said it> · <app>
Window: <from> — <to> (<zone>). Runs: <N> (✅ a · ❌ b · ⏹️ c), not counted: <k> (skipped / cancelled while queued).
Tests: ✅ <p> · ❌ <f> · ⏩ <s>. Detail source: <summary N, junit M, …>.

| Workflow | ✅ | ❌ | ⏹️ |
|---|---|---|---|

### Failed most often
| Scenario | Failed | Passed | Class | Fingerprint |
|---|---|---|---|---|

### Flaky candidates
<scenarios that both passed and failed in the window, with counts; none → "none">

### Red runs with no per-test detail
<run-level failures: workflow, failed step, class>

### Breakdown
<one card per distinct fingerprint>

### Proposed …
```

## triage

```markdown
## Run <id> · <workflow> · <verdict>
<PR #N "title" (author, merged by) or branch> · [<sha7>](commit url) · <duration> · <tally>
<source note when not summary>

<cards>

### Proposed …
```
