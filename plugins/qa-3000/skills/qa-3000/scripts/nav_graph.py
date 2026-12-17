#!/usr/bin/env python3
"""The navigation map as a graph: screens are nodes, routes are edges.

A map lives in the app's repo: `.claude/qa-3000/nav/` — a folder of markdown files: `00-map.md` (intro,
Settings, Journey), one file per journey stage (its screens and the routes that end there),
`dead-ends.md` — or, in the old layout, one `.claude/qa-3000/nav.md`. QA_NAV_MAP overrides the path. The
app's other nav files sit beside it as `.claude/qa-3000/nav-<name>.md`; the pictures as
`.claude/qa-3000/nav.graph.svg` and `nav.graph.md`. Markdown with `- key: value` lines, so it needs no
YAML parser and stays readable on GitHub (start one from `<skill>/templates/nav/`):

  ## Settings   - start / jump-screens / route-packages / route-exclude / route-alias / product-map / hosts
  ## Journey    - <stage>: screen ids, left to right (the columns of the picture)
  ## Screens    ### <screen-id>  - route, what, code, pm, platforms, leads-to (generated from code)
  ## Routes     ### NAV-<name>   - from, to, via (screen ids), pm, goal, entry, steps, alt, done-when,
                                  gotchas, verified
  ## Dead ends  | What | Where | Use instead |

The app repo's `docs/qa/nav/pending.md` is read along with the map.

Usage (run in the app's checkout; the map defaults to its .claude/qa-3000/nav/; --map <folder or file>
picks another, --repo <checkout> another app):
  nav_graph.py read-set                  the files an agent reads in full before it navigates (the hook's list)
  nav_graph.py index                     one line per screen, route and dead end
  nav_graph.py show <id>|dead-ends       a route, a screen (with its routes in and out) or the table
  nav_graph.py find <text>               every entry and dead end that mentions <text>
  nav_graph.py path <screen|NAV-id> [--from <screen>] [--platform web|android|ios]
                                         the chain of routes from --from (default: the map's start)
  nav_graph.py coverage [--repo <app>]   product-map paths with a route / reached only in code / none
  nav_graph.py check [--repo <app>]      references, duplicates, required fields, stale pictures; exit 1 on errors
  nav_graph.py scaffold --repo <app> [--write]
                                         screens and code transitions from the app's GoRouter code
  nav_graph.py restage [--write]         rewrite the stage files from ## Journey (after a Journey edit)
  nav_graph.py prune [--write]           drop from pending.md what the map already holds as it is
  nav_graph.py picture [--write|--check] nav.graph.svg (ELK, run by bun) and nav.graph.md beside the map
  nav_graph.py diff [--base <ref>]       what this checkout changed in its map since its merge-base with
                                         <ref> (default origin/main): a section for the PR description, a
                                         Mermaid picture and a list — paste it into the description
"""
import glob, heapq, json, os, re, sys

FIELD = re.compile(r"^- ([a-z][a-z-]*): ?(.*)$")
STATUSES = ("broken", "stale", "unverified", "ok")
# A hop's cost when the path finder chains routes: a walked route, one that may have drifted,
# one only taken from code or the e2e suite, a transition seen only in code (label unknown).
COST = {"ok": 1, "stale": 2, "unverified": 2, "code": 4}


# ── parsing ──────────────────────────────────────────────────────────────────────────────────

class Map:
    def __init__(self):
        self.settings, self.screens, self.routes, self.deadends = {}, {}, {}, []
        self.files, self.dead_header, self.has_screens = [], [], False
        self.extra = {}   # id -> pending.md entries for an id the map already has (updates)
        self.journey = []  # [(stage, [screen ids])] in the user's order, left to right

    def is_graph(self):
        return self.has_screens


def _split_list(v):
    return [x.strip() for x in re.split(r"[,;]", v) if x.strip() and x.strip() not in ("—", "-", "none")]


def parse_into(m, path, pending=False):
    """Read one map file into m. Entries keep their raw text, so show prints them as written."""
    m.files.append(path)
    section, entry, rows = "", None, None
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    def close():
        if entry is not None:
            entry["raw"] = "\n".join(entry["raw"]).rstrip()
            kind = entry.pop("_kind")
            target = m.screens if kind == "screen" else m.routes
            if pending and entry["id"] in target:
                m.extra.setdefault(entry["id"], []).append(entry)
            else:
                target.setdefault(entry["id"], entry)
    for line in lines:
        if line.startswith("## "):
            close(); entry = None
            title = line[3:].strip().lower()
            section = ("settings" if title.startswith("settings") else "screens" if title.startswith("screens")
                       else "journey" if title.startswith("journey")
                       else "dead" if title.startswith("dead ends") else "routes" if "route" in title else title)
            if section == "screens":
                m.has_screens = True
            rows = None
            continue
        if line.startswith("### "):
            close()
            head = line[4:].strip()
            eid = head.split()[0] if head else ""
            kind = "screen" if section == "screens" and not eid.startswith("NAV-") else "route"
            entry = {"id": eid, "title": head, "raw": [line], "_kind": kind, "pending": pending,
                     "file": path}
            continue
        if section == "dead" and not line.startswith("|"):
            rows = None                          # a new table starts with its own header
        if section == "dead" and line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            if rows is None:
                rows = [c.lower() for c in cells]
                m.dead_header = m.dead_header or cells
                continue
            m.deadends.append({"cells": cells, "row": dict(zip(rows, cells)), "pending": pending})
            continue
        f = FIELD.match(line)
        if section == "settings" and f and entry is None:
            m.settings[f.group(1)] = f.group(2).strip()
            continue
        if section == "journey" and f and entry is None and not pending:
            m.journey.append((f.group(1), _split_list(f.group(2))))
            continue
        if entry is not None:
            entry["raw"].append(line)
            if f:
                entry[f.group(1)] = f.group(2).strip()
    close()


PLATFORM = re.compile(r"\b(web|android|ios)\b")


def _platforms(entry):
    """The platforms of `entry: where · platforms · account`: the first segment that starts with one
    (an account segment like "a web subscriber" must not count), else any platform word in the entry."""
    for seg in entry.split("·"):
        seg = seg.strip().lower()
        if re.match(r"(web|android|ios)\b", seg):
            return set(PLATFORM.findall(seg))
    return set(PLATFORM.findall(entry.lower())) or {"any"}


def finish(m):
    for r in m.routes.values():
        v = r.get("verified", "").lower()
        r["status"] = next((s for s in STATUSES if re.search(r"\b" + s + r"\b", v)), "ok" if v else "unverified")
        r["platforms"] = _platforms(r.get("entry", ""))
    for r in m.routes.values():
        r["pm"] = _split_list(r.get("pm", "")) if isinstance(r.get("pm"), str) else r.get("pm", [])
        r["via"] = _split_list(r.get("via", "")) if isinstance(r.get("via"), str) else r.get("via", [])
    for s in m.screens.values():
        s["pm"] = _split_list(s.get("pm", ""))
        s["leads"] = _split_list(s.get("leads-to", ""))
    return m


def load(maps, with_pending=True, repo=None):
    m = Map()
    for p in maps:
        parse_into(m, p)
    if with_pending:
        pend = pending_path(repo)
        if pend and os.path.isfile(pend):
            parse_into(m, pend, pending=True)
    return finish(m)


# ── where things are ─────────────────────────────────────────────────────────────────────────

def app_root(repo=None):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import navlog
    return navlog.project_root(repo)


def map_files(path):
    """A map is a folder of .md files — the journey, one file per stage, the dead ends — or, in the old
    layout, one .md file."""
    if os.path.isdir(path):
        return sorted(os.path.join(path, f) for f in os.listdir(path) if f.endswith(".md"))
    return [path]


