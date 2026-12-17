# Baseline and cleanup

What the cycle starts, it closes; what it writes, it deletes — and nothing
else. The baseline (phase 0) records what was there before; the cleanup
(phase 6) works against it.

## Baseline (phase 0)

Before you launch anything — the user's own emulator, simulator or browser
tabs must outlive the cycle:

```bash
{ adb devices; xcrun simctl list devices booted; pgrep -lx 'Simulator|DeviceHub'
  pgrep -fl 'chrome-devtools-mcp/chrome-profile|ms-playwright'; } > <scratchpad>/baseline.txt 2>&1
{ git -C <main checkout> status --porcelain --untracked-files=all --ignored
  find <scratchpad> ~/Downloads -maxdepth 3; } > <scratchpad>/baseline-files.txt 2>&1
```

The second file lists what existed before the cycle: the cleanup never
deletes a path it names. From here on keep `<scratchpad>/written.txt` — one
line per file you create or download outside a worktree (a dump, a script, a
payload, an APK) — because the cleanup deletes only what that list names.

If the chrome-devtools browser is in `baseline.txt`, add its `list_pages`:
pages mean it is this session's (or the user's through it); `The browser is
already running for …/chrome-profile` means another session holds this
machine's one browser — that goes into the Stop 1 round. With no such
browser running, do not call `list_pages` now: it would start one before
the baseline is written, and the cleanup would then take it for someone
else's. If you have a locale-pinned browser helper (a `locale-browser` skill
or the like), add its status too. The cleanup closes only what is not in this
file.

## Cleanup (phase 6)

When the cycle is over — the report is out and each Stop 2 write is done,
declined or still waiting for an answer (then keep what it needs, below) —
close everything the cycle started; what `<scratchpad>/baseline.txt`
and `<scratchpad>/baseline-files.txt` list stays as it was:

- **processes**: a local app run, the e2e run, `adb logcat` and `screenrecord`
  captures, a `screencast_start` still recording, the Proxyman rules and
  network conditions you added;
- **browsers**: pages and contexts are closed as soon as their item is done
  (`reference/live-web.md` → Stand, step 3); this step only sweeps up what is
  still open. chrome-devtools `close_page` for every tab you opened. The
  last tab cannot be closed, so when the browser itself is not in the baseline,
  quit it: `pkill -f 'chrome-devtools-mcp/chrome-profile'`. Only one session
  can hold that profile, so a browser missing from the baseline is this
  session's; the MCP launches it again at its next call, and the profile keeps
  the Jira login. A browser that is in the baseline belongs to the user or to
  another session — leave it running. Playwright MCP → `browser_close`;
  stop each locale-pinned browser you started; a Chromium the e2e runner
  left behind (`pgrep -fl ms-playwright`, not in the baseline) → `kill` it;
  a charter closes its own page; one still in `list_pages` with
  `isolatedContext=<slug>` after every charter replied → `close_page` it.
  Close nothing in the browser while a charter still runs;
- **emulators and simulators** you or a native run booted — for the live run,
  a native run, the e2e run or a replay: `adb -s emulator-<port> emu kill`; `xcrun simctl shutdown <udid>`,
  then quit the Simulator app (DeviceHub on Xcode 27) unless the baseline has
  it. A physical device is the user's — leave it as it is;
- **herdr**: the e2e tab, the native-run workers, the backend worker and the
  Phase 5 autotest workers this cycle opened, as `reference/workers.md` →
  Cleanup says — the
  tab by the id the cycle kept, a worker only on the user's yes and only once
  its reply is in. A tab or worker the cycle did not open is the user's;
- `git worktree remove` every worktree this cycle created — yours
  (`<scratchpad>/wt`, `wt-e2e` once its run has ended — never from under a
  live runner, `reference/workers.md` → Cleanup —, every `wt-spec-<repo>`,
  each native run's `wt-<platform>` and `wt-be-<key>` from the backend clone
  after its worker is closed (a subagent's run: after its last reply), and the
  e2e and `wt-regress` ones after their tests are on their branches and
  pushed), the audit subagent's (`wt-audit`) and the Phase 5 agents' — an
  autotest worker's and a qa-3000 update subagent's, once its branch is pushed, its
  draft PR open and the fixes its review led to pushed; `git worktree list` in each
  repository, leave the rest. A
  `wt-spec-<repo>` left with drafts nobody said "yes" to holds untracked
  files, so it needs `--force`;
- list the test users you created (email only) in the chat — the charters'
  too — and say which the human still needs for the Needs a human checks;
- update the navigation map: each successful search becomes a route with its
  `from:`/`to:`/`via:` screens, each dead end a row, a failed route `broken` with its
  replacement, a route not walked for 3 releases `stale` — into
  `docs/qa/nav/pending.md`, checked with `nav_graph.py check`, with the
  `nav_report.py` output in § Verification (`reference/navigation.md`);
- **files**: delete the files the cycle wrote that are not the record —
  only paths in `<scratchpad>/written.txt`, and never one that
  `baseline-files.txt` lists. Those that hold a secret go first: magic links,
  access and refresh tokens, passwords, copies of `.env`. Then ticket and API
  dumps, helper scripts, Jira and TestRail payloads, rendered evidence HTML,
  logs, downloaded APKs and archives — in the scratchpad, in the app repo
  outside `docs/qa/` (a probe script, a stray screenshot, `.playwright-mcp/`
  output of this cycle), in `/tmp` and in `~/Downloads`.

  Always kept: `docs/qa/**` (the record — the report, the HTML, the shots,
  the test cases, the nav `pending.md`); what you handed to the user (the
  APK, the screenshot zip — name it); every worktree (the bullet above removes
  them with `git worktree remove`, never `rm`); and, while Stop 2 answers are
  pending, every file those writes read or attach (`<KEY>.json`, title and
  duplicate dumps, charter videos and screenshots, the report folder for the
  republish).

  To catch what the list missed, run the `baseline-files.txt` commands again:
  a new path that is not in `written.txt` is not yours to judge — a parallel
  cycle, the main session, the user. Name it in the reply; do not delete it.
  A tracked file in the main checkout is never reverted here: the cycle's
  tracked changes live in its worktrees, and a modified file you did not edit
  is the user's work;
- keep `docs/qa/`: it is the record, and it is not in git.

Then run both baseline commands again and compare each output with its
baseline file. Anything of yours still up — a kill the permission check
declined, an emulator that would not stop — goes into the reply by name, so
the user can close it.

If Stop 2 answers are still pending, keep only what those writes need — the
chrome-devtools browser with the Jira tab, the e2e worktree, the files those
writes read or attach — close the rest now (emulators, simulators, the local
app run), and name what stays up. Running as a subagent: clean up the same
way before you return the Stop 2 drafts, and name what stays up for the main
session.
