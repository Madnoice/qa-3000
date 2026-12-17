# Release verdict — which defects block the release

The report opens with one verdict on the change under test. It is a
recommendation with its evidence; the release owner (PM) makes the call.

A blocker is a separate yes / no, not a priority and not a score: it never
changes a defect's priority (`reference/jira.md` → Priority), and no number of
small defects adds up to one. No weights — the four gates below, in order.

## The four gates

A defect blocks the release only when it passes **all four**, each with its
evidence — a run, as `SKILL.md` → Evidence: a run, not the code defines it:

1. **Reproduced** in phase 3c on the platform it is about — where, on which
   device and ref. A review candidate, a "by code" lead, a tool artefact or
   stand data never blocks.
2. **Brought by this release.** Production users do not have it today:
   not reproduced on the build production runs now — the last production
   release (the repo's release tags or branches; unclear → ask at Stop 1) —
   by the same steps on the same platform, while it reproduces on the ref
   under test; never test on production where the profile forbids it. The
   diff (`git log <last production tag>..<ref>`, `git blame`) only says which
   build to run first: an origin shown by code alone keeps the defect a
   possible blocker until that run.
   Already in production → not a blocker: filed as an ordinary bug; a
   `Highest` one goes to Decisions and access as a separate hotfix for the PM.
   A release that makes an existing defect worse (more users, a new path into
   it) counts as bringing it.
3. **Reaches production users** with the configuration production will have
   at release — shown by a run, not by reading which content or users would
   take the path ("no enabled widget sends it" is a run over those widgets, or
   it is a possible blocker):
   - behind a feature flag that stays off in production at release → blocks
     turning the flag on, not the release (a condition, below);
   - only on the stand's data (CMS content, a test account's state) → not a
     defect of the release; check the production data instead.
4. **Its level:**
   - `Highest` → blocks;
   - `High` on a money path or the core flow (profile → Jira), or a security
     and privacy `High` → blocks;
   - any other `High` → a condition: the PM decides, with the defect's reason
     in one line;
   - `Medium`, `Low`, `Lowest` → never block.

Then one exception: **fixable without an app release** — a Remote Config
value, CDN content, a backend change the app needs nothing for — the defect
does not block the build; it becomes a condition "release after <the fix>,
owner".

A gate you cannot answer is not a pass: a defect that would block but lacks
the evidence for one gate (its origin unknown, the flag's production value
unknown, only a device can confirm it) goes to the conditions as "possible
blocker — what is missing to decide, who checks it". It never sits in the
blockers on a guess, and it never disappears.

## The verdict

| Verdict | When |
|---|---|
| 🔴 **Do not release** | at least one blocker |
| 🟡 **Release with conditions** | no blockers, at least one condition: a possible blocker waiting for a check (Needs a human, a flag value, the defect's origin), a fix outside the app to make before release, a defect behind a flag ("release, keep the flag off"), a `High` for the PM to decide |
| 🟢 **Ready to release** | no blockers and no conditions; `Medium` and lower defects may remain — say how many |

A bug-fix cycle states one more line: whether the fix holds (§ Verification).
A fix that does not hold leaves production no worse, so it is not a blocker by
itself, but the bug does not move to its release status.

## In the report

`<KEY>.md` § Release verdict and the HTML verdict card, both right after the
header, before everything else (headings in the report language,
`reference/test-docs.md` → Report language):

- the verdict in one line, with the count of blockers and conditions;
- **Blockers** — a table: defect (id or key, one line of what the user sees) ·
  why it blocks (priority and path: `Highest — purchase, every iOS user`) ·
  new in this release — how proven (`not on release-2.52.0+… — Pixel 7,
  Android 15`) · reaches production (platforms, flag state, what ran) · why
  it cannot wait for the next release;
- **Conditions** — a table: condition · what would change the verdict · who
  (person or role);
- the defects that do not block are not repeated here: they stay in the
  defects by priority, and the verdict line says how many there are.

Each blocker's "why it blocks" is the same reason its priority carries in the
Stop 2 draft. The verdict is recomputed whenever a defect changes: a priority
changed at Stop 2, a human check returned, a delta closed a defect.