def map_base(path):
    """.claude/qa-3000/nav(/ or .md) -> .claude/qa-3000/nav: where the pictures go, next to the map."""
    p = path.rstrip("/")
    return p[:-3] if p.endswith(".md") else p


MAP_DIR = os.path.join(".claude", "qa-3000")   # in the app repo: the map, its other nav files, the pictures


def default_map(repo=None):
    """The app's map: QA_NAV_MAP, else <app repo>/.claude/qa-3000/nav/ (a folder), else …/nav.md."""
    env = os.environ.get("QA_NAV_MAP")
    if env:
        return env
    base = os.path.join(app_root(repo), MAP_DIR, "nav")
    return base if os.path.isdir(base) else base + ".md"


def read_set(repo=None, mp=None):
    """Every file an agent reads before it navigates: the map, the other nav files of the app
    (nav-<name>.md: say, the overlays its e2e suite clears and its test personas), and the app repo's
    pending.md. The pictures are not in it."""
    mp = mp or default_map(repo)
    files = map_files(mp) if os.path.exists(mp) else []
    base = map_base(mp)
    extra = sorted(f for f in glob.glob(base + "-*.md") if not f.endswith(".graph.md"))
    pend = pending_path(repo)
    return [f for f in files + extra + ([pend] if pend and os.path.isfile(pend) else []) if os.path.isfile(f)]


def pending_path(repo=None):
    try:
        return os.path.join(app_root(repo), "docs/qa/nav/pending.md")
    except Exception:
        return None


# ── index / show ─────────────────────────────────────────────────────────────────────────────

def _cut(s, n):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def incoming(m):
    """Screen -> routes that reach it: its `to` or one of the screens it passes (`via`)."""
    inc = {}
    for r in m.routes.values():
        if r.get("to") and r["status"] != "broken":
            for t in [r["to"], *r.get("via", [])]:
                inc.setdefault(t, []).append(r["id"])
    return inc


def code_incoming(m):
    inc = {}
    for s in m.screens.values():
        for t in s["leads"]:
            inc.setdefault(t, []).append(s["id"])
    return inc


def index(m, cmd="nav_graph.py"):
    out = []
    names = ", ".join(os.path.basename(f) for f in m.files)
    me = cmd
    out.append(f"Navigation map index ({names}): {len(m.screens)} screens, {len(m.routes)} routes, "
               f"{len(m.deadends)} dead ends — one line each. The entries themselves are in the map files "
               f"(`{me} read-set` lists them); `{me} show <id>` prints one, `{me} find <text>` searches them, "
               f"`{me} path <screen-id> [--from <screen-id>] [--platform web|android|ios]` chains routes to a screen. "
               f"(pending) = only in the app repo's docs/qa/nav/pending.md; (+pending) = pending.md updates it.")
    if m.is_graph():
        inc, cinc = incoming(m), code_incoming(m)
        out.append("\nScreens (route and what it shows: show <screen-id>; ~ = reached only in code, "
                   "* = nothing reaches it yet):")
        names, free = [], {m.settings.get("start", "home"), *_split_list(m.settings.get("jump-screens", ""))}
        for s in sorted(m.screens.values(), key=lambda x: x["id"]):
            names.append(s["id"] + ("" if s["id"] in inc or s["id"] in free else "~" if s["id"] in cinc else "*"))
        line = "  "
        for n in names:
            if len(line) + len(n) > 110:
                out.append(line.rstrip(", ")); line = "  "
            line += n + ", "
        out.append(line.rstrip(", "))
        out.append("\nRoutes — id: from → to · platforms · status · goal:")
        for r in m.routes.values():
            plats = ",".join(sorted(r["platforms"]))
            pend = " (pending)" if r["pending"] else " (+pending)" if r["id"] in m.extra else ""
            out.append(f"  {r['id']}{pend}: {r.get('from', '?')} → {r.get('to', '?')} · {plats} · {r['status']} · "
                       f"{_cut(r.get('goal', ''), 75)}")
    else:
        out.append("\nRoutes — id: goal · entry:")
        for r in m.routes.values():
            pend = " (pending)" if r["pending"] else ""
            out.append(f"  {r['id']}{pend}: {_cut(r.get('goal', ''), 80)} · {_cut(r.get('entry', ''), 70)}")
    if m.deadends:
        out.append("\nDead ends — where: what (the way around: show dead-ends):")
        for d in m.deadends:
            c = d["cells"]
            where = c[1] if len(c) > 1 else ""
            out.append(f"  {_cut(where, 16)}: {_cut(c[0], 85)}")
    return "\n".join(out)


def show(m, key):
    if key in ("dead-ends", "deadends", "dead"):
        hdr = m.dead_header or ["What", "Where", "Use instead"]
        lines = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
        lines += ["| " + " | ".join(d["cells"]) + " |" for d in m.deadends]
        return "\n".join(lines)
    if key in m.routes:
        r = m.routes[key]
        out = [r["raw"]]
        if r["pending"]:
            out.insert(0, "(from pending.md)")
        out += ["\n(update in pending.md)\n" + e["raw"] for e in m.extra.get(key, [])]
        return "\n".join(out)
    if key in m.screens:
        s = m.screens[key]
        out = [s["raw"]]
        into = [r for r in m.routes.values() if r.get("to") == key]
        outof = [r for r in m.routes.values() if r.get("from") == key]
        if into:
            out.append("\nRoutes in: " + ", ".join(f"{r['id']} (from {r.get('from')}, {r['status']})" for r in into))
        if outof:
            out.append("Routes out: " + ", ".join(f"{r['id']} (to {r.get('to')})" for r in outof))
        ci = code_incoming(m).get(key)
        if ci:
            out.append("Reached in code from: " + ", ".join(ci))
        if not into:
            out.append(f"\nNo route ends here yet. `nav_graph.py path {key}` shows the nearest way.")
        return "\n".join(out)
    hits = [i for i in list(m.routes) + list(m.screens) if key.lower() in i.lower()]
    return "Not found: " + key + (". Did you mean: " + ", ".join(hits[:10]) if hits else "")


def find(m, text):
    """Entries whose text holds `text` (case-insensitive): the way to search the map for a word."""
    q = text.lower()
    hits = [e for e in [*m.screens.values(), *m.routes.values()] if q in e["raw"].lower()]
    rows = [d for d in m.deadends if q in " ".join(d["cells"]).lower()]
    out = [f"{len(hits)} entries and {len(rows)} dead ends mention \"{text}\":"]
    for e in hits:
        line = next((l for l in e["raw"].split("\n")[1:] if q in l.lower()), e["raw"].split("\n")[0])
        out.append(f"  {e['id']}: {_cut(line, 150)}")
    out += [f"  dead end — {_cut(d['cells'][0], 140)}" for d in rows]
    return "\n".join(out)


# ── path finding ─────────────────────────────────────────────────────────────────────────────

def edges(m, platform=None):
    """(from, to, kind, ref, cost): routes first, then code transitions with no route on them."""
    es, covered = [], set()
    for r in m.routes.values():
        if not r.get("from") or not r.get("to") or r["status"] == "broken":
            continue
        if platform and not (platform in r["platforms"] or "any" in r["platforms"]):
            continue
        es.append((r["from"], r["to"], "route", r["id"], COST.get(r["status"], 2)))
        covered.add((r["from"], r["to"]))
        for v in r.get("via", []):               # a screen the route passes: reach it by walking the route
            es.append((r["from"], v, "route", r["id"], COST.get(r["status"], 2)))
            covered.add((r["from"], v))
    for s in m.screens.values():
        for t in s["leads"]:
            if (s["id"], t) not in covered:
                es.append((s["id"], t, "code", s["id"], COST["code"]))
    return es


