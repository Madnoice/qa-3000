# Bug cycles — the two refs, the rollback, the regression test

A **bug** cycle — a Bug ticket, or a PR that fixes one — runs the whole cycle
as `SKILL.md` lays it out and adds three things: the two refs and the
rollback (phase 0), the bug slots of the tests audit (3a) and the regression
test (3d). A fix that lands in no repository — a third-party template,
Remote Config, CMS content — has neither ref: § A fix outside the repository.

## The two refs and the rollback (phase 0)

A bug needs two refs: the fix (the fix PR's merge commit, or the open PR's
head) and the pre-fix (that merge commit's first parent, or
`git merge-base origin/<base> <head>` for an open PR — not the base branch's
tip, which has moved on). The audit and phase 3d prove the regression test
against both.

**Rolling the fix back** means, in a worktree at the fix ref with nothing
uncommitted: for each non-test path in
`git diff --name-status --no-renames <pre-fix> <fix>` (a move then shows as
`D` + `A`, not `R`), `M`, `T` or `D` → `git checkout <pre-fix> -- <path>`,
`A` → `git rm -q <path>`; codegen again if those paths feed it.
`git reset --hard HEAD` brings the fix back.

## The audit's bug slots (3a)

Fill the brief's bug slots: the key, both refs, the symptom, the ticket's
steps and expected result, and where its spec lives (profile → spec
repositories). The audit then proves, bug case by bug case, whether the fix
ships a test that fails on the pre-fix ref (its § Regression test).

## Regression test (3d)

A bug counts as fixed only when an automated test fails on the pre-fix ref
and passes on the fix: the app behaving today proves the fix, the test is
what stops the bug from coming back — for every bug case (each AC of the
bug's spec, or each condition of its ticket, as the audit lists them), not
only the one the fix's test happens to drive. Take the verdicts from the
audit's § Regression test, one per bug case:

- **catches the bug** — name the test in § Verification; nothing to write.
- **missing**, **cannot fail** or **does not compile on pre-fix** — write a
  test for that bug case yourself, whatever its layer. Steps 1–5 run once per
  such bug case, in the same worktree; step 6 once, for all of them:
  1. A worktree `<scratchpad>/wt-regress` detached at the fix ref itself — not
     `origin/main`: later commits there would turn the rollback into something
     else — with the codegen profile → Repo and specs names. Created for the
     first bug case, reused for the rest.
  2. The lowest layer that reproduces it: unit when the failure is in a use
     case, repository or cubit; widget when the user sees it on one screen; e2e
     only when only the journey shows it (profile → E2E layer rule, the app's
     e2e skill or runner). Follow the conventions of the test files next to it.
  3. Drive the condition the ticket names — the 404, the null, the throw, the
     order — and assert what the user loses: the screen it stays on, the
     navigation that never happens, the wrong value. Not that the fix's new code
     ran.
  4. Use only API that exists on both refs, so the test compiles on the pre-fix
     code.
  5. Commit the test locally, then prove it: green as is; roll the fix back
     (above) and run it — red, failing the way the bug looks, at the
     assertion that encodes the bug (a finder timeout or a compile error
     before it is not red: the test is wrong); `git reset --hard HEAD`.
     Green on the rolled-back code too → it catches nothing; rewrite it.
  6. Move them onto the branch the PR will come from: `git switch -c
     test/<KEY>-regression origin/main` (or the app's CLAUDE.md branch
     template), `git cherry-pick` every test commit, run the touched test
     files and the analyzer there — green on today's main. The push and the
     draft PR wait for Stop 2 (`SKILL.md` → Phase 5 → Autotests).

§ Verification gets one row per bug case: the test (`file:line`), red on
`<pre-fix>` with its first error line, green on `<fix>`, and whether this
cycle wrote it.

## A fix outside the repository

Some fixes land in no repository at all: a third-party template (a consent
banner's custom CSS in the vendor's console), Remote Config, CMS content,
another team's backend configuration. Then there is no fix ref, no pre-fix ref and
no rollback, and no test in the app's repo can fail on the old state — so the
steps above do not apply. Instead:

- **Phase 0.** Record the published state you test and, when you can still
  get it, the state before: a config export, a version or publish date, the
  hash and length of the changed value (for a consent banner, the custom
  CSS of each of its rules — profile → Stand says where to read it). Save it in the
  scratchpad: it is the only "pre-fix" there will be.
- **3a.** The audit's bug slots say "no ref — config fix"; the audit maps the
  bug cases and reports that no test in the repo covers the config.
- **The live run is the verification.** Every bug case is re-checked on the
  published config, in both views, on two instances of each case (another
  geo, another locale, another account — `reference/delta.md`), plus a
  regression pass over the variants the fix did not target: a config fix for
  one variant can break another, as a CSS fix written for one banner rule
  may apply to every rule.
- **3d — the guard is a check against the published config, not a unit
  test.** It runs where the config changes: nightly, or by hand before the
  config is published to production — never in the PR gate, since it
  depends on a third party and on changes no PR carries. Its defect check
  feeds it the pre-fix state recorded in phase 0, through a mock or a route
  (`reference/live-web.md` → Conditions), and it must go red at the assertion
  that encodes the bug. This cycle does not write it: it stands in the
  **Autotests** block as proposed (`reference/test-docs.md`) and goes to
  Stop 2 as an autotest task in the app's tracker, with that defect check
  named.

§ Verification then gets one row per bug case: "no repo test — config fix",
the run that proves the fix (`run: <platform> · <stand> · <config state>`),
and the proposed guard.
