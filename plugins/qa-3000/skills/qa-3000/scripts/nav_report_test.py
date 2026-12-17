#!/usr/bin/env python3
"""Tests for nav_report.py: python3 -m unittest nav_report_test.py (run from this folder)."""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "nav_report.py")


def run(*args):
    env = {k: v for k, v in os.environ.items() if k not in ("QA_NAV_LOG", "QA_NAV_MAP")}
    env["CLAUDE_CODE_SESSION_ID"] = "s1"
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=env, cwd=HERE)


class NavReportTest(unittest.TestCase):
    def test_missing_log_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "nav-log.jsonl")
            r = run(log)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"no navigation log yet: {log}", r.stdout)

    def test_finished_target_is_counted(self):
        rows = [
            {"t": "2026-12-17T10:00:00", "session": "s1", "mark": "start", "arg": "Settings", "arg2": "route-a"},
            {"t": "2026-12-17T10:00:05", "session": "s1", "action": "tap"},
            {"t": "2026-12-17T10:00:12", "session": "s1", "mark": "done", "arg": "Settings", "arg2": ""},
        ]
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "nav-log.jsonl")
            with open(log, "w") as f:
                f.write("".join(json.dumps(x) + "\n" for x in rows))
            r = run(log)
        self.assertEqual(r.returncode, 0, r.stderr)
        line = next(l for l in r.stdout.splitlines() if l.startswith("Settings"))
        self.assertEqual(line.split()[1:], ["route-a", "1", "12", "0", "0", "ok"])


if __name__ == "__main__":
    unittest.main()