def find_path(m, target, start, platform=None):
    adj = {}
    for e in edges(m, platform):
        adj.setdefault(e[0], []).append(e)
    if platform in (None, "web"):              # a URL opens from any state
        for j in _split_list(m.settings.get("jump-screens", "")):
            if j in m.screens and j != start:
                adj.setdefault(start, []).append((start, j, "jump", j, 1))
    best, heap, prev = {start: 0}, [(0, start)], {}
    while heap:
        c, n = heapq.heappop(heap)
        if n == target:
            break
        if c > best.get(n, 1e9):
            continue
        for e in adj.get(n, []):
            nc = c + e[4]
            if nc < best.get(e[1], 1e9):
                best[e[1]], prev[e[1]] = nc, e
                heapq.heappush(heap, (nc, e[1]))
    if target != start and target not in prev:
        return None
    chain, n = [], target
    while n != start:
        e = prev[n]; chain.append(e); n = e[0]
    return list(reversed(chain))


def path(m, target, start=None, platform=None):
    start = start or m.settings.get("start", "home")
    via = None
    if target in m.routes:                      # a route: reach its start, then take it
        via, target = target, m.routes[target].get("from")
        if not target:
            return show(m, via)
    if target not in m.screens:
        return show(m, target)
    chain = find_path(m, target, start, platform)
    out = []
    if chain is None:
        into = [r for r in m.routes.values() if r.get("to") == target and r["status"] != "broken"]
        out.append(f"No chain from {start} to {target}" + (f" on {platform}" if platform else "") + ".")
        code_from = code_incoming(m).get(target, [])
        if into:
            out.append("Routes that end there start elsewhere — reach their start first:")
            out += ["", *[r["raw"] for r in into]]
        elif code_from:
            out.append(f"The code reaches it from {', '.join(code_from)}, but no route leads to "
                       + ("that screen" if len(code_from) == 1 else "those screens")
                       + " yet: search from there, then add the route to pending.md.")
        else:
            out.append("No route and no code transition reaches it: search, then add the route to pending.md.")
        return "\n".join(out)
    hops = chain + ([(target, m.routes[via]["to"], "route", via, 0)] if via else [])
    out.append(f"{start} → " + " → ".join(h[1] for h in hops) + (f"  ({platform})" if platform else ""))
    for h in hops:
        if h[2] == "route":
            out.append("\n" + m.routes[h[3]]["raw"])
        elif h[2] == "jump":
            out.append(f"\n{h[0]} → {h[1]}: {m.screens[h[1]].get('what', 'a jump')}")
        else:
            code = m.screens[h[0]].get("code", "")
            out.append(f"\n{h[0]} → {h[1]}: only seen in code ({code}) — the label is not in the map yet; find it on "
                       f"the screen and add the route to pending.md.")
    return "\n".join(out)


# ── product map coverage ─────────────────────────────────────────────────────────────────────

def product_map(m, repo=None):
    rel = m.settings.get("product-map")
    if not rel:
        return None, None
    p = os.path.join(app_root(repo), rel)
    if not os.path.isfile(p):
        return p, None
    ids, titles, cur = [], {}, None
    for line in open(p, encoding="utf-8"):
        a = re.match(r"^\s*- id:\s*(\S+)", line)
        if a:
            cur = a.group(1); ids.append(cur); continue
        b = re.match(r"^\s*title:\s*(.+)$", line)
        if b and cur and cur not in titles:
            titles[cur] = b.group(1).strip().strip('"')
        if re.match(r"^exclusions:", line):
            break
    return p, [(i, titles.get(i, "")) for i in ids]


def coverage(m, repo=None):
    p, pm = product_map(m, repo)
    if pm is None:
        return None, ("no product map: " + (p or "no `product-map` in Settings"))
    start = m.settings.get("start", "home")
    live = [r for r in m.routes.values() if r["status"] in ("ok", "stale")]
    paper = [r for r in m.routes.values() if r["status"] == "unverified"]

    def reached(pid, rs):
        scr = {s["id"] for s in m.screens.values() if pid in s["pm"]}
        return any(pid in r["pm"] or r.get("to") in scr or scr & set(r.get("via", [])) for r in rs) or start in scr
    cinc = code_incoming(m)
    res = {"walked": [], "unverified": [], "code": [], "none": []}
    for pid, title in pm:
        if reached(pid, live):
            res["walked"].append(pid)
        elif reached(pid, paper):
            res["unverified"].append(pid)
        elif any(s["id"] in cinc for s in m.screens.values() if pid in s["pm"]):
            res["code"].append(pid)
        else:
            res["none"].append(pid)
    n, w, u = len(pm), len(res["walked"]), len(res["unverified"])
    line = (f"product map: {w + u}/{n} paths have a route ({w} walked live, {u} only from code or the e2e suite) · "
            f"{len(res['code'])} reached only in code · {len(res['none'])} none")
    return res, line


# ── check ────────────────────────────────────────────────────────────────────────────────────

def check(m, repo=None, use_product_map=True):
    errs, warns = [], []
    seen = {}
    for f in [f for f in m.files if not f.endswith("pending.md")]:
        for line in open(f, encoding="utf-8"):
            if line.startswith("### "):
                i = line[4:].split()[0] if line[4:].split() else ""
                seen.setdefault(i, []).append(os.path.basename(f))
    errs += [f"{i} defined {len(fs)} times ({', '.join(fs)})" for i, fs in seen.items() if len(fs) > 1]
    if m.is_graph():
        for r in m.routes.values():
            for k in ("from", "to"):
                v = r.get(k)
                if not v:
                    errs.append(f"{r['id']}: no `{k}:`")
                elif v not in m.screens:
                    errs.append(f"{r['id']}: `{k}: {v}` is not a screen")
            for k in ("goal", "steps", "verified"):
                if not r.get(k):
                    errs.append(f"{r['id']}: no `{k}:`")
            for v in r.get("via", []):
                if v not in m.screens:
                    errs.append(f"{r['id']}: `via: {v}` is not a screen")
        for s in m.screens.values():
            for t in s["leads"]:
                if t not in m.screens:
                    errs.append(f"screen {s['id']}: leads-to {t} is not a screen")
        if use_product_map:
            p, pm = product_map(m, repo)
            if pm is not None:
                known = {i for i, _ in pm}
                for e in list(m.screens.values()) + list(m.routes.values()):
                    for i in e["pm"]:
                        if i not in known:
                            errs.append(f"{e['id']}: pm {i} is not in {os.path.basename(p)}")
        if m.journey:
            placed = {}
            for stage, ids in m.journey:
                for i in ids:
                    if i not in m.screens:
                        errs.append(f"journey {stage}: {i} is not a screen")
                    elif i in placed:
                        errs.append(f"journey: {i} is in both {placed[i]} and {stage}")
                    placed.setdefault(i, stage)
            unplaced = [s for s in m.screens if s not in placed]
            if unplaced:
                warns.append(f"{len(unplaced)} screens in no journey stage (drawn last): " + ", ".join(unplaced))
        inc = incoming(m)
        skip = {m.settings.get("start", "home"), *_split_list(m.settings.get("jump-screens", ""))}
        lonely = [s for s in m.screens if s not in inc and s not in skip]
        if lonely:
            warns.append(f"{len(lonely)} screens with no route in: " + ", ".join(lonely))
    return errs, warns


# ── scaffold from the app's code ─────────────────────────────────────────────────────────────

CONST = re.compile(r"static\s+(?:const\s+|final\s+)?(?:String\s+)?(?:get\s+)?(\w+)\s*(?:\(\))?\s*(?:=>|=)\s*"
                   r"((?:'[^']*'\s*|\"[^\"]*\"\s*)+|[A-Z]\w*\.\w+\s*);")
