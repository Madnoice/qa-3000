# Backlog report template

The report is one file, `docs/qa/backlog-<YYYY-MM-DD>.md` in the app repo, in
the report language (English by default; the fixed words below are English —
another language translates each heading and fixed word the same way and
keeps the symbols). It is read top to bottom by someone with a minute: what to
decide, then the table, then — only if they open it — a card.

Rebuild the whole file when the pass moves on (a second batch, Jira writes,
a ticket closed meanwhile); never append "what changed" sections. Keep the
previous version as a copy in the scratchpad.

## Skeleton

````markdown
# <PROJECT> bug backlog — refresh <YYYY-MM-DD>–<YYYY-MM-DD>

<N> <PROJECT> bugs in <status> on <YYYY-MM-DD> re-checked<, updated in Jira on YYYY-MM-DD>.
Where I checked: <web stand + build>; <devices + builds>; <prod telemetry used>.
Screenshots and logs — `docs/qa/shots/backlog-<date>/` (<n> files)<, archive `<path>.zip` when the user asked for one>.

## In short

**Result:** 🟥 reproduces — n · 🟨 partly — n · 🟩 does not reproduce — n · 🟧 code only — n · ⬜ not checked — n · 🟦 closed / obsolete — n.

**Done in Jira:** ✅ description extended in n · 💬 comment in n · 📎 attachments in n (m files) · ⬆️⬇️ priority changed in n · 🔗 links … · 🔒 closed ….
(Before the writes: **Proposed for Jira:** the same line as a proposal.)

**For you to decide:**

- <emoji> [KEY](https://<host>/browse/KEY) — what is open and what answers it.

## All bugs by priority

<legend — one line each for priority, verdict and "Done">

| Ticket | Gist | Priority | Verdict | Where checked | Done in Jira <YYYY-MM-DD> |
|---|---|---|---|---|---|
| [KEY](url)< · status if not the selection status> | <one-liner> | 🟡 Medium → **🟠 High** | 🟥 reproduces | web, both views | ✅ description · ⬆️ priority |

## Ticket cards

### <Area>

<details>
<summary><b>KEY</b> — <gist> · <i><verdict></i> · <"done" marks></summary>

Jira: <status> · <old> → <new> | <prio> (unchanged). Verdict: **<verdict>**.
**Done in Jira <YYYY-MM-DD>:** <marks>

- **In the ticket:** what the ticket claims (steps, platform, numbers, expected).
- **Checked:** build, view or device, forced condition, control (or "no control").
- **Saw:** the result, with numbers and payloads where they exist.
- **Mismatch:** each claim of the ticket that no longer matches; "matches" when none.
- **Screenshots and videos:** file names; after the uploads — "📎 in Jira: <names>".

</details>

---

## Appendices

<details>
<summary><b>Why the priorities changed</b></summary>
… one line per change, grouped "Raise / Keep / Lower / Close or decide" …
</details>

<details>
<summary><b>Telemetry data</b> — <source, window></summary>
… tables from the crash, error or analytics tool that a card refers to …
</details>

<details>
<summary><b>Test data and side effects</b></summary>
… test users (email only), records created on prod, device state left …
</details>
````

## Fixed symbols

| Column | Symbols |
|---|---|
| Priority | 🔴 Highest · 🟠 High · 🟡 Medium · 🔵 Low · ⚪ Lowest; changed → `🟡 Medium → **🟠 High**` |
| Verdict | 🟥 reproduces · 🟨 partly · 🟩 does not reproduce · 🟧 code only · ⬜ not checked · 🟦 closed / obsolete |
| Done | ✅ description · 💬 comment · 📎 attachments · ⬆️ / ⬇️ / ➖ priority · 🔗 link · 🔒 closed · ⏸️ not checked · ❓ waiting for an answer |
| To decide | ❓ steps needed · 📊 analytics · 🎨 design · 🧭 product decision · 🔑 access needed · 💬 did not reach Jira |

## Rules

- Sort the table by the **new** priority, then by key; closed tickets last.
- `<summary>` is HTML: inline code inside it is `<code>…</code>`, not backticks.
- A ticket link is the full Jira URL; a file link is relative to the repo root.
- Numbers from telemetry carry their window and version ("219 events in 30 days, the last on 2026-11-03").
- One card per ticket, even for "matches" — the card is where the evidence lives.
