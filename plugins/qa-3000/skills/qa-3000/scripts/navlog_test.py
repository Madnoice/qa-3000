#!/usr/bin/env python3
"""Tests for navlog.py's map gate on Bash commands: python3 -m unittest navlog_test.py (run from this folder)."""
import json, os, shutil, subprocess, sys, tempfile, unittest, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import navlog  # noqa: E402

HELPER = "tap_text_android.sh"


def gate(command):
    """The map gate's decision for one Bash command, against a one-file map nobody has read."""
    tmp = tempfile.mkdtemp()
    sid = "test-" + uuid.uuid4().hex
    try:
        os.makedirs(os.path.join(tmp, "nav"))
        with open(os.path.join(tmp, "nav", "00-map.md"), "w") as f:
            f.write("# Navigation map\n\nA test map: the gate needs a map, not its routes.\n")
        env = dict(os.environ, QA_NAV_MAP=os.path.join(tmp, "nav"), QA_NAV_LOG=os.path.join(tmp, "log.jsonl"),
                   CLAUDE_PROJECT_DIR=tmp)
        stdin = json.dumps({"session_id": sid, "hook_event_name": "PreToolUse", "tool_name": "Bash",
                            "tool_input": {"command": command}})
        r = subprocess.run([sys.executable, os.path.join(HERE, "navlog.py"), "hook"], input=stdin,
                           capture_output=True, text=True, env=env, cwd=tmp)
        out = r.stdout.strip()
        return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "allow"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        for f in os.listdir("/tmp"):
            if f.startswith(f"qa-nav-map-{sid}"):
                os.remove(os.path.join("/tmp", f))


class GateTest(unittest.TestCase):
    """What the gate refuses before the map is read: a command that acts on the device, nothing else."""

    def test_running_the_tap_helper_is_gated(self):
        self.assertEqual(gate(f'scripts/{HELPER} "Settings"'), "deny")

    def test_an_adb_tap_is_gated(self):
        self.assertEqual(gate("adb -s X shell input tap 1 2"), "deny")

    def test_reading_the_tap_helper_is_not_gated(self):
        self.assertEqual(gate(f"head -30 scripts/{HELPER}"), "allow")

    def test_grepping_for_am_start_is_not_gated(self):
        self.assertEqual(gate(f'grep -n "am start" scripts/{HELPER}'), "allow")

    def test_adb_logcat_piped_to_grep_is_not_gated(self):
        self.assertEqual(gate("adb logcat -d | grep 'am start'"), "allow")


class ShellActionTest(unittest.TestCase):
    """shell_action: only a program the shell runs counts; a name in an argument, a string or a heredoc does not."""

    ACTS = [
        f'cd /app && FOO=1 scripts/{HELPER} "A b"',
        f'bash ./{HELPER} "Next" emulator-5554',
        "timeout 20 adb shell input text hello",
        "adb shell 'am start -n com.example/.Main'",
        "adb shell \\\n  input keyevent 4",
        "bash -c 'adb shell input swipe 1 2 3 4'",
        "axe tap --label Next --udid X",
        "dart run scripts/drive.dart ws://127.0.0.1:1/ws '{\"command\":\"tap\",\"finder\":\"ByText\"}'",
    ]
    READS = [
        f"git diff -- scripts/{HELPER}",
        f"cat scripts/{HELPER} | grep uiautomator",
        "adb shell uiautomator dump /sdcard/ui.xml",
        "echo 'adb shell input tap 1 2'",
        f"cat <<'EOF' > notes.md\nRun {HELPER} \"X\" to tap\nadb shell input tap 1 2\nEOF",
        "grep '\"command\": \"tap\"' scripts/drive.dart",
        "axe describe-ui --udid X",
        "echo 'unbalanced",
    ]

    def test_device_actions_are_found(self):
        for c in self.ACTS:
            with self.subTest(c):
                self.assertIsNotNone(navlog.shell_action(c))

    def test_reads_are_not_actions(self):
        for c in self.READS:
            with self.subTest(c):
                self.assertIsNone(navlog.shell_action(c))

    def test_the_helper_logs_its_own_taps(self):
        self.assertEqual(navlog.shell_action(f'scripts/{HELPER} "A"'), (f"shell:{HELPER}", True))
        self.assertFalse(navlog.shell_action("adb shell input tap 1 2")[1])


if __name__ == "__main__":
    unittest.main()
