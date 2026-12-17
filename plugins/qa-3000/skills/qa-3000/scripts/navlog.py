#!/usr/bin/env python3
"""The navigation log and the navigation-map gate of the qa-3000 plugin.

Usage:
    navlog.py mark <start|deadend|human|done> [arg] [arg2]   (nav_mark.sh)
    navlog.py action "<what>"                                (tap_text_*.sh)
    navlog.py path                                           print the log's path
    navlog.py hook                                           (hooks/hooks.json, stdin = hook input): the map gate

Everything lands in docs/qa/nav/nav-log.jsonl of the app repo's main checkout (QA_NAV_LOG
overrides it), whether the call comes from the hook, from that checkout or from one of its
worktrees, so a removed worktree takes no metrics with it. Every record carries the Claude
session; the hook's records also carry the subagent that acted, so nav_report.py can keep one
session's main agent apart from the charters running beside it.
"""
import glob, json, os, re, shlex, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MARKERS = "/tmp/qa-nav-map-"
# Navigation actions of chrome-devtools and Playwright (Playwright's "browser_" prefix dropped).
WEB_ACTIONS = {"click", "drag", "drop", "fill", "fill_form", "hover", "press_key", "type", "type_text",
               "select_option", "navigate", "navigate_back", "navigate_page", "new_page",
               "handle_dialog", "upload_file", "file_upload"}
# Actions that take the page to a URL: the URL decides whether the page is the app's.
URL_ACTIONS = {"navigate", "navigate_page", "new_page"}
# Scripts run in the page (chrome-devtools evaluate_script, Playwright evaluate / run_code, Claude in Chrome's
# javascript_tool): navigation only when they act on the page — the map itself drives Flutter web by a DOM
# .click() on a semantics node.
SCRIPT_ACTIONS = {"evaluate_script", "evaluate", "run_code", "run_code_unsafe", "javascript_tool", "javascript_exec"}
SCRIPT_NAV = re.compile(r"\.click\(|dispatchEvent\(|pushState\(|location\.(?:href\s*=|assign|replace)|\.goto\(|"
                        r"mouse\.(?:click|down)|keyboard\.(?:press|type)|\.fill\(|\.tap\(")
# Claude in Chrome / Claude Browser: the tools and computer-tool actions that change the page. Reading it
# (screenshots, page text, find, console), opening an empty tab, resizing and recording are not navigation.
CHROME_NAV = {"navigate", "form_input", "upload_image", "left_click", "right_click", "double_click", "triple_click",
              "middle_click", "left_click_drag", "type", "key", "scroll", "hover", "click", "drag", "fill",
              "press_key", "select_option"}
# Dart MCP flutter_driver and the skill's drive.dart (iOS physical device): the commands that move the app.
DRIVER_ACTIONS = {"tap", "enter_text", "scroll", "scrollIntoView", "send_text_input_action"}
DRIVE = re.compile(r"\"command\"\s*:\s*\"(tap|enter_text|scroll\w*)\"")
# adb and axe commands that act on the device (a UI dump or a screenshot only reads it).
ADB_ACT = re.compile(r"\b(input (?:tap|swipe|text|keyevent|draganddrop|motionevent|roll)|am start)\b")
AXE_ACT = re.compile(r"^(tap|swipe|type|key\w*|button)$")
TAP_HELPER = re.compile(r"^tap_text_(android|ios)\.sh$")
# A Bash command is read as shell: only the program a simple command runs counts, so a helper or adb named
# in a cat, a grep, a git diff, a quoted string or a heredoc's body acts on nothing.
SEPARATORS = ";&|()\n"
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)
WRAPPERS = {"env", "sudo", "nohup", "time", "exec", "command", "xargs"}
SHELLS = {"bash", "sh", "zsh"}
TIMEOUTS = {"timeout", "gtimeout"}
# A Read of a map file: the cheap test that keeps the hook from resolving the map on every Read anywhere —
# .claude/qa-3000/nav/<file>.md, the old single-file nav.md, the other nav files nav-<name>.md, pending.md.
MAP_FILE = re.compile(r"/\.claude/qa-3000/nav(?:/[^/]+|-[^/]+)?\.md$|/docs/qa/nav/pending\.md$")


def project_root(base=None):
    """The main checkout of the git repository at base (default: the project dir, else the cwd)."""
    base = base or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    try:
        common = subprocess.run(["git", "-C", base, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        common = ""
    return os.path.dirname(common) if os.path.basename(common) == ".git" else base


def log_path(root=None):
    return os.environ.get("QA_NAV_LOG") or os.path.join(root or project_root(), "docs/qa/nav/nav-log.jsonl")


def append(rec, session=None, root=None):
    rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "session": session or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), **rec}
    path = log_path(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(rec) + "\n")


