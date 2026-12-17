# <App> — navigation map

<!-- The app's navigation map for the qa-3000 skill: copy this folder to
.claude/qa-3000/nav/ in the app's repo and commit it. Local additions between
PRs go to docs/qa/nav/pending.md in the same format. Before its first
navigation action every agent reads all of these files in full — the plugin's
hook refuses navigation in the app until it has. Rules and the full format:
<skill>/reference/navigation.md. Delete this comment once the map is real. -->

This folder is the map, a graph: **screens** are nodes, **routes** are edges
from one screen to another (`from:` → `to:`, with the screens a route passes in
`via:`). `00-map.md` (this file) holds the settings and the journey; each stage
of the journey has its file, `NN-<stage>.md`, with the stage's screens and the
routes that end in it; `dead-ends.md` holds the wrong turns. The picture:
[nav.graph.md](../nav.graph.md) (`nav_graph.py picture --write`).

Steps are **visible labels** (Flutter semantics), so one route works on every
platform:
- web — switch semantics on first (a click at the centre of
  `flt-semantics-placeholder`, `reference/live-web.md` → Driving), then
  `take_snapshot` → `click <uid>`; sheets and dialogs may be missing from the
  plain snapshot — take a `verbose` one;
- Android — `<skill>/scripts/tap_text_android.sh "<label>" [serial]`
  (uiautomator; `--list` prints labels and their centres);
- iOS simulator — `<skill>/scripts/tap_text_ios.sh "<label>" [udid]` (AXe).

Labels follow the app language. Statuses: `ok` (worked on the build in
*verified*) · `stale` (not verified for 3 releases — re-check on the way) ·
`broken` (failed; replacement noted) · `unverified` (taken from code or the e2e
suite, never walked live).

## Settings

- start: home
- jump-screens: url
- route-packages: <Dart packages whose routes count as the app's, or none>
- route-exclude: <routes no user reaches, e.g. /example_screen>
- product-map: <path to the product map in the app repo, or none>
- hosts: app.example.com, localhost

## Journey

The user's way through the app, left to right — the order the picture draws.
Each line is a stage with its screens in order; a stage is a file
(`NN-<stage>.md`) and a column of the picture. After editing it,
`nav_graph.py restage --write` moves the entries.

- start: url, splash, sign-in, home