CLASS = re.compile(r"^(?:abstract\s+|final\s+|sealed\s+|base\s+)*class\s+(\w+)", re.M)
PATH_ARG = re.compile(r"\bpath:\s*(?:'([^']*)'|\"([^\"]*)\"|([A-Za-z_]\w*(?:\.\w+)?))")
PATH_IDENT = re.compile(r"[A-Za-z_]\w*(?:\.\w+)?")
NAV_CALL = re.compile(r"(?:context|GoRouter\.of\(context\)|\brouter|_router|appRouter|AppRouter\.router)\s*\.\s*"
                      r"(?:go|push|pushReplacement|replace)\s*(?:<[^>]*>)?\(\s*([A-Z]\w*)\.(\w+)")


SCREEN_CLASS = re.compile(r"(Screen|Page|Container|View|Sheet|Dialog|Tab)$")


def _last_segment(route):
    parts = [p for p in route.split("?")[0].strip("/").split("/") if p and not p.startswith(":") and "$" not in p]
    return parts[-1] if parts else ""


def screen_id(route):
    parts = [p for p in route.strip("/").split("/") if p and not p.startswith(":")]
    return re.sub(r"-+", "-", "-".join(parts).replace("_", "-")) or "root"


def dart_roots(m, repo):
    root = app_root(repo)
    roots = [("", os.path.join(root, "lib"))]
    pc = os.path.join(root, ".dart_tool/package_config.json")
    want = _split_list(m.settings.get("route-packages", ""))
    if want and os.path.isfile(pc):
        for p in json.load(open(pc)).get("packages", []):
            if p["name"] in want:
                u = p["rootUri"]
                u = u[7:] if u.startswith("file://") else os.path.normpath(os.path.join(root, ".dart_tool", u))
                roots.append((p["name"], os.path.join(u, "lib")))
    missing = [w for w in want if w not in [r[0] for r in roots]]
    return root, roots, missing


def scan(m, repo):
    """Routes (screen id → route, file) and code transitions (screen id → screen ids) of the app."""
    root, roots, missing = dart_roots(m, repo)
    consts, files = {}, []
    for pkg, d in roots:
        for f in glob.glob(os.path.join(d, "**", "*.dart"), recursive=True):
            if f.endswith((".g.dart", ".freezed.dart")):
                continue
            src = open(f, encoding="utf-8", errors="replace").read()
            classes = [(mm.start(), mm.group(1)) for mm in CLASS.finditer(src)]
            rel = (f"package:{pkg}/" + os.path.relpath(f, d)) if pkg else os.path.relpath(f, root)
            files.append((f, rel, src, classes))
            for c in CONST.finditer(src):
                owner = next((n for s, n in reversed(classes) if s < c.start()), "")
                v = c.group(2).strip()
                val = ("${" + v + "}") if v[0] not in "'\"" else "".join(a or b for a, b in re.findall(r"'([^']*)'|\"([^\"]*)\"", v))
                consts[f"{owner}.{c.group(1)}"] = (val, rel, owner)

    def resolve(v, owner, depth=0):
        if depth > 5:
            return v
        v = re.sub(r"\$\{(\w+)\.(\w+)\}", lambda x: resolve(consts.get(f"{x.group(1)}.{x.group(2)}", (x.group(0),))[0],
                                                            x.group(1), depth + 1), v)
        v = re.sub(r"\$\{?(\w+)\}?", lambda x: consts.get(f"{owner}.{x.group(1)}", (x.group(0),))[0], v)
        return v
    exclude = set(_split_list(m.settings.get("route-exclude", "")))
    alias = dict(tuple(x.strip() for x in a.split("=", 1)) for a in _split_list(m.settings.get("route-alias", ""))
                 if "=" in a)
    # What GoRouter really registers: the `path:` arguments — literals (a nested route's are relative:
    # `path: 'my_subscription'` under `/profile`) and constants. A `pagePath` no `path:` names is a
    # leftover constant, not a screen (route-alias maps one onto the route that shows that screen).
    reg_values, reg_segments = set(), set()
    for f, rel, src, classes in files:
        for c in PATH_ARG.finditer(src):
            lit = c.group(1) if c.group(1) is not None else c.group(2)
            lits = [lit] if lit is not None else []
            if lit is None:
                # One constant, or an expression that picks between several
                # (`path: isBook ? _pagePathBook : _pagePathLesson`): every constant on the line counts.
                owner = next((n for st, n in reversed(classes) if st < c.start()), "")
                end = src.find("\n", c.start())
                line = src[c.start():end if end != -1 else len(src)]
                for ident in [c.group(3), *PATH_IDENT.findall(line)]:
                    hit = consts.get(ident) or consts.get(f"{owner}.{ident}")
                    if hit:
                        lits.append(resolve(hit[0], hit[2]))
            for lit in lits:
                if lit:
                    reg_values.add(lit)
                    seg = _last_segment(lit)
                    if seg:
                        reg_segments.add(seg)
    routes, by_file, owners, phantom, dupes = {}, {}, {}, [], {}
    for k, (val, rel, owner) in list(consts.items()):
        name = k.split(".", 1)[1]
        if not name.lower().endswith("path") or not SCREEN_CLASS.search(owner):
            continue
        r = resolve(val, owner)
        if not r.startswith("/") or "$" in r or r in exclude:
            continue
        r = alias.get(r, r)
        consts[k] = (r, rel, owner)
        if r not in reg_values and _last_segment(r) not in reg_segments:
            phantom.append(r)
            consts[k] = ("", rel, owner)
            continue
        sid = screen_id(r)
        # Not a second page: a constant that only points at another (`pagePath = Shell.settingsPath`), or a
        # tab shell (a *Container) registering the route of the page it shows.
        same_const = re.fullmatch(r"\$\{\w+\.\w+\}", val.strip()) is not None
        if sid in routes and routes[sid]["code"] != rel and not same_const \
                and "Container" not in owner and "Container" not in routes[sid]["owner"]:
            dupes.setdefault(r, {routes[sid]["code"]}).add(rel)
        routes.setdefault(sid, {"route": r, "code": rel, "owner": owner})
        by_file.setdefault(rel, set()).add(sid)
        owners.setdefault(rel, set()).add(owner)
    m.scan_segments, m.scan_phantom, m.scan_dupes = reg_segments, sorted(set(phantom)), dupes
    # Where a page exists: a route table named *web_routes* registers web-only pages, *mobile_routes*
    # Android and iOS ones; a page in both, in a common table or in none of them exists everywhere —
    # also when a platform table registers it again (a detail page in both the common and the mobile table).
    kind_of = lambda b: "web" if "web_routes" in b else "mobile" if "mobile_routes" in b else "common"
    tables = [(kind_of(os.path.basename(f)), src) for f, rel, src, _ in files
              if re.search(r"(web|mobile|common)_routes[^/]*\.dart$", os.path.basename(f))]
    m.scan_platforms = {}
    for rel, names in owners.items():
        kinds = {kind for kind, src in tables for n in names if re.search(rf"\b{re.escape(n)}\b", src)}
        m.scan_platforms[rel] = ["web"] if kinds == {"web"} else ["android", "ios"] if kinds == {"mobile"} else []
    leads = {}
    for f, rel, src, classes in files:
        for c in NAV_CALL.finditer(src):
            t = consts.get(f"{c.group(1)}.{c.group(2)}") or consts.get(f"{c.group(1)}.pagePath")
            if not t or not t[0].startswith("/") or t[0] in exclude:
                continue
            src_screens = by_file.get(rel)
            d = os.path.dirname(rel)
            while not src_screens and d and os.path.basename(d) not in ("features", "lib", ""):
                owners = {s for fr, ss in by_file.items() if os.path.dirname(fr) == d for s in ss}
                src_screens = owners if len(owners) == 1 else None
                if owners and len(owners) > 1:
                    break
                d = os.path.dirname(d)
            for s in src_screens or ():
                tgt = screen_id(t[0])
                if tgt != s:
                    leads.setdefault(s, set()).add(tgt)
    return routes, leads, missing


