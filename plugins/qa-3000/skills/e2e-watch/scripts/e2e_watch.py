#!/usr/bin/env python3
"""e2e-watch: collect the e2e CI runs of an app and pre-triage them.

The app's config is the ```json e2e-watch``` block of the section `## E2E CI`
in the app checkout's qa-3000 profile, `.claude/qa-3000/profile.md` (a draft
not committed yet: `docs/qa/profile.md`). The checkout is --repo-dir, else the
git top level of the current directory.

Reads GitHub Actions through the `gh` CLI (the user's own login) — never a chat
channel. Per-test verdicts come, in order of preference, from:

  summary   the summary artifact (`summary.json` in the artifact the profile
            names as `summary_artifact`, default `e2e-summary`, written by a
            step of the app's own CI)
  junit     the report artifact's JUnit `results.xml`, one per leg (web)
  xcresult  the report artifact's `.xcresult` bundle (iOS; needs `xcrun`)
  log       the PASS/FAIL rows the runner prints into the job log (a Patrol-
            style log: `🧪 <scenario>_test <name>`, then `✅ / ❌ / ⏩ <name>`)
  none      run level only: the conclusion and the failed step

Everything but `summary` is a FALLBACK, and the record says so (`source`), so
the report can say where its per-test detail came from.

Every failed test gets a fingerprint (scenario + normalised error signature), a
classification HINT (a rule match, not a verdict — SKILL.md requires evidence
before a class is stated), the step trail from the job log and the evidence
files from the report artifact (video, screenshots, the HTML report).

Commands (all print JSON on stdout; progress goes to stderr):

  config                         the app's resolved e2e-watch config
  triage RUN_ID                  one run, full detail
  digest [--hours H]             the latest run of each nightly workflow
  sweep [--since T] [--dry-run]  every run completed since the cursor; moves it
  range FROM [TO]                every run completed in [FROM, TO); no cursor
  history [--days N]             per-scenario pass rates from the local history
  known list|add|rm              failure fingerprint → Jira / PR
  quarantine list|add|rm         scenarios parked on purpose

Times: ISO dates or datetimes (local time zone unless they carry an offset),
`now`, `today`, `yesterday`, or relative `7d` / `36h` (that long ago).

State lives in $E2E_WATCH_STATE (default ~/.local/state/qa-e2e-watch)/<app>/,
where <app> is --app, else the checkout's remote name (upstream, else origin),
else its folder name:
state.json (cursor, known fingerprints, quarantine), history.jsonl (one row per
run × scenario), runs/ (cached run records), art/ (downloaded artifacts and
logs, pruned after ART_TTL_DAYS — GitHub keeps them 14 days anyway).

Python 3.9 compatible (macOS's python3): no match, no `X | Y` at runtime.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SKILL_DIR = Path(__file__).resolve().parent.parent
PROFILE_PATHS = (Path(".claude/qa-3000/profile.md"), Path("docs/qa/profile.md"))  # committed, then a local draft
STATE_ROOT = Path(os.environ.get("E2E_WATCH_STATE") or Path.home() / ".local" / "state" / "qa-e2e-watch")

# Bump when the record shape changes: cached records of another version are rebuilt.
RECORD_VERSION = 1
ART_TTL_DAYS = 15
MAX_DETAIL = 1200
TRAIL_LINES = 14
SEEN_TTL_DAYS = 10
# A run is looked up by creation time; one created this long before the window
# can still complete inside it.
DEFAULT_MAX_RUN_HOURS = 6
# A re-run keeps its run's creation time and can end days later: runs created
# this long before the window are listed too, so the re-run is not missed.
DEFAULT_RERUN_LOOKBACK_HOURS = 168

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\^\[\[[0-9;?]*[A-Za-z]")
LOG_TS = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?")

# Rules every app shares. A profile's own `signatures` are tried first.
GENERIC_RULES = [
    {"class": "infra", "pattern": r"\b50[234]\b|Bad Gateway|Service Unavailable|Gateway Time-?out",
     "why": "HTTP 5xx from the stand"},
    {"class": "infra", "pattern": r"ECONNRESET|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|socket hang up|Connection (reset|refused)",
     "why": "network error"},
    {"class": "infra", "pattern": r"No space left on device|received a shutdown signal|lost communication with the server",
     "why": "runner"},
]


# ───────────────────────────── small helpers ─────────────────────────────

def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def parse_ts(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_iso(dt: datetime) -> str:
    return dt.astimezone().strftime("%Y-%m-%d %H:%M %Z")


def parse_when(text: str, end: bool = False) -> datetime:
    """`2026-11-05`, `2026-11-05T10:00`, `now`, `today`, `yesterday`, `7d`, `36h`.

    A bare date is local midnight; as the END of a window it means the end of
    that day (`range 2026-11-05 2026-11-05` is that whole day).
    """
    t = text.strip().lower()
    local_now = datetime.now().astimezone()
    midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    if t == "now":
        return local_now
    if t == "today":
        return midnight + (timedelta(days=1) if end else timedelta())
    if t == "yesterday":
        return midnight - timedelta(days=1) + (timedelta(days=1) if end else timedelta())
    m = re.fullmatch(r"-?(\d+)([dhm])", t)  # "7d" = 7 days ago; argparse eats a leading "-"
    if m:
        n, unit = int(m.group(1)), m.group(2)
        return local_now - {"d": timedelta(days=n), "h": timedelta(hours=n), "m": timedelta(minutes=n)}[unit]
    try:
        dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        sys.exit(f"cannot read the time {text!r}: use ISO (2026-11-05, 2026-11-05T10:00), today, yesterday, 7d, 36h")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=local_now.tzinfo)
    if end and re.fullmatch(r"\d{4}-\d\d-\d\d", text.strip()):
        dt += timedelta(days=1)
    return dt


def run_cmd(cmd: List[str], check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:4])}…: {proc.stderr.strip()[:400]}")
    return proc


def gh_api(path: str, paginate: bool = False) -> Any:
    cmd = ["gh", "api", "-H", "Accept: application/vnd.github+json", path]
    if paginate:
        cmd += ["--paginate", "--slurp"]
    return json.loads(run_cmd(cmd).stdout or "null")


def gh_text(path: str) -> str:
    return run_cmd(["gh", "api", "--allow-escape-sequences", path]).stdout


# ───────────────────────────── config & state ─────────────────────────────

def checkout_root(repo_dir: Optional[str]) -> Path:
    """The app checkout: --repo-dir, else the git top level of the current directory."""
    if repo_dir:
        root = Path(repo_dir).expanduser().resolve()
        if not root.is_dir():
            sys.exit(f"--repo-dir {repo_dir}: no such directory")
        return root
    proc = run_cmd(["git", "rev-parse", "--show-toplevel"], check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        sys.exit("not inside a git checkout: run from the app's checkout or pass --repo-dir <checkout>")
    return Path(proc.stdout.strip())


def app_name(root: Path) -> str:
    """The state key: the checkout's remote name (upstream, else origin), else its folder name."""
    for remote in ("upstream", "origin"):
        proc = run_cmd(["git", "-C", str(root), "remote", "get-url", remote], check=False)
        url = proc.stdout.strip()
        if proc.returncode == 0 and url:
            name = re.split(r"[/:]", url.rstrip("/"))[-1]
            return name[:-4] if name.endswith(".git") else name
    return root.name


