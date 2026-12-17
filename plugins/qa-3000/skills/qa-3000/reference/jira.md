# Filing bugs in Jira

The host, cloud id, project, bug fields and components are in profile → Jira.
Below, `<host>`, `<PROJECT>` and the field roles stand for them: three in
every profile, plus *additional details* when the profile maps it.

When profile → Jira has the **Overrides:** line that turns on the
dev-process-toolkit module (a Jira project shared between repositories and
guarded by that toolkit's hooks), `jira-dev-process-toolkit.md` decides who
creates a bug and how every write goes; the shape, the priority and the
attachments below still apply.

Jira is written through the Atlassian MCP v2 (`https://mcp.atlassian.com/v2/mcp`).
It has no ADF: descriptions, comments and rich-text fields are read and
written as markdown or HTML, and anything with links, line-by-line lists or
tables goes as HTML (`contentFormat: "html"`, `responseContentFormat: "html"`).
An operation missing from the tool list (an issue link, the transitions, the
field metadata) runs through `executeRead` / `executeWrite` by the name
`discover` returns. Every answer comes wrapped in `{"data": …}`, and a read
returns a compact view unless it asks for `view: "full"`. The compact view
drops fields, and nothing says so: `getJiraIssue` has been seen to lose
`issuetype`, `creator`, `project` and `issuelinks` (it kept `attachment`), and
`searchJiraIssuesUsingJql` to lose `project` and `status.statusCategory.key`;
custom fields come back only when named by id. A read that relies on one
of those asks for `view: "full"` — the re-read after filing below, and the
reads of the dev-process-toolkit module.

## The shape of one bug

| Field | Value |
|---|---|
| Issue type | the profile's bug type (usually `Bug`) |
| Summary | `[FE]` / `[BE]` + area + the defect in one line: `[FE] Library: the header shows "0 items" when loading fails` |
| Priority | what a real user loses and what it costs the business — § Priority below |
| Components | by the profile's rule; unclear ownership: ask at Stop 2 |
| *what's wrong* | 1–3 sentences: what the user sees (for analytics: what is sent), then the cause with a source file reference |
| *how it should be* | 1–2 sentences |
| *steps* | The steps you replayed in phase 3c, unchanged, **in English on every line**: precondition paragraph (account, build, platform, any forced condition, `Reproduced on web, stage, main @ <sha>.` or `Reproduced by <person> on <device>.`), ordered list of steps, `Actual: … (screenshot 2)` or `Actual: … (video)` — for analytics the payload itself — and `Expected: …` |
| *additional details* | Only when the profile maps this role: the cause with file references, the console / logcat lines as text, related tickets. Then *what's wrong* keeps to what the user sees and leaves the cause here |
| Link | `Relates` → the story it was found under |
| Attachments | **Required when the defect is visible**, from the 3c replay, in the medium its video test picked (SKILL.md 3c step 2, the `Capture:` line). Video → **one video instead of screenshots**: the replay as H.264 `.mp4` (`live-web.md` → Video), named `video-<what-it-shows>.mp4` and cited in Actual as "(video)" (two views: "(video, desktop)", "(video, mobile)"), plus a screenshot only of what the video does not show. Screenshots → what the user sees; a pair when one condition splits two states (before / after, normal / large text); an error symptom → the console lines as an image. A person's photo or video goes first. **Not needed** when the evidence is a payload (an analytics event, a response body) — it goes into Steps verbatim; log lines go as text into *additional details* (else Steps) and, from web, also as the console image. Rename to what they show (`1-offline-fresh.jpg`, `2-offline-expired-error.jpg`) and refer to them from Steps as "(screenshot 1)" |

Everything in English, compact — no "Impact" / "Scenarios" / "Artifacts"
sections. The steps are English **including the UI labels**: a label is quoted
exactly as the app shows it, then its English meaning in parentheses. Wrong:
`Home → "Einstellungen" → "Konto löschen" → "Abbrechen"`. Right:
`Home → tap "Einstellungen" (Settings) → tap "Konto löschen" (Delete account) → tap "Abbrechen" (Cancel)`.
Before the write, read the steps once for any word that is not English and
translate it. When the profile maps the roles to custom fields, those are
rich-text fields written as HTML, and the system Description stays empty;
when it maps them to sections of the Description, write one HTML body with a
heading per role.

Keep the fields dense — the condition, `:`, the cause; facts chained with
`;` — and never run them through a prose humanizer: unpacked into full
sentences they read worse. A design mismatch with several items: *what's
wrong* is a bullet list of the concrete differences, *how it should be* one
line (`Match the Figma design: <link>`).

## Priority

Priority is what a real user loses and what that costs the business — not
how wrong the code is, how hard the bug was to find, or how many layers it
touches. A real user is someone on production, on an ordinary device and
network, using the app as it is meant to be used.

**First: can a real user notice it, now or later?** When only a tool shows
the defect and nothing follows from it for the user, it is `Low` or
`Lowest` — always, whatever it breaks in the code:

- analytics off the money paths: an event missing, doubled or misnamed, a
  wrong property;
- a console or logcat error, a non-fatal in the crash reporter;
- an extra or slow request the screen does not show;
- a fallback, cache or retry that is wrong while the screen stays right and
  nothing is lost;
- a debug or QA-only surface production cannot reach.

`Low` when it skews a number the business decides on (the registration
funnel, activation, retention); `Lowest` otherwise.

Three kinds of quiet defect are not capped — they take the priority of what
they cost:

- **Harm that shows later** — rate it as the visible defect it turns into,
  reach rule included: a purchase request sent twice (a double charge),
  progress kept only in the cache (gone on another device), a payment SDK
  that fails to start (the next purchase is not granted), a missing paywall
  fallback (an empty paywall while the provider is down).
- **Money data** — purchase, paywall and attribution events missing or
  wrong: `Medium`; `High` when they stop for every user, since ad spend and
  pricing are decided on them.
- **Security and privacy** — a token, a password or another person's data
  in a log, an analytics payload or a response; a debug surface on
  production that exposes data or switches the backend: `High`; `Highest`
  when it opens someone else's account or payment.

**A defect the user sees** takes its priority from the path it is on.
Profile → Jira names the app's money paths (paywall, purchase, restore,
sign-up, sign-in, anything bought) and its core flow (what people open the
app for); a profile without them: ask at Stop 1 and add them to it.

