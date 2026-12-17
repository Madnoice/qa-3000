# Delta — a cycle that continues an earlier one

Phase 0 step 2 found a prior cycle for the key: run a delta, not a new cycle.

- A ticket that came back to the profile's ready-for-testing status after a
  fix is taken into testing again (SKILL.md phase 0 step 5).
- Same key, same files, same Artifact URL — read it first; if you cannot
  edit it, publish a new page that links the old one.
- Re-run what is not ✅ plus whatever the diff since the last tested ref
  touches; create the missing format parts; mark new checklist items
  "(delta)" (its translation in another report language,
  `reference/test-docs.md` → Report language).
- Reproduce the filed bugs again on the new ref: still there → a text
  comment draft, the ticket keeps the attachments it was filed with; gone →
  say so.
- A fixed bug is rechecked twice: on the original case and on one more
  instance with the same trait (a second category whose ids differ, another
  locale, another account type) — a fix can hold for the one case it was
  tested on.
- A flow that runs once per user (a celebration, a first purchase,
  onboarding) is rechecked with a new account: the old one cannot cross that
  line again.
- A gated feature also gets its negative rechecked on the new ref — a user
  without the entitlement, taken past the point the fix touched (e.g. to 100%
  of a category), sees nothing and sends no request for it.
- Accounts you provisioned earlier or handed to someone may have been used
  since: read each one's state from its own session (progress, entitlement)
  before using it.
- A defect the delta closes is closed everywhere the report still shows it —
  the release verdict, the summary tiles, the walked path, decisions, Needs a human, open
  questions — not only on its own line; the report then says what works now,
  and the old failure stays as one line of history.
- Recompute the release verdict on the new ref (`reference/release-verdict.md`):
  a blocker fixed, a condition resolved by a human check or a flag decision,
  a new defect — the verdict line changes with them.