def load_config(root: Path, app: str) -> Dict[str, Any]:
    path = next((root / p for p in PROFILE_PATHS if (root / p).is_file()), None)
    if path is None:
        sys.exit(f"no qa-3000 profile in {root} ({' or '.join(map(str, PROFILE_PATHS))}): "
                 "e2e-watch needs its section '## E2E CI'")
    text = path.read_text(encoding="utf-8")
    m = re.search(r"```json e2e-watch\n(.*?)\n```", text, re.S)
    if not m:
        sys.exit(f"{path} has no ```json e2e-watch block (section '## E2E CI'): e2e-watch is not set up for {app}")
    try:
        cfg = json.loads(m.group(1))
    except ValueError as e:
        sys.exit(f"{path}: the ```json e2e-watch block is not valid JSON: {e}")
    cfg["app"] = app
    cfg["profile"] = str(path)
    return cfg


class State:
    def __init__(self, app: str) -> None:
        self.dir = STATE_ROOT / app
        self.runs_dir = self.dir / "runs"
        self.art_dir = self.dir / "art"
        self.history_path = self.dir / "history.jsonl"
        self.path = self.dir / "state.json"
        for d in (self.runs_dir, self.art_dir):
            d.mkdir(parents=True, exist_ok=True)
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}
        self.data.setdefault("sweep", {})
        self.data.setdefault("known", {})
        self.data.setdefault("quarantine", {})

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def prune_art(self) -> None:
        cutoff = now_utc().timestamp() - ART_TTL_DAYS * 86400
        for child in self.art_dir.iterdir():
            try:
                if child.stat().st_mtime < cutoff:
                    shutil.rmtree(child, ignore_errors=True)
            except OSError:
                pass

    # history.jsonl: one row per (run, attempt, scenario); "__run__" rows carry run-level verdicts.
    def history_rows(self) -> List[Dict[str, Any]]:
        rows = []
        try:
            with self.history_path.open(encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        try:
                            rows.append(json.loads(line))
                        except ValueError:
                            pass
        except OSError:
            pass
        return rows

    def record_history(self, record: Dict[str, Any]) -> None:
        key = f"{record['id']}/{record['attempt']}"
        done = {f"{r.get('run_id')}/{r.get('attempt')}" for r in self.history_rows() if r.get("scenario") == "__run__"}
        if key in done:
            return
        base = {
            "run_id": record["id"], "attempt": record["attempt"], "workflow": record["file"],
            "kind": record["kind"], "platform": record["platform"], "completed_at": record["completed_at"],
            "branch": record["branch"], "sha": record["sha"][:7], "source": record["source"],
        }
        rows = [dict(base, scenario="__run__", status=record["conclusion"],
                     negative_control=record["negative_control"])]
        fp_by_scenario: Dict[str, str] = {}
        for f in record["failures"]:
            fp_by_scenario.setdefault(f["scenario"], f["fingerprint"])
        if not record["negative_control"]:
            for name, sc in sorted(record["scenarios"].items()):
                row = dict(base, scenario=name, leg=sc.get("leg", ""), status=sc["status"])
                if name in fp_by_scenario:
                    row["fingerprint"] = fp_by_scenario[name]
                rows.append(row)
        with self.history_path.open("a", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")


# ───────────────────────────── signatures ─────────────────────────────

NOISE_LINE = re.compile(
    r"^(tests/\S+:\d+:\d+ › |Error: ══|═|─|When the exception was thrown|dart-sdk/|package:|>?\s*\d+ \||\||at /|"
    r"attachment #|\.\./)"
)


def clean_detail(text: str) -> str:
    text = ANSI.sub("", text or "")
    # Flutter repeats the test name after the error; the heading has it already.
    text = re.split(r"\n\s*The test description was", text)[0]
    lines = [ln.rstrip() for ln in text.splitlines()]
    out = []
    for ln in lines:
        s = ln.strip()
        if not s or NOISE_LINE.match(s):
            if out and out[-1] != "":
                out.append("")
            continue
        out.append(s)
    return "\n".join(out).strip()


def headline(text: str) -> str:
    flat = " ".join(clean_detail(text).split())
    m = re.search(r"The following (\w+) was thrown[^:]*:\s*(.*)", flat)
    if m:
        return f"{m.group(1)}: {m.group(2)}"[:300]
    m = re.search(r"\b(\w*(?:Exception|Error))\b:?\s*(.*)", flat)
    if m:
        return f"{m.group(1)}: {m.group(2)}"[:300]
    return flat[:300]


def normalise(text: str) -> str:
    text = re.sub(r"[0-9a-fA-F]{8}-[0-9a-fA-F-]{27,}", "<uuid>", text)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<email>", text)
    text = re.sub(r"\b[0-9a-f]{12,}\b", "<hex>", text)
    text = re.sub(r"\d+(?:[.:]\d+)*", "#", text)
    return " ".join(text.split())


def signature(detail: str) -> str:
    """The stable part of a failure: exception type + what it was about."""
    flat = " ".join(clean_detail(detail).split())
    exc = re.search(r"The following (\w+) was thrown", flat) or re.search(r"\b(\w+(?:Exception|Error))\b", flat)
    parts = [exc.group(1)] if exc else []
    finder = re.search(r'Finder "(.+?)"(?= did not| found|\s*$)', flat)
    expected = re.search(r"Expected: (.+?) Actual: (.+?)(?: Which:| When|$)", flat)
    if finder:
        parts.append("finder " + re.sub(r":\s*\[\]$", "", finder.group(1)))
    elif expected:
        parts.append(f"expected {expected.group(1)[:80]}")
    elif not parts or len(parts[0]) < 4:
        parts.append(flat[:160])
    else:
        rest = re.search(re.escape(parts[0]) + r":?\s*(.{0,120})", flat)
        if rest:
            parts.append(rest.group(1))
    return normalise(" · ".join(p for p in parts if p))[:220] or "no failure text"


def fingerprint(scenario: str, sig: str) -> str:
    return hashlib.sha1(f"{scenario}|{sig}".encode()).hexdigest()[:10]


def classify(cfg: Dict[str, Any], scenario: str, text: str) -> Optional[Dict[str, str]]:
    """First matching rule → a HINT {class, why, ref}. None when nothing matched.

    `text` is matched as ONE line (whitespace collapsed), so a pattern can span
    the wrapped lines of a Flutter error without DOTALL.
    """
    text = " ".join(text.split())
    for rule in list(cfg.get("signatures") or []) + GENERIC_RULES:
        if rule.get("scenario") and not re.search(rule["scenario"], scenario):
            continue
        if re.search(rule["pattern"], text, re.I):
            out = {"class": rule["class"], "why": rule.get("why", ""), "rule": rule["pattern"][:80]}
            if rule.get("ref"):
                out["ref"] = rule["ref"]
            return out
    return None


# ───────────────────────────── GitHub reads ─────────────────────────────

def list_runs(cfg: Dict[str, Any], since: datetime, until: datetime,
              kinds: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Completed runs of the app's e2e workflows whose completion is in [since, until)."""
    repo = cfg["repo"]
    created_from = since - timedelta(hours=max(cfg.get("max_run_hours", DEFAULT_MAX_RUN_HOURS),
                                               cfg.get("rerun_lookback_hours", DEFAULT_RERUN_LOOKBACK_HOURS)))
    out = []
    for wf, meta in cfg["workflows"].items():
        if kinds and meta.get("kind") not in kinds:
            continue
        q = (f"repos/{repo}/actions/workflows/{wf}/runs?per_page=100&status=completed"
             f"&created=%3E%3D{iso(created_from)}")
        try:
            pages = gh_api(q, paginate=True) or []
        except RuntimeError as exc:
            log(f"warning: {wf}: {exc}")
            continue
        for page in pages:
            for run in page.get("workflow_runs", []):
                done = parse_ts(run.get("updated_at"))
                if done and since <= done < until:
                    run["_file"] = wf
                    out.append(run)
    out.sort(key=lambda r: r.get("updated_at") or "")
    return out


def latest_runs(cfg: Dict[str, Any], wf: str, n: int = 15) -> List[Dict[str, Any]]:
    data = gh_api(f"repos/{cfg['repo']}/actions/workflows/{wf}/runs?per_page={n}&status=completed")
    runs = data.get("workflow_runs", []) if data else []
    for r in runs:
        r["_file"] = wf
    return runs


def started_any_step(jobs: List[Dict[str, Any]]) -> bool:
    return any(step.get("conclusion") not in (None, "skipped")
               for job in jobs for step in job.get("steps") or [])


def ignore_reason(run: Dict[str, Any], jobs: Optional[List[Dict[str, Any]]]) -> Optional[str]:
    if run.get("conclusion") == "skipped":
        return "skipped"
    if run.get("conclusion") == "cancelled" and jobs is not None and not started_any_step(jobs):
        return "cancelled while queued"
    return None


def pull_request(cfg: Dict[str, Any], run: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if run.get("event") != "pull_request":
        return None
    try:
        prs = run.get("pull_requests") or gh_api(f"repos/{cfg['repo']}/commits/{run['head_sha']}/pulls") or []
        if not prs:
            return None
        pr = gh_api(f"repos/{cfg['repo']}/pulls/{prs[0]['number']}")
        return {"number": pr["number"], "title": pr.get("title", ""), "url": pr.get("html_url", ""),
                "author": (pr.get("user") or {}).get("login", ""),
                "merged_by": (pr.get("merged_by") or {}).get("login", "")}
    except (RuntimeError, KeyError, ValueError):
        return None


def download_artifact(cfg: Dict[str, Any], state: State, run_id: int, name: str) -> Optional[Path]:
    dest = state.art_dir / str(run_id) / name
    if dest.is_dir() and any(dest.iterdir()):
        return dest
    # Download beside it and move it in only once gh is done: a download killed half way (Ctrl-C, a
    # timeout) must not leave a folder the next run takes for the whole artifact.
    part = dest.with_name(f".{name}.partial")
    shutil.rmtree(part, ignore_errors=True)
    part.mkdir(parents=True)
    log(f"  downloading artifact {name} of run {run_id}")
    proc = run_cmd(["gh", "run", "download", str(run_id), "-R", cfg["repo"], "-n", name, "-D", str(part)], check=False)
    if proc.returncode != 0:
        log(f"  warning: could not download {name}: {proc.stderr.strip()[:200]}")
        shutil.rmtree(part, ignore_errors=True)
        return None
    shutil.rmtree(dest, ignore_errors=True)
    part.rename(dest)
    return dest


def job_log(state: State, cfg: Dict[str, Any], run_id: int, job_id: int) -> List[str]:
    path = state.art_dir / str(run_id) / f"job-{job_id}.log"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        log(f"  downloading log of job {job_id}")
        try:
            raw = gh_text(f"repos/{cfg['repo']}/actions/jobs/{job_id}/logs")
        except RuntimeError as exc:
            log(f"  warning: no log for job {job_id}: {exc}")
            return []
        lines = [LOG_TS.sub("", ANSI.sub("", ln)) for ln in raw.splitlines()]
        path.write_text("\n".join(lines), encoding="utf-8")
    return path.read_text(encoding="utf-8").splitlines()


# ───────────────────────────── per-test parsers ─────────────────────────────

def scenario_of(name: str) -> str:
    head = name.split(" ")[0]
    return head if head.endswith("_test") else name


def from_summary(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
        return None
    return data


def from_junit(root: Path) -> List[Dict[str, Any]]:
    cases = []
    for xml in sorted(root.rglob("results.xml")):
        leg = xml.parent.name if xml.parent.name != "playwright-report" else ""
        try:
            tree = ET.parse(xml).getroot()
        except (ET.ParseError, OSError):
            continue
        for node in tree.iter("testcase"):
            failure = node.find("failure")
            if failure is None:
                failure = node.find("error")
            if failure is not None:
                status, detail = "failed", (failure.text or failure.get("message") or "")
            elif node.find("skipped") is not None:
                status, detail = "skipped", ""
            else:
                status, detail = "passed", ""
            name = node.get("name") or "?"
            cases.append({"name": name, "scenario": scenario_of(name), "leg": leg, "status": status,
                          "seconds": float(node.get("time") or 0), "detail": detail[:MAX_DETAIL * 3]})
    return cases


def from_xcresult(root: Path) -> List[Dict[str, Any]]:
    if not shutil.which("xcrun"):
        return []
    cases: List[Dict[str, Any]] = []
    # An expected failure (XCTExpectFailure) is a test that passed: the failure it expected happened.
    statuses = {"passed": "passed", "failed": "failed", "skipped": "skipped", "expected failure": "passed"}

    def walk(node: Dict[str, Any]) -> None:
        if node.get("nodeType") == "Test Case":
            detail = "\n".join(c.get("name", "") for c in node.get("children", [])
                               if c.get("nodeType") == "Failure Message")
            name = (node.get("name") or "?").replace("+", " ")
            cases.append({"name": name, "scenario": scenario_of(name), "leg": "",
                          "status": statuses.get((node.get("result") or "").lower(), "passed"),
                          "seconds": float(node.get("durationInSeconds") or 0), "detail": detail})
            return
        for child in node.get("children", []):
            walk(child)

    for bundle in sorted(root.rglob("*.xcresult")):
        proc = run_cmd(["xcrun", "xcresulttool", "get", "test-results", "tests", "--path", str(bundle),
                        "--format", "json"], check=False)
        try:
            for node in json.loads(proc.stdout).get("testNodes", []):
                walk(node)
        except ValueError:
            continue
    return cases


TEST_START = re.compile(r"^🧪 (\S+_test) (.+)$")
TEST_RESULT = re.compile(r"^(✅|❌|⏩) (?!\s*\d+\.\s)(?!Successful:|Failed:|Skipped:)(.+?)(?: \(/(\S+?)\.dart\))?(?: \((\d+)s\))?$")
LEG = re.compile(r"→ leg '(\w+)'")
STEP_LINE = re.compile(r"^(✅|❌) +\d+\. ")


def from_log(lines: List[str]) -> List[Dict[str, Any]]:
    cases, leg, current = [], "", None
    for raw in lines:
        ln = raw.strip()
        m = LEG.search(ln)
        if m:
            leg = m.group(1)
            continue
        m = TEST_START.match(ln)
        if m:
            current = m.group(1)
            continue
        m = TEST_RESULT.match(ln)
        if m:
            icon, name, scen, secs = m.groups()
            scenario = scen or current or "?"
            status = {"✅": "passed", "❌": "failed", "⏩": "skipped"}[icon]
            cases.append({"name": f"{scenario} {name}", "scenario": scenario, "leg": leg, "status": status,
                          "seconds": float(secs or 0), "detail": ""})
            current = None
    return cases


def trail_for(lines: List[str], case_name: str) -> Tuple[List[str], str]:
    """The step trail of one test from the job log, and the failure text printed after it."""
    scenario = scenario_of(case_name)
    test = case_name[len(scenario):].strip()[:60]
    start = None
    for i, raw in enumerate(lines):
        ln = raw.strip()
        if ln.startswith("🧪 ") and scenario in ln and (not test or test[:40] in ln):
            start = i  # the LAST matching start wins: a retried test prints twice
    if start is None:
        return [], ""
    steps: List[str] = []
    end = len(lines)
    for j in range(start + 1, len(lines)):
        ln = lines[j].strip()
        if ln.startswith("🧪 "):
            end = j
            break
        if TEST_RESULT.match(ln) and not ln.startswith("⏩"):
            end = j + 1
            break
        if STEP_LINE.match(ln):
            steps.append(" ".join(ln.split()))
    # keep the tail, but every ❌ step
    tail = steps[-TRAIL_LINES:]
    reds = [s for s in steps[:-TRAIL_LINES] if s.startswith("❌")]
    after = "\n".join(l.strip() for l in lines[end:end + 12] if l.strip())
    return reds + tail, after


def failed_step_tail(lines: List[str], n: int = 25) -> List[str]:
    for i, ln in enumerate(lines):
        if "##[error]" in ln:
            chunk = [l for l in lines[max(0, i - n):i + 3] if l.strip() and not l.startswith("##[")]
            return chunk[-n:] + [ln.replace("##[error]", "ERROR: ")]
    return [l for l in lines[-n:] if l.strip()]


def evidence_for(art: Optional[Path], case: Dict[str, Any]) -> Dict[str, Any]:
    if not art:
        return {}
    scen = case["scenario"].replace("_test", "").replace("_", "-")
    leg = case.get("leg") or ""
    videos, shots = [], []
    for d in art.rglob("*"):
        if d.is_dir() and d.name.startswith("tests-test-" + scen) and (not leg or d.parent.name == leg):
            videos += [str(p) for p in d.rglob("*.webm")]
            shots += [str(p) for p in d.rglob("*.png")]
    report = [str(p) for p in art.rglob("index.html") if not leg or p.parent.name == leg]
    out = {}
    if videos:
        out["video"] = sorted(videos)
    if shots:
        out["screenshots"] = sorted(shots)
    if report:
        out["html_report"] = report[0]
    return out


# ───────────────────────────── the run record ─────────────────────────────

def with_current_marks(state: State, rec: Dict[str, Any]) -> Dict[str, Any]:
    """known and quarantined are the watcher's state, not facts of the run: a cached record takes them from
    the state as it is now, so a `known add` after the first look is not alarmed about again."""
    for f in rec.get("failures", []):
        f["known"] = state.data["known"].get(f.get("fingerprint"))
        f["quarantined"] = state.data["quarantine"].get(f.get("scenario"))
    return rec


def build_record(cfg: Dict[str, Any], state: State, run: Dict[str, Any], evidence: bool = True,
                 refresh: bool = False) -> Optional[Dict[str, Any]]:
    run_id, attempt = run["id"], run.get("run_attempt", 1)
    cache = state.runs_dir / f"{run_id}-{attempt}.json"
    if cache.exists() and not refresh:
        try:
            cached = json.loads(cache.read_text(encoding="utf-8"))
            if cached.get("version") == RECORD_VERSION and (cached.get("evidence_checked") or not evidence
                                                           or not cached.get("failures")):
                return with_current_marks(state, cached)
        except ValueError:
            pass

    log(f"run {run_id}: {run.get('name')} · {run.get('conclusion')}")
    jobs = (gh_api(f"repos/{cfg['repo']}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100") or {}).get("jobs", [])
    reason = ignore_reason(run, jobs)
    wf = run.get("_file") or Path(run.get("path", "")).name.split("@")[0]
    meta = cfg["workflows"].get(wf, {})
    started, done = parse_ts(run.get("run_started_at")), parse_ts(run.get("updated_at"))
    rec: Dict[str, Any] = {
        "version": RECORD_VERSION, "id": run_id, "attempt": attempt, "url": run.get("html_url"),
        "workflow": run.get("name"), "file": wf, "kind": meta.get("kind", "other"),
        "platform": meta.get("platform", ""), "event": run.get("event"), "branch": run.get("head_branch"),
        "sha": run.get("head_sha", ""), "created_at": run.get("created_at"), "completed_at": run.get("updated_at"),
        "duration_min": int((done - started).total_seconds() // 60) if started and done else None,
        "conclusion": run.get("conclusion"), "ignored": reason, "pr": None,
        "failed_steps": [f"{j.get('name')} › {s.get('name')}" for j in jobs for s in j.get("steps") or []
                         if s.get("conclusion") == "failure"],
        "suite_reached": False, "source": "none", "negative_control": False,
        "tally": {"passed": 0, "failed": 0, "skipped": 0}, "scenarios": {}, "failures": [],
        "run_failure": None, "notes": [], "evidence_checked": evidence,
    }
    if reason:
        cache.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        return rec
    rec["pr"] = pull_request(cfg, run)
    suite_steps = set(cfg.get("suite_steps") or [])
    rec["suite_reached"] = any(s.get("name") in suite_steps and s.get("conclusion") not in (None, "skipped")
                               for j in jobs for s in j.get("steps") or [])

    artifacts = (gh_api(f"repos/{cfg['repo']}/actions/runs/{run_id}/artifacts?per_page=100") or {}).get("artifacts", [])
    names = {a["name"]: a for a in artifacts if not a.get("expired")}
    expired = [a["name"] for a in artifacts if a.get("expired")]
    if expired:
        rec["notes"].append(f"artifacts expired: {', '.join(expired)}")
    report_name = next((n for n in names for pat in cfg.get("report_artifacts") or [] if fnmatch.fnmatch(n, pat)), None)

    cases: List[Dict[str, Any]] = []
    summary_name = cfg.get("summary_artifact", "e2e-summary")
    if summary_name in names:
        path = download_artifact(cfg, state, run_id, summary_name)
        data = from_summary(path) if path else None
        if data is not None:
            cases = [c for c in data["cases"] if isinstance(c, dict)]
            rec["source"] = "summary"
            rec["negative_control"] = data.get("negative_control") is True
            if not cases and data.get("reports"):
                rec["notes"].append("the report carried no test cases — the run executed nothing")
    report_dir: Optional[Path] = None
    if rec["source"] == "none" and report_name:
        report_dir = download_artifact(cfg, state, run_id, report_name)
        if report_dir:
            cases = from_junit(report_dir)
            rec["source"] = "junit" if cases else "none"
            if not cases:
                cases = from_xcresult(report_dir)
                rec["source"] = "xcresult" if cases else "none"

    suite_jobs = [j for j in jobs if any(s.get("name") in suite_steps for s in j.get("steps") or [])] or jobs
    log_lines: List[str] = []
    need_log = rec["conclusion"] != "success" or rec["source"] == "none"
    if need_log and suite_jobs:
        for j in suite_jobs:
            log_lines += job_log(state, cfg, run_id, j["id"])
    if rec["source"] == "none" and log_lines and rec["suite_reached"]:
        cases = from_log(log_lines)
        if cases:
            rec["source"] = "log"
    if rec["source"] == "none" and rec["conclusion"] == "success" and not rec["suite_reached"]:
        rec["notes"].append("green, but the suite step never ran")

    nc_scenario = cfg.get("negative_control_scenario", "")
    if not rec["negative_control"] and cases and nc_scenario and all(c.get("scenario") == nc_scenario for c in cases):
        rec["negative_control"] = True

    for c in cases:
        st = c.get("status", "passed")
        rec["tally"][st] = rec["tally"].get(st, 0) + 1
        sc = rec["scenarios"].setdefault(c.get("scenario") or "?", {"status": "skipped", "leg": c.get("leg", ""),
                                                                    "cases": 0, "failed": 0})
        sc["cases"] += 1
        if st == "failed":
            sc["failed"] += 1
            sc["status"] = "failed"
        elif st == "passed" and sc["status"] == "skipped":
            sc["status"] = "passed"

    if evidence and rec["tally"]["failed"] and report_dir is None and report_name:
        report_dir = download_artifact(cfg, state, run_id, report_name)

    known = state.data["known"]
    quarantine = state.data["quarantine"]
    for c in cases:
        if c.get("status") != "failed":
            continue
        trail, after = trail_for(log_lines, c.get("name", "")) if log_lines else ([], "")
        detail = c.get("detail") or after
        sig = signature(detail)
        fp = fingerprint(c["scenario"], sig)
        # Only the error and the RED steps: a passed step naming a widget must not match a rule.
        text = "\n".join([detail] + [s for s in trail if s.startswith("❌")])
        f = {
            "scenario": c["scenario"], "leg": c.get("leg", ""), "name": c.get("name", ""),
            "seconds": c.get("seconds"), "headline": headline(detail), "signature": sig, "fingerprint": fp,
            "detail": clean_detail(detail)[:MAX_DETAIL], "trail": trail,
            "hint": classify(cfg, c["scenario"], text), "known": known.get(fp),
            "quarantined": quarantine.get(c["scenario"]),
            "evidence": evidence_for(report_dir, c) if evidence else {},
        }
        if rec["negative_control"] and c["scenario"] == nc_scenario:
            f["hint"] = {"class": "expected", "why": "negative control: this failure is the PASS condition"}
        rec["failures"].append(f)

    if rec["negative_control"] and rec["scenarios"].get(nc_scenario, {}).get("status") == "passed":
        rec["run_failure"] = {"class": "test", "why": f"negative control: {nc_scenario} PASSED — the harness does "
                              "not catch failures, green runs cannot be trusted", "step": "", "log_tail": []}
    elif rec["conclusion"] not in ("success",) and not rec["failures"]:
        step = rec["failed_steps"][0] if rec["failed_steps"] else ""
        step_name = step.split(" › ")[-1]
        tail = failed_step_tail(log_lines) if log_lines else []
        hint = classify(cfg, "", "\n".join(tail))
        if not hint:
            if rec["conclusion"] == "cancelled":
                hint = {"class": "noise", "why": "cancelled after it started (by hand, a newer run or a timeout)"}
            elif rec["conclusion"] == "timed_out":
                hint = {"class": "infra", "why": "the job hit its timeout"}
            elif step_name and step_name not in suite_steps:
                hint = {"class": "infra", "why": f"failed before the tests, in '{step_name}'"}
            else:
                hint = None
        rec["run_failure"] = {"step": step, "hint": hint, "log_tail": tail[-25:]}

    cache.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return rec


def compact(rec: Dict[str, Any]) -> Dict[str, Any]:
    """A run without the bulky parts, for multi-run outputs."""
    out = {k: rec[k] for k in ("id", "attempt", "url", "workflow", "kind", "platform", "event", "branch",
                               "completed_at", "duration_min", "conclusion", "source", "negative_control",
                               "tally", "failed_steps", "notes")}
    out["sha"] = rec["sha"][:7]
    out["pr"] = rec.get("pr")
    out["failures"] = [{k: f.get(k) for k in ("scenario", "leg", "headline", "fingerprint", "hint", "known",
                                              "quarantined")} for f in rec["failures"]]
    if rec.get("run_failure"):
        rf = dict(rec["run_failure"])
        rf["log_tail"] = rf.get("log_tail", [])[-6:]
        out["run_failure"] = rf
    return out


# ───────────────────────────── aggregates ─────────────────────────────

def pass_rates(rows: List[Dict[str, Any]], since: Optional[datetime] = None,
               until: Optional[datetime] = None) -> Dict[str, Dict[str, Any]]:
    stats: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if r.get("scenario") == "__run__":
            continue
        t = parse_ts(r.get("completed_at"))
        if (since and t and t < since) or (until and t and t >= until):
            continue
        s = stats.setdefault(r["scenario"], {"passed": 0, "failed": 0, "skipped": 0, "last_failed": None,
                                             "fingerprints": {}})
        s[r["status"]] = s.get(r["status"], 0) + 1
        if r["status"] == "failed":
            if not s["last_failed"] or r["completed_at"] > s["last_failed"]:
                s["last_failed"] = r["completed_at"]
            if r.get("fingerprint"):
                s["fingerprints"][r["fingerprint"]] = s["fingerprints"].get(r["fingerprint"], 0) + 1
    for s in stats.values():
        ran = s["passed"] + s["failed"]
        s["pass_rate"] = round(s["passed"] / ran, 2) if ran else None
    return stats


def aggregate(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    real = [r for r in records if not r.get("ignored")]
    by_conclusion: Dict[str, int] = {}
    by_workflow: Dict[str, Dict[str, int]] = {}
    for r in real:
        by_conclusion[r["conclusion"]] = by_conclusion.get(r["conclusion"], 0) + 1
        w = by_workflow.setdefault(r["workflow"], {})
        w[r["conclusion"]] = w.get(r["conclusion"], 0) + 1
    sc: Dict[str, Dict[str, Any]] = {}
    fps: Dict[str, Dict[str, Any]] = {}
    for r in real:
        if r["negative_control"]:
            continue
        for name, s in r["scenarios"].items():
            e = sc.setdefault(name, {"passed": 0, "failed": 0, "skipped": 0, "failed_runs": []})
            e[s["status"]] += 1
            if s["status"] == "failed":
                e["failed_runs"].append(r["id"])
        for f in r["failures"]:
            e = fps.setdefault(f["fingerprint"], {"scenario": f["scenario"], "headline": f["headline"],
                                                  "hint": f["hint"], "known": f["known"], "runs": []})
            e["runs"].append(r["id"])
    no_detail = [r["id"] for r in real if r["conclusion"] != "success" and not r["failures"]]
    top = sorted(((n, e) for n, e in sc.items() if e["failed"]), key=lambda x: (-x[1]["failed"], x[0]))
    flaky = sorted(n for n, e in sc.items() if e["failed"] and e["passed"])
    sources: Dict[str, int] = {}
    for r in real:
        sources[r["source"]] = sources.get(r["source"], 0) + 1
    return {
        "runs": len(real), "ignored": len(records) - len(real), "by_conclusion": by_conclusion,
        "by_workflow": by_workflow, "sources": sources,
        "tests": {k: sum(r["tally"].get(k, 0) for r in real if not r["negative_control"])
                  for k in ("passed", "failed", "skipped")},
        "top_failing": [dict(scenario=n, **e) for n, e in top[:10]],
        "flaky_candidates": [dict(scenario=n, passed=sc[n]["passed"], failed=sc[n]["failed"]) for n in flaky],
        "fingerprints": [dict(fingerprint=k, count=len(v["runs"]), **v)
                         for k, v in sorted(fps.items(), key=lambda kv: -len(kv[1]["runs"]))],
        "red_without_test_detail": no_detail,
    }


# ───────────────────────────── commands ─────────────────────────────

def collect(cfg: Dict[str, Any], state: State, runs: List[Dict[str, Any]], evidence: bool,
            write_history: bool = True) -> List[Dict[str, Any]]:
    records = []
    for run in runs:
        try:
            rec = build_record(cfg, state, run, evidence=evidence)
        except RuntimeError as exc:
            log(f"warning: run {run.get('id')}: {exc}")
            continue
        if rec is None:
            continue
        if write_history and not rec.get("ignored"):
            state.record_history(rec)
        records.append(rec)
    return records


def cmd_triage(cfg, state, args) -> Dict[str, Any]:
    run = gh_api(f"repos/{cfg['repo']}/actions/runs/{args.run_id}")
    if run.get("status") != "completed":
        return {"run": args.run_id, "status": run.get("status"), "note": "not completed yet"}
    run["_file"] = Path(run.get("path", "")).name
    rec = build_record(cfg, state, run, evidence=True, refresh=args.refresh)
    if rec and not rec.get("ignored"):
        state.record_history(rec)
    rates = pass_rates(state.history_rows(), since=now_utc() - timedelta(days=args.days))
    if rec:
        rec["history"] = {f["scenario"]: rates.get(f["scenario"]) for f in rec["failures"]}
    return rec or {}


def cmd_digest(cfg, state, args) -> Dict[str, Any]:
    out: Dict[str, Any] = {"app": cfg["app"], "generated_at": local_iso(now_utc()), "nightlies": []}
    horizon = now_utc() - timedelta(hours=args.hours)
    for wf, meta in cfg["workflows"].items():
        if meta.get("kind") != "nightly":
            continue
        recent = [r for r in latest_runs(cfg, wf) if r.get("conclusion") != "skipped"]
        streak, first = 0, None
        for r in recent:
            first = first or r.get("conclusion")
            if r.get("conclusion") != first:
                break
            streak += 1
        latest = next((r for r in recent if (parse_ts(r.get("updated_at")) or horizon) >= horizon), None)
        entry: Dict[str, Any] = {"workflow_file": wf, "platform": meta.get("platform"),
                                 "streak": {"conclusion": first, "runs": streak, "of_last": len(recent)}}
        if latest is None:
            entry["missing"] = f"no completed run in the last {args.hours} h"
        else:
            rec = build_record(cfg, state, latest, evidence=True)
            if rec and not rec.get("ignored"):
                state.record_history(rec)
            entry["run"] = rec
        out["nightlies"].append(entry)
    rows = state.history_rows()
    rates = pass_rates(rows, since=now_utc() - timedelta(days=args.days))
    failing = {f["scenario"] for e in out["nightlies"] for f in (e.get("run") or {}).get("failures", [])}
    out["history"] = {"days": args.days, "earliest": min((r["completed_at"] for r in rows), default=None),
                      "failing_scenarios": {s: rates.get(s) for s in sorted(failing)}}
    # Since yesterday's digest: what else went red (merge / manual runs), run level only.
    others = [compact(r) for r in collect(cfg, state, list_runs(cfg, horizon, now_utc(),
                                                                kinds=["merge", "manual"]), evidence=False)
              if not r.get("ignored")]
    out["other_runs"] = others
    return out


def cmd_sweep(cfg, state, args) -> Dict[str, Any]:
    cur = state.data["sweep"]
    if args.since:
        since = parse_when(args.since)
    elif cur.get("last_completed_at"):
        # overlap: a run that started before the cursor may finish after it
        since = parse_ts(cur["last_completed_at"]) - timedelta(hours=3)
    else:
        since = now_utc() - timedelta(hours=args.first_hours)
    until = now_utc()
    seen = cur.get("seen", {})
    runs = [r for r in list_runs(cfg, since, until) if f"{r['id']}/{r.get('run_attempt', 1)}" not in seen]
    records = collect(cfg, state, runs, evidence=True, write_history=not args.dry_run)
    out = {"app": cfg["app"], "window": {"from": local_iso(since), "to": local_iso(until)},
           "cursor_before": {k: cur.get(k) for k in ("last_run_id", "last_completed_at")},
           "new_runs": len([r for r in records if not r.get("ignored")]),
           "ignored": [{"id": r["id"], "workflow": r["workflow"], "why": r["ignored"]} for r in records if r.get("ignored")],
           "runs": [r if r["conclusion"] != "success" else compact(r) for r in records if not r.get("ignored")]}
    rates = pass_rates(state.history_rows(), since=now_utc() - timedelta(days=14))
    out["history"] = {f["scenario"]: rates.get(f["scenario"]) for r in records for f in r.get("failures", [])}
    if not args.dry_run and records:
        for r in records:
            seen[f"{r['id']}/{r['attempt']}"] = r["completed_at"]
        last = max(records, key=lambda r: r["completed_at"] or "")
        cutoff = iso(now_utc() - timedelta(days=SEEN_TTL_DAYS))
        cur.update(last_run_id=last["id"], last_completed_at=max(last["completed_at"], cur.get("last_completed_at") or ""),
                   seen={k: v for k, v in seen.items() if (v or "") >= cutoff})
        state.save()
    elif not args.dry_run and not cur.get("last_completed_at"):
        cur["last_completed_at"] = iso(until)
        state.save()
    out["cursor_after"] = {k: cur.get(k) for k in ("last_run_id", "last_completed_at")}
    out["dry_run"] = bool(args.dry_run)
    return out


def cmd_range(cfg, state, args) -> Dict[str, Any]:
    since = parse_when(args.start)
    until = parse_when(args.end, end=True) if args.end else now_utc()
    if until <= since:
        sys.exit("the window is empty: TO must be after FROM")
    records = collect(cfg, state, list_runs(cfg, since, until), evidence=args.evidence)
    agg = aggregate(records)
    rows = state.history_rows()
    agg["history_pass_rate"] = {e["scenario"]: pass_rates(rows, since, until).get(e["scenario"], {}).get("pass_rate")
                                for e in agg["top_failing"]}
    return {"app": cfg["app"], "window": {"from": local_iso(since), "to": local_iso(until)},
            "aggregate": agg, "runs": [compact(r) for r in records if not r.get("ignored")],
            "ignored": [{"id": r["id"], "workflow": r["workflow"], "why": r["ignored"]} for r in records if r.get("ignored")]}


def cmd_history(cfg, state, args) -> Dict[str, Any]:
    rows = state.history_rows()
    rates = pass_rates(rows, since=now_utc() - timedelta(days=args.days))
    if args.scenario:
        rates = {k: v for k, v in rates.items() if args.scenario in k}
    return {"days": args.days, "earliest": min((r["completed_at"] for r in rows), default=None),
            "runs": len({r["run_id"] for r in rows}),
            "scenarios": dict(sorted(rates.items(), key=lambda kv: (kv[1]["pass_rate"] if kv[1]["pass_rate"] is not None else 2, kv[0])))}


def cmd_known(cfg, state, args) -> Dict[str, Any]:
    known = state.data["known"]
    if args.action == "add":
        if not (args.fingerprint and args.ref):
            sys.exit("known add FINGERPRINT REF [--class C] [--note N]")
        known[args.fingerprint] = {"ref": args.ref, "class": args.cls, "note": args.note,
                                   "added": local_iso(now_utc())}
        state.save()
    elif args.action == "rm":
        known.pop(args.fingerprint or "", None)
        state.save()
    return {"known": known}


def cmd_quarantine(cfg, state, args) -> Dict[str, Any]:
    q = state.data["quarantine"]
    if args.action == "add":
        if not (args.scenario and args.ref):
            sys.exit("quarantine add SCENARIO REF [--note N]")
        q[args.scenario] = {"ref": args.ref, "note": args.note, "since": local_iso(now_utc())}
        state.save()
    elif args.action == "rm":
        q.pop(args.scenario or "", None)
        state.save()
    return {"quarantine": q}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--repo-dir", help="the app checkout holding .claude/qa-3000/profile.md (default: this git checkout)")
    p.add_argument("--app", help="name of the app's local state (default: the checkout's git remote name, else its folder)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("config")
    t = sub.add_parser("triage")
    t.add_argument("run_id", type=int)
    t.add_argument("--refresh", action="store_true", help="rebuild the cached record")
    t.add_argument("--days", type=int, default=14, help="history window for pass rates")
    d = sub.add_parser("digest")
    d.add_argument("--hours", type=int, default=30, help="how far back a nightly still counts as 'last night'")
    d.add_argument("--days", type=int, default=14)
    s = sub.add_parser("sweep")
    s.add_argument("--since", help="override the cursor (does not reset it)")
    s.add_argument("--first-hours", type=int, default=24, help="window of the very first sweep")
    s.add_argument("--dry-run", action="store_true", help="touch neither the cursor nor the history")
    r = sub.add_parser("range")
    r.add_argument("start")
    r.add_argument("end", nargs="?")
    r.add_argument("--evidence", action="store_true", help="also download report artifacts of red runs")
    h = sub.add_parser("history")
    h.add_argument("--days", type=int, default=14)
    h.add_argument("--scenario")
    k = sub.add_parser("known")
    k.add_argument("action", choices=["list", "add", "rm"])
    k.add_argument("fingerprint", nargs="?")
    k.add_argument("ref", nargs="?")
    k.add_argument("--class", dest="cls", choices=["product", "test", "infra", "account", "noise"])
    k.add_argument("--note", default="")
    q = sub.add_parser("quarantine")
    q.add_argument("action", choices=["list", "add", "rm"])
    q.add_argument("scenario", nargs="?")
    q.add_argument("ref", nargs="?")
    q.add_argument("--note", default="")
    args = p.parse_args()

    if not shutil.which("gh"):
        sys.exit("gh is not installed")
    root = checkout_root(args.repo_dir)
    cfg = load_config(root, args.app or app_name(root))
    if args.cmd == "config":
        print(json.dumps(cfg, ensure_ascii=False, indent=1))
        return 0
    state = State(cfg["app"])
    state.prune_art()
    handler = {"triage": cmd_triage, "digest": cmd_digest, "sweep": cmd_sweep, "range": cmd_range,
               "history": cmd_history, "known": cmd_known, "quarantine": cmd_quarantine}[args.cmd]
    result = handler(cfg, state, args)
    result_meta = {"state_dir": str(state.dir)}
    if isinstance(result, dict):
        result.setdefault("_meta", result_meta)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