| Priority | In normal use |
|---|---|
| `Highest` | Money or the core flow stops: no purchase, a purchase not granted, no sign-up or sign-in, a crash or a hang at launch or in the core flow, lost progress |
| `High` | A money or core path is broken or misleading, with no way around it: a paywall link that does nothing, a wrong price or trial length, a funnel the user cannot get back to, a whole screen or the app in the wrong language |
| `Medium` | Visible and in the way, but with a way around it, or off the money and core paths |
| `Low` | Visible but minor, off the money paths: copy, a single untranslated string, a layout that stays usable |
| `Lowest` | Cosmetics: spacing, alignment, an icon a few pixels off |

Then reach, at every level: one level down when the defect needs a rare
real condition (a backend outage, a lost network where the feature does not
promise to work offline, one old OS version); `Low` at most when only a
response the backend never sends shows it (a malformed body, an empty
`200`).

A reach that lowers it — only some content, users, locales or devices take the
path — is shown by a run over them (`SKILL.md` → Evidence: a run, not the
code); read from the code, it lowers nothing.

Not a reason to raise it: a regression, a charter's severity, a
review candidate's `High`, the story's own priority. The Stop 2 draft gives
every priority its reason in a few words — `Low — invisible: analytics
only`, `High — paywall, every iOS user`.

Whether a defect blocks the release is a separate call
(`reference/release-verdict.md`): a regression decides the blocker, never
the priority.

## Create → fill → link

**With the Atlassian MCP:** `createJiraIssue` (`projectKey: <PROJECT>`,
`issueType`, `summary`, `priority`, `labels`, `additional_fields: {components: [{name}]}`)
→ `editJiraIssue` with `contentFormat: "html"` and one HTML body per role in
the profile's fields → `executeWrite` `createJiraIssueLink` (`linkType: Relates`,
`inwardIssue: <new>`, `outwardIssue: <story>`). Then read the role fields back
with `responseContentFormat: "html"`: a field that shows its tags as text
(`&lt;p&gt;`) took the HTML literally. Stop there — another write would be the
same call that just failed. Tell the user the key and the field, which is
theirs to fix in Jira, and make no further write to that field.