def _read_marker(who, path):
    import hashlib
    return f"{who}-read-{hashlib.sha1(os.path.realpath(path).encode()).hexdigest()[:12]}"


def _mtime(p):
    try:
        return os.stat(p).st_mtime_ns
    except OSError:
        return None


def map_info(sid):
    """The files of the map (read-set) and its hosts, for the project this session works in. Cached per
    session and checked by mtimes — the map files, the map folder and pending.md's folder, so an added file
    or an edited Settings refreshes it — so a click costs a few stat calls, not git and a parse of the map."""
    base = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    key = base + "|" + os.environ.get("QA_NAV_MAP", "")
    path = f"{MARKERS}{sid}-cache.json"
    try:
        with open(path) as f:
            c = json.load(f)
        if c["key"] == key and all(_mtime(p) == t for p, t in c["stamps"].items()):
            return c
    except Exception:
        pass
    import nav_graph
    root = project_root(base)
    files = nav_graph.read_set(root)
    mp = nav_graph.default_map(root)
    settings = nav_graph.load(nav_graph.map_files(mp), with_pending=False).settings if os.path.exists(mp) else {}
    watch = files + [mp, os.path.dirname(nav_graph.map_base(mp)), os.path.join(root, "docs/qa/nav")]
    c = {"key": key, "root": root, "files": files, "hosts": nav_graph._split_list(settings.get("hosts", "")),
         "stamps": {p: _mtime(p) for p in watch}}
    try:
        with open(path, "w") as f:
            json.dump(c, f)
    except OSError:
        pass
    return c


def _text(v):
    """Every string in a tool response (a string, content blocks, a dict of fields), joined."""
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return "\n".join(_text(x) for x in v.values())
    if isinstance(v, list):
        return "\n".join(_text(x) for x in v)
    return ""


def _whole_file_in(text, path):
    """Did the Read return the file itself? Its first and last lines must be in the response — a "file
    unchanged" stub, an error or a cut-off read does not put the map into the context."""
    try:
        lines = [l.strip()[:200] for l in open(path, encoding="utf-8").read().splitlines() if l.strip()]
    except OSError:
        return False
    return not lines or (lines[0] in text and lines[-1] in text)


def _with_scheme(url):
    return url if re.match(r"^[a-z][\w+.-]*://|^(?:about|data|javascript|blob|chrome|view-source):", url) \
        else "https://" + url


def foreign(url, hosts):
    """A page outside the app: not http(s), or a host the map's `hosts` does not list."""
    from urllib.parse import urlsplit
    url = _with_scheme(url)
    if not url.startswith(("http:", "https:")):
        return True
    host = (urlsplit(url).hostname or "").lower()
    return bool(hosts) and not any(host == h or host.endswith("." + h) for h in hosts)


def _pages(who):
    try:
        with open(who + "-pages.json") as f:
            return json.load(f)
    except Exception:
        return {"sel": "", "urls": {}}


def _save_pages(who, st):
    try:
        with open(who + "-pages.json", "w") as f:
            json.dump(st, f)
    except OSError:
        pass


def _tab(ti, st):
    """The tab an action acts on: the one it names (pageId, tabId), else the selected one."""
    t = ti.get("pageId", ti.get("tabId", ti.get("tab_id")))
    return str(t) if t not in (None, "") else st.get("sel", "")


def track_pages(who, tool, ti, resp):
    """After a browser call: which page is where. chrome-devtools lists every page with its URL and marks
    the selected one; Playwright prints the current page's URL and lists its tabs."""
    st, text = _pages(who), _text(resp)
    rows = []
    for i, rest in re.findall(r"^(\d+): (.*)$", text, re.M):   # "13: Title (https://…) [selected]", "11: about:blank"
        u = re.search(r"\(((?:[a-z][\w+.-]*://|about:|data:|chrome:)[^\s)]*)\)", rest) \
            or re.match(r"((?:[a-z][\w+.-]*://|about:|data:|chrome:)\S*)", rest)
        if u:
            rows.append((i, u.group(1), rest))
    if rows and "chrome-devtools__" in tool:
        st["urls"] = {i: u for i, u, _ in rows}
        st["sel"] = next((i for i, _, rest in rows if "[selected]" in rest), st.get("sel", ""))
    tabs = re.findall(r"^- (\d+): (\(current\) )?.*\(((?:[a-z][\w+.-]*://|about:)[^\s)]*)\)\s*$", text, re.M)
    if tabs and "playwright__" in tool:
        st["urls"] = {i: u for i, _, u in tabs}
        st["sel"] = next((i for i, cur, _ in tabs if cur), st.get("sel", ""))
    m = re.search(r"Page URL: (\S+)", text)
    if m and "playwright__" in tool:
        st["urls"][st.get("sel", "")] = m.group(1)
    _save_pages(who, st)


