# Jira through dev-process-toolkit (optional module)

For teams that run [dev-process-toolkit](https://github.com/nesquikm/dev-process-toolkit)
and share one Jira project between several repositories. Off unless profile →
Jira turns it on with an **Overrides:** line; `jira.md` still gives the shape
of a bug, its priority, the Atlassian MCP v2 calls and the attachments.

A file a dev-process-toolkit command reads holds the `data` object of the
MCP answer, never the whole answer: the toolkit cannot read the `{"data": …}`
wrapper. The reads it needs ask for `view: "full"` (`jira.md`: the compact
view drops fields without saying so).

## Why the writes go through the toolkit

When the app's CLAUDE.md declares its Jira project a shared tracker container,
the dev-process-toolkit hook `pre-tracker-write-gate` refuses an MCP write to
that project unless the toolkit's own commands decided it first — while its
per-user setting `tracker_write_gate` is `enforce`. With `off` the hook lets
every write through, and the agent keeps the same order by itself. The
profile says so in an **Overrides:** line under Jira. Jira then gets the bug and
nothing else — no milestone or Epic; a bug's spec, when the profile asks for
one, lives in the repository the bug belongs to (below). The agent writes
to that project through the MCP only, attachments included (`jira.md` →
Attachments);
the logged-in tab is the attachments fallback, on a ticket this checkout owns.
Never a create, edit or link around the toolkit, REST included. The hook sees
neither REST nor every MCP v2 write (§ Writing to an existing ticket), and
the rule holds all the same.

**One checkout, one toolkit copy.** Receipts count only in the checkout that
announced them, and the hook reads that checkout's working-tree CLAUDE.md
(the branch it is on, not `main`). Run every check, deciding command and Jira
write of phase 5 from the app's main checkout, set as the shell's working
directory in a Bash call of its own — except the filing steps of a bug that
belongs to another repository, which run from that repository's checkout
(§ Filing a bug). `<toolkit>` is the plugin root the hooks
run from, written as an absolute path: the cache copy
`<home>/.claude/plugins/cache/dev-process-toolkit/dev-process-toolkit/<version>`
for a marketplace install, `<checkout>/plugins/dev-process-toolkit` for a
directory one. A hook refusal prints that root in its first line; when a
receipt is ignored although the command was plain, the copy differs — rerun
from the root the refusal names. The hook counts only a plain invocation: no
`cd … &&`, pipe, redirect, `~` or `$` in the command.

**Before Stop 1**, two checks; either failing, or the user turning the
Override down at Stop 1, means the agent writes nothing to that project and
every Stop 2 draft goes to the user to file or post by hand:

- `bun` sits where Claude Code's own environment finds it (a Homebrew install
  in `/opt/homebrew/bin` or `/usr/local/bin`), not only on a shell-profile
  path such as `~/.bun/bin`: the hooks `exec bun` with that environment and,
  without it, pass everything silently.
- `bun run <toolkit>/adapters/_shared/src/workspace_binding.ts <checkout>`
  prints the binding as one JSON line, then `running=<version> floor=ok`.
  `floor=refused` → too old. Run it on the clone of every other repository
  the profile lists under its spec repositories as well: its `repoTag` is the
  label its bugs get, and one that fails gets its bugs drafted for the user to
  file.

When both pass, a third check decides who creates bugs:
`bun run <toolkit>/adapters/_shared/src/tracker_write_gate_setting.ts <checkout>`
prints the hook's per-user setting `tracker_write_gate`.

- The agent creates them only when all of these hold: the command prints
  `off (per-user)`, the toolkit is 2.101 or newer (both this command and
  `decide --bug` below arrive in 2.101), and the user kept the Override at
  Stop 1. The hook then checks no write, so the agent still runs the
  deciding commands of § Filing a bug for the duplicate check and the labels.
- Anything else → the user: `enforce`, an older toolkit, the command missing
  or failing. Under `enforce` the hook lets a create through only with an
  `attach-target` receipt from `attach_project_milestone.ts` that binds it to
  a milestone (an Epic as parent, or a `milestone-<M>` label). A bug has no
  milestone, so the hook refuses it. No issue type is exempt:
  nesquikm/dev-process-toolkit#114, which proposed the exemption, was closed
  unmerged.

Name the answer in the Stop 1 round.

The Atlassian MCP is needed as well; without it the drafts go to the user.

## Filing a bug

