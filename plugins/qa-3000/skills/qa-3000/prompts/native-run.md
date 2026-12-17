# Brief for a native run

One run per platform the cycle tests on a device — Android, iOS — started
with the charters at the start of phase 3b, while the main session walks web
(`reference/workers.md` → A native run beside the web run). It goes to a
worker in a herdr tab as its kickoff, or to a background subagent as its
prompt. Fill the `<…>` slots; send everything below the line.

---

You run the `<Android | iOS>` part of the QA cycle of `<KEY>` (`<app>`) on a
device, while the main session tests the web build at the same time. What you
bring back are checklist statuses and leads: the main session sorts the leads
and files nothing before it reproduces them. Do not argue severity, and write
nothing to Jira, TestRail, git or a PR.

- **Device:** `<model, OS — adb serial | simulator udid | coredevice id>`.
  It is yours alone until your reply: nobody else drives it meanwhile.
- **Build:** `<deployed build <n> from <App Distribution | TestFlight | Play
  internal track>, which carries the change>` | `<build it in the worktree
  <absolute path of <scratchpad>/wt-<platform>>, at <ref>, as <profile →
  Stand / the native notes' section> says>`. Every build, codegen and env
  file command runs in that worktree, never in the main checkout: start
  each shell call with `cd <that path>`, because a subagent's shell goes
  back to the main checkout after every call. Before the first item,
  confirm the build carries the change: `<how — the first build with the
  merge commit, profile → Stand>`. It does not → stop and reply with ended:
  blocked (build).
  `<Only when the other platform also builds locally and goes first:>` Start
  your build only once `<scratchpad>/native-<key>-<other platform>.up`
  exists — two native builds beside the tests audit can exhaust the
  machine's memory. Wait for it at most 30 minutes, then build anyway.
  `<Only when this platform goes first and the other builds locally after
  it:>` When your build step ends — the app is up on the device, or the
  build failed and you are about to reply blocked —
  `touch <scratchpad>/native-<key>-<platform>.up`, so the other platform
  does not wait out its 30 minutes.
- **Driving:** `<as profile → Stand and the native notes say for this
  platform. A worker: the Dart MCP's flutter_driver, one command per message.
  A subagent: dart run <skill>/scripts/drive.dart <ws-uri> '<json>' — never
  the Dart MCP, which is the main session's — plus adb or WebDriverAgent>`.
  `<Only when the profile has the user tap on a physical device:>` You never
  inject a tap or a swipe. The user is in this tab: give them one screen's
  steps at a time, wait for their word, then take the screenshot, the
  recording or the log yourself.
- **Account:** `<email>`, signed in by `<how — profile → Accounts>`. It is
  yours alone: the main session and the charters have their own.
- Before your first navigation, read in full every file of the navigation
  map: `<the nav_graph.py read-set paths>` — the plugin's hook refuses
  navigation in the app until you have.
- **Never touch:** `<destructive or paid controls: cancel subscription,
  delete account, a purchase>`.
- **Not bugs here:** `<profile → Known — do not file, plus the prior
  report's not-filed block>`.

## The items

`<each item this device checks, in the checklist's order, with its number:
NN — the check — the failure it hunts — its screen and the route to it in
the navigation map>`

Check them in order. After each, append one line to
`<main checkout>/docs/qa/<KEY>-<platform>.md`:
`NN · <platform> ✅ | ❌ | ◐ | N/A — <what you saw>`, and save a screenshot
`<main checkout>/docs/qa/shots/<KEY>/NN-<what>-<platform>.jpg`. Something
that moves — a flash, a jump, a double action, a loader that never ends —
also gets a screen recording (`<adb shell screenrecord | xcrun simctl io
<udid> recordVideo>`, ≤ 180 s a file) into
`<main checkout>/docs/qa/video/<KEY>/`. An item this device cannot reach is
N/A with the reason. Anything wrong, on an item or off it: try once more
from a fresh state, write it as a lead and go on — do not chase it.

## When you are done

Stop your app run, `logcat` and `screenrecord`. Undo every change you made
to the device's settings — a proxy, the language, the screen size — and read
each setting back. Leave the app installed and the account as it is.

## Reply — nothing else

`<A worker:>` with SendMessage to `uds:<the main session's address>` — the
address, not a name — loading the tool first if it is deferred; printing the
reply does not count. `<A subagent:>` as your final message. Told to stop
before you are done → stop at once and reply with what you have, ended:
blocked (stopped).

```
Native <platform> · <device, OS> · build <n> (<ref>) · ended: done | blocked (<why>)
Items: <n> ✅ · <n> ❌ · <n> ◐ · <n> N/A — the lines are in <file>
Not reached: <items, and why>

N-01 · issue | warning · severity 1–5 · <screen> · item <NN | none>
Expected: <what should happen>
Actual: <what happened>
Steps: 1. … 2. … 3. … (from the app's start, as a user would do them)
Evidence: <screenshot and video paths>; <logcat or payload lines>
```

`issue` = something is wrong for the user; `warning` = polish. Severity: 5
critical (data loss, blocked flow, money), 4 high, 3 medium, 2 low, 1
trivial. No preamble, no summary, no advice on fixes.

After the reply the main session may send you a lead to replay on this
device: the steps and the medium to capture. Replay them from a fresh state,
capturing from the first step, put back the settings you changed, and reply
the same way.