def _commands(cmd):
    """The simple commands of a shell line, each a list of words. A heredoc's body is data, not commands;
    a line shlex cannot parse (an unbalanced quote) is split on separators and blanks instead."""
    cmd = HEREDOC.sub(lambda m: m.group(3), cmd).replace("\\\n", " ")
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=SEPARATORS)
        lex.whitespace, lex.whitespace_split, lex.commenters = " \t\r", True, ""
        tokens = list(lex)
    except ValueError:
        return [part.split() for part in re.split(f"[{re.escape(SEPARATORS)}]+", cmd) if part.split()]
    out, cur = [], []
    for tok in tokens:
        if tok and all(ch in SEPARATORS for ch in tok):
            if cur:
                out.append(cur)
            cur = []
        else:
            cur.append(tok)
    return out + ([cur] if cur else [])


def _program(words):
    """The program a simple command runs and its arguments, past VAR=value, env / sudo / timeout N and a shell
    running a file. A shell's -c script comes back as ("-c", [script])."""
    i, n = 0, len(words)
    while i < n:
        base = os.path.basename(words[i])
        if re.match(r"^[A-Za-z_]\w*=", words[i]):
            i += 1
        elif base in WRAPPERS or base in SHELLS:
            i += 1
            while i < n and words[i].startswith("-"):
                if base in SHELLS and re.match(r"^-\w*c\w*$", words[i]) and i + 1 < n:
                    return "-c", [words[i + 1]]
                i += 1
        elif base in TIMEOUTS:
            i += 1
            while i < n and not re.match(r"^\d+(\.\d+)?[smhd]?$", words[i]):
                i += 1
            i += 1
        else:
            return base, words[i + 1:]
    return "", []


def shell_action(cmd, depth=0):
    """What a Bash command does to the device, as (action, logs_itself), or None when it acts on nothing.
    The tap helpers log their own taps; adb input / am start, axe and drive.dart are logged by the hook."""
    for words in _commands(cmd):
        prog, args = _program(words)
        if prog == "-c":
            hit = shell_action(args[0], depth + 1) if depth < 2 else None
            if hit:
                return hit
        elif TAP_HELPER.match(prog):
            return "shell:" + prog, True
        elif prog == "adb" and ADB_ACT.search(" ".join(args)):
            return "shell:" + " ".join(["adb"] + args)[:60], False
        elif prog == "axe" and args and AXE_ACT.match(args[0]):
            return "shell:axe " + args[0], False
        elif prog == "dart" and any(os.path.basename(a) == "drive.dart" for a in args):
            m = DRIVE.search(" ".join(args))
            if m:
                return "shell:drive.dart " + m.group(1), False
    return None