- **The agent creates it** (every condition of the third check holds):
  1. The Summary goes into `<scratchpad>/title-<n>.txt` (no trailing newline)
     and every command below takes `--title-file` with it — quotes and
     apostrophes in a summary break a plain invocation otherwise.
  2. `bun run <toolkit>/adapters/_shared/src/create_idempotency_probe.ts query <checkout> --title-file <file>`
     prints one JSON line with `jql` and `fields`.
  3. `searchJiraIssuesUsingJql` with exactly that `jql` and those `fields`,
     plus `view: "full"`. Without it `project` is missing, and `decide`
     refuses the page as soon as it holds an issue; `status.statusCategory.key`
     is missing too, and `decide` then takes a closed ticket for an open one
     and answers `reused` where it should answer `create`. Each page's `data`
     object into `<scratchpad>/dup-<n>-<page>.json`; a page after the first
     gets one key added at the top level of that object, `requestCursor`,
     holding the `nextPageToken` that page was requested with.
  4. `… create_idempotency_probe.ts decide <checkout> <pages> --title-file <file> --attempt fast --bug`:
     `reused` → the bug already exists under that key, no create; `refused`
     → stop and ask; `create` → step 5. `--bug` puts the binding's bug type
     (`jira_bug_issue_type` in the checkout's CLAUDE.md, `Bug` when unset)
     into the printed `createPayload` as `issueType`; it exempts the create
     from nothing. An `issueType` other than the profile's bug type → stop:
     the draft goes to the user, and the profile or the binding is fixed.
  5. `createJiraIssue`: the `issueType` of the printed `createPayload`, the
     Summary byte for byte, its labels (the repo tag is among them),
     priority, components, no parent. Then
     `editJiraIssue` with one HTML body per role field, the `Relates` link and
     the attachments, as `jira.md` says: the ticket was created in this session, so
     they need no ownership step.
- **The user creates it** (anything else): the Stop 2 draft carries every
  field the Jira form asks for — type, Summary, the repo tag as a label (a
  ticket without it cannot take the agent's follow-up writes), priority,
  components, the role-field texts. The user answers with the key; the agent
  runs the ownership step below and adds what is left: attachments, the link,
  a missing field.

**A bug that belongs to another repository** sharing the project — the
profile names its label — is filed by the same steps when the agent creates
bugs (the third check), run from that repository's clone (profile → spec repositories) instead of the app's main
checkout: the toolkit puts the tag of the checkout it runs in on the
create, so steps 2–5 from the app's checkout would label it as the app's.
Set that clone as the shell's working directory in a Bash call of its own,
run steps 2–5 with `<checkout>` = that clone, and go back to the app's main
checkout the same way right after the create, its edit, link and
attachments. Its binding check (above) failed → the user files it by hand
with that repository's label, and since it is then that repository's
ticket, its attachments and any edit go to the user too, with the draft. Its
spec goes to its own repository when the profile lists it (below).

**A refusal is not a to-do list.** The hook's remedies point at milestone
decisions, attach targets and `decide --attempt retry-<N>`. Follow none of
them. The one retry is running `decide` again, and only while no create for
this bug has been sent. Anything else, or a create that timed out, stops the
filing — the draft goes to the user, who checks Jira for the ticket first.

## The bug's spec in the repository

Every bug whose repository the profile lists under its spec repositories
gets its spec in that repository — the app's own for its bugs, a sibling's
(the backend, say) for the sibling's bugs, by the same steps:
`specs/frs/<KEY>.md`, plus its place in a milestone plan (§ Which milestone)
when the profile names a plan for that repository. The spec is
the toolkit's bug FR (`kind: bug`). A developer who fixes it through
`/implement` → `/tdd` or `/debug` (toolkit 3.8.0+) is asked for the test its
`Regression:` criterion names, red at its assertion on the code before the
fix. When that proof is missing, `/implement`'s final report lists the
criterion as unproved but does not stop, and no hook refuses a fix committed
without a test. So the cycle writes no test for a bug it files, and when it
later tests the fix, phase 3d checks that the test exists and is red on the
pre-fix ref. Where it goes follows the profile's "Spec PRs merge
themselves" for that repository:

- **Yes** — on a spec branch of its own, whose PR lands on the trunk as soon
  as it is opened: the repository's workflow marks it ready and merges it.
  Never mark it ready or merge it yourself — the workflow does, and an
  agent's merge is refused anyway. The developer cuts the fix branch from the
  trunk, the spec already there. A spec on the trunk turns the toolkit's
  active-ticket probe (#14) red there for everyone but the bug's developer
  until its ticket is Done: Backlog fails it, and so does In Progress for
  anyone but the assignee. That is accepted.
- **No** — on the fix branch, with a draft PR that the developer who takes
  the bug continues, so the spec lands with its fix. A spec PR of its own
  would wait there as a draft nobody reviews, and the fix branch would start
  without the spec. This PR is never merged as a spec PR: it is the bug's
  PR, the developer pushes the fix to it, and it merges once, with the fix,
  after review. Its body says so right under the ticket link, and it is
  assigned to the profile's spec PR assignee for that repository, when it
  names one.

A repository the profile does not list, or one the user cannot push to yet,
gets no spec — name the bug in the report instead. This step writes nothing
to Jira.

**Which milestone.** A bug found while testing a task (a story, a task, an
epic) joins that task's milestone: the `milestone:` value in the task's FR in
that repository (`specs/frs/<KEY>.md` or `specs/frs/archive/<KEY>.md`), never
`M<task number>` — `APP-15`'s may well be `M_APP_599`, and an `M15` there is
another feature's plan. The plan gets the bug's FR row and its task (step 3). A plan
already archived comes back: `git mv specs/plan/archive/<M>.md specs/plan/<M>.md`,
`status: active`, `archived_at: null`, no `ship_state: parked`, and a line at
the end of its **Dependency graph** that these bugs reopened it and it is
archived again once they close; while a `chore(specs): archive <M>` PR is
open, the Stop 2 draft says it must wait for these bugs. Only a bug with no
task in that repository — found on its own, or the task has no FR there —
gets a plan of its own, `M<N>` with `N` = the bug key's number (APP-579 →
M579).

The agent writes the spec files itself, not with
`/dev-process-toolkit:spec-write`: in a tracker mode spec-write mints a
milestone only as an Epic and refuses a typed `M<N>`, and its import builds
the spec from the system Description, which a bug leaves empty.

**Never leave the shell inside a worktree.** The Jira writes run from the
main checkout (above), a sibling's bug from its clone (§ Filing a bug); a
`cd` into a worktree that outlives its command makes the next Jira write
come from another checkout, which the hook refuses.
Address a worktree with `git -C <wt>`, a path argument, or a
`( cd <wt> && … )` subshell — with the path written out, never in a shell
variable: the commit hook places a commit by reading the command, and a
`$VAR` hides the target, so the commit is graded against the main checkout
and refused.

**Before Stop 1**, per listed repository: its clone exists where the profile
says (`git clone` it there once if not) and
`gh api repos/<owner>/<repo> --jq .permissions.push` answers `true`. Name the
repositories that fail in the Stop 1 round: their bugs get no spec. Where
the profile names a spec PR assignee, `gh api repos/<owner>/<repo>/assignees/<login>`
answers 204; otherwise `gh pr create --assignee` fails and opens no PR — name
it in the same round, and open that repository's PRs without an assignee.

1. **A worktree from the repository's trunk**, never the user's checkout:
   `git -C <clone> fetch origin`, then
   `git -C <clone> worktree add --detach <scratchpad>/wt-spec-<repo> origin/<trunk>`
   once per session. The bugs' branches come in step 6, after the "yes",
   when every key is known.
2. **The FR**, keys, heading form and section order of that repository's
   example spec in the profile, its prose not copied (the example may break
   the caps below), in the toolkit's bug FR shape:
   - frontmatter, in this order: `title: "<Summary>"` (double-quoted, inner
     `"` escaped as `\"`), `milestone: <M>` from § Which milestone (or
     `null` where the profile names no plan), `status: active`,
     `archived_at: null`, `tracker:` with `jira: <KEY>` on the next line
     indented two spaces, `created_at:` (now, ISO 8601), `kind: bug`,
     `changelog_category: Fixed`, `needs_technical_review: true`;
   - the example's title heading with this key and Summary, e.g.
     `# <KEY>: <Summary> {#<KEY>}`;
   - `## Summary`: 3–6 lines of plain prose about what the user sees — at
     most 80 words, no sentence over 20 words, no backticks, no file paths,
     no AC ids;
   - `## Requirement` with three subsections, as in the role fields:
     `### Steps to reproduce` (numbered, from a clean state), `### Expected`,
     `### Actual`;
   - `## Acceptance Criteria`: first
     `- AC-<KEY>.1: Regression: a test that <drives the condition in the steps> and asserts <the expected result> fails before the fix and passes after it.`,
     then one `- AC-<KEY>.<n>: …` line per expected behaviour from *how it
     should be*;
   - `## Technical Design` and `## Testing`: each the line
     `[needs technical review — run /spec-write <KEY> to complete]`, exactly —
     the toolkit's `needs_technical_review` probe wants it in both while the
     flag is `true`, and its bug-shape probe accepts it for the root cause.
     When the cycle found the cause (the file and the faulty assumption), add
     `### Root cause` with it under `## Technical Design`, beside the line;
   - `## Notes`, at most 60 words: the ticket, where and on which build it was
     reproduced, and `milestone_attach_skipped_adapter_limit` — the milestone
     is local only, by design.
3. **The plan**, only where the profile names one. The task's plan (§ Which
   milestone) gets the bug's row in its **FR list** table and, under
   **Tasks**, `- [ ] Fix <KEY> (AC-<KEY>.1 – .<n>) — <KEY>` with an indented
   `verify:` line (the regression test passes, and what to check on the
   stand) — every bug of the cycle in that one plan. A plan of the bug's own
   takes the example plan's shape: frontmatter `milestone: M<N>`,
   `status: active`, `archived_at: null`, `kickoff_branch: <fix branch>` —
   named by the repository's CLAUDE.md branch template with type `fix`; the
   developer cuts it where spec PRs merge themselves, and it is the spec's own
   branch elsewhere — `frozen_at: null`, `migration: none` and the `kind` the
   profile names; then `# Implementation Plan — M<N>`,
   `## M<N> — <Summary> {#M<N>}`, a one-sentence **Goal**, the **FR list**
   table with its one row, **Tasks** with a single
   `- [ ] Fix <KEY> (AC-<KEY>.1 – .<n>) — <KEY>`, the **Gate** line from that
   repository's CLAUDE.md and **Dependency graph**: standalone.
4. **Check the drafts.** Copy them into the worktree, then
   `bun run <skill>/scripts/spec_probes.ts <toolkit> <wt> '<keys regex>'`
   (e.g. `'APP-48[2-6]|M48[2-6]'`): the toolkit's spec probes, the bug-shape
   one included, rows for these keys only. Every one clean before the Stop 2
   draft; a row is fixed in the draft, never argued.
5. **The commit gate's receipt.** Invoke `/dev-process-toolkit:gate-check <wt>`
   and run its first command, the receipt
   (`bun run <toolkit>/adapters/_shared/src/gate_receipt.ts gate-check <wt>`),
   before anything else; at its ticket-binding question answer No — the gate
   then ends without reading or writing Jira, and the receipt the commit hook
   wants stays. Once per worktree.
6. **Branch, commit and push** on a fresh branch from the trunk:
   `git -C <wt> switch -c <branch> origin/<trunk>`, named by that
   repository's CLAUDE.md branch template — type `docs` where spec PRs merge
   themselves, `fix` elsewhere. Where spec PRs merge themselves, the bugs
   that share a plan share one branch named after the task
   (`docs/<task KEY>-<slug>`) and one commit
   `docs(<KEY>, <KEY>, …): Add the bugs' specs` — separate PRs would conflict
   on the plan; a bug
   with a plan of its own, and every bug on a fix branch, goes one at a time. The drafts copied in at step 4 carry
   over as untracked files; one drafted before its key existed gets the real
   key now, and the spec probes run once more. Never rename a branch once its
   PR is open: GitHub closes a pull request whose head branch is renamed.
   `git -C <wt> add` the bugs' spec files and the plan they changed or
   created, then `git -C <wt> commit` with the
   subject the profile names for that repository — a `docs` type, never
   spec-write's `chore(specs): write FR <KEY>`, which gate-check reads as a
   spec-write commit made without its gates. Where spec PRs merge themselves,
   that subject is also how the repository's workflow tells a bug's spec from
   a developer's: keep it exactly, and put nothing else on the branch, or the
   PR waits for a review. Then `git -C <wt> push -u origin <branch>`.
7. **The PR.** `/dev-process-toolkit:spec-review <wt>/specs/frs/<KEY>.md` once
   per worktree: the PR hook wants the skill run and its receipt in the
   repository the PR is for. In Jira mode it reads the ticket's ACs
   from the empty Description and stops — the bug's ACs live in the spec — so
   record its receipt with the command the skill itself runs,
   `bun run <toolkit>/adapters/_shared/src/gate_receipt.ts spec-review <wt>`,
   and go on. Then
   `( cd <wt> && gh pr create --draft --base <trunk> --head <branch> … )`:
   title the commit subject; body what the spec records, the bug key and that
   it was written from the reproduced bug — on a fix branch, also that the
   developer continues the fix on it, with
   `**Do not merge on its own** — the <KEY> fix lands on this branch.` as the
   line under the ticket link, and `--assignee <login>` from the profile's
   spec PR assignee; no future-work block, no reviewer
   unless the user names one. Where spec PRs merge themselves, wait for its
   `merge` check to finish, `gh pr checks <n> --watch` (right after the PR
   opens it may say there are no checks yet — run it again), then read
   `gh pr view <n> --json state,autoMergeRequest`. `MERGED` is done once
   its branch is gone: a merge by the workflow's token leaves the head branch
   despite the repository's delete-on-merge setting, so
   `git -C <wt> push origin --delete <branch>`. Two spec PRs opened seconds
   apart race: the second one's `merge` job fails with `Base branch was
   modified` (on a retry, `did not compute mergeability within a minute`) and
   the PR goes back to draft — `gh run rerun <run id> --failed` until it
   merges, and open the next PR only after the previous one's `merge`
   finished. Open with auto-merge on means the trunk's rules still want something (an open
   review thread, say), and it lands once they are met. Open without it goes
   into the report with the reason the check's log gives
   (`gh run view <run id> --log`; the run id is in the `merge` check's link,
   `gh pr checks <n> --json name,link`), a conflict with the trunk, say.
   Never merge it yourself.
8. **The ticket link.** The key in the branch, the commit subject and the PR
   title lets the Jira GitHub integration list the PR in the ticket's
   Development field (profile → Jira names it); the PR body opens with the
   ticket's link for the other direction. After the PRs are open, read that
   field for each ticket: a `pullrequest` entry means linked. Its summary is
   cached (`isStale`) and lags by minutes — read again later; still absent
   after that → draft a comment on the ticket with the PR's link, which goes
   through the ownership step and the user's "yes".

Steps 1–4 run before the Stop 2 draft, which shows the files of each spec
(with `<KEY>` where the key is not known yet) and their probe result, and,
where spec PRs merge themselves, says the spec lands on the trunk at once;
elsewhere it names the PR's assignee, since GitHub notifies that person.
The "yes" covers writing them with the real key filled in, the branch, the
commit, the push, the PR with its assignee, the spec landing on the trunk
where it merges itself, and the link check. Phase 6 removes every `wt-spec-<repo>` after the
last PR is open.

## Writing to an existing ticket

Under `enforce`, the hook lets a write through only on a ticket this checkout
owns: created in this session, bound by an FR file on the checkout's current
branch, or confirmed by the ownership command. Under `off` it checks nothing,
and the agent follows the same steps anyway. On the Atlassian MCP v2 the hook
(dev-process-toolkit 3.6.1) matches `createJiraIssue`, `editJiraIssue` and
`transitionJiraIssue` only: a comment (`addOrEditJiraIssueComment`), a link
and an attachment (both `executeWrite`) pass it unchecked even under
`enforce`, so for those the steps below are the only check. Before a comment,
an edit, a link or an attachment on any other ticket:

1. `getJiraIssue` with `fields: [summary, issuetype, labels, description, creator, project, status]`
   and `view: "full"` — the compact view drops `issuetype`, `creator` and
   `project`; `decide` needs `summary`, `issuetype` and `project` on every
   ticket, and `labels`, `description` and `creator` too in a shared
   project — and the answer's `data` object into `<scratchpad>/<KEY>.json`.
   An issue type that keeps its text in custom fields (a Bug type, often) comes back
   with no `description` key at all, and `decide` refuses: "required field
   `description` is missing". The field is empty, not unread — add
   `"description": null` to the saved object and run `decide` again.
2. `bun run <toolkit>/adapters/_shared/src/ticket_ownership.ts decide <checkout> <scratchpad>/<KEY>.json`
   prints the verdict:
   - `owned` → `… ticket_ownership.ts confirm <checkout> <KEY> <scratchpad>/<KEY>.json`;
   - `unowned` → AskUserQuestion whose question names the key, with the option
     `Adopt <KEY>`; on exactly that answer, `confirm … --adopt`;
   - `foreign-repo`, `foreign-project`, `container` → no write from here, an
     attachment included: the draft and the files go to the user. Any label
     other than the repo tag, a `milestone-` one or `needs-technical-review`
     makes a ticket another repo's.
3. Then the write.

A link needs one owned side only, as long as it carries no `comment`: a
plain `Relates` link from a bug created in this session goes through
whatever the story's labels; a comment on a link needs every side owned.

## Start of testing

The move of `jira.md` → Start of testing is off in a shared project unless
its profile records a path. With one, the move runs from the main checkout
after the checks of § Why the writes go through the toolkit passed and the
user kept the Override at Stop 1, and moves only a ticket the ownership
command (§ Writing to an existing ticket) already reports `owned` — never
one that would need the `Adopt` question, since the move asks nothing. A
refusal by the toolkit's hook stops the move for that ticket, as `jira.md`
says.
