# Visible tabs and workers (herdr)

herdr (a terminal workspace that agents can drive) and a `spawn-agent` skill
(plugin `agent-toolkit`) are optional. Three tracks of the cycle run where the
user can watch them, when herdr is here: the e2e run on an unmerged branch (3a, only after the user's yes at
Stop 1) in a plain shell tab, each native run on a device (3b) in a Claude
Code worker beside the web run, and a backend lead (3c) in a Claude Code
worker in a worktree of the backend's clone. Without herdr each falls back
as its section says; § Verification says which way each ran.

## Is herdr here

Check once, in phase 0 step 3, with the baselines. herdr is here when a Bash
call's environment has `HERDR_ENV=1` and non-empty `HERDR_PANE_ID` and
`HERDR_WORKSPACE_ID`, and `herdr workspace get "$HERDR_WORKSPACE_ID"` exits 0.
That is a session in a herdr pane, or one an editor panel starts with those
variables set (a SessionStart hook can give it a herdr slot). Anything else → the
fallbacks below, said in one line in the Stop 1 round. A herdr command that
fails later in the cycle (`tab create`, `pane run`, a worker that never
registers) → that track falls back as well, and the reply says why.

Running as a subagent: the e2e tab works the same, but there is no worker.
A worker replies to the session that holds the herdr slot — the main one,
not you — so read the backend yourself, and give the native runs to
background subagents (A native run beside the web run → Fallbacks).

## An e2e run in a tab (3a, unmerged branch)

The suite runs about 15 minutes and the user wants its output on screen; a
background Bash hides it, and a foreground one stops at 10 minutes. So it runs
in a herdr tab's own shell, not in a Claude session, and the cycle goes on.

`<log>` below is the one path the profile's command redirects to
(`> <log> 2>&1`, e.g. `<scratchpad>/e2e.log`). Every step uses that same
path.

1. Prepare `<scratchpad>/wt-e2e` at the ref under test as profile → E2E says
   (codegen, the env files).
2. Write the run into `<scratchpad>/e2e-run.sh` with your file tool, so the
   profile's command is never quoted inside another shell string, and add the
   script to `written.txt`:
   ```sh
   cd <scratchpad>/wt-e2e
   <the profile's command, without its "> <log> 2>&1">
   rc=$?
   printf '\nQA-E2E-EXIT=%s\n' "$rc"
   ```
   The leading `\n` keeps the exit line on a line of its own when the run's
   last output has no newline.
3. Open the tab in the background, labelled for the cycle:
   `herdr tab create --workspace "$HERDR_WORKSPACE_ID" --cwd <scratchpad>/wt-e2e --label <key>-e2e --no-focus [--env NAME=value …]`
   and keep `.result.root_pane.pane_id`, `.result.root_pane.terminal_id` and
   `.result.tab.tab_id` for the wait and the cleanup. The tab's shell has the
   user's login environment, not the cycle's: whatever the run needs that the
   cycle exported — the `JAVA_HOME` of the Java the profile names, an `E2E_*`
   override — goes in as `--env NAME=value`, one flag per variable. Never type
   a secret into the command: it stays on screen and in the shell's history.
4. Remove the old log — it already holds the previous run's exit line — and
   start the run:
   `rm -f <log>`, then
   `herdr pane run <pane> "sh <scratchpad>/e2e-run.sh 2>&1 | tee <log>"`.
5. Wait with one background Bash (`run_in_background: true`), bounded at
   30 minutes:
   ```sh
   P=<pane>; LOG=<log>; n=0
   while :; do
     sleep 10
     grep -q '^QA-E2E-EXIT=' "$LOG" 2>/dev/null && { grep '^QA-E2E-EXIT=' "$LOG"; break; }
     herdr pane get "$P" >/dev/null 2>&1 || { echo QA-E2E-GONE; break; }
     herdr pane process-info --pane "$P" | python3 -c 'import json,sys; d=json.load(sys.stdin)["result"]["process_info"]; sys.exit(d["foreground_process_group_id"] == d["shell_pid"])' \
       || { grep '^QA-E2E-EXIT=' "$LOG" || echo QA-E2E-ABORTED; break; }
     n=$((n+1)); [ $n -ge 180 ] && { echo QA-E2E-TIMEOUT; break; }
   done
   ```
   Its notification ends the wait, and its last line says how the run ended:

   | line | what happened | next |
   | --- | --- | --- |
   | `QA-E2E-EXIT=<code>` | the run finished | read the log, as SKILL.md 3a says |
   | `QA-E2E-ABORTED` | the shell is back at its prompt and no exit line came: Ctrl-C, or the runner was killed | read the tab (`herdr pane read <pane> --source recent-unwrapped --lines 200`) and the log. The run has no result: say so in § Verification, and run it again only on the user's word |
   | `QA-E2E-GONE` | the tab was closed, and the run died with it | as ABORTED, from the log alone |
   | `QA-E2E-TIMEOUT` | still running after 30 minutes, twice the suite's time | read the tab twice, a minute apart. New lines → run the same wait once more. None → it hangs: stop it (`herdr pane send-keys <pane> C-c`, then `process-info` until the shell is back in the foreground) and write "hung, stopped after N min" with the log's last lines into § Verification |

