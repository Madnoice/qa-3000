#!/usr/bin/env python3
"""Tests for jira_append.py: python3 -m unittest jira_append_test.py (run from this folder)."""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIELD = "customfield_1"


def run(tmp, issues, notes, prios=None):
    """Run the script on one search page; return (exit code, {key: payload} written to the out folder)."""
    page, notes_f, out = (os.path.join(tmp, n) for n in ("page.json", "notes.json", "out"))
    with open(page, "w") as f:
        json.dump({"appliedContentFormat": "html", "issues": issues}, f)
    with open(notes_f, "w") as f:
        json.dump(notes, f)
    args = [sys.executable, os.path.join(HERE, "jira_append.py"), page, "--notes", notes_f, "--field", FIELD,
            "--out", out]
    if prios is not None:
        prio_f = os.path.join(tmp, "prio.json")
        with open(prio_f, "w") as f:
            json.dump(prios, f)
        args += ["--priority", prio_f]
    r = subprocess.run(args, capture_output=True, text=True)
    written = {}
    for name in sorted(os.listdir(out)) if os.path.isdir(out) else []:
        with open(os.path.join(out, name)) as f:
            written[name[:-len(".json")]] = json.load(f)
    return r.returncode, written


class JiraAppendTest(unittest.TestCase):
    def test_note_and_priority_go_into_one_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = run(tmp, [{"key": "APP-1", "fields": {FIELD: "<p>Steps</p>"}}],
                            {"APP-1": "Re-checked: still there"}, {"APP-1": "High"})
        self.assertEqual(code, 0)
        self.assertEqual(out["APP-1"], {FIELD: "<p>Steps</p><p>Re-checked: still there</p>",
                                        "priority": {"name": "High"}})

    def test_priority_is_written_when_the_paragraph_is_already_there(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = run(tmp, [{"key": "APP-1", "fields": {FIELD: "<p>Steps</p><p>Re-checked: still there</p>"}}],
                            {"APP-1": "Re-checked: still there"}, {"APP-1": "Medium"})
        self.assertEqual(code, 0)
        self.assertEqual(out.get("APP-1"), {"priority": {"name": "Medium"}})

    def test_nothing_is_written_when_paragraph_and_priority_are_both_there(self):
        fields = {FIELD: "<p>Re-checked: still there</p>", "priority": {"name": "Medium"}}
        with tempfile.TemporaryDirectory() as tmp:
            code, out = run(tmp, [{"key": "APP-1", "fields": fields}],
                            {"APP-1": "Re-checked: still there"}, {"APP-1": "Medium"})
        self.assertEqual(code, 0)
        self.assertEqual(out, {})

    def test_a_paragraph_already_there_is_not_appended_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = run(tmp, [{"key": "APP-1", "fields": {FIELD: "<p>Re-checked: still there</p>"}}],
                            {"APP-1": "Re-checked: still there"})
        self.assertEqual(code, 0)
        self.assertEqual(out, {})


if __name__ == "__main__":
    unittest.main()
