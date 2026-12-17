# Testing the running app on the web

The app-specific half — stand URLs, build commands, accounts, endpoints, cache
TTLs, language rules — is in the profile (`.claude/qa-3000/profile.md`). This file is how
to drive and observe a Flutter web app, whichever one it is.

## Stand

1. **Which build.** A merged change → the deployed stand (profile → Stand):
   check its build number contains the change before you start. A branch, or a
   check that needs the driver → a local build:
   - a worktree at the ref under test, never the teammate's checkout:
     `git worktree add --detach <scratchpad>/wt <ref>`, then the codegen and SDK
     version from profile → Repo and specs;
   - launch in the background, log to a file, with the profile's run command
     (`flutter run … -d web-server --web-port=8787 --web-hostname=127.0.0.1 --target test_driver/app.dart`).
     The `Debug service listening on ws://…/ws` line appears only after a
     browser opens the page.
2. **Accounts** (profile → Accounts) — a user who can reach the feature; for a
   gated feature, one with the entitlement and one without it for the negative
   checks. Read the entitlement from the request the profile names rather than
   trusting a provisioning script's "ok". Credentials go to the chat only —
   never into a report, a ticket or a file in the repo.
3. **Browser** — chrome-devtools `new_page <stand>`, then the view under test
   (below). Close any cookie banner (profile → Stand) before the
   first screenshot — `take_snapshot`, then `click` its close button; it comes
   back in every new profile or isolated context and covers the bottom of every
   shot. A browser restart closes every tab; an isolated context also loses the
   login. Splash forever after that on a local build → restart `flutter run`
   (DWDS wedges when its tab disappears).

   **Close what you open as soon as you are done with it** — not in Phase 6.
   A page opened for one item, account or view → `close_page` once its
   results are written down; a page still recording → `screencast_stop`
   first, or the take is cut. `close_page` hands the selection to the
   browser's first page, which may be the user's or another session's, so
   `select_page` the page you go on with before the next command. The last
   page cannot be closed — leave it to Phase 6. On a local `flutter run` build
   the app's pages and contexts stay open until Phase 6 (DWDS wedges when they
   come and go, above); close only helper pages such as `about:blank` and
   `robots.txt`. A Playwright context (`browser.newContext()` in
   `browser_run_code_unsafe`) → `await ctx.close()` in the same call
   (`try { … } finally { await ctx.close(); }`) or, if you keep it on an object
   to come back to, in the first call after you stop needing it (`close()`,
   then delete the reference); never open a second context for a retry while
   the first is still open. A headed Chrome shows every context as a window
   of its own, and they pile up over a cycle. Close only your own pages — not
   the user's, another session's or a running charter's. Phase 6
   (`reference/cleanup.md`) catches only what is left over.

## Desktop and mobile view

Every feature is checked in both — never one of them (`SKILL.md` → Phase 2,
Both views). Set the view with one chrome-devtools `emulate` call (each call
replaces the previous emulation, so pass everything at once), then reload the
page with `navigate_page` `type: "reload"`: Flutter reads the platform and the
size at start-up.