6. Tell the user in one line which tab shows the run. The triage and the rule
   not to edit the runner while it runs are as in SKILL.md 3a.

Without herdr: the background Bash run of SKILL.md 3a, unchanged.

## A native run beside the web run (3b)

When the cycle tests Android or iOS on a device — the Stop 1 answer, a
profile override, or items only the mobile routes show — the device checks
run at the same time as your web walk, never after it. One run per platform,
briefed with `prompts/native-run.md`, starts right after the charters are
dispatched. Each has its own agent: the web walk and a device each need a
driver, an account and someone at the screen, and one session walking them
in turn adds the devices' whole time to the cycle.

- **Its items:** the native-only items and every item checked on web and
  on that platform, in the checklist's order and with the same `NN`.
- **The device is the run's** until its final reply: you, the charters and
  the e2e run of 3a do not drive it. An e2e run that would need it (profile
  → E2E) takes another device or waits.
- **An account of its own**, for the reason a charter has one
  (`reference/charters.md` → Accounts). Stop 1 counts one per platform
  beside the charters'; when the user allows fewer accounts, drop charters —
  below three, to none if need be — before a native run shares one, and say
  so in § Charters.
- **Its checkout and build.** A deployed build that carries the change is
  installed, not built. A local build gets its own worktree
  `<scratchpad>/wt-<platform>` at the ref under test: two builds in one
  checkout collide. You create it before the dispatch (`git worktree add
  --detach <scratchpad>/wt-<platform> <ref>`) and write its absolute path
  into the brief; the run prepares it as profile → E2E says (codegen, the
  env files). When both platforms build locally, Android goes first and the
  iOS brief waits for its `.up` file, which Android touches when its build
  step ends, up or failed (`prompts/native-run.md` → Build); add both `.up`
  paths to `written.txt`. When your own web build is local too, dispatch
  the local-build runs once the web app is up: a third Flutter build beside
  the tests audit exhausts a 16 GB machine.
- **The worker**, when herdr is here, the `spawn-agent` skill is installed
  and you are not a subagent: load `spawn-agent` and follow it as for the
  backend worker below — the ledger, the watcher, readiness by the registry
  (a new worktree means a folder-trust prompt), the `uds:` address, your own
  permission class. Name it `<key>-<platform>` in lower case
  (`app-801-android`); its directory is its worktree, or the main checkout
  when it installs a deployed build; the filled brief is its kickoff. Tell
  the user in one line which tab shows each run — a run where the user taps
  works with them in that tab.
- **Its reply is material**, as a charter's is. Copy each status line from
  `docs/qa/<KEY>-<platform>.md` into `<KEY>.md` beside the views:
  `desktop ✅ · mobile ✅ · android ❌ · ios ✅`. An item is done when every
  view and platform it names has a status. The `N-NN` leads go to 3c with the
  charters' findings. A candidate on that device is replayed by the run
  itself while it lives: SendMessage it the steps of 3c step 1 and the medium
  of step 2, one lead per message. After it is closed, you replay it.
