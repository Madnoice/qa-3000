"""Tests for `nav_graph.py`: where an app's map is found, and `diff` — what a PR changed in a map, as the
PR description shows it.

Run: python3 -m unittest plugins/qa-3000/skills/qa-3000/scripts/nav_graph_test.py
"""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nav_graph as ng  # noqa: E402


def build(journey, screens, routes=(), dead=()):
    """A one-file map: journey [(stage, [ids])], screens {id: [extra lines]},
    routes [(id, from, to, [extra lines])], dead-end rows [(what, where, instead)]."""
    lines = ["# Demo — navigation map", "", "## Journey", ""]
    lines += [f"- {st}: {', '.join(ids)}" for st, ids in journey]
    lines += ["", "## Screens", ""]
    for sid, extra in screens.items():
        lines += [f"### {sid}", f"- route: /{sid}", *extra, ""]
    lines += ["## Routes", ""]
    for rid, a, b, extra in routes:
        lines += [f"### {rid}", f"- from: {a}", f"- to: {b}", *extra, ""]
    lines += ["## Dead ends", "| What | Where | Use instead |", "|---|---|---|"]
    lines += [f"| {w} | {wh} | {u} |" for w, wh, u in dead]
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "00-map.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return ng.load(ng.map_files(d), with_pending=False)


def folder(files):
    """A map folder from {file name: text}, loaded."""
    with tempfile.TemporaryDirectory() as d:
        for name, text in files.items():
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        return ng.load(ng.map_files(d), with_pending=False)


HOME = {"home": []}
J = [("home", ["home"]), ("profile", ["about"])]