**Without it** (never with the dev-process-toolkit module on): REST from a Jira tab that is already logged in (chrome-devtools
`evaluate_script`, same origin, cookie auth). Two calls, because
`evaluate_script` rejects long functions and anything with backticks or an
`await` inside an expression ("missing ) after argument list"):

```js
// call 1 — build the payloads on window (⟦…⟧ marks inline code)
() => {
  window.__jira = { project: '<PROJECT>', type: '<bug type>',
    what: '<whats-wrong field>', how: '<how-it-should-be field>', steps: '<steps field>',
    more: null };  // profile → Jira; more = the additional-details field, or null
  const txt = s => s.split(/(⟦[^⟧]+⟧)/).filter(Boolean).map(p => p.startsWith('⟦')
    ? { type: 'text', text: p.slice(1, -1), marks: [{ type: 'code' }] } : { type: 'text', text: p });
  const P = s => ({ type: 'paragraph', content: txt(s) });
  const OL = items => ({ type: 'orderedList', content: items.map(i => ({ type: 'listItem', content: [P(i)] })) });
  const doc = (...c) => ({ type: 'doc', version: 1, content: c });
  window.__bugs = [{   // example shape — values are illustrative
    link: '<STORY>', priority: 'Low', components: ['<component>'],
    summary: '[FE] Library: the header shows "0 items" when loading fails',
    w: doc(P('When a list fails to load, its header still renders "0 items" above the error text (⟦library_header.dart⟧).')),
    h: doc(P('On a load error the counts line is hidden.')),
    s: doc(P('Precondition: account with access to the library. Reproduced on web, stage, main @ <sha>.'),
           OL(['Open the library → a list: the header shows its count (screenshot 1).', 'Go back and cut the network.', 'Open a list not opened in this session.']),
           P('Actual: "0 items" above the error (screenshot 2).'), P('Expected: only the name and the error.')),
    d: null,   // with J.more: doc(P('Cause: …'), P('Related: …'))
  }];
  return window.__bugs.length;
}
```

```js
// call 2 — create, fill, link; returns the new keys
async () => {
  const J = window.__jira;
  const H = { 'Content-Type': 'application/json', 'Accept': 'application/json', 'X-Atlassian-Token': 'no-check' };
  const out = [];
  for (const b of window.__bugs) {
    if (!b.key) {
      const create = { fields: { project: { key: J.project }, issuetype: { name: J.type }, summary: b.summary,
        priority: { name: b.priority }, components: b.components.map(n => ({ name: n })) } };
      const r1 = await fetch('/rest/api/3/issue', { method: 'POST', headers: H, body: JSON.stringify(create) });
      const j1 = await r1.json();
      if (!j1.key) { out.push({ error: r1.status, body: j1 }); return out; }
      b.key = j1.key;
    }
    if (b.editStatus !== 204) {
      const edit = { fields: { [J.what]: b.w, [J.how]: b.h, [J.steps]: b.s } };
      if (J.more) edit.fields[J.more] = b.d;
      const r2 = await fetch('/rest/api/3/issue/' + b.key, { method: 'PUT', headers: H, body: JSON.stringify(edit) });
      b.editStatus = r2.status; b.editBody = r2.status === 204 ? null : await r2.text();
    }
    if (b.linkStatus !== 201) {
      const link = { type: { name: 'Relates' }, inwardIssue: { key: b.key }, outwardIssue: { key: b.link } };
      const r3 = await fetch('/rest/api/3/issueLink', { method: 'POST', headers: H, body: JSON.stringify(link) });
      b.linkStatus = r3.status; b.linkBody = r3.status === 201 ? null : await r3.text();
    }
    out.push({ key: b.key, edit: b.editStatus, link: b.linkStatus, editBody: b.editBody, linkBody: b.linkBody });
  }
  return out;
}
```

`edit` must be `204` and `link` `201`; anything else — read its body, fix the
cause, run call 2 again: each bug remembers its key and the steps that
succeeded, so a rerun creates nothing twice and repeats only the step that
failed. When the profile puts the roles into the Description instead, send
one `description` doc in `edit`.

## Start of testing

Phase 0 step 5 moves each ticket the cycle tests out of the profile's
ready-for-testing status into its testing status, without a Stop 2 draft —
only in a cycle with a live run, only when the profile gives a path, and
not when a Stop 1 answer said "don't move". For each ticket, one at a time:

1. Read its status (`getJiraIssue`, `fields: [status, issuetype, project]`,
   `view: "full"`). Not the path's first status → no move; the status goes
   into § Impact.
2. Read the transitions the current status offers (`executeRead`
   `listJiraIssueTransitions`; the ids depend on the status, so never reuse
   one from another ticket or an earlier run). Take the transition whose
   target is the next status on the profile's path — by its target status,
   not by its name. A transition that skips ahead (straight to the post-QA
   status) or leaves the path (`Closed`, `Done`) is never taken here.
3. `transitionJiraIssue` with that `transitionId` and no fields. Repeat 2–3
   until the ticket stands in the testing status, then re-read the status.
4. Note the move for § Impact's ticket breakdown (phase 1 writes it):
   `APP-1234: Ready for Testing → Testing (phase 0, 14:05)`.

No transition to the next status, a screen that asks for fields, or a
refusal (a hook, a permission) → stop for that ticket, no
workaround, no retry loop: one line in § Impact with the reason and the
status it stays in, and the cycle goes on — the tester moves it by hand.
With the dev-process-toolkit module on, the move runs only as
`jira-dev-process-toolkit.md` → Start of testing says. Cleanup never
reverts a move, and the move is not a verdict: the post-QA status stays a Stop 2 write, only when
asked.

## Checklist comment

The cycle's results on the story, when the user asks for them. One form,
whatever the story:

```text
Checked on web (stage, build 413) and iOS (stage debug build), account qa.user@example.com:

✅ CL-01 Password login on web: the login request carries the header, the preflight passes, Home opens
✅ CL-02 The profile request carries the header
❌ CL-03 Logout on iOS: the next login still sends the old token → APP-612
✅ CL-04 Control before the fix (build 410): the original bug reproduces

Found out of scope: APP-534 — the Version row on Profile keeps the previous language after a language switch.
```

- **Header** — one line: platform, stand, build; the account without its
  password.
- **A check** — one line: `✅` passed, or `❌` the defect reproduces and the
  line ends with `→ <bug key>`; then `CL-NN`, counted from `CL-01` in the
  comment's own order (not the report's numbering), the check and what was
  observed.