def hook():
    """The map gate and the navigation log.
    PostToolUse on Read: an agent read a file of the map in full — remember it.
    PostToolUse on a browser call: remember which tab shows which URL.
    PreToolUse on a navigation action in the app: refuse it until this agent has read every file of the map
    (nav_graph.py read-set); once it has, log the action. Actions outside the app (a tab on a host the map
    does not list, a local file) are neither refused nor logged.
    SessionStart (compact): forget what the main agent read — the compaction took the map out of its context
    (a subagent keeps its own context, and its marks)."""
    try:
        d = json.load(sys.stdin)
    except Exception:
        return
    sid = d.get("session_id", "x")
    agent = d.get("agent_id") or ""
    who = f"{MARKERS}{sid}-{agent or 'main'}"
    event = d.get("hook_event_name")
    if event == "SessionStart":
        for m in glob.glob(f"{MARKERS}{sid}-main-read-*"):
            try: os.remove(m)
            except OSError: pass
        return
    tool = d.get("tool_name", ""); ti = d.get("tool_input", {}) or {}
    if event == "PostToolUse":
        if tool == "Read":
            fp = os.path.realpath(str(ti.get("file_path", "")))
            if not MAP_FILE.search(fp) and not os.environ.get("QA_NAV_MAP"):
                return
            try:
                if fp not in {os.path.realpath(f) for f in map_info(sid)["files"]}:
                    return
                # What counts is the content that came back: its first and last lines (a part, an error or
                # a "file unchanged" stub does not count). Without a response, the call's own range decides.
                if "tool_response" in d:
                    if not _whole_file_in(_text(d["tool_response"]), fp):
                        return
                elif ti.get("offset") or ti.get("limit"):
                    return
                open(_read_marker(who, fp), "w").close()
            except Exception:
                pass
        else:
            track_pages(who, tool, ti, d.get("tool_response"))
        return
    web = re.search(r"(?:chrome-devtools__|playwright__browser_)(\w+)$", tool)
    chrome = tool.startswith(("mcp__Claude_Browser__", "mcp__claude-in-chrome__"))
    self_logging, url, act = False, None, ""
    if tool == "Bash":
        hit = shell_action(str(ti.get("command", "")))
        if not hit: return
        action, self_logging = hit
    elif web or chrome:
        act = web.group(1) if web else (ti.get("action") or tool.split("__")[-1])
        name = web.group(1) if web else tool.split("__")[-1]
        if act in SCRIPT_ACTIONS or name in SCRIPT_ACTIONS:
            # A script counts only when it acts on the page: a DOM click, a history push, a typed key.
            if not SCRIPT_NAV.search(json.dumps(ti)): return
            action = "web:script-" + name
        elif (act if web else (act if name == "computer" else name)) in (WEB_ACTIONS if web else CHROME_NAV):
            if act in URL_ACTIONS or name in URL_ACTIONS or act == "navigate_back":
                # back / forward / reload go to a page nobody named: unknown, so it counts as the app's.
                u = str(ti.get("url") or "")
                kind = str(ti.get("type") or "")
                url = "" if act == "navigate_back" or kind in ("back", "forward", "reload") \
                    or u.lower() in ("back", "forward", "") else u
            action = "web:" + act + (":" + url[:80] if url else "")
        else:
            return
    elif tool == "mcp__Claude_Code_iOS_Simulator__control":
        a = ti.get("action", "")
        if a in ("screenshot", "attach", "detach"): return
        action = "ios:" + a
    elif tool == "mcp__dart__flutter_driver":
        c = ti.get("command", "")
        if c not in DRIVER_ACTIONS: return
        action = "flutter:" + c + ":" + str(ti.get("text") or ti.get("label") or ti.get("keyValueString") or ti.get("type") or "")[:40]
    else:
        return
    try:
        info = map_info(sid)
    except Exception:
        return                                # a broken map must not stop the agent: no gate, no log
    files, root = info["files"], info["root"]
    if not files:
        return                                # no map for this project: the hook does nothing
    if action.startswith("web:"):
        # A tab outside the app's hosts (a Jira page, a local file) is not navigation in the app. Each tab
        # keeps its own: a click goes to the tab it names, else to the selected one; a tab nobody has seen
        # a URL for counts as the app's, so an unknown page is gated rather than let through.
        st = _pages(who)
        tab = _tab(ti, st)
        if url is not None:                   # the action takes the tab to a URL (or back / forward)
            if act == "new_page":
                tab = st["sel"] = "new"       # the new page's id comes with the response (track_pages)
            st["urls"][tab] = url
            _save_pages(who, st)
        page = st["urls"].get(tab) or ""
        if page and foreign(page, info["hosts"]):
            return
    unread = [f for f in files if not os.path.exists(_read_marker(who, f))]
    if unread:
        scripts = os.path.dirname(os.path.abspath(__file__))
        reason = ("The QA navigation map is not in this agent's context yet, and this action navigates the app. "
                  "Read each of these files in full with the Read tool (no offset or limit), then repeat the action — "
                  "the routes, gotchas and dead ends in them are how to get where you are going:\n"
                  + "\n".join(f"- {f}" for f in unread)
                  + "\nIf Read answers that a file is unchanged since an earlier read, read it again with offset 1 and "
                    "a limit above its length: the gate counts the content that comes back."
                  + f"\nAfter that, `{scripts}/nav_graph.py path <screen>` gives the chain of routes to a screen "
                    "(reference/navigation.md).")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason[:9000]}}))
        return
    if not self_logging:
        try: append({"action": action, **({"agent": agent} if agent else {})}, session=sid, root=root)
        except Exception: pass


def main(argv):
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "hook":
        hook()
    elif cmd == "mark" and args:
        append({"mark": args[0], "arg": args[1] if len(args) > 1 else "", "arg2": args[2] if len(args) > 2 else ""})
    elif cmd == "action" and len(args) == 1:
        append({"action": args[0]})
    elif cmd == "path":
        print(log_path())
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