def scaffold(m, files, repo, write):
    routes, leads, missing = scan(m, repo)
    out = []
    if missing:
        out.append("not resolved (run `flutter pub get` in the app): " + ", ".join(missing))
    known_routes = {s.get("route", "").split(" ")[0]: s["id"] for s in m.screens.values()}
    new = [(sid, r) for sid, r in sorted(routes.items()) if sid not in m.screens and r["route"] not in known_routes]
    code_routes = {r["route"] for r in routes.values()}
    stale = [s["id"] for s in m.screens.values()
             if s.get("route", "").startswith("/") and s["route"].split(" ")[0] not in code_routes
             and _last_segment(s["route"].split(" ")[0]) not in m.scan_segments]
    out.append(f"code: {len(routes)} routes · map: {len(m.screens)} screens · new {len(new)} · gone from code {len(stale)}")
    out += [f"  + {sid} {r['route']} ({r['code']})" for sid, r in new]
    out += [f"  - {sid}: its route is no longer in the code" for sid in stale]
    if m.scan_phantom:
        out.append("  declared but never registered (no `path:` names them; skipped): " + ", ".join(m.scan_phantom))
    for r, fs in sorted(m.scan_dupes.items()):
        out.append(f"  {r} is declared by more than one page ({', '.join(sorted(fs))}): the map needs a screen for "
                   "each, and code transitions from the second one are attributed to the first")
    if write:
        id_for_route = {r["route"]: sid for sid, r in routes.items()}
        texts = {f: open(f, encoding="utf-8").read() for f in files}
        shared = {}
        for s in m.screens.values():
            shared.setdefault(s.get("route", "").split(" ")[0], []).append(s["id"])
        for s in m.screens.values():          # leads-to is generated: rewrite it where the screen lives
            cid = _code_id(s, routes)
            owner = len(shared.get(s.get("route", "").split(" ")[0], [])) < 2 or \
                routes.get(cid, {}).get("code") == s.get("code")
            ids = sorted(map_id(m, id_for_route, routes, t) for t in leads.get(cid, ())) if owner else []
            ids = [i for i in ids if i and i != s["id"]]
            f = s["file"]
            if f in texts:
                texts[f] = set_field(texts[f], s["id"], "leads-to", ", ".join(ids))
                # Only a narrower set is written: a page the tables register everywhere may still be kept
                # off a platform by a feature toggle, which a hand-written `platforms:` records.
                if s.get("route", "").startswith("/") and m.scan_platforms.get(s.get("code")):
                    texts[f] = set_field(texts[f], s["id"], "platforms", ", ".join(m.scan_platforms[s["code"]]),
                                         before="leads-to")
        if new:
            block = "".join(f"\n### {sid}\n- route: {r['route']}\n- code: {r['code']}\n- pm:\n- what:\n"
                            + (f"- leads-to: {', '.join(sorted(leads.get(sid, ())))}\n" if leads.get(sid) else "")
                            for sid, r in new)
            folder = os.path.dirname(files[0]) if len(files) > 1 else None
            target = os.path.join(folder, "99-unsorted.md") if folder else files[0]
            if folder and target not in texts:
                texts[target] = ("# Screens in no stage yet\n\nNew screens `scaffold` found; move each into the "
                                 "stage file it belongs to and add it to `## Journey`.\n\n## Screens\n")
            texts[target] = insert_in_section(texts[target], "## Screens", block)
        for f, t in texts.items():
            if not os.path.isfile(f) or open(f, encoding="utf-8").read() != t:
                open(f, "w", encoding="utf-8").write(t)
        out.append("written: " + ", ".join(sorted({os.path.basename(f) for f in texts})))
    return "\n".join(out)


def _code_id(screen, routes):
    r = screen.get("route", "").split(" ")[0]
    return next((sid for sid, x in routes.items() if x["route"] == r), screen["id"])


def map_id(m, id_for_route, routes, code_sid):
    r = routes.get(code_sid, {}).get("route")
    return next((s["id"] for s in m.screens.values() if s.get("route", "").split(" ")[0] == r), code_sid if code_sid in m.screens else None)


def set_field(text, eid, key, value, before=None):
    lines = text.split("\n")
    i = next((n for n, l in enumerate(lines) if l.startswith("### ") and l[4:].split()[:1] == [eid]), None)
    if i is None:
        return text
    j = i + 1
    while j < len(lines) and not lines[j].startswith("#") and lines[j].strip():
        j += 1
    body = lines[i + 1:j]
    k = next((n for n, l in enumerate(body) if l.startswith(f"- {key}:")), None)
    if value:
        new = f"- {key}: {value}"
        if k is None:
            at = next((n for n, l in enumerate(body) if before and l.startswith(f"- {before}:")), len(body))
            body.insert(at, new)
        else:
            body[k] = new
    elif k is not None:
        del body[k]
    return "\n".join(lines[:i + 1] + body + lines[j:])


def insert_in_section(text, heading, block):
    lines = text.split("\n")
    i = next((n for n, l in enumerate(lines) if l.strip() == heading), None)
    if i is None:
        return text.rstrip("\n") + f"\n\n{heading}\n{block}"
    j = next((n for n in range(i + 1, len(lines)) if lines[n].startswith("## ")), len(lines))
    while j > i + 1 and not lines[j - 1].strip():
        j -= 1
    return "\n".join(lines[:j] + block.rstrip("\n").split("\n") + [""] + lines[j:])


# ── restage ──────────────────────────────────────────────────────────────────────────────────

def restage(files, write):
    """Lay the stage files out again from `## Journey` (00-map.md): each screen in its stage's file, in
    journey order, each route in the file of its `to`. Run after a Journey edit; 00-map.md and
    dead-ends.md stay as they are."""
    folder = os.path.dirname(files[0])
    if len(files) < 2 or not os.path.isfile(os.path.join(folder, "00-map.md")):
        return "restage needs the folder layout (00-map.md, stage files, dead-ends.md)"
    m = load(files, with_pending=False)
    stages = _stages(m)
    if not m.journey:
        return "no ## Journey in 00-map.md"
    stage_of = {i: k for k, (_, ids) in enumerate(stages) for i in ids}
    out, plan = [], {}
    for k, (st, ids) in enumerate(stages):
        name = "99-unsorted.md" if st == "other" else f"{k + 1:02d}-{st}.md"
        rt = [r["raw"] for r in m.routes.values() if stage_of.get(r.get("to")) == k]
        head = ("# Screens in no stage yet\n\nMove each into the stage file it belongs to and add it to "
                "`## Journey`.\n\n" if st == "other" else
                f"# {k + 1} · {st}\n\nThe screens of the **{st}** stage and the routes that end in them "
                "(the journey: `00-map.md`).\n\n")
        plan[name] = (head + "## Screens\n\n" + "\n\n".join(m.screens[i]["raw"] for i in ids) + "\n\n## Routes\n\n"
                      + ("\n\n".join(rt) if rt else "No route ends in this stage yet.") + "\n")
    lost = [r for r in m.routes.values() if r.get("to") not in stage_of]
    if lost:
        return "routes whose `to` is no screen: " + ", ".join(r["id"] for r in lost)
    old = [f for f in files if re.match(r"\d\d-.*\.md$", os.path.basename(f)) and os.path.basename(f) != "00-map.md"]
    gone = [f for f in old if os.path.basename(f) not in plan]
    out.append(f"{len(plan)} stage files" + (f"; removing {', '.join(os.path.basename(f) for f in gone)}" if gone else ""))
    if write:
        for f in gone:
            os.remove(f)
        for name, text in plan.items():
            open(os.path.join(folder, name), "w", encoding="utf-8").write(text)
        out.append("written")
    return "\n".join(out)


