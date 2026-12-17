# Navigation — map, tap by text, metrics

An app's navigation map lives in the app's repo, `.claude/qa-3000/nav/`, a folder: `00-map.md` (how
to drive the app, the settings, the journey), one file per journey stage (`NN-<stage>.md`: the stage's
screens and the routes that end in them) and `dead-ends.md`. Start one by copying
`<skill>/templates/nav/`. It is a graph: **screens** are nodes and **routes** are edges — each route
names the screen it starts on (`from:`), the one it reaches (`to:`) and the screens it passes
(`via:`). A map in the old layout is one `.claude/qa-3000/nav.md`, a plain list of routes. An app's
other nav files sit beside the map as `.claude/qa-3000/nav-<name>.md` and are read with it — e.g.
`nav-e2e.md` with what the app's e2e suite knows that is not a route (the overlays and how the suite
clears them, the test personas).

## The gate: every agent reads the whole map before it navigates

The plugin's hook (`hooks/hooks.json` → `scripts/nav_map_hook.sh` → `scripts/navlog.py`) refuses an
agent's first navigation action in the app — a browser click, navigation or typing on a host the map
lists, a page script that clicks, `flutter_driver`, `drive.dart`, iOS simulator control,
`adb input` / `am start`, `tap_text_*` — until that agent has read every file of
`scripts/nav_graph.py read-set` in full with Read: the map, the app's other nav files and the app
repo's `docs/qa/nav/pending.md`. Reading the app (a screenshot, a UI dump, the page text), opening an
empty tab or resizing the window is not gated. A read counts when its response holds the whole file
— a part does not, and neither does Read's "file unchanged" answer: read that file again with offset
1 and a limit above its length. The refusal lists the files still unread; read them and repeat the
action. It holds for the main session and for each subagent on its own, and after a compaction the
main agent reads the map again (the compaction takes it out of its context).

Each browser tab is judged by its own URL: the hook remembers which tab shows what, from the URLs
the agent opens and from the page lists the browser tools return, and a click goes to the tab it
names or to the selected one. A tab outside the map's `hosts` (a Jira page, a local file) is not
gated; a tab whose URL the hook does not know (after back or forward) is. A URL typed without a
scheme counts as `https://`, and a host in `hosts` covers its subdomains; `localhost` there makes a
local build the app.

The gate is there because nothing else gets the map to the agent: a hook can put at most 10 000
characters into the context — longer text becomes a file path and a 2 000-character preview the
agent is not asked to read — and a PreToolUse hook's context arrives after the call it rode on.

The hook also logs every navigation action it lets through to `docs/qa/nav/nav-log.jsonl` in the
app repo's main checkout, where the helpers below log too, also from a worktree. A repo with no
map: the hook does nothing.

## Before you navigate

1. With the map read, find the screen's route. Helpers when the map is big:
   `scripts/nav_graph.py path <screen-id> [--from <screen-id>] [--platform web|android|ios]` — the
   chain of routes from the map's start (`home`, signed in; `--from sign-in` or `--from onboarding`
   when logged out), every entry included; a hop marked "only seen in code" is a transition the app
   makes with no walked route on it yet, the label is yours to find. `nav_graph.py show <id>` prints
   one entry (a screen with its routes in and out), `show dead-ends` the table, `find <text>` every
   entry and dead end that mentions a word.
   A route fits → `scripts/nav_mark.sh start <target> <NAV-id>`; none → `scripts/nav_mark.sh start
   <target> search`.
