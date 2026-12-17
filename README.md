# qa-3000

A Claude Code plugin for QA. Its main skill runs one full QA cycle for a
feature or a bug fix: from a Jira story, a PR or a branch to a release
verdict, a published report with screenshots and video, reproduced Jira bugs
and the missing tests. Two smaller skills reuse the same app profile: a
bug-backlog refresh and an e2e CI triage.

Documentation comes first, evidence second: nothing is tested before it is
written down as a checklist and atomic cases, no bug is filed before it has
been reproduced in the app, no claim about users rests on reading the code
alone, and nothing goes to Jira, TestRail or GitHub without your explicit
"yes".

## What one cycle does

| # | Phase | Output |
|---|---|---|
| 0 | Scope | One round of questions (Stop 1); the tickets moved into testing |
| 1 | Impact | What changes for the user, ticket breakdown, ACs vs what shipped |
| 2 | Test documentation | ~25-item checklist, atomic test cases with a ★ smoke set, 3–5 exploratory charters |
| 3a | Background tracks | Tests audit and diff review (subagents); e2e — CI's merge run read for merged code, the suite run on an unmerged branch only after a "yes" |
| 3b | Live run | The checklist on the web stand, in the desktop **and** the mobile view, screenshots per view; charters explore in parallel, each in its own isolated browser context and account; a native run per device platform at the same time |
| 3c | Reproduce | Every lead sorted (tool artefact, environment, design, data, candidate); the capture medium (video, screenshots or text) picked before the replay; each candidate replayed from a fresh state |
| 3d | Regression test (bug fixes) | A test per bug case, proven red on the pre-fix ref and green on the fix |
| 4 | Report | A release verdict (four gates: reproduced, new in this release, reaches production, its level), `docs/qa/<KEY>.md` and an HTML report published as a private Artifact |
| 5 | External writes (Stop 2) | Jira bugs, TestRail smoke cases, e2e and regression-test draft PRs, profile and navigation-map PRs, PR comments — all in one message, each after a "yes" |
| 6 | Cleanup | Closes only the browsers, emulators, processes and worktrees the cycle started, deletes only the files it wrote |

## The other skills

- **backlog-refresh** — re-checks every bug in a Jira selection on the stand
  and devices, gives each a verdict with evidence, flags tickets that no longer
  match reality, proposes priorities and, after a "yes", updates Jira.
- **e2e-watch** — reads an app's e2e runs from GitHub Actions (a morning
  digest, an hourly sweep, a date range or one run), sorts every failure into
  product bug / test or harness / stand or infra / stale account / noise with
  evidence, and keeps a failure-fingerprint map and per-scenario pass rates.
  It drafts bugs and test fixes; filing them waits for a "yes".

## Install

```text
/plugin marketplace add Madnoice/qa-3000
/plugin install qa-3000@qa-3000
```

Then, in an app's repo: `/qa-3000 APP-123`, or just ask "test APP-123",
"QA this PR", "full test cycle for this branch". The other skills:
`/qa-3000:backlog-refresh`, `/qa-3000:e2e-watch digest`.

## Set up an app: the profile and the map

Everything specific to one app lives in its repo, committed, so the whole
team shares it:

- `.claude/qa-3000/profile.md` — repo and specs, Jira fields, statuses and
  components, TestRail project, stands, test accounts, network and analytics,
  language and locale tests, e2e (and, for e2e-watch, its CI workflows),
  extra checks, and the "known — do not file" list. Start from
  [`templates/profile.md`](plugins/qa-3000/skills/qa-3000/templates/profile.md).
  Long companions (native driving notes, billing) sit beside it.
- `.claude/qa-3000/nav/` — the navigation map, a graph: screens, the routes
  between them by visible label, and the dead ends, one file per journey
  stage. Start from [`templates/nav/`](plugins/qa-3000/skills/qa-3000/templates/nav/).
  `scripts/nav_graph.py` finds a path to a screen, checks the map, scaffolds
  screens from the app's GoRouter code, draws the map as an SVG and prints
  what a PR changed in it. The plugin's hook refuses an agent's first
  navigation action in the app until that agent has read the whole map, and
  again after a compaction.

No profile yet? The first cycle drafts one into `docs/qa/profile.md` from what
the repo and the APIs show, asks only for what is missing, and offers it as a
PR at the end. A section marked "none" turns its step off (no TestRail, no
e2e suite, no web stand).

## Requirements

The skill is built for **Flutter apps with a web build**; the live run drives
Flutter's semantics tree. Another stack needs its own driving notes in the
profile.

- **chrome-devtools MCP** (1.9+, with `pageId` support) — the live run and the
  charters. Playwright works as a fallback.
- **Atlassian MCP** — reading stories and filing bugs; without it, REST from a
  logged-in Jira tab.
- **`gh`** — PRs, diffs, draft PRs and the e2e runs e2e-watch reads.
- **Python 3** for the scripts; **bun** (optional) to draw the navigation map's
  picture.
- **TestRail** (optional) — `scripts/testrail.py` reads `TESTRAIL_URL`,
  `TESTRAIL_USER` and `TESTRAIL_API_KEY`, or a JSON file named by
  `TESTRAIL_CONFIG`.
- **Dart MCP** (optional) — driving a local debug build; `scripts/drive.dart`
  is the fallback.
- Native helpers (optional): `adb` for `tap_text_android.sh`,
  [AXe](https://github.com/cameroncooke/AXe) for `tap_text_ios.sh`,
  WebDriverAgent for a real iPhone, `ffmpeg` for bug videos.
- herdr and a `spawn-agent` skill (optional) — the e2e run, the native runs
  and the backend reader open in tabs you can watch; without them they run as
  background tasks and subagents.
- [dev-process-toolkit](https://github.com/nesquikm/dev-process-toolkit)
  (optional) — when several repositories share one Jira project guarded by its
  hooks, the profile turns on the module in
  `reference/jira-dev-process-toolkit.md`: bugs are filed through the
  toolkit's decisions, and each bug gets its spec in the repository.

## Report language

English by default. Ask for another one in the arguments ("report in
Russian", "на русском") or set the team's language in the profile; a Russian
translation of the report's fixed phrases ships with the skill. Jira bugs,
TestRail and test cases always stay in English.

## Layout

```text
plugins/qa-3000/
  hooks/hooks.json            navigation-map gate and log
  skills/qa-3000/
    SKILL.md                  the cycle
    reference/                live run, charters, Jira, bug fixes, deltas, release verdict,
                              workers, cleanup, test docs, navigation
    prompts/                  briefs for the audit, review, charter and native-run agents
    scripts/                  network harness, driver, tap-by-label, navigation map and metrics, TestRail
    templates/                profile, navigation map, HTML report
  skills/backlog-refresh/     bug-backlog re-check
  skills/e2e-watch/           e2e CI triage
```

## License

MIT