class MapDiffTest(unittest.TestCase):
    def test_a_new_screen_and_route_are_drawn_green_and_listed(self):
        old = build(J, HOME)
        new = build(J, {**HOME, "about": []}, [("NAV-about", "home", "about", ["- verified: web · ok"])])
        d = ng.map_diff(old, new)
        self.assertEqual(d["screens"]["added"], ["about"])
        self.assertEqual(d["routes"]["added"], ["NAV-about"])
        s = ng.diff_section("demo", old, new)
        self.assertIn("### demo", s)
        self.assertIn("screens: +1 · routes: +1", s)
        self.assertIn("```mermaid", s)
        self.assertIn('["🆕 about"]:::added', s)
        self.assertIn('==>|"about"|', s)
        self.assertIn("linkStyle 0 stroke:#16a34a", s)
        self.assertIn("- 🆕 screen `about` — profile", s)
        self.assertIn("- 🆕 `NAV-about`: home → about", s)

    def test_a_verified_line_edit_is_a_changed_route_drawn_orange(self):
        r = ("NAV-about", "home", "about")
        old = build(J, {**HOME, "about": []}, [(*r, ["- verified: web · 01.11.2026 · ok"])])
        new = build(J, {**HOME, "about": []}, [(*r, ["- verified: web · 02.12.2026 · ok"])])
        self.assertEqual(ng.map_diff(old, new)["routes"]["changed"], ["NAV-about"])
        s = ng.diff_section("demo", old, new)
        self.assertIn("routes: ✏️1", s)
        self.assertIn('-->|"about"|', s)
        self.assertIn("linkStyle 0 stroke:#d97706", s)
        self.assertIn('["home"]:::ctx', s)
        self.assertIn("- ✏️ `NAV-about`: home → about", s)

    def test_a_removed_route_and_screen_are_listed_and_the_route_drawn_red_dashed(self):
        old = build(J, {**HOME, "about": [], "gone": []}, [("NAV-about", "home", "about", [])])
        new = build(J, {**HOME, "about": []})
        d = ng.map_diff(old, new)
        self.assertEqual((d["screens"]["removed"], d["routes"]["removed"]), (["gone"], ["NAV-about"]))
        s = ng.diff_section("demo", old, new)
        self.assertIn('-.->|"✖ about"|', s)
        self.assertIn("linkStyle 0 stroke:#dc2626", s)
        self.assertIn("- ✖ screen `gone`", s)
        self.assertIn("- ✖ `NAV-about`: home → about", s)

    def test_a_route_through_via_screens_is_drawn_as_one_chain(self):
        screens = {**HOME, "mid": [], "about": []}
        old = build([("home", ["home", "mid"]), ("profile", ["about"])], screens)
        new = build([("home", ["home", "mid"]), ("profile", ["about"])], screens,
                    [("NAV-x", "home", "about", ["- via: mid"])])
        s = ng.diff_section("demo", old, new)
        self.assertIn('demo_n0 ==>|"x"| demo_n1', s)
        self.assertIn("demo_n1 ==> demo_n2", s)
        self.assertIn("linkStyle 1 stroke:#16a34a", s)
        self.assertIn("- 🆕 `NAV-x`: home → about (via mid)", s)

    def test_two_maps_pictures_do_not_share_ids(self):
        old, new = build(J, HOME), build(J, {**HOME, "about": []})
        a, b = ng.diff_section("my-app", old, new), ng.diff_section("shop", old, new)
        self.assertIn('myapp_n0["🆕 about"]', a)
        self.assertIn("subgraph myapp_g1", a)
        self.assertIn('shop_n0["🆕 about"]', b)

    def test_a_screen_moved_to_another_stage_is_changed(self):
        old = build(J, {**HOME, "about": []})
        new = build([("home", ["home", "about"]), ("profile", [])], {**HOME, "about": []})
        self.assertEqual(ng.map_diff(old, new)["screens"]["changed"], ["about"])
        self.assertIn("- ✏️ screen `about` — home (was: profile)", ng.diff_section("demo", old, new))

    def test_dead_ends_alone_are_a_list_without_a_picture(self):
        row = ("`Consent.changeLanguage` then Cookie Settings", "web", "a fresh context")
        old = build(J, HOME, dead=[("Old trap", "web", "x")])
        new = build(J, HOME, dead=[("Old trap", "web", "y"), row])
        s = ng.diff_section("demo", old, new)
        self.assertNotIn("```mermaid", s)
        self.assertIn("dead ends: +1 ✏️1", s)
        self.assertIn("- 🆕 dead end: `Consent.changeLanguage` then Cookie Settings", s)
        self.assertIn("- ✏️ dead end: Old trap", s)

    def test_an_unchanged_map_gives_no_section_and_no_block(self):
        old = build(J, HOME, [("NAV-x", "home", "home", [])])
        new = build(J, HOME, [("NAV-x", "home", "home", [])])
        self.assertEqual(ng.diff_section("demo", old, new), "")
        self.assertEqual(ng.diff_block(["", ""]), "")

    def test_trailing_spaces_alone_are_no_change(self):
        a = build(J, HOME, [("NAV-x", "home", "home", ["- goal: g"])])
        b = build(J, HOME, [("NAV-x", "home", "home", ["- goal: g   "])])
        self.assertEqual(ng.diff_section("demo", a, b), "")

    def test_a_route_moved_to_another_stage_file_is_no_change(self):
        head = "# Demo — navigation map\n\n## Journey\n\n- home: home\n- profile: about\n"
        screens = "## Screens\n\n### home\n- route: /home\n\n### about\n- route: /about\n"
        route = "### NAV-x\n- from: home\n- to: about\n- goal: g\n"
        old = folder({"00-map.md": head, "01-home.md": f"{screens}\n## Routes\n\n{route}",
                      "02-profile.md": "## Routes\n"})
        new = folder({"00-map.md": head, "01-home.md": f"{screens}\n## Routes\n",
                      "02-profile.md": f"## Routes\n\n{route}"})
        self.assertEqual(ng.diff_section("demo", old, new), "")

    def test_a_long_list_is_cut_with_the_count_of_the_rest(self):
        ids = [f"s{i}" for i in range(ng.DIFF_LIST_MAX + 5)]
        new = build([("home", ids)], {i: [] for i in ids})
        s = ng.diff_section("demo", build([("home", [])], {}), new)
        self.assertEqual(sum(line.startswith("- 🆕") for line in s.splitlines()), ng.DIFF_LIST_MAX)
        self.assertIn("- …and 5 more", s)

    def test_too_many_screens_for_a_picture_keep_the_list(self):
        ids = [f"s{i}" for i in range(ng.DIFF_PICTURE_MAX + 1)]
        old = build([("home", ["home"])], HOME)
        new = build([("home", ["home", *ids])], {**HOME, **{i: [] for i in ids}})
        s = ng.diff_section("demo", old, new)
        self.assertNotIn("```mermaid", s)
        self.assertIn(f"{len(ids)} screens do not fit", s)
        self.assertIn("- 🆕 screen `s0` — home", s)

    def test_the_block_has_the_heading_and_every_section(self):
        b = ng.diff_block(["### a\n\nx\n", "", "### b\n\ny\n"])
        self.assertTrue(b.startswith("## Navigation map changes\n"))
        self.assertIn("### a", b)
        self.assertIn("### b", b)