2. Walk the steps by **visible label**, not by screenshot coordinates:
   - **Android** — `scripts/tap_text_android.sh "<label>" [serial]` (uiautomator; `--list` prints
     the labels with their centres; exit 2 = not found or not tapped, it prints why and what is
     visible; 4 = the UI dump or the tap failed). On a physical device only when the user said
     you may drive it and profile → Stand does not forbid it (some teams' profiles do); otherwise
     give them the same steps.
   - **iOS simulator** — `scripts/tap_text_ios.sh "<label>" [udid]` (needs AXe:
     `brew install cameroncooke/axe/axe`). It scans the screen with `axe describe-ui --point`
     because the full `describe-ui` fails on Xcode 27 / DeviceHub, so a tap takes ~10 s — and
     several times that when the 60 pt pass does not settle the label and a 30 pt pass runs.
   - **Web (Flutter canvas)** — switch semantics on with the click at the centre of
     `flt-semantics-placeholder` (`reference/live-web.md` → Driving), then `take_snapshot` →
     `click <uid>` of the label; a sheet or a dialog missing from the snapshot shows in a `verbose`
     one.
   The two native helpers tap the whole label first, else the one single-line label that contains
   the query (`scripts/tap_match.py`). A query found only inside a merged label
   (`Topic | Finance | Change`) is not tapped — that node's centre is another element; pass the
   whole label to tap the card itself.
   Screenshots are evidence and the fallback for screens without labels (a game WebView), not the
   way to find a button.
3. Mark the way: `nav_mark.sh deadend "<what>"` for every wrong turn or locked screen,
   `nav_mark.sh human "<what>"` when you had to ask a person, `nav_mark.sh done <target> ok|fail` on
   arrival. `scripts/nav_report.py` prints per target: actions, seconds, dead ends, human asks, and
   the map hit rate — for this session's main agent (`--all` for every session; subagents'
   actions never count) — then how many of the agent's navigation actions fell inside a
   start…done window (an unmarked action is in nobody's numbers) and the map's product-map
   coverage.

## After the cycle (phase 6)

Write to the app repo's `docs/qa/nav/pending.md`, in the map's own format (below):
- every `search` that reached its screen → a new route with `from:`/`to:` (and `via:` for the
  screens it passes), steps by label, tier, platform, verified build and date, cost; a screen the map
  lacks → a Screens entry;
- every dead end or tier limit → a row of the dead-ends table;
- a route that failed → `broken` with the date, the build and the replacement;
- a route you walked → its *verified* line updated; one not verified for 3 releases → `stale`.

Run `scripts/nav_graph.py check` (it reads pending.md along with the map: every `from`/`to`/`via`
must name a screen) and put the `nav_report.py` output into § Verification. At Stop 2 offer
`pending.md` merged into the app repo's `.claude/qa-3000/nav/` — each entry into the file of its stage
(a route into the stage of its `to`) — with `nav_graph.py picture --write` run after the edit, as a
draft PR to the app's repo; once it is merged, `scripts/nav_graph.py prune --write` drops from
pending.md every entry and dead end the map now holds as it is — an entry that differs from the map's
(an update not merged yet) stays, and prune names it.

The PR's description does not list the map's changes by hand: `scripts/nav_graph.py diff
[--base origin/main]`, run in the app checkout, prints a section for it — a Mermaid picture of the
screens and routes the PR adds (green) or changes (orange, a `verified` edit counts) with the screens
around them, a removed route red and dashed, then the list, dead ends included (60 lines a map at
most, the rest as a count). Paste it under the description's own words on what the PR does and why;
run it again after a push that changes the map. A team that wants it kept fresh can run the same
command in its own CI.

## Map format

```markdown
## Settings                             (00-map.md)
- start: home                          the screen `path` starts from by default
- jump-screens: url, web-funnel        screens any state reaches at once (web: a typed URL)
- route-packages: app_platform        Dart packages whose routes count as the app's (scaffold)
- route-exclude: /example_screen       routes no user reaches
- route-alias: /library_home = /library  a declared route the app shows under another one
- product-map: specs/product-map.yaml  in the app repo: the denominator of `coverage`
- hosts: example.com, localhost        pages the gate covers and the log records (and their subdomains)

## Journey                              (00-map.md)
- funnel-web: url, web-funnel          the user's way left to right: each stage with its screens in
- app-start: deep-link, splash, …      order; a stage is a file and a column of the picture — after
- funnel-app: registration, …          editing it, `nav_graph.py restage --write` moves the entries

## Screens                              (NN-<stage>.md)
### <screen-id>
- route: /path/:param                  or `none — <a sheet / a WebView / an external site …>`
- what: how to recognise it
- code: the file that declares the route
- pm: product-map ids the screen carries
- platforms: where the screen exists; none — on web, Android and iOS. `scaffold --write` sets it from the
  route tables (a page only in `web_routes` → web, only in `mobile_routes` → android, ios); by hand
  for a screen with no route (a native paywall, a store sheet, a system dialog) or one a feature
  toggle keeps off a platform — `scaffold` never widens it
- leads-to: screens the code navigates to from here (generated — do not edit)

## Routes                               (NN-<stage>.md of the route's `to`)
### NAV-<kebab-name>
- from: <screen-id>
- to: <screen-id>
- via: screens the route passes between from and to, in order (a login passes `login`) — they count
  as reached, and `path` to one of them takes this route
- pm: product-map ids the route walks, when its `to` does not carry them (a login ends on home)
- goal: the screen or state reached
- entry: where it starts · platforms · account
- steps: label → label → label
- alt: another way, if one is known
- done-when: what proves arrival
- gotchas: overlays, timing, platform differences
- verified: <stand/build> · <date> · ok|stale|broken|unverified · cost <N> actions

## Dead ends                            (dead-ends.md)
| What | Where | Use instead |
```

`unverified` marks a route taken from code or the e2e suite and never walked live; `path` prefers
walked routes. A screen id is the route without its parameters, `/` and `_` turned into `-`
(`/support/chat/:chatId` → `support-chat`). The screens come from the app's code:
`scripts/nav_graph.py scaffold --repo <app checkout>` lists the routes the map lacks, those the code
no longer has and a route two pages declare; `--write` puts new screens into `99-unsorted.md` (move
each into its stage file and add it to `## Journey`) and rewrites every `leads-to` and every `platforms` the route tables narrow.

## The picture for people

`scripts/nav_graph.py picture --write` draws the map next to it: `.claude/qa-3000/nav.graph.svg` — every
screen in its `## Journey` column, left to right, routes between stages as labelled curves (dashed when
not walked live yet), routes inside a stage as arcs, screens no route touches as dashed cards — and
`.claude/qa-3000/nav.graph.md`, which shows it on GitHub with the screens of each stage. A card names the
platforms its screen exists on (`platforms:`) when that is not all three, or when a route still misses
one of them: a platform a route reaches the screen on is in colour, one no route reaches it on yet is
grey — the places to walk next. Inside a column the cards keep the journey order. ELK lays it out
(`scripts/nav_graph_svg.mjs`, run by bun, which fetches elkjs 0.9.3 on its first run); Mermaid cannot
keep the stages in columns. The SVG carries a hash of what it draws, so `check` tells a stale picture
without bun. Transitions seen only in code stay in the map and are not drawn.
