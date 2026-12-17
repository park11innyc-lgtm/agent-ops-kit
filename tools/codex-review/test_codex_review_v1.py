import json, os, stat, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "codex_review_v1.py"
FAKE_KEY = "ghp_" + "a1" * 15  # built at runtime so the repo never holds a key-shaped literal

FAKE_CODEX = """#!/usr/bin/env python3
import json, sys
a = sys.argv
out = a[a.index("-o") + 1]
json.dump({"summary": "reviewed; token %s seen", "findings": [
  {"severity": "high", "title": "t1", "file": "a.py", "line": 3, "body": "leak %s"},
  {"severity": "low", "title": "t2", "file": "b.py", "line": None, "body": "minor"}]}, open(out, "w"))
""" % (FAKE_KEY, FAKE_KEY)



GIT_OVERRIDES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                 "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_CEILING_DIRECTORIES")


def _no_git_overrides(env):
    """fixture git never inherits a caller's repository overrides (a hook's GIT_DIR would aim commits at its repo)"""
    return {k: v for k, v in env.items() if k not in GIT_OVERRIDES}

class T(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        codex = self.tmp / "codex"
        codex.write_text(FAKE_CODEX); codex.chmod(codex.stat().st_mode | stat.S_IXUSR)
        s = json.load(open(HERE / "settings_v1.json"))
        s.update(codex_bin=str(codex), reviews_dir=str(self.tmp / "reviews"), post_to_github=False,
                 projects={"p1": [str(self.tmp / "src")]})
        self.settings = self.tmp / "settings.json"
        self.settings.write_text(json.dumps(s))
        (self.tmp / "src").mkdir(); (self.tmp / "src" / "a.py").write_text("x = 1\n")
        self.env = {**_no_git_overrides(os.environ), "CODEX_REVIEW_SETTINGS": str(self.settings)}

    def run_tool(self, *args, script=TOOL, stdin=None):
        return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True,
                              env=self.env, input=stdin)

    def test_review_redacts_and_ledgers(self):
        r = self.run_tool("review", str(self.tmp / "src"), "--unit", "u1", "--project", "p1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("2 findings", r.stdout)
        led = (self.tmp / "reviews" / "ledger.json").read_text()
        self.assertNotIn(FAKE_KEY, led)
        self.assertIn("[REDACTED-SECRET]", led)
        md = list((self.tmp / "reviews" / "p1" / "u1").glob("*.md"))
        self.assertEqual(len(md), 1); self.assertNotIn(FAKE_KEY, md[0].read_text())

    def test_status_resolve_and_hook(self):
        self.run_tool("review", str(self.tmp / "src"), "--unit", "u1", "--project", "p1")
        r = self.run_tool("status", "--project", "p1", "--brief")
        self.assertIn("2 open review findings (1 high/critical)", r.stdout)
        h = self.run_tool(script=HERE / "session_hook_v1.py", stdin=json.dumps({"cwd": str(self.tmp / "src")}))
        self.assertIn("for p1", h.stdout)
        fid = json.loads((self.tmp / "reviews" / "ledger.json").read_text())["units"]["u1"]["findings"][0]["id"]
        self.assertEqual(self.run_tool("resolve", fid, "fixed", "patched").returncode, 0)
        self.assertIn("1 open", self.run_tool("status", "--project", "p1", "--brief").stdout)
        self.assertNotEqual(self.run_tool("resolve", "nope", "fixed", "x").returncode, 0)

    def test_bad_names_and_scope_refused(self):
        for args in (["--unit", "../x", "--project", "p1"], ["--unit", "u", "--project", "p1", "--scope", "commit:$(id)"]):
            r = self.run_tool("review", str(self.tmp / "src"), *args)
            self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.tmp / "reviews" / "ledger.json").exists())

    def test_dry_run_touches_nothing(self):
        r = self.run_tool("review", str(self.tmp / "src"), "--unit", "u1", "--project", "p1", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("DRY RUN", r.stdout)
        self.assertFalse((self.tmp / "reviews" / "ledger.json").exists())

    def test_pem_block_fully_redacted(self):
        import re
        pem = "-----BEGIN " + "RSA PRIVATE KEY-----\nMIIBOgIBAAJBAKj34\nGkxFhD90vcNLYLInFEX\n-----END " + "RSA PRIVATE KEY-----"
        text = "before\n" + pem + "\nafter"
        for pat in json.load(open(HERE / "settings_v1.json"))["secret_patterns"]:
            text = re.sub(pat, "[REDACTED-SECRET]", text)
        self.assertEqual(text, "before\n[REDACTED-SECRET]\nafter")

    def test_partial_review_does_not_suppress_full(self):
        src = self.tmp / "src"
        genv = {**_no_git_overrides(self.env), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "@".join(["t", "example.invalid"]),
                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "@".join(["t", "example.invalid"])}
        for cmd in (["init", "-q"], ["add", "."], ["commit", "-qm", "init"]):
            subprocess.run(["git", "-C", str(src), *cmd], env=genv, check=True, capture_output=True)
        (src / "a.py").write_text("x = 2\n")
        r1 = self.run_tool("review", str(src), "--unit", "u1", "--project", "p1", "--scope", "uncommitted")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        r2 = self.run_tool("review", str(src), "--unit", "u1", "--project", "p1")
        self.assertNotIn("already reviewed", r2.stdout)
        r3 = self.run_tool("review", str(src), "--unit", "u1", "--project", "p1")
        self.assertIn("already reviewed", r3.stdout)
        (src / "new.py").write_text("a = 1\n")
        self.assertEqual(self.run_tool("review", str(src), "--unit", "u1", "--project", "p1").returncode, 0)
        (src / "new.py").write_text("a = 2\n")  # untracked content edit must not reuse the old review
        self.assertNotIn("already reviewed", self.run_tool("review", str(src), "--unit", "u1", "--project", "p1").stdout)

    def test_escaped_and_straddling_secrets_redacted(self):
        esc = "\\u0067" + FAKE_KEY[1:]  # JSON escape of the first char: only matchable after decoding
        (self.tmp / "codex").write_text("#!/usr/bin/env python3\nimport sys\na = sys.argv\nopen(a[a.index('-o') + 1], 'w').write("
            + repr('{"summary": "s", "findings": [{"severity": "high", "title": "t", "file": "a.py", "line": 1, "body": "leak %s"}]}' % esc) + ")\n")
        r = self.run_tool("review", str(self.tmp / "src"), "--unit", "u1", "--project", "p1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(FAKE_KEY, (self.tmp / "reviews" / "ledger.json").read_text())
        self.assertNotIn(FAKE_KEY, self.run_tool("status", "--project", "p1").stdout)
        # a token straddling the 600-char stderr cut must not leak its tail
        (self.tmp / "codex").write_text("#!/usr/bin/env python3\nimport sys\nsys.stderr.write('x' * 50 + %r + 'y' * 580)\nsys.exit(1)\n" % FAKE_KEY)
        r = self.run_tool("review", str(self.tmp / "src"), "--unit", "u1", "--project", "p1", "--force")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn(FAKE_KEY[14:], r.stderr); self.assertIn("[REDACTED-SECRET]", r.stderr)

    def test_daily_cap(self):
        s = json.loads(self.settings.read_text()); s["max_reviews_per_day"] = 1; self.settings.write_text(json.dumps(s))
        self.run_tool("review", str(self.tmp / "src"), "--unit", "u1", "--project", "p1")
        r = self.run_tool("review", str(self.tmp / "src"), "--unit", "u2", "--project", "p1")
        self.assertIn("daily cap", r.stderr)


    # --- audit deferred gaps (security-audit run-1, quick-profile critic) ---

    def git_env(self):
        mail = "@".join(["t", "example.invalid"])
        return {**_no_git_overrides(self.env), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
                "GIT_AUTHOR_EMAIL": mail, "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": mail}

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd, env=self.git_env(), check=True, capture_output=True, text=True).stdout.strip()

    def set_settings(self, **kw):
        s = json.loads(self.settings.read_text()); s.update(kw); self.settings.write_text(json.dumps(s))

    def test_resolve_keeps_an_audit_trail(self):
        # gap: the agent can resolve its own findings. Not preventable in-kit (README security model), so every
        # resolution must carry a reason and stay in the ledger for a human to audit; it is never deleted.
        self.run_tool("review", str(self.tmp / "src"), "--unit", "u1", "--project", "p1")
        fid = json.loads((self.tmp / "reviews" / "ledger.json").read_text())["units"]["u1"]["findings"][0]["id"]
        for why in ("", "   "):
            r = self.run_tool("resolve", fid, "dismissed", why)
            self.assertNotEqual(r.returncode, 0); self.assertIn("needs a reason", r.stderr)
        self.assertEqual(self.run_tool("resolve", fid, "dismissed", "false positive: input is constant").returncode, 0)
        f = [x for x in json.loads((self.tmp / "reviews" / "ledger.json").read_text())["units"]["u1"]["findings"] if x["id"] == fid]
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["status"], f[0]["note"]), ("dismissed", "false positive: input is constant"))

    def test_reviewer_text_is_data_and_prompt_fences_secrets(self):
        # gap: the reviewer reads the repo and its text is relayed to agents. Reviewer text must never be executed,
        # and secret paths inside the reviewed tree are named in the prompt as off-limits.
        src = self.tmp / "src"; (src / "conf").mkdir(); (src / "conf" / "prod.env").write_text("A=1\n")
        self.set_settings(secret_paths=[str(src / "conf" / "prod.env"), str(self.tmp / "elsewhere.env")])
        pwn = self.tmp / "PWNED"
        evil = "$(touch %s) `touch %s` ; touch %s" % (pwn, pwn, pwn)
        (self.tmp / "codex").write_text(
            "#!/usr/bin/env python3\nimport json, sys\na = sys.argv\nopen(%r, 'w').write(a[-1])\n"
            "json.dump({'summary': %r, 'findings': [{'severity': 'high', 'title': %r, 'file': 'a.py', 'line': 1, 'body': %r}]},"
            " open(a[a.index('-o') + 1], 'w'))\n" % (str(self.tmp / "prompt.txt"), evil, evil, evil))
        r = self.run_tool("review", str(src), "--unit", "u1", "--project", "p1")
        self.assertEqual(r.returncode, 0, r.stderr)
        st = self.run_tool("status", "--project", "p1")
        self.assertIn(evil, st.stdout)                       # shown verbatim, as data
        self.assertFalse(pwn.exists())                       # never run by the tool or its status/hook output
        self.run_tool(script=HERE / "session_hook_v1.py", stdin=json.dumps({"cwd": str(src)}))
        self.assertFalse(pwn.exists())
        prompt = (self.tmp / "prompt.txt").read_text()
        self.assertIn("conf/prod.env", prompt)               # secret path under the reviewed tree is forbidden by name
        self.assertNotIn("elsewhere.env", prompt)            # one outside it is not advertised
        self.assertIn("read-only", prompt)

    def make_remote(self):
        origin = self.tmp / "origin.git"; work = self.tmp / "work"
        self.git("init", "-q", "--bare", "-b", "main", str(origin))
        self.git("clone", "-q", str(origin), str(work))
        (work / "app.py").write_text("v = 1\n")
        self.git("add", ".", cwd=work); self.git("commit", "-qm", "init", cwd=work); self.git("push", "-q", "origin", "main", cwd=work)
        return origin, work

    def test_repin_never_resets_a_checkout_someone_works_in(self):
        # gap: re-pin force-checkouts and cleans the path named in settings. A misconfigured path (the main checkout,
        # or a worktree on a branch) must be refused with its untracked files intact; only a detached pinned worktree is reset.
        origin, work = self.make_remote()
        keep = work / "notes.txt"; keep.write_text("mine")
        self.set_settings(pinned_checkouts=[{"path": str(work), "repo": str(work), "ref": "main"}])
        r = self.run_tool("review", str(work), "--unit", "u1", "--project", "p1", "--dry-run")
        self.assertNotEqual(r.returncode, 0); self.assertIn("refused", r.stderr)
        self.assertEqual(keep.read_text(), "mine")
        wt = self.tmp / "wt-branch"
        self.git("worktree", "add", "-q", "-b", "feature", str(wt), cwd=work)
        (wt / "draft.txt").write_text("wip")
        self.set_settings(pinned_checkouts=[{"path": str(wt), "repo": str(work), "ref": "main"}])
        r = self.run_tool("review", str(wt), "--unit", "u1", "--project", "p1", "--dry-run")
        self.assertNotEqual(r.returncode, 0); self.assertIn("on_branch=True", r.stderr)
        self.assertEqual((wt / "draft.txt").read_text(), "wip")
        pinned = self.tmp / "pinned"
        self.set_settings(pinned_checkouts=[{"path": str(pinned), "repo": str(work), "ref": "main"}])
        r = self.run_tool("review", str(pinned), "--unit", "u1", "--project", "p1", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("re-pinned", r.stdout)
        (pinned / "stray.txt").write_text("x")
        r = self.run_tool("review", str(pinned), "--unit", "u1", "--project", "p1", "--dry-run")
        self.assertIn("1 stray file(s) removed", r.stdout); self.assertFalse((pinned / "stray.txt").exists())
        self.assertEqual(keep.read_text(), "mine")           # the main checkout was never touched

    def test_session_hook_matches_whole_folders_only(self):
        # gap: project mapping by path prefix. A sibling whose name extends a project folder must not match it;
        # the longest (most nested) project wins; a symlinked cwd resolves to its real folder.
        src = self.tmp / "src"; (self.tmp / "src2").mkdir(); (src / "inner").mkdir(); (src / "other").mkdir()
        self.set_settings(projects={"p1": [str(src)], "p2": [str(self.tmp / "src2")], "p3": [str(src / "inner")]})
        self.run_tool("review", str(src), "--unit", "u1", "--project", "p1")
        hook = lambda cwd: self.run_tool(script=HERE / "session_hook_v1.py", stdin=json.dumps({"cwd": str(cwd)}))
        self.assertEqual(hook(self.tmp / "src2").stdout, "")
        self.assertEqual(hook(src / "inner").stdout, "")
        self.assertIn("for p1", hook(src / "other").stdout)
        link = self.tmp / "link"; link.symlink_to(src)
        self.assertIn("for p1", hook(link).stdout)

    def test_session_hook_never_blocks_and_says_why(self):
        h = self.run_tool(script=HERE / "session_hook_v1.py", stdin="not json")
        self.assertEqual(h.returncode, 0)
        # a ledger the status call can't read must not look like "no open findings"
        self.run_tool("review", str(self.tmp / "src"), "--unit", "u1", "--project", "p1")
        (self.tmp / "reviews" / "ledger.json").write_text("{broken")
        h = self.run_tool(script=HERE / "session_hook_v1.py", stdin=json.dumps({"cwd": str(self.tmp / "src")}))
        self.assertEqual(h.returncode, 0); self.assertIn("review status unavailable (status exited 1)", h.stdout)
        self.assertNotIn("Traceback", h.stdout)
        self.settings.write_text("{broken")
        h = self.run_tool(script=HERE / "session_hook_v1.py", stdin=json.dumps({"cwd": str(self.tmp)}))
        self.assertEqual(h.returncode, 0); self.assertIn("review status unavailable (JSONDecodeError)", h.stdout)

    def test_backfill_skips_reviewed_and_missing_and_pauses_at_cap(self):
        # gap: backfill file handling. Units already in the ledger and units whose path is gone are skipped;
        # each unit's path goes to the review as one argv item; the run pauses on the daily cap.
        bf = self.tmp / "bf"; bf.mkdir()
        (bf / "backfill_v1.py").write_text((HERE / "backfill_v1.py").read_text())
        calls = self.tmp / "calls.jsonl"
        (bf / "codex_review_v1.py").write_text(
            "import json, sys\nn = sum(1 for _ in open(%r)) if __import__('os').path.exists(%r) else 0\n"
            "open(%r, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
            "if n >= 1:\n    sys.exit('daily cap 1 reached')\nprint(sys.argv[4] + ': 0 findings')\n"
            % (str(calls), str(calls), str(calls)))
        spaced = self.tmp / "dir with space"; spaced.mkdir()
        units = {"units": [{"unit": "done", "project": "p1", "path": str(self.tmp / "src")},
                           {"unit": "gone", "project": "p1", "path": str(self.tmp / "nope")},
                           {"unit": "a", "project": "p1", "path": str(spaced)},
                           {"unit": "b", "project": "p1", "path": str(self.tmp / "src")},
                           {"unit": "c", "project": "p1", "path": str(self.tmp / "src")}]}
        (self.tmp / "units.json").write_text(json.dumps(units))
        (self.tmp / "reviews").mkdir()
        (self.tmp / "reviews" / "ledger.json").write_text(json.dumps({"units": {"done": {}}, "daily": {}}))
        self.set_settings(units_file=str(self.tmp / "units.json"))
        r = self.run_tool(script=bf / "backfill_v1.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1/5 reviewed, 4 to go", r.stdout)
        self.assertIn("skip gone: missing", r.stdout)
        self.assertIn("backfill paused", r.stdout)
        got = [json.loads(l) for l in calls.read_text().splitlines()]
        self.assertEqual([c[3] for c in got], ["a", "b"])     # 'done' and 'gone' never reviewed; 'c' waits for the next run
        self.assertEqual(got[0][1], str(spaced))              # a path with a space stays one argument

if __name__ == "__main__":
    unittest.main()