# ── pending.md ───────────────────────────────────────────────────────────────────────────────

def _same(a, b):
    """Two entries are the same when they differ only in whitespace and in the fields scaffold generates."""
    norm = lambda t: re.sub(r"\s+", " ", "\n".join(l for l in t.splitlines()
                                                   if not re.match(r"- (leads-to|platforms):", l))).strip()
    return norm(a) == norm(b)


def prune(files, pend, write=False):
    """Drop from pending.md the entries and dead ends the map now holds as they are. One that differs —
    an update not merged yet (a `broken` verdict, a new step) — stays and is named."""
    base = Map()
    for f in files:
        parse_into(base, f)
    finish(base)
    if not os.path.isfile(pend):
        return f"no {pend}"
    known = {i: e["raw"] for i, e in list(base.screens.items()) + list(base.routes.items())}
    cell = lambda c: re.sub(r"\s+", " ", c).strip().lower()
    dead_rows = {tuple(cell(c) for c in d["cells"]) for d in base.deadends}
    dead_first = {cell(d["cells"][0]) for d in base.deadends}
    out, removed, differ, block = [], [], [], None

    def flush():
        nonlocal block
        if block is not None:
            eid = (block[0][4:].split() or [""])[0]
            if eid in known and _same("\n".join(block).rstrip(), known[eid]):
                removed.append(eid)
            else:
                if eid in known:
                    differ.append(eid)
                out.extend(block)
        block = None

    for line in open(pend, encoding="utf-8").read().split("\n"):
        if line.startswith("### "):
            flush(); block = [line]
        elif line.startswith(("## ", "# ")):
            flush(); out.append(line)
        elif block is not None:
            block.append(line)
        else:
            cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
            if cells and not all(set(c) <= set("-: ") for c in cells):
                if tuple(cell(c) for c in cells) in dead_rows:
                    removed.append("dead end: " + _cut(cells[0], 50))
                    continue
                if cell(cells[0]) in dead_first:
                    differ.append("dead end: " + _cut(cells[0], 50))
            out.append(line)
    flush()
    verb = "removed" if write else "would remove (run with --write)"
    msg = f"{verb} {len(removed)} from {pend}" + "".join(f"\n  {r}" for r in removed)
    if differ:
        msg += ("\nkept — the map has an entry by that id, but not this text (merge the change into the map, "
                "or delete it from pending.md by hand):" + "".join(f"\n  {r}" for r in differ))
    if write and removed:
        open(pend, "w", encoding="utf-8").write(re.sub(r"\n{3,}", "\n\n", "\n".join(out)))
    return msg


# ── the picture ──────────────────────────────────────────────────────────────────────────────────

def _stages(m):
    """[(stage, [screen ids])] along `## Journey`, then the screens in no stage; without a Journey one
    group per id prefix."""
    stages = [(st, [i for i in ids if i in m.screens]) for st, ids in m.journey]
    placed = {i for _, ids in stages for i in ids}
    rest = [s for s in m.screens if s not in placed]
    if not stages:
        groups = {}
        for s in m.screens:
            groups.setdefault(s.split("-")[0], []).append(s)
        return sorted(groups.items())
    return stages + ([("other", rest)] if rest else [])


def _label(ids):
    return ", ".join(ids) if len(ids) <= 2 else f"{ids[0]} +{len(ids) - 1}"


RENDERER = "nav_graph_svg.mjs"
RENDERER_VERSION = "4"          # bump when the drawing changes, so check asks for a new picture


def picture_data(m):
    """What the picture draws, as plain data — the SVG renderer's input and the hash check's subject."""
    stages = _stages(m)
    touched = {i for r in m.routes.values() for i in [r.get("from"), r.get("to"), *r.get("via", [])]}
    nodes = []
    for n, (_, ids) in enumerate(stages):
        for i in ids:
            route = m.screens[i].get("route", "")
            kind = route if route.startswith("/") else re.sub(r"^none\s*—\s*", "", route)
            exists = set(_split_list(m.screens[i].get("platforms", "").lower())) or {"web", "android", "ios"}
            covered = set()
            for r in m.routes.values():
                if i in (r.get("from"), r.get("to"), *r.get("via", [])):
                    covered |= {"web", "android", "ios"} if "any" in r["platforms"] else r["platforms"]
            # A card names the platforms when the screen is not on all three, or when a route still misses one
            # of them; a card no route touches is dashed already, so all-grey "web, android, iOS" adds nothing.
            full = exists >= {"web", "android", "ios"}
            quiet = full and (covered >= exists or not covered)
            shown = [] if quiet else [p for p in ("web", "android", "ios") if p in exists]
            label = lambda p: "iOS" if p == "ios" else p
            nodes.append({"id": i, "stage": n, "gap": i not in touched, "kind": kind[:34],
                          "platforms": [label(p) for p in shown],
                          "uncovered": [label(p) for p in shown if p not in covered]})
    pairs = {}
    for r in m.routes.values():
        if r.get("from") in m.screens and r.get("to") in m.screens and r["status"] != "broken" \
                and r["from"] != r["to"] and not r["pending"]:
            pairs.setdefault((r["from"], r["to"]), []).append(r)
    edges = [{"s": a, "t": b, "label": _label([x["id"][4:] for x in rs]),
              "paper": all(x["status"] == "unverified" for x in rs)} for (a, b), rs in pairs.items()]
    title = re.sub(r"\s+—\s+navigation map$", "", (open(m.files[0], encoding="utf-8").readline()[2:].strip())) \
        if m.files else "App"
    return {"v": RENDERER_VERSION, "title": f"{title} navigation map",
            "sub": f"{len(m.screens)} screens · {len(m.routes)} routes · left to right along the user's journey",
            "stages": [st for st, _ in stages], "nodes": nodes, "edges": edges}


