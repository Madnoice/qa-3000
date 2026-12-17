#!/usr/bin/env python3
"""Tests for e2e_watch.py: python3 -m unittest e2e_watch_test.py (run from this folder). No network: GitHub
and xcrun are replaced by fakes."""
import json, os, re, subprocess, sys, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e2e_watch as ew  # noqa: E402


class CachedRecordTest(unittest.TestCase):
    """known and quarantine are the watcher's state, not facts of a run: a cached record must show them as
    they are now."""

    def build_from_cache(self, cached_failure, known, quarantine):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(ew, "STATE_ROOT", Path(d)):
            state = ew.State("app")
            rec = {"version": ew.RECORD_VERSION, "evidence_checked": True, "id": 7, "attempt": 1,
                   "failures": [cached_failure]}
            (state.runs_dir / "7-1.json").write_text(json.dumps(rec), encoding="utf-8")
            state.data["known"].update(known)
            state.data["quarantine"].update(quarantine)
            with mock.patch.object(ew, "gh_api", side_effect=AssertionError("a cached record calls no API")):
                return ew.build_record({}, state, {"id": 7, "run_attempt": 1})["failures"][0]

    def test_known_and_quarantine_added_after_caching_show_up(self):
        f = self.build_from_cache({"scenario": "s1_login_test", "fingerprint": "fp1", "known": None,
                                   "quarantined": None},
                                  {"fp1": {"ref": "APP-1"}}, {"s1_login_test": {"ref": "APP-2"}})
        self.assertEqual((f["known"], f["quarantined"]), ({"ref": "APP-1"}, {"ref": "APP-2"}))

    def test_known_removed_after_caching_is_cleared(self):
        f = self.build_from_cache({"scenario": "s1_login_test", "fingerprint": "fp1", "known": {"ref": "APP-1"},
                                   "quarantined": {"ref": "APP-2"}}, {}, {})
        self.assertEqual((f["known"], f["quarantined"]), (None, None))


class ListRunsTest(unittest.TestCase):
    """A re-run keeps its run's creation time and ends much later; it must still be listed in the window it
    ends in."""

    def test_a_rerun_of_an_older_run_ending_inside_the_window_is_listed(self):
        since = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
        until = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
        runs = [
            {"id": 1, "run_attempt": 2, "created_at": "2026-12-15T02:00:00Z", "updated_at": "2026-12-17T11:30:00Z"},
            {"id": 2, "run_attempt": 1, "created_at": "2026-12-17T09:00:00Z", "updated_at": "2026-12-17T09:40:00Z"},
            {"id": 3, "run_attempt": 1, "created_at": "2026-12-15T02:00:00Z", "updated_at": "2026-12-15T03:00:00Z"},
        ]

        def api(path, paginate=False):
            # GitHub's `created` filter, as the endpoint applies it
            m = re.search(r"created=%3E%3D([^&]+)", path)
            bound = ew.parse_ts(unquote(m.group(1))) if m else None
            return [{"workflow_runs": [dict(r) for r in runs
                                       if bound is None or ew.parse_ts(r["created_at"]) >= bound]}]

        cfg = {"repo": "o/r", "workflows": {"nightly.yaml": {"kind": "nightly"}}}
        with mock.patch.object(ew, "gh_api", side_effect=api):
            ids = sorted(r["id"] for r in ew.list_runs(cfg, since, until))
        self.assertEqual(ids, [1, 2])


class XcresultTest(unittest.TestCase):
    def test_an_expected_failure_counts_as_passed(self):
        tree = {"testNodes": [{"nodeType": "Test Plan", "children": [
            {"nodeType": "Test Case", "name": "testKnownIssue()", "result": "Expected Failure",
             "durationInSeconds": 1.5},
            {"nodeType": "Test Case", "name": "testLogin()", "result": "Failed",
             "children": [{"nodeType": "Failure Message", "name": "boom"}]},
        ]}]}
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "ios.xcresult").mkdir()
            with mock.patch.object(ew.shutil, "which", return_value="/usr/bin/xcrun"), \
                    mock.patch.object(ew, "run_cmd",
                                      return_value=subprocess.CompletedProcess([], 0, json.dumps(tree), "")):
                cases = ew.from_xcresult(Path(d))
        self.assertEqual({c["name"]: c["status"] for c in cases},
                         {"testKnownIssue()": "passed", "testLogin()": "failed"})


class DownloadArtifactTest(unittest.TestCase):
    def test_a_download_killed_half_way_is_not_taken_for_the_artifact(self):
        calls = []

        def gh(cmd, check=True):
            calls.append(cmd)
            into = Path(cmd[cmd.index("-D") + 1])
            into.mkdir(parents=True, exist_ok=True)
            (into / "video.mp4").write_text("v")
            if len(calls) == 1:
                raise KeyboardInterrupt          # killed before results.xml arrived
            (into / "results.xml").write_text("<testsuites/>")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with tempfile.TemporaryDirectory() as d, mock.patch.object(ew, "STATE_ROOT", Path(d)), \
                mock.patch.object(ew, "run_cmd", side_effect=gh):
            state = ew.State("app")
            with self.assertRaises(KeyboardInterrupt):
                ew.download_artifact({"repo": "o/r"}, state, 7, "web-e2e")
            got = ew.download_artifact({"repo": "o/r"}, state, 7, "web-e2e")
            self.assertEqual(len(calls), 2)
            self.assertTrue((got / "results.xml").is_file())
            self.assertEqual([p.name for p in (state.art_dir / "7").iterdir()], ["web-e2e"])

    def test_a_failed_download_leaves_nothing(self):
        def gh(cmd, check=True):
            into = Path(cmd[cmd.index("-D") + 1])
            into.mkdir(parents=True, exist_ok=True)
            (into / "part").write_text("x")
            return subprocess.CompletedProcess(cmd, 1, "", "no such artifact")

        with tempfile.TemporaryDirectory() as d, mock.patch.object(ew, "STATE_ROOT", Path(d)), \
                mock.patch.object(ew, "run_cmd", side_effect=gh):
            state = ew.State("app")
            self.assertIsNone(ew.download_artifact({"repo": "o/r"}, state, 7, "web-e2e"))
            self.assertEqual(list((state.art_dir / "7").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