- **Only what was checked on the app** — an item checked in part goes in as
  the part that was checked. Out: "not checked", "remaining" or N/A lines;
  unit, widget and static checks (CI's job); a bold heading, an
  `Environment:` block, a `- [x]` list (Jira escapes it into a literal `[x]`).
- **No rollout notes and no checker** — "not deployed yet", "the stand
  serves build N" go to the chat; who checked and how ("checked by hand —
  <who>") stays in `docs/qa/<KEY>.md`.
- **A replay of a filed bug** (a recheck, "not a regression" on the pre-fix
  build) is text only: the bug's attachments went on once, at filing.
- **Found out of scope** — one closing line per finding outside the task,
  unless the user said to ignore them.

Post it with `addOrEditJiraIssueComment`, `contentFormat: "html"`, so keys
and URLs become links and every check keeps its own line. The header, the
checks and the out-of-scope lines are three `<p>`; lines inside one are split
by `<br>`; a key is `<a href="https://<host>/browse/<KEY>">KEY</a>`, a URL the
same with its own `href`. The call echoes the body as HTML: check that every
key sits in an `<a href>` and every check is its own line. A posted comment
is fixed by the same call with its `commentId`; that replaces the whole body,
so send all of it.

Screenshots the checks cite go below the checks, in one table: a header row
of captions (`1. EU, 390×844, mobile`, …) and one row of images, so the
comment stays one screen tall instead of a column of full-size images. Each
cell holds one media node built from the upload's `fileId` and collection
(§ Attachments, inline) —
`<td><figure data-type="media-single" data-layout="center" data-width="100" data-width-type="percentage"><div data-type="media" data-media-type="file" data-id="<fileId>" data-collection="<collection>" data-alt="<file name>"></div></figure></td>`.
Only a screenshot a line of the comment cites goes in: when a check leaves
the comment, its screenshot leaves with it.

## Attachments

Through the Atlassian MCP, one file per call and two phases; the bytes go
from disk, never as base64 through the context:

1. Copy each file under the name it should have in Jira — the attachment
   takes the file's own name: `<scratchpad>/upload/<KEY>/1-list-online-count.jpg`.
   A photo from the user's phone (`images/N.jpg`, often 6–8 MB) goes through
   `sips -Z 2400 -s formatOptions 80` on the way.
2. `executeWrite` `uploadAttachmentToJiraIssue` with `issueIdOrKey` and the
   absolute `filePath` → an `uploadCommand`. Run it in Bash exactly as
   returned, right away: it carries a token that lives about 20 minutes —
   expired, call phase 1 again. Never copy the command into a report, a
   draft or a file. It answers HTTP 201 with JSON; `data.id` is the `fileId`.
3. The same operation with `issueIdOrKey` and that `fileId` → the response
   carries the `attachmentId`; the file is on the ticket.

Phase 1 also offers to embed the file inline in a body (`inlineFileId` on
`editJiraIssue` / `addOrEditJiraIssueComment`) instead of phase 3. Do one or
the other, never both: inline embedding attaches the file itself, so the
pair leaves a duplicate. Bugs here take phase 3 — the steps cite attachments
by name; a checklist comment takes inline media. `inlineFileId` takes an
array but appends every file at the end; for a place of your choosing (a
table, a caption) put the media node in the HTML body yourself.

The MCP cannot delete an attachment, with one exception. A file attached in
phase 3 stays until the user removes it in Jira. A file embedded inline
belongs to the body that holds it: edit that body without its media node,
and Jira drops the attachment from the ticket — removing 11 of 15
screenshots from a comment has been seen to remove those 11 files. That is how a wrong inline file is taken back, and why an edit
must keep every media node that should stay.

One file after another, in the order the steps cite them (screenshot 1, 2, …,
then the video). Then re-read the issue (`getJiraIssue` with
`fields: [attachment, issuelinks, <what's wrong field>[, <additional details field>]]`
and `view: "full"` — the compact view drops `issuelinks`, and a link that is
there would read as missing) and confirm the attachment names, the link and
the filled fields before reporting the key to the user. A visible defect with an empty `attachment`
list is not done — upload before reporting it.

An upload command that fails, or an MCP without `uploadAttachmentToJiraIssue`
→ re-read the ticket's `attachment` first and take into the fallback below only
the files that are not on it yet: a file already attached would land twice,
and the MCP cannot delete the copy. No chrome-devtools browser with a Jira login either →
hand the user the files to attach in the same order, with their absolute
paths; the report says "attachments pending" until they are on the ticket.

### Fallback: a file input in a logged-in Jira tab

Upload from disk through a file input instead of pushing base64 through
`evaluate_script`:

1. chrome-devtools `new_page` → `https://<host>/robots.txt`
   (same origin as Jira, so the session cookie applies; the page is tiny, so its
   snapshot is two lines).
2. `evaluate_script`:
   `() => { document.body.innerHTML = '<input type="file" id="up" multiple aria-label="upload">'; return true; }`
3. `take_snapshot` → the `button "upload"` uid → `upload_file` with that uid and
   `filePaths: [...]` (an array, even for one file).
4. `evaluate_script`:

```js
async () => {
  const plan = [                                        // key, local name, name in Jira
    ['<KEY>', '31-list-online.jpg', '1-list-online-count.jpg'],
    ['<KEY>', '32-list-offline-error.jpg', '2-list-offline-error-0-items.jpg'],
  ];
  const byName = {};
  for (const f of document.getElementById('up').files) byName[f.name] = f;
  const out = [];
  for (const [key, src, name] of plan) {
    const fd = new FormData();
    fd.append('file', new File([byName[src]], name, { type: byName[src].type }));
    const r = await fetch('/rest/api/3/issue/' + key + '/attachments',
      { method: 'POST', headers: { 'X-Atlassian-Token': 'no-check' }, body: fd });
    out.push({ key, name, status: r.status });
  }
  return out;
}
```

Every status must be `200`. Whatever they are, `close_page` the `robots.txt`
page, then re-read the issue as above. The `plan`
renames on upload, so here the local files keep their names; a phone photo
still goes through `sips` first.

When the permission check refuses the `robots.txt` page or its snapshot (auto
mode has called it an exfiltration), `close_page` it and hand the files and
the key to the user.