def data_hash(data):
    import hashlib
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def render_svg(data):
    """Lay the picture out with ELK (elkjs 0.9.3, run by bun) and stamp it with the data hash."""
    import shutil, subprocess
    bun = shutil.which("bun")
    if not bun:
        raise SystemExit("the picture needs bun (https://bun.sh): ELK runs in it; check works without it")
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), RENDERER)
    r = subprocess.run([bun, "run", script], input=json.dumps(data), capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or "<svg" not in r.stdout:
        raise SystemExit("the renderer failed: " + (r.stderr.strip() or r.stdout.strip())[-2000:])
    svg = r.stdout[r.stdout.index("<svg"):]
    return f"<!-- nav-graph-data {data_hash(data)} -->\n{svg}"


def svg_hash(path):
    try:
        first = open(path, encoding="utf-8").readline()
    except OSError:
        return None
    mm = re.match(r"<!-- nav-graph-data (\w+) -->", first)
    return mm.group(1) if mm else None


def graph_md(m, base):
    """The page GitHub shows next to the map: the picture and the screens of each stage."""
    stages = _stages(m)
    inc, start = incoming(m), m.settings.get("start", "home")
    jumps = set(_split_list(m.settings.get("jump-screens", "")))
    name, folder = os.path.basename(base), os.path.isdir(base)
    title = "Navigation map" if name == "nav" else name
    src = f"[{name}/]({name}/)" if folder else f"[{name}.md]({name}.md)"
    out = [f"# {title} — graph", "",
           f"Generated by `scripts/nav_graph.py picture --write` from the map in {src}; do not edit by hand. "
           "Left to right is the user's journey (`## Journey`): one column per stage, a card per screen, an "
           "arrow per route between stages with its NAV id, an arc for a route inside a stage; dashed — taken "
           "from code or the e2e suite and not walked live yet. Transitions seen only in code stay in the map "
           "(`leads-to`) and are not drawn.", "",
           f"![{title}]({name}.graph.svg)", "",
           f"Full size: [{name}.graph.svg]({name}.graph.svg).", "", "## Screens by stage", "",
           "In journey order; *italic* — no route reaches the screen yet.", ""]
    for n, (st, ids) in enumerate(stages):
        names = [(f"`{i}`" if i in inc or i in jumps or i == start else f"*`{i}`*") for i in ids]
        out.append(f"- **{n + 1} · {st}** — " + ", ".join(names))
    out.append("")
    return "\n".join(out)


def picture_check(m, base):
    """[] when <base>.graph.md and <base>.graph.svg match the map, else what is stale (no bun needed)."""
    errs, gm, gs = [], base + ".graph.md", base + ".graph.svg"
    if not m.is_graph():
        return errs
    if os.path.isfile(gm) and open(gm, encoding="utf-8").read() != graph_md(m, base):
        errs.append(f"{os.path.basename(gm)} is stale — run nav_graph.py picture --write")
    if os.path.isfile(gs) and svg_hash(gs) != data_hash(picture_data(m)):
        errs.append(f"{os.path.basename(gs)} is stale — run nav_graph.py picture --write (needs bun)")
    return errs


# ── diff: what a PR changed in a map, for its description ─────────────────────────────────────

DIFF_PICTURE_MAX = 40      # more screens than this and the picture is no longer quicker to read than the list
DIFF_LIST_MAX = 60         # list lines per map; the rest is a count, so a restaged map cannot overflow the PR body
DIFF_COLOR = {"added": "#16a34a", "changed": "#d97706", "removed": "#dc2626"}
DIFF_MARK = {"added": "🆕", "changed": "✏️", "removed": "✖"}


def _norm(raw):
    return "\n".join(line.rstrip() for line in raw.strip().splitlines())


def _stage_of(m):
    return {i: st for st, ids in _stages(m) for i in ids}


def map_diff(old, new):
    """Screens, routes and dead ends `new` added, changed or removed against `old`, and the screens a
    picture of that needs (the changed ones and the ends of every changed route), in `new`'s order.
    An entry changed when its text did (a `verified` line counts) or, for a screen, its stage."""
    st_old, st_new = _stage_of(old), _stage_of(new)

    def entries(a, b, moved=lambda k: False):
        return {"added": [k for k in b if k not in a], "removed": [k for k in a if k not in b],
                "changed": [k for k in b if k in a and (_norm(a[k]["raw"]) != _norm(b[k]["raw"]) or moved(k))]}
    screens = entries(old.screens, new.screens, lambda k: st_old.get(k) != st_new.get(k))
    routes = entries(old.routes, new.routes)
    rows_old = [tuple(d["cells"]) for d in old.deadends if not d["pending"]]
    rows_new = [tuple(d["cells"]) for d in new.deadends if not d["pending"]]
    gone, came = [r[0] for r in rows_old if r not in rows_new], [r[0] for r in rows_new if r not in rows_old]
    dead = {"added": [w for w in came if w not in gone], "changed": [w for w in came if w in gone],
            "removed": [w for w in gone if w not in came]}
    want = set(screens["added"]) | set(screens["changed"])
    for rid in routes["added"] + routes["changed"]:
        r = new.routes[rid]
        want |= {r.get("from"), r.get("to"), *r.get("via", [])}
    for rid in routes["removed"]:
        want |= {old.routes[rid].get("from"), old.routes[rid].get("to")}
    return {"screens": screens, "routes": routes, "dead": dead,
            "focus": [s for s in new.screens if s in want]}


def _counts(d):
    out = []
    for key, label in (("screens", "screens"), ("routes", "routes"), ("dead", "dead ends")):
        c = d[key]
        bits = [f"+{len(c['added'])}" if c["added"] else "", f"✏️{len(c['changed'])}" if c["changed"] else "",
                f"−{len(c['removed'])}" if c["removed"] else ""]
        if any(bits):
            out.append(f"{label}: " + " ".join(b for b in bits if b))
    return " · ".join(out)


def _mq(s):
    return str(s).replace('"', "#quot;")


def diff_mermaid(old, new, d, prefix=""):
    """The changed part of the map as a Mermaid flowchart: one box per journey stage, new screens and
    routes green, changed orange, a removed route red and dashed, the screens around them grey. `prefix`
    keeps the ids of two maps' pictures apart when one page holds both."""
    stage, order = _stage_of(new), {st: n for n, (st, _) in enumerate(_stages(new))}
    nid = {s: f"{prefix}n{k}" for k, s in enumerate(d["focus"])}
    state = {**{s: "added" for s in d["screens"]["added"]}, **{s: "changed" for s in d["screens"]["changed"]}}
    out, groups = ["flowchart LR"], {}
    for s in d["focus"]:
        groups.setdefault(stage.get(s, "other"), []).append(s)
    for st in sorted(groups, key=lambda x: order.get(x, len(order))):
        n = order.get(st, len(order))
        out.append(f'  subgraph {prefix}g{n}["{n + 1} · {_mq(st)}"]')
        for s in groups[st]:
            mark = DIFF_MARK.get(state.get(s), "")
            out.append(f'    {nid[s]}["{(mark + " ") if mark else ""}{_mq(s)}"]:::{state.get(s, "ctx")}')
        out.append("  end")
    links = []
    for kind, m, ids in (("added", new, d["routes"]["added"]), ("changed", new, d["routes"]["changed"]),
                         ("removed", old, d["routes"]["removed"])):
        for rid in ids:
            r = m.routes[rid]
            if r.get("from") not in nid or r.get("to") not in nid:
                continue
            # through its via screens, one chain with the NAV id on its first hop
            hops = [x for x in [r["from"], *r.get("via", []), r["to"]] if x in nid]
            arrow = {"added": "==>", "changed": "-->", "removed": "-.->"}[kind]
            label = ("✖ " if kind == "removed" else "") + (rid[4:] if rid.startswith("NAV-") else rid)
            for k, (x, y) in enumerate(zip(hops, hops[1:])):
                links.append((f'  {nid[x]} {arrow}' + (f'|"{_mq(label)}"|' if k == 0 else "") + f" {nid[y]}", kind))
    out += [line for line, _ in links]
    out += [f"  linkStyle {k} stroke:{DIFF_COLOR[kind]},stroke-width:{3 if kind == 'added' else 2}px"
            for k, (_, kind) in enumerate(links)]
    out += ["  classDef added fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d",
            "  classDef changed fill:#fef3c7,stroke:#d97706,stroke-width:2px,color:#78350f",
            "  classDef ctx fill:#f1f5f9,stroke:#cbd5e1,color:#475569"]
    return "\n".join(out)


def _cut_cell(s, n=140):
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def diff_section(name, old, new):
    """`### <name>` with the counts, the picture and the list; "" when the map did not change."""
    d = map_diff(old, new)
    counts = _counts(d)
    if not counts:
        return ""
    stage_new, stage_old = _stage_of(new), _stage_of(old)
    out = [f"### {name}", "", counts, ""]
    if d["focus"] and len(d["focus"]) <= DIFF_PICTURE_MAX:
        out += ["```mermaid", diff_mermaid(old, new, d, re.sub(r"[^A-Za-z0-9]", "", name) + "_"), "```", ""]
    elif d["focus"]:
        out += [f"_{len(d['focus'])} screens do not fit one picture — the list only._", ""]
    items = []
    for kind in ("added", "changed", "removed"):
        for s in d["screens"][kind]:
            line = f"- {DIFF_MARK[kind]} screen `{s}`"
            if kind != "removed":
                line += f" — {stage_new.get(s, 'other')}"
                if kind == "changed" and stage_old.get(s) != stage_new.get(s):
                    line += f" (was: {stage_old.get(s, 'other')})"
            items.append(line)
    for kind in ("added", "changed", "removed"):
        m = old if kind == "removed" else new
        for rid in d["routes"][kind]:
            r = m.routes[rid]
            via = f" (via {', '.join(r['via'])})" if r.get("via") else ""
            items.append(f"- {DIFF_MARK[kind]} `{rid}`: {r.get('from', '?')} → {r.get('to', '?')}{via}")
    for kind in ("added", "changed", "removed"):
        items += [f"- {DIFF_MARK[kind]} dead end: {_cut_cell(w)}" for w in d["dead"][kind]]
    if len(items) > DIFF_LIST_MAX:      # a PR description holds 65536 characters
        items = items[:DIFF_LIST_MAX] + [f"- …and {len(items) - DIFF_LIST_MAX} more"]
    return "\n".join(out + items) + "\n"


def diff_block(sections):
    """The PR description's section: a heading and every map's part; "" when no map changed."""
    parts = [s for s in sections if s]
    if not parts:
        return ""
    return "\n".join(["## Navigation map changes", "",
                      "_Made by `nav_graph.py diff` from the map's files; run it again after a new push rather "
                      "than editing by hand. 🆕 added, ✏️ changed, ✖ removed._", "", *parts])


def _git(root, *args):
    import subprocess
    # utf-8 whatever the locale: CI runs under C, and map files and their names are not ASCII-only
    r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def _git_paths(root, *args):
    """A git file list read with -z: without it a non-ASCII name comes back quoted and escaped."""
    return [p for p in _git(root, *args[:1], "-z", *args[1:]).split("\0") if p]


MAP_PATH = re.compile(r"^(?P<base>nav)(?:/[^/]+\.md|\.md)$")   # under .claude/qa-3000/: nav/<file>.md or nav.md


def changed_maps(root, base):
    """The maps (repo-relative `.claude/qa-3000/nav` or `.claude/qa-3000/nav.md`) that differ between `base`
    and the checkout: the folder and the old single file both, when a PR moves one into the other."""
    d = MAP_DIR.replace(os.sep, "/")
    paths = _git_paths(root, "diff", "--name-only", "--no-renames", base, "--", d)
    paths += _git_paths(root, "ls-files", "--others", "--exclude-standard", "--", d)
    found = set()
    for p in paths:
        rel = p[len(d) + 1:] if p.startswith(d + "/") else ""
        mm = MAP_PATH.match(rel)
        if mm:
            found.add(d + "/" + mm.group("base") + ("" if "/" in rel else ".md"))
    return sorted(found)


def load_at(root, ref, rel):
    """The map at `rel` as it was at `ref`; an empty map when it did not exist there."""
    import tempfile
    files = [f for f in _git_paths(root, "ls-tree", "-r", "--name-only", ref, "--", rel)
             if f.endswith(".md") and (f == rel or os.path.dirname(f) == rel)]
    if not files:
        return finish(Map())
    with tempfile.TemporaryDirectory(prefix="nav-diff-") as tmp:
        for f in files:
            with open(os.path.join(tmp, os.path.basename(f)), "w", encoding="utf-8") as out:
                out.write(_git(root, "show", f"{ref}:{f}"))
        return load(map_files(tmp), with_pending=False)


def diff_cmd(base_ref, repo=None):
    """Run in the app's checkout (or --repo <checkout>): the section is named after the app's repo."""
    root = os.path.realpath(_git(repo or os.getcwd(), "rev-parse", "--show-toplevel").strip())
    base = _git(root, "merge-base", base_ref, "HEAD").strip()
    name = os.path.basename(app_root(root)) or "nav map"   # the main checkout's folder, also from a worktree
    sections = []
    for rel in changed_maps(root, base):
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            continue                     # a map the PR removed, or the old file of a map it moved
        old = load_at(root, base, rel)
        if not old.files and not rel.endswith(".md"):
            old = load_at(root, base, rel + ".md")   # the map moved from one file into a folder
        sections.append(diff_section(name, old, load(map_files(path), with_pending=False)))
    return diff_block(sections)


# ── cli ──────────────────────────────────────────────────────────────────────────────────────

def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__); return 0 if argv else 2
    cmd, args = argv[0], argv[1:]

    def opt(name, default=None, flag=False):
        if name in args:
            i = args.index(name)
            if flag:
                del args[i]; return True
            v = args[i + 1]; del args[i:i + 2]; return v
        return False if flag else default
    given = []
    while "--map" in args:
        given.append(opt("--map"))
    repo = opt("--repo")
    start, platform = opt("--from"), opt("--platform")
    write, chk, no_pending = opt("--write", flag=True), opt("--check", flag=True), opt("--no-pending", flag=True)
    no_pm = opt("--no-product-map", flag=True)
    if cmd == "diff":                  # the map as the checkout changed it against its merge-base
        out = diff_cmd(opt("--base", "origin/main"), repo)
        if out:
            print(out, end="")
        return 0
    given = given or [default_map(repo)]
    for p in given:
        if not os.path.exists(p):
            print(f"no map: {p}", file=sys.stderr); return 2
    files = [f for p in given for f in map_files(p)]
    base = map_base(given[0])
    m = load(files, with_pending=not no_pending and cmd not in ("scaffold", "picture", "prune"), repo=repo)
    if cmd == "index":
        print(index(m))
    elif cmd == "show" and args:
        print(show(m, args[0]))
    elif cmd == "path" and args:
        print(path(m, args[0], start, platform.lower() if platform else None))
    elif cmd == "find" and args:
        print(find(m, " ".join(args)))
    elif cmd == "read-set":
        print("\n".join(read_set(repo, given[0])))
    elif cmd == "coverage":
        res, line = coverage(m, repo)
        print(line)
        if res:
            for k, label in (("unverified", "routes not walked live yet"), ("code", "reached only in code"),
                             ("none", "no screen or no route")):
                if res[k]:
                    print(f"  {label}: " + ", ".join(res[k]))
    elif cmd == "check":
        errs, warns = check(m, repo, use_product_map=not no_pm)
        errs += picture_check(m, base)
        for w in warns:
            print("warning: " + w)
        for e in errs:
            print("error: " + e)
        print(f"{len(errs)} errors, {len(warns)} warnings ({os.path.basename(base)})")
        return 1 if errs else 0
    elif cmd == "scaffold":
        print(scaffold(m, files, repo, write))
    elif cmd == "restage":
        print(restage(files, write))
    elif cmd == "prune":
        print(prune(files, pending_path(repo), write))
    elif cmd == "picture":
        if chk:
            errs = picture_check(m, base)
            print("\n".join(errs) or "fresh"); return 1 if errs else 0
        if not m.is_graph():
            print("the map has no Screens section: nothing to draw", file=sys.stderr); return 2
        md = graph_md(m, base)
        if not write:
            print(md); return 0
        data = picture_data(m)
        # Render first: without bun, or when ELK fails, neither file changes (a new .md beside an old SVG
        # is a stale pair that check refuses).
        svg = render_svg(data) if svg_hash(base + ".graph.svg") != data_hash(data) else None
        open(base + ".graph.md", "w", encoding="utf-8").write(md)
        if svg:
            open(base + ".graph.svg", "w", encoding="utf-8").write(svg)
        print(f"written: {os.path.basename(base)}.graph.md, {os.path.basename(base)}.graph.svg")
    else:
        print(__doc__, file=sys.stderr); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