- **Its time.** A local build and ten items take 30–90 minutes; the ceiling
  is 120 minutes from the dispatch. No reply by the time your walk and the
  charters are done → read its screen (spawn-agent → "you are owed a
  reply"). Still checking and under the ceiling → leave it; the sort waits
  for it. Past the ceiling → stop it: a worker by SendMessage ("stop now and
  reply with what you have") — nothing within 5 minutes is "no reply"; a
  subagent with TaskStop, "no reply" too. The lines it wrote to
  `docs/qa/<KEY>-<platform>.md` stand either way. Stopped, lost, past the
  ceiling or blocked on the build → its unchecked items are yours, on the
  same device, after the web walk, and § Verification says so.
- **Fallbacks.**
  - No herdr, no `spawn-agent`, or you are a subagent → each run is a
    background subagent (Agent tool, `run_in_background: true`) with the same
    brief, dispatched in the charters' message. It drives with
    `scripts/drive.dart`, adb or WebDriverAgent, never the Dart MCP it would
    share with you.
  - A run where the user taps (profile → Stand) needs a worker: a subagent
    cannot talk to the user. Without one, that platform runs in this session
    after the web walk, and the Stop 1 round says so.
  - No device for a platform → its items go to Needs a human.

## A backend lead in a worker (3c)

A lead points at the backend when the app sent the right request and got a
wrong answer: a wrong or missing field, a 4xx or 5xx for a valid request,
data that disagrees with what the account did. When profile → Jira lists a
backend repository with a clone, herdr is here, the `spawn-agent` skill
(plugin `agent-toolkit`) is installed and you are not a subagent, one worker
reads the backend for the cause while you go on with the other leads.

- **A checkout at the stand's code.** The clone is the user's and may sit on
  any branch. Fetch, and make a worktree at the ref the stand runs — the exact
  ref when the stand or the profile names one, else the backend's base branch
  from the profile's table:
  `git -C <clone> fetch -q origin && git -C <clone> worktree add --detach <scratchpad>/wt-be-<key> origin/<base branch>`.
  Name that ref in the kickoff and in the `[BE]` draft: evidence read off
  another ref can point at code the stand does not run.
- **The worker.** Load `spawn-agent` and follow it as written: the ledger, the
  watcher, readiness by the registry (the worktree is a new folder, so expect
  its folder-trust prompt), the `uds:` address, a worker in your own
  permission class. Name it `<key>-be` in lower case (`app-602-be`); its
  directory is `<scratchpad>/wt-be-<key>`. A second backend lead goes to the
  same worker by SendMessage while it lives — one case per message, the same
  reply shape; after it is closed, the next worker is `<key>-be-2`.
- **The kickoff** carries the whole case, and the worker writes nothing:
  ```
  Read-only investigation in this backend checkout for the QA cycle of <KEY>.
  This checkout is at <ref>, the code the stand runs.
  Do not create branches, commit, push, edit files, call the stand or write to
  Jira; there are no gates for you to approve.
  The request: <method> <path>, body <body>, token as <TOKEN>.
  The answer: <status> <the part that is wrong>. Expected: <what and why>.
  The frontend at <ref> sent it from <screen>.
  Find the code that answers it, why it answers so, and since which commit.
  Reply with SendMessage to uds:<your address> (you are <your name>; send to the
  address, not the name) — the body in English:
  verdict: backend bug | data | frontend sent the wrong request | cannot tell from the code
  evidence: file:line for each step, the commit
  cause: one paragraph a [BE] bug can quote
  You MUST deliver the reply with the SendMessage tool, loading it first if it
  is deferred; printing the reply as output does not count as replying.
  ```
- **Its time.** Expect the reply within 20 minutes. No reply by then, or a
  watcher `DONE` / `GATE` with no reply in hand → read its screen
  (spawn-agent → "you are owed a reply"). Still reading → leave it. Stopped,
  printed its answer instead of sending it, or lost → read the backend
  yourself, the same questions, and say so in § Verification.
- **Its reply is material**, as a review candidate is: the defect is still
  reproduced on the stand with the exact request (3c steps 1–3) before it is
  drafted. By verdict:

  | verdict | what it becomes |
  | --- | --- |
  | backend bug | the `[BE]` draft's *what's wrong*, with its evidence and the ref |
  | frontend sent the wrong request | an `[FE]` candidate: check the request in the app's code |
  | data | the account's data is wrong, not the code: find what wrote it. An earlier request of the app → that request is the candidate; a hand edit, a stand reset or a seed → a note in the report, no bug |
  | cannot tell from the code | the lead stays a candidate: reproduce it, and a `[BE]` draft carries the request and the answer without a cause |

- **Fallbacks.** Without herdr, without the `spawn-agent` skill, or as a
  subagent: read the backend yourself, read-only, in the same
  `wt-be-<key>` worktree, with the same questions. No backend clone in the
  profile: nobody reads the backend — the `[BE]` draft carries the request and
  the answer, and the report says the cause was not looked for.

## Cleanup (phase 6)

- **The e2e tab**, by the ids kept in step 3 — never another tab. First check
  it is still the cycle's: `herdr pane get <pane>` shows the `terminal_id`
  kept (another one, or `pane_not_found` → not the tab you opened; close
  nothing), and `herdr pane process-info --pane <pane>` shows in the
  foreground either the shell (`foreground_process_group_id` equal to
  `shell_pid`) or the run itself (a process whose command line names
  `<scratchpad>/e2e-run.sh` or `tee <log>`). Anything else is the user's:
  leave the tab and name it in the reply. The run still going → stop it first
  (`herdr pane send-keys <pane> C-c`, then the same check until the shell is
  back), so `wt-e2e` is never removed from under a live runner. Then
  `herdr tab close <tab>`; `herdr pane get <pane>` now exits 1.
- **The worker** — each native run, the backend one and every Phase 5
  autotest worker: spawn-agent → "Offer to close what the run opened" and
  "Finish the run", in the final message — its tab is closed only on the
  user's yes and only after its reply is in. `wt-<platform>`, `wt-be-<key>`
  and an autotest worker's worktree go after the worker is closed, with the
  other worktrees (`reference/cleanup.md`).