class AppRepo(unittest.TestCase):
    """A throwaway git repository shaped like an app's: the map in .claude/qa-3000/, the scripts
    elsewhere (where the plugin is installed), the app reached through a symlink, as /tmp ->
    /private/tmp is on macOS."""
    name = "app"

    def setUp(self):
        import shutil, subprocess
        self.run_ = subprocess.run
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        self.repo = os.path.join(tmp, self.name)
        os.makedirs(self.repo)
        self.git("init", "-q", "-b", "main")
        self.link = os.path.join(tmp, "link")
        os.symlink(self.repo, self.link)
        self.script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nav_graph.py")
        env = dict(os.environ)
        for k in ("QA_NAV_MAP", "CLAUDE_PROJECT_DIR"):
            env.pop(k, None)
        self.env = env

    def git(self, *args):
        r = self.run_(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                      capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def write(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def nav(self, *args):
        r = self.run_([sys.executable, self.script, *args], capture_output=True, text=True, cwd=self.link,
                      env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        return r.stdout


PAGE = "# Demo — navigation map\n\n## Journey\n\n- home: home\n\n## Screens\n\n### home\n- route: /home\n"


class ReadSetTest(AppRepo):
    """Where the hook and the commands find an app's map."""

    def test_the_folder_its_other_nav_files_and_pending_are_read_and_the_pictures_are_not(self):
        self.write(".claude/qa-3000/nav/00-map.md", PAGE)
        self.write(".claude/qa-3000/nav/dead-ends.md", "## Dead ends\n| What | Where | Use instead |\n|---|---|---|\n")
        self.write(".claude/qa-3000/nav-e2e.md", "# What the e2e suite knows\n")
        self.write(".claude/qa-3000/nav.graph.md", "# picture\n")
        self.write("docs/qa/nav/pending.md", "## Routes\n")
        got = [os.path.relpath(os.path.realpath(p), os.path.realpath(self.repo))
               for p in self.nav("read-set").split()]
        self.assertEqual(got, [".claude/qa-3000/nav/00-map.md", ".claude/qa-3000/nav/dead-ends.md",
                               ".claude/qa-3000/nav-e2e.md", "docs/qa/nav/pending.md"])

    def test_the_old_single_file_map_is_found_when_there_is_no_folder(self):
        self.write(".claude/qa-3000/nav.md", PAGE)
        got = [os.path.relpath(os.path.realpath(p), os.path.realpath(self.repo))
               for p in self.nav("read-set").split()]
        self.assertEqual(got, [".claude/qa-3000/nav.md"])

    def test_a_read_of_any_map_file_passes_the_hooks_cheap_filter(self):
        import navlog
        for p in ("/r/.claude/qa-3000/nav/00-map.md", "/r/.claude/qa-3000/nav.md",
                  "/r/.claude/qa-3000/nav-e2e.md", "/r/docs/qa/nav/pending.md"):
            self.assertTrue(navlog.MAP_FILE.search(p), p)
        for p in ("/r/.claude/qa-3000/nav.graph.md", "/r/.claude/qa-3000/profile.md", "/r/README.md"):
            self.assertFalse(navlog.MAP_FILE.search(p), p)


class DiffCommandTest(AppRepo):
    """`nav_graph.py diff` end to end, run in the app's checkout."""
    name = "démo-app"

    def test_a_map_with_non_ascii_names_is_found_through_a_symlinked_path(self):
        self.write(".claude/qa-3000/nav/00-carte-é.md", PAGE)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.git("checkout", "-q", "-b", "pr")
        self.write(".claude/qa-3000/nav/00-carte-é.md", PAGE + "\n### about\n- route: /about\n")
        out = self.nav("diff", "--base", "main")
        self.assertTrue(out.startswith("## Navigation map changes\n"), out)
        self.assertIn("### démo-app", out)
        self.assertIn("- 🆕 screen `about`", out)

    def test_a_map_moved_from_one_file_to_a_folder_shows_only_what_changed(self):
        self.write(".claude/qa-3000/nav.md", PAGE)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.git("checkout", "-q", "-b", "pr")
        self.git("rm", "-q", ".claude/qa-3000/nav.md")
        self.write(".claude/qa-3000/nav/00-map.md", PAGE + "\n### about\n- route: /about\n")
        out = self.nav("diff", "--base", "main")
        self.assertIn("screens: +1", out)
        self.assertNotIn("`home`", out)

    def test_other_nav_files_and_pictures_are_not_maps(self):
        self.write(".claude/qa-3000/nav/00-map.md", PAGE)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.git("checkout", "-q", "-b", "pr")
        self.write(".claude/qa-3000/nav-e2e.md", PAGE + "\n### about\n- route: /about\n")
        self.write(".claude/qa-3000/nav.graph.md", "# picture\n")
        self.assertEqual(self.nav("diff", "--base", "main"), "")


if __name__ == "__main__":
    unittest.main()
