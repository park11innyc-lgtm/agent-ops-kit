import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

# fixtures run git with no inherited repository overrides, so a hook or wrapper's GIT_DIR / GIT_WORK_TREE /
# GIT_INDEX_FILE can never point add/commit/reset --hard at the caller's repository
GIT_CLEAN_ENV = {k: v for k, v in os.environ.items()
                 if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                              "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_CEILING_DIRECTORIES")}

HERE = Path(__file__).resolve().parent


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        src = self.tmp / "proj"; src.mkdir()
        (src / "app.py.bak").write_text("x")
        (src / "tool_v1.py").write_text("x = 1\n"); (src / "tool_v2.py").write_text("x = 2\n")
        (src / "lib.py").write_text("def f():\n    # TODO remove after launch\n    return 1\n")
        (src / "test_empty.py").write_text("def test_nothing():\n    pass\n")
        mem = self.tmp / "mem"; mem.mkdir()
        (mem / "MEMORY.md").write_text("- [a](a.md)\n- [gone](gone.md)\n")
        (mem / "a.md").write_text("see [[b]]\n"); (mem / "b.md").write_text("x"); (mem / "orphan.md").write_text("x")
        s = json.load(open(HERE / "settings_v1.json"))
        s.update(report_dir=str(self.tmp / "reports"), state_dir=str(self.tmp / "state"),
                 targets={"p": [str(src)]}, memory_dirs={"p": str(mem)}, skip_projects=["dead"])
        self.cfg = self.tmp / "s.json"; self.cfg.write_text(json.dumps(s))

    def scan(self, *args):
        return subprocess.run([sys.executable, "-I", str(HERE / "maid_scan_v1.py"), *args], capture_output=True, text=True,
                              env={**os.environ, "MAID_SETTINGS": str(self.cfg)})

    def test_report(self):
        r = self.scan("p", "--stdout")
        self.assertEqual(r.returncode, 0, r.stderr); o = r.stdout
        self.assertIn("Backup files (.bak/.orig/~): **1**", o)
        self.assertIn("tool_v1.py (newest is v2)", o)
        self.assertIn("Stale-looking comments (TODO/temporary/legacy/remove-after…): **1**", o)
        self.assertIn("Test files with no assertion: **1**", o)
        self.assertIn("unreachable from MEMORY.md (direct or via other notes): **1**", o)   # b.md is reachable via [[b]]
        self.assertIn("missing `gone.md`", o)

    def test_read_only(self):
        before = sorted(p.name for p in (self.tmp / "proj").iterdir())
        self.scan("p", "--stdout")
        self.assertEqual(before, sorted(p.name for p in (self.tmp / "proj").iterdir()))

    def test_delta_and_skip(self):
        self.assertIn("no growth", self.scan("p", "--delta").stdout)
        (self.tmp / "proj" / "more.py.bak").write_text("x")
        self.assertIn("MAID grew", self.scan("p", "--delta").stdout)
        self.assertIn("Skipped project", self.scan("dead", "--stdout").stdout)


    # --- audit deferred gaps: the unpinned vulture fetch (since fixed) and maid's walk + git argv as its own unit ---

    def fakebin(self, *names):
        b = self.tmp / "bin"; b.mkdir(exist_ok=True)
        for n in names:
            (b / n).write_text("#!/bin/sh\ntouch %s\n" % (self.tmp / ("RAN-" + n))); (b / n).chmod(0o755)
        return str(b)

    def test_deep_never_fetches_vulture(self):
        path = self.fakebin("uvx", "pipx", "pip", "pip3")   # a fetcher on PATH must still never be run
        r = subprocess.run([sys.executable, "-I", str(HERE / "maid_scan_v1.py"), "p", "--stdout", "--deep"], capture_output=True,
                           text=True, env={**os.environ, "MAID_SETTINGS": str(self.cfg), "PATH": path + ":/usr/bin:/bin"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("vulture skipped: not installed", r.stdout)
        self.assertEqual(sorted(p.name for p in self.tmp.glob("RAN-*")), [])

    def test_walk_skips_symlinks_and_nested_repos(self):
        outside = self.tmp / "outside"; outside.mkdir(); (outside / "secret.bak").write_text("x")
        (self.tmp / "proj" / "link").symlink_to(outside)                  # a symlinked dir pointing out of the target
        (self.tmp / "proj" / "file.bak").symlink_to(outside / "secret.bak")  # a symlinked file
        nested = self.tmp / "proj" / "vendor"; (nested / ".git").mkdir(parents=True); (nested / "old.bak").write_text("x")
        r = self.scan("p", "--stdout")
        self.assertIn("Backup files (.bak/.orig/~): **1**", r.stdout)   # only proj/app.py.bak
        self.assertNotIn("secret.bak", r.stdout); self.assertNotIn("old.bak", r.stdout)

    def git(self, repo, *a):
        mail = "@".join(["t", "example.invalid"])
        env = {**GIT_CLEAN_ENV, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
               "GIT_AUTHOR_EMAIL": mail, "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": mail}
        subprocess.run(["git", "-C", str(repo), *a], env=env, check=True, capture_output=True)

    def test_git_section_with_odd_path_and_branch_names(self):
        repo = self.tmp / "-odd dir; echo hi"                           # spaces, a leading dash and shell syntax in the name
        repo.mkdir(); (repo / "a.py").write_text("x = 1\n")
        self.git(repo, "init", "-q", "-b", "main"); self.git(repo, "add", "."); self.git(repo, "commit", "-qm", "init")
        self.git(repo, "branch", "done-$(id)")                           # merged into main, shell syntax in the name
        self.git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        s = json.loads(self.cfg.read_text()); s["targets"] = {"p": [str(repo)]}; self.cfg.write_text(json.dumps(s))
        r = self.scan("p", "--stdout")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Local branches already merged into `origin/main`: **1**", r.stdout)  # done-$(id), read as a name
        self.assertNotIn("uid=", r.stdout + r.stderr)

    def test_git_refusal_reads_unavailable_not_zero(self):
        repo = self.tmp / "proj"; repo.mkdir(exist_ok=True)
        (repo / ".git").write_text("gitdir: /nonexistent-gitdir\n")      # git exits nonzero on every call
        r = self.scan("p", "--stdout")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Git data unavailable", r.stdout)
        self.assertNotIn("Worktrees besides main checkout: **0**", r.stdout)

    def test_feature_checkout_does_not_become_merge_base(self):
        repo = self.tmp / "proj"
        self.git(repo, "init", "-q", "-b", "main"); self.git(repo, "add", "."); self.git(repo, "commit", "-qm", "init")
        self.git(repo, "checkout", "-q", "-b", "topic"); self.git(repo, "commit", "-q", "--allow-empty", "-m", "t")
        self.git(repo, "checkout", "-q", "-b", "feature")                  # feature contains topic; main does not
        r = self.scan("p", "--stdout")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Local branches already merged into `main`: **0**", r.stdout)

    def test_same_named_tag_cannot_stand_in_for_main(self):
        repo = self.tmp / "proj"
        self.git(repo, "init", "-q", "-b", "main"); self.git(repo, "add", "."); self.git(repo, "commit", "-qm", "init")
        self.git(repo, "checkout", "-q", "-b", "topic"); self.git(repo, "commit", "-q", "--allow-empty", "-m", "t")
        self.git(repo, "tag", "main")                                      # tag 'main' holds topic's commit; branch main does not
        self.git(repo, "checkout", "-q", "main")
        r = self.scan("p", "--stdout")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Local branches already merged into `main`: **0**", r.stdout)

    def test_no_integration_branch_reads_unavailable(self):
        repo = self.tmp / "proj"
        self.git(repo, "init", "-q", "-b", "work"); self.git(repo, "add", "."); self.git(repo, "commit", "-qm", "init")
        r = self.scan("p", "--stdout")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("no integration branch", r.stdout)

    def test_non_utf8_branch_name_does_not_abort(self):
        repo = self.tmp / "proj"
        self.git(repo, "init", "-q", "-b", "main"); self.git(repo, "add", "."); self.git(repo, "commit", "-qm", "init")
        self.git(repo, "commit", "-q", "--allow-empty", "-m", "side")      # a commit main won't contain: branch stays unmerged
        sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                             env=GIT_CLEAN_ENV).stdout.strip()
        self.git(repo, "reset", "-q", "--hard", "HEAD~1")
        with open(repo / ".git" / "packed-refs", "ab") as fh:   # packed refs carry raw bytes the filesystem may refuse
            fh.write(sha.encode() + b" refs/heads/old-\xff\xfe\n")
        s = json.loads(self.cfg.read_text()); s["stale_branch_days"] = -1; self.cfg.write_text(json.dumps(s))
        r = self.scan("p", "--stdout")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("Local branches already merged", r.stdout)
        self.assertIn("old-\\xff\\xfe", r.stdout)                # rendered escaped, not mangled or dropped
        self.assertIn("Worktrees besides main checkout: **0**", r.stdout)   # the main checkout itself never counts

    def test_undecodable_names_stay_distinct(self):
        # two branch names that differ only in an undecodable byte vs U+FFFD must never be conflated
        a = b"x-\xff".decode("utf-8", "surrogateescape"); b = "x-\ufffd"
        self.assertNotEqual(a, b)
        import importlib.util
        spec = importlib.util.spec_from_file_location("maid", HERE / "maid_scan_v1.py")
        old = os.environ.get("MAID_SETTINGS"); os.environ["MAID_SETTINGS"] = str(self.cfg)
        try:
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        finally:
            os.environ.pop("MAID_SETTINGS") if old is None else os.environ.__setitem__("MAID_SETTINGS", old)
        self.assertEqual(m.shown(a), "x-\\xff"); self.assertEqual(m.shown(b), b)

    def test_git_missing_is_reported_not_clean(self):
        repo = self.tmp / "proj"; (repo / ".git").mkdir()
        r = subprocess.run([sys.executable, "-I", str(HERE / "maid_scan_v1.py"), "p", "--stdout"], capture_output=True, text=True,
                           env={**os.environ, "MAID_SETTINGS": str(self.cfg), "PATH": self.fakebin()})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("maid: git symbolic-ref", r.stderr); self.assertIn("FileNotFoundError", r.stderr)

if __name__ == "__main__":
    unittest.main()