| View | `emulate` | The reload |
|---|---|---|
| Desktop | `viewport: "1440x900x1"`, `userAgent: ""` (the browser's own) | no `initScript` |
| Mobile | `viewport: "390x844x3,mobile,touch"`, `userAgent:` an iPhone Safari string (`Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1`) | `initScript: "Object.defineProperty(Navigator.prototype, 'platform', { get: () => 'iPhone' });"` |

- **Width alone is not the mobile view, and neither is the user agent.** An
  app can branch on `defaultTargetPlatform`, which Flutter web takes from
  `navigator.platform` first: on a Mac host that is `MacIntel`, and with at
  most two touch points (emulated touch gives one) Flutter stays on macOS
  whatever the user agent and the width say. The `initScript` makes it
  `iPhone`. It covers one navigation only — pass it again with every reload
  or `navigate_page` in the mobile view. An Android view: `'Linux armv8l'`
  and an Android Chrome user agent. Check the view took, before switching
  semantics on: `evaluate_script`
  `() => [innerWidth, navigator.platform, document.querySelector('flt-semantics-placeholder')?.getBoundingClientRect().width]`
  — Flutter's placeholder spans the whole width when it took a mobile
  platform, and is 1 px wide on desktop.
- Profile → Stand may name the app's own breakpoints or views; then check at
  each of them, still at least one desktop and one mobile.
- The reload drops `scripts/net.js` — install it again after every switch,
  or the second view runs with no network log and no analytics.
- Clear the emulation (`emulate` with no `viewport` and `userAgent: ""`)
  before the next check on the same page.

## Driving

- **Dart MCP present** (`mcp__dart__*`) and a local build: connect it to the
  app's Dart Tooling Daemon and drive with its `flutter_driver` tool (the
  repo's own launch skill, if it has one, says how).
- **Otherwise, local build** `dart run <skill>/scripts/drive.dart <ws-uri> '<json>'`
  (the skill's base directory, see `SKILL.md`) — flutter_driver commands over
  the VM service; `texts` lists every string on screen. Prefer `ByType` with the
  widget class name — `ByText` often matches a title and a button at once.
- **Real browser clicks** (any build): `evaluate_script`
  `() => { const p = document.querySelector('flt-semantics-placeholder'); if (!p) return 'already on'; const r = p.getBoundingClientRect(); p.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2 })); return true; }`
  switches on Flutter's semantics tree; then `take_snapshot` and `click <uid>`.
  The click must land on the placeholder's centre: on a mobile platform
  Flutter takes only a click within 1 px of it (the way a screen reader taps)
  and switches on ~0.3 s later; a plain `.click()` lands at 0,0 and is
  ignored there. Desktop takes any click on the placeholder.
  These are trusted CDP clicks delivered as `SemanticsAction.tap` — they skip
  hit-testing, so they cannot prove a tap *dead zone* either way.
- **A double tap or a double click** (a timing defect: two likes counted, a
  screen closed twice) is never replayed with `click <uid>` `dblClick: true`
  or two `.click()` on a semantics node. Both send two `SemanticsAction.tap`
  in one frame, without hit-testing — no user can do that, and Flutter
  ignores a second real tap on a route that is already popping. Replay it as
  pointer events on `flutter-view`, with a human interval. Install the helper
  once per page load with `evaluate_script`:

  ```js
  () => {
    window.__qaTaps = async (x, y, type, n, gapMs) => {
      const v = document.querySelector('flutter-view');
      const s = ms => new Promise(r => setTimeout(r, ms));
      const o = { bubbles: true, composed: true, clientX: x, clientY: y, pointerId: 7,
        pointerType: type, isPrimary: true, button: 0, buttons: 1, pressure: 0.5 };
      for (let i = 0; i < n; i++) {
        v.dispatchEvent(new PointerEvent('pointerdown', o));
        await s(60);
        v.dispatchEvent(new PointerEvent('pointerup', { ...o, buttons: 0, pressure: 0 }));
        if (i < n - 1) await s(gapMs);
      }
    };
    return true;
  }
  ```

  Then tap the control through its uid from `take_snapshot`, passed in
  `args: ["<uid>"]` — the function gets the element:
  `async (el) => { const r = el.getBoundingClientRect(); await window.__qaTaps(r.left + r.width / 2, r.top + r.height / 2, 'mouse', 2, 40); return [r.top, innerHeight]; }`
  - First a control: `n` 1 must do what one click does, in the same view.
    If it does nothing, the pointer path does not reach the control and the
    double proves nothing either way.
  - Then `n` 2 at 16, 40 and 120 ms — `type` `mouse` on desktop, `touch` in
    the mobile view.
  - The control's centre must be inside the viewport: a returned `r.top`
    beyond `innerHeight` means it is below the fold. Scroll the list under
    it first —
    `new WheelEvent('wheel', { bubbles: true, cancelable: true, composed: true, clientX: innerWidth / 2, clientY: innerHeight / 2, deltaY: 300 })`
    dispatched on `flutter-view`, a few times 300 ms apart — then read the
    rect again.
  - A defect that shows only with the same-frame semantics double is a tool
    artifact, not a bug. One that shows with pointer events is filed, and its
    video comes from this same replay (→ Video); the pointer helper fires no
    `click`, so the HUD's tap ring listens to `pointerdown` instead.
- **Typing**: `click` the field, wait ~0.7 s, then `type_text` — typed at
  once, the first character is lost. `fill` does not reach
  Flutter's text input. In semantics mode the keyboard can detach a few seconds
  after a send — click another element, then the field again. That "other
  element" must be inert (a heading, the app bar): a click below the field can
  land on a list row and open it. Read the typed value from a screenshot — the
  DOM `input.value` is stale once the field has lost focus. With Playwright,
  per-key typing loses characters after a fresh load and in release builds
  (a few letters of a whole email); click the field, wait ~0.7 s, then
  `page.keyboard.insertText(value)` and read `document.activeElement.value`
  while the field still has focus — retry until it equals the value.
- **chrome-devtools `type_text` raises console noise**: the text lands, but
  Flutter's `KeyboardConverter` throws `Uncaught TypeError … reading
  'toString'` on CDP synthetic keys — one per "-", and 4–5 for an email and a
  password typed into a login form. Ignore it in console checks, or avoid such
  input when the console is the evidence.
- **Enter in a Flutter field** (`textInputAction` search / done, no
  `onSubmitted`) drops focus on web, and the next keystrokes go nowhere —
  click the field again before typing more. When the story is about the field
  itself, that is a finding to check, not a harness step to hide.
- **Session after a password change**: setting a test user's password (the
  profile's script) ends its sessions — a saved login state then logs out
  mid-run. Log in again and save the state anew.
- **Login codes while another session holds the browser**: no mailbox is
  readable then — mint login links and codes with the auth provider's admin
  API (a sign-in link or code minted server-side, as profile → Accounts says)
  and say so in the report.
- A DWDS timeout on a driver `tap` does not say whether the tap happened —
  screenshot before concluding.
- **Dart MCP `flutter_driver`**: one command per message — calls sent
  together run in parallel: `enter_text` lands in the field focused before
  the last tap, and taps fail with "Guarded function conflict". Nested
  finders (`Descendant` / `Ancestor`) fail through the MCP
  (`FormatException`): move to the next field with
  `send_text_input_action next`, submit with `done`. Screens that never
  settle (games, a WebView) time out its commands — leave them with a hot
  restart. iOS system dialogs (ATT, Local Network, the rating prompt) are
  invisible to it: WebDriverAgent where installed, else the person taps;
  without "Allow" on Local Network `flutter run` finds no VM service.
- **No chrome-devtools MCP in the session**: drive the stand with
  `playwright-core` from the scratchpad (`npm i playwright-core@<the version
  whose Chromium is already in ~/Library/Caches/ms-playwright>`), headless,
  500×896. Keep one browser in a small Node process that runs posted snippets,
  so state survives between Bash calls; save the login with `storageState` and
  start every check from a fresh context. Start that process as a tracked
  background task (the Bash tool's background run), not `nohup … &` — that one
  dies with the shell that started it; and check the port first, another
  session's driver may hold it. The same semantics clicks apply:
  click the centre of `flt-semantics-placeholder`, then a real
  `page.mouse.click` at the centre of the labelled node. The mobile view
  takes the same `navigator.platform` override, through `page.addInitScript`.
- **Merged labels**: a parent semantics node carries all its children's text
  (`Topic\nHistory\nChange`, a whole list in one row). Match the exact label
  (`^Change$`), never a substring, or the click lands in the parent's centre —
  on another row.
- The Flutter semantics layer covers iframes: a game's own button inside an
  iframe takes a DOM click from inside the frame, not a mouse click. With
  Playwright, `frame.evaluate(() => el.click())`. With chrome-devtools,
  `take_snapshot` lists the frame's own nodes, and `evaluate_script` with that
  node's uid as the argument and `(el) => el.click()` runs in the frame, a
  cross-origin one too. A plain `click <uid>` worked on one game's "Close" and
  timed out on another's "Exit" — rely on it only where the route says so.

## Observing

- **Where chrome-devtools may read and write**: only inside the session's
  workspace roots, the working directories Claude Code gives it. Any other
  path is refused with "not within any of the configured workspace roots"
  (seen for `take_screenshot`, `take_snapshot` and `evaluate_script`
  `sourcePath`). The scratchpad passes only in a session that has it under a
  working directory (`/tmp` added as one), so keep evidence, videos and helper
  scripts under the app repo's `docs/qa/…`, which every session can reach.
- **Screenshots**: chrome-devtools `take_screenshot` with an absolute
  `filePath: <main checkout>/docs/qa/shots/<KEY>/NN-what-it-shows.jpg` (not the
  worktree — it gets removed), `format: jpeg`,
  `quality: 70`. flutter_driver's `screenshot` crashes on web (`RangeError`).
  A screenshot is read whole, not only where the check that took it looks.
  In a non-English locale every word on it is in that locale, the words drawn
  into images included: a mock-up of another screen, a caption, a badge.
  Those words never reach the semantics tree, so `take_snapshot` and a text
  read cannot clear them; only the picture can. `take_screenshot` sees only
  the viewport, and `fullPage` adds nothing on Flutter web, which scrolls
  inside its canvas — so a locale check scrolls the screen to its end with
  the `WheelEvent` from Driving and takes a screenshot of each part. Words too
  small to read at `quality: 70` (a button inside a mock-up in the desktop
  view) are read from a `format: png` shot of that part — `uid` of the node
  around the image when the snapshot has one; words you could not read are
  not cleared. Not findings: a logo or wordmark, a product or proper name, a
  word the app's own translated strings keep in English. An image with
  English words on a translated screen is a lead for 3c — usually one asset
  for every locale.
- **Network**: install `scripts/net.js` once per page load; `window.__qa.log`
  says which hosts and paths the app hit and when. Which of them matter —
  content hosts, version and entitlement endpoints — is in profile → Network
  and analytics. When you keep response bodies, keep content responses whole:
  a catalogue index runs to hundreds of KB, and a body cut at a fixed size no
  longer parses. On a local debug build, count requests by the API host, not
  by a path word alone: the app's own Dart modules load as separate files
  (`…/user_config.dart.lib.js`, `…/subscriptions/…`), and a bare
  `/user_config/` match counts them too. Analytics batches run past 20 KB,
  so keep those bodies whole as well.
- **Analytics**: `window.__qa.amp` holds decoded Amplitude events, but it
  has been seen to catch only the first batch — it is a quick look, not the
  record. The record is every batch's body: `list_network_requests`, then
  `get_network_request` with `requestFilePath` on each
  `api2.amplitude.com/2/httpapi` request. Another vendor → read its requests in `window.__qa.log` and the network panel.
  Check **every** vendor profile → Network and analytics names, not the first
  one that shows the event, and read each vendor's **response**: a request
  that went out but came back 4xx (an unregistered event name, a rejected
  property) is an event the dashboard never gets — a defect even when the
  app looks right. Compare them
  with the app's event classes (profile → Network and analytics) and with the
  same event on the last release tag (`git show <tag>:<file>`): a kept name
  with changed properties breaks dashboards silently.
- **Clipboard** (a Copy button): `navigator.clipboard.readText()` and
  Meta+V time out or paste nothing in a page that is not in front, and the
  real `writeText` can reject there too, which sends the app down its
  refusal path. Replace the writer before the tap, once per page load (a
  reload drops it) —
  `() => { if (window.__qaCopied) return 'already'; window.__qaCopied = []; navigator.clipboard.writeText = (t) => { window.__qaCopied.push(t); return Promise.resolve(); }; }`
  — tap Copy, then check both the app's own confirmation (a "Copied" toast
  or label) and `window.__qaCopied`. The text alone is no pass: a writer
  that forwards to the real one records the text while the app, refused,
  shows no confirmation. For the refusal path, return
  `Promise.reject(new DOMException('denied', 'NotAllowedError'))` instead and
  expect no confirmation. The native clipboard on a device stays a Needs a
  human check.
- **Console**: `list_console_messages` — grep for the error signatures in
  profile → Network and analytics. As a Jira attachment: `new_page about:blank`,
  `evaluate_script` that writes the relevant lines into a `<pre>` (dark
  background, a caption with the ref and the action that triggered them), then
  `take_screenshot` of that page, `close_page` it and `select_page` the stand
  again. The same lines also go
  into Steps as text.
- **Errors on open**: for every screen, sheet and dialog the change adds,
  read the console errors and the error reporter's requests (profile →
  Network and analytics; Sentry: the `…/envelope/` POST — its `level`,
  `exception.values[0].type` and `mechanism.handled`) from the moment it
  opens, before touching anything in it. Something there while the screen
  looks right is still a defect: an unhandled error on every open floods the
  reporter and drags the crash-free rate. Prove it with three runs and two
  controls:
  - open it 3 times from a fresh load, and once the same path without opening
    it — the error must belong to the opening;
  - one opening with Flutter semantics never enabled: no
    `flt-semantics-placeholder` click, a plain `mouse.click` at coordinates
    read from an earlier semantics run. Semantics mode drives text input
    through its own strategy, so an error seen only with semantics on is a
    harness or accessibility-only finding, not one for every user;
  - debug and release builds word it differently — a Flutter assertion in
    debug (an e2e run: "The DOM element of this text editing strategy is not
    currently active") becomes `Null check operator used on a null value` in
    a release build; match them by where and when, not by text.
- **Toasts** vanish in ~3 s: with semantics on, a `MutationObserver` on
  `document.body` that watches `innerText` for the toast's text (an
  `aria-live` watcher misses it), then a screenshot at once. To show one
  never came, start the watcher before the action, keep it running past the
  toast's lifetime and quote its empty log in Steps: a shot with no toast
  alone cannot tell "never shown" from "gone before the shot".
- **Batched analytics**: Amplitude on web sends its batch ~30 s after the
  events. Wait that long before calling an event missing, and confirm with a
  control that other events of the same session did arrive.
- **A PDF the app opens**: fetch its URL with the context's own request API,
  then render page 1 to read it — `sips -s format png file.pdf --out page.png`
  on macOS. Keep the PDF and the image as evidence.
- **Video** — chrome-devtools `screencast_start` (`filePath:
  <main checkout>/docs/qa/video/<KEY>-raw.mp4`) before the first step, `screencast_stop`
  after the result. Which recorder runs is set by the args the chrome-devtools
  MCP is started with (in the plugin's `plugin.json` or your MCP config): from
  chrome-devtools-mcp 1.11.0, none means Chrome's own recorder;
  `--experimentalScreencast --experimentalFfmpegPath <path to ffmpeg>` mean the
  ffmpeg recorder, the only one before 1.11.0 (a plugin update drops args added
  in its `plugin.json`).
  The cropping and VP9 notes below were measured with the ffmpeg recorder;
  Chrome's own has not been measured here — check its frames and its codec
  (`ffprobe`) on the first take.
  - The ffmpeg recorder records the browser window, not the emulated viewport: a page
    `emulate`d wider than the window comes out cropped (a 500×786 window cut
    a desktop take). Before `screencast_start`, clear the viewport
    emulation and `resize_page` to the size the view needs.
  - Frames are captured only on repaint, so put a small HUD on the page: a
    fixed `div` with `pointer-events:none` over an area the defect does not
    need (never the screen title or the control under test), holding the step
    caption, a log of the requests and events that prove the defect, and a
    pulsing dot (a CSS animation). Without the dot the last caption often
    never reaches the file.
  - A take that spans a load or a reload — a defect at start-up, a state
    that survives a reload: put the HUD and its request log into the
    `initScript` of every `navigate_page`, wrapping `fetch` and
    `XMLHttpRequest` there and keeping the log in `localStorage`, so each
    load shows it again (Playwright: `context.addInitScript`). Reload by
    navigating to the URL: a plain `navigate_page` reload runs no init
    script. An `evaluate_script` HUD and `scripts/net.js` die with the
    reload and come too late for the requests the app sends at start-up.
    Sentry's envelopes never reach such a log: the JS SDK sends with a
    `fetch` taken from a hidden iframe once `window.fetch` is wrapped, so
    read them with `list_network_requests` and `get_network_request`
    (→ Analytics: the same recipe) and let the HUD show the app request
    that caused the report.
  - Write each step's caption from what that step's screen shows in this
    replay, not from an earlier run: the account's state may have moved
    (another topic, another language), and a caption that disagrees with the
    frame makes the video evidence against the ticket. Check the frames
    against the captions before attaching.
  - `click <uid>` draws no cursor: a capture-phase `click` listener can draw a
    ring at the point and log "tap N" in the HUD.
  - The HUD logs only what the page observed — requests with their status,
    taps, typed text. Never write a verdict line ("text gone", "no request")
    from a script that cannot see it: the frame and the request log are the
    proof, and a blind caption that turns out wrong spoils the take.
  - Slow an endpoint below the app's own request timeout (→ Conditions, Slow
    endpoint): past it the take shows the app giving up, not a slow answer.
    `net.js` cancels a held request the app aborts and logs it `aborted`.
  - A race whose window is shorter than the driver's round trip (each tool
    call takes 1–6 s): do the input and the tap inside one `evaluate_script`
    — focus the semantics `input`, set its `value` and dispatch `input`, wait
    a human interval (100–200 ms), then tap the button's centre through the
    pointer helper (→ Driving, `__qaTaps` with `n` 1), never with clicks on
    its semantics node — and say in Steps that the tap is scripted.
  - The ffmpeg recorder's raw file is VP9 / gbrp, which Jira may not play
    (Chrome's own: re-encode too unless `ffprobe` shows H.264 yuv420p). Re-encode:
    `ffmpeg -i raw.mp4 -vf "scale=720:-2,fps=15" -c:v libx264 -pix_fmt yuv420p -crf 24 -movflags +faststart -an video.mp4`,
    then check three or four frames (`ffmpeg -ss <t> -i video.mp4 -frames:v 1`)
    before attaching.
  - Decide on video by the video test before the replay (SKILL.md →
    3c step 2), so a defect in time is never captured twice. Only when a video
    is added later to a bug already filed with screenshots of the same thing,
    and only on a ticket this cycle may write to — with the dev-process-toolkit
    module on, one `reference/jira-dev-process-toolkit.md` → Writing to an
    existing ticket lets this checkout write (any other verdict: the draft and
    the files go to the user): delete those attachments (`DELETE /rest/api/3/attachment/<id>`,
    after checking the id's filename), keep the screenshots of what the video
    does not show, point Steps at "(video)" instead of "(screenshot N)", and
    say so in the comment — all in the same draft as the upload, on the user's
    "yes".
  - No chrome-devtools MCP, or the ffmpeg recorder with no `ffmpeg` (`which
    ffmpeg` is empty) and no way to switch it off: record
    with a Playwright context's `recordVideo`, the HUD (dot included) added
    through `context.addInitScript`. The result is VP8 WebM: browsers play it,
    Jira may offer it only as a download — attach it as `.webm` and say so in
    the draft. Check frames without ffmpeg: load the file in a page's
    `<video>`, set `currentTime`, wait for `seeked`, take a screenshot.

## Compare with Figma

When the story has a design (`SKILL.md` → Phase 0), every screen, state and
generated file the change shows is compared with its frame, in each view the
design has, not only checked for the right data.

1. Figma MCP: `create_session` with the file key from the link, then
   `get_metadata` to find the frame by name (prefer the one marked final or
   approved, and the desktop or mobile frame matching the view), then
   `get_screenshot` of that frame. A frame you cannot find or open is an open
   question with the link, never a pass.
2. Put the frame next to your screenshot from the same state and compare:
   layout and order, copy (in the locale under test), logo and illustrations,
   colours, typography, spacing, icons and states (empty, loading, error,
   disabled). A generated file (PDF, preview image, email) is opened and
   compared the same way.
3. Each difference is a lead for 3c. A placeholder (a text logo, a CSS
   shape, a "PLACEHOLDER" comment in the template) is a defect unless the story
   says the design is still pending. Two elements styled differently on the
   same screen are a defect even when no frame covers one of them. Only a
   designer's or the story's explicit ruling makes a difference "by design",
   and the rejected line names who ruled.
4. The result line names the frame: `matches Figma frame <node-id>` or what
   differs. A design defect's ticket carries the pair: the frame and the app
   from the replay, plus the frame's link
   (`figma.com/design/<fileKey>/…?node-id=<id>`).

## Conditions

| Condition | How on web | Notes |
|---|---|---|
| Offline | `window.__qa.block = true` (from `net.js`) | No reload — on web, caches often live in memory and a reload wipes them. Cross the TTLs the profile lists, on both sides |
| Slow endpoint | `window.__qa.delay = {match: '<path part>', ms: 6000}` | Leave-mid-load races: tap Back while it waits, then read the console. Keep the hold under the app's connect timeout: a held XHR never connects, so a longer hold ends as a connect timeout, not as a slow answer |
| Forged response | Proxyman (below), or an XHR / fetch override in the page that answers the matched URL with your status and body | Proxyman-injected 4xx need `Access-Control-Allow-Origin: *`, else the app sees a CORS error. A mock on `127.0.0.1` called from an https stand is cut by Chrome's Private Network Access (`net::ERR_ABORTED`) — a trap, not an app bug; it answers only a localhost build |
| A real 404 from the backend | An `XMLHttpRequest.prototype.open` override that rewrites the URL to an id that does not exist (`…/items/999999999/complete`) | The backend answers 404 with CORS headers, at once — no mock |
| 500 or a dropped connection (Dio on web) | An `XMLHttpRequest.prototype.send` override that sends nothing: `Object.defineProperty` `readyState` 4, `status` 500 (or 0), `response` an `ArrayBuffer`, then `dispatchEvent` `load` (or `error`) and `loadend` | Dio's web adapter reads bytes, so the body must be an `ArrayBuffer`. A delayed answer must honour `abort()`: once the app's own timeout aborts the XHR, a fake that still fires `load` answers a request the app gave up on, and Dio fails with `Bad state: Future already completed` — an error no user can produce (profile → Network and analytics) |
| A request the app sends at start-up (bootstrap, config, a gating list) | Playwright `context.route` set before `goto` — abort, delay, fulfil with your body, or `continue({url})` to rewrite it. With chrome-devtools only: `navigate_page` with an `initScript` that wraps `window.fetch` or `XMLHttpRequest.prototype.open` before the app's code runs — answer with a new `Response`, or point the XHR at a closed port to fail it | `net.js` arrives after the app has loaded, too late for these. An `initScript` lasts one navigation — set it again on every reload. Clear only the feature's own `localStorage` keys (`flutter.<key>`) in an init script — clearing all of it logs the user out |
| A defect that blocks the rest of the flow | Rewrite or forge the one failing request (`continue({url})`, `fulfill`) and go on | Name the forced condition in every result and step it produced; the defect itself is reproduced first without it |
| Pop-up blocked | Init script `window.open = () => null` | A real `window.open` gives the context a new page — wait for its first request to read the URL |
| 404 / broken content | Open an id that does not exist | |
| Large text | `document.documentElement.style.fontSize = '32px'` (×2), `'48px'` (×3); `''` resets | Flutter web derives the text scale from the root font size |
| Start a session in a language | profile → Language | Clearing `localStorage` is usually part of it |
| Test the language switch itself | The in-app language picker; clear nothing | Clearing `localStorage` wipes the stored choice the switch is supposed to keep |
| Browser locale (formats, Accept-Language) | a separate browser pinned to that locale (a `locale-browser`-style skill, or Chrome started with `--lang` plus, on macOS, `-AppleLanguages`) | chrome-devtools cannot drive that browser |
| Browser preferred languages (`navigator.languages`), no locale-pinned browser | Playwright: a context `locale` plus an init script overriding `Navigator.prototype.languages` / `language` — a list like `['it','fr','en']` tests the fallback order; to change it mid-session, read the list from `sessionStorage` in the init script and reload | Confirm a finding without overrides: `launchPersistentContext` on one profile, launched with `--lang=<a> --accept-lang=<a>`, then relaunched with `<b>` — the session survives, as a user changing Chrome's languages |
| Narrow screen | the mobile view's `emulate` with `viewport: "320x640x2,mobile,touch"` | Not the same as a 320 dp phone with a large system font |

**Proxyman** — `claude mcp add proxyman -- /Applications/Proxyman.app/Contents/MacOS/mcp-server`,
turn on Settings → MCP in Proxyman, restart Claude Code. The chrome-devtools
browser is not proxied, so a proxied check runs in a Chrome the user drives,
logged in on the stand, while you read the flows (`get_flows`,
`get_flow_detail`) and add the rules. `map_local` cannot set headers — a
status the app must see goes through a scripting rule (`onResponse` sets
`response.statusCode` and `Access-Control-Allow-Origin`).

## Web cannot tell you

Safe area and notches, the system back button and swipe-back, the native
clipboard and share sheet, in-app purchases, push and deep links from outside
the app, the disk cache across a relaunch. These go to the **Needs a human**
table with the device, the setting and three steps.
