#!/bin/bash
# The qa-3000 plugin's hook, the gate that puts the whole navigation map in front of every agent.
# PreToolUse on a navigation action in the app (browser click, navigate or typing on an app host, a page
# script that clicks, flutter_driver / drive.dart, iOS simulator control, adb input / uiautomator /
# am start, tap_text_*): refused until this agent — the main session or a subagent — has read every
# file of the map in full (`nav_graph.py read-set`: the app repo's .claude/qa-3000/nav/ (or the old
# single-file .claude/qa-3000/nav.md; QA_NAV_MAP overrides it), its other nav files
# .claude/qa-3000/nav-<name>.md and its local docs/qa/nav/pending.md); then the action is logged for
# the metrics. PostToolUse on Read: records which map files the agent read. SessionStart (compact):
# forgets it all, so the map is read again after a compaction. No map for this project → the hook
# does nothing.
exec python3 "$(dirname "$0")/navlog.py" hook
