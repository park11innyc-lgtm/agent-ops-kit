import json, os, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(script, payload, env=None, args=()):
    return subprocess.run([sys.executable, str(HERE / script), *args], input=payload, capture_output=True, text=True,
                          env={**os.environ, **(env or {})})


class GhLogGuard(unittest.TestCase):
    def rc(self, cmd):
        return run("gh_log_guard_v1.py", json.dumps({"tool_input": {"command": cmd}})).returncode

    def test_blocks(self):
        for cmd in ("gh run view 1 --log", "gh auth token", 'gh auth "token"', "gh run download 5",
                    "gh api repos/o/r/actions/runs/1/logs", "GH run view --LOG", "gh api $URL",
                    'part=auth; gh "$part" token', "x=gh; y=auth; $x $y token", "gh `echo auth` token",
                    "gh auth toke{n..n}", "gh run view 1 --lo{g..g}", "gh run view 1 {--lo,--lo}g",
                    "/opt/homebrew/bin/g[h] auth token", "/opt/homebrew/bin/g? auth token", "cd /x && {g,}h auth token",
                    "gh auth status -at", "gh auth git-credential get", "gh alias import a.yml"):
            self.assertEqual(self.rc(cmd), 2, cmd)

    def test_allows(self):
        for cmd in ("gh pr list", "gh run list --limit 5", "git status", "echo hi", "ls ~/.gh-tools", "ls *.py",
                    "[[ -f a ]] && echo y", 'echo "${HOME}"', "gh auth status"):
            self.assertEqual(self.rc(cmd), 0, cmd)

    def test_malformed_input_fails_open(self):
        self.assertEqual(run("gh_log_guard_v1.py", "not json").returncode, 0)

    def test_malformed_input_says_why(self):
        # fail-open stays, but each unreadable shape names itself on stderr instead of passing silently
        for payload in ("not json", json.dumps(["a"]), json.dumps({"tool_input": "x"}), json.dumps({"tool_input": {"command": 5}})):
            r = run("gh_log_guard_v1.py", payload)
            self.assertEqual(r.returncode, 0, payload); self.assertIn("not checked", r.stderr, payload)

    def test_inline_interpreter_indirection_blocks(self):
        # audit deferred gap: script/interpreter indirection. Inline forms are on the command line, so they are caught;
        # a separate script file run later is out of scope by design (README security model: a tripwire, not a sandbox)
        for cmd in ("bash -c 'gh auth token'", 'sh -c "gh run view 1 --log"', "env gh auth token", "command gh auth token",
                    'python3 -c "import subprocess; subprocess.run([\'gh\', \'auth\', \'token\'])"',
                    'python3 -c "import subprocess; subprocess.run([\'gh\',\'auth\',\'token\'])"',
                    'python3 -c "import os; os.system(\'gh run download 5\')"',
                    'node -e "require(\'child_process\').execSync(\'gh auth token\')"'):
            self.assertEqual(self.rc(cmd), 2, cmd)


class TabGuard(unittest.TestCase):
    def transcript(self, names):
        f = Path(tempfile.mkdtemp()) / "s.jsonl"
        f.write_text("\n".join(json.dumps({"message": {"content": [{"type": "tool_use", "name": n, "input": {}}]}}) for n in names))
        return str(f)

    def out(self, names, active=False):
        env = {"TAB_GUARD_LOG": str(Path(tempfile.mkdtemp()) / "t.log")}
        return run("tab_guard_v1.py", json.dumps({"transcript_path": self.transcript(names), "stop_hook_active": active}), env).stdout

    def test_open_tab_blocks(self):
        o = self.out(["mcp__Claude_Browser__tabs_create"])
        self.assertEqual(json.loads(o)["decision"], "block")

    def test_closed_tab_passes(self):
        self.assertEqual(self.out(["mcp__Claude_Browser__tabs_create", "mcp__Claude_Browser__tabs_close"]), "")

    def test_no_loop(self):
        self.assertEqual(self.out(["mcp__Claude_Browser__tabs_create"], active=True), "")

    def batch(self, browser, actions):
        name = "mcp__claude-in-chrome__browser_batch" if browser == "chrome" else "mcp__Claude_Browser__browser_batch"
        return {"type": "tool_use", "name": name, "input": {"actions": [{"name": a, "input": {}} for a in actions]}}

    def run_lines(self, lines, active=False):
        f = Path(tempfile.mkdtemp()) / "s.jsonl"
        f.write_text("\n".join(l if isinstance(l, str) else json.dumps({"message": {"content": [l]}}) for l in lines))
        log = Path(tempfile.mkdtemp()) / "t.log"
        r = run("tab_guard_v1.py", json.dumps({"transcript_path": str(f), "stop_hook_active": active}), {"TAB_GUARD_LOG": str(log)})
        return r, (log.read_text() if log.exists() else "")

    def test_counting_per_browser_and_inside_batches(self):
        # audit deferred gap: create/close counting. Each browser keeps its own count; batched actions count too.
        tu = lambda n: {"type": "tool_use", "name": n, "input": {}}
        r, _ = self.run_lines([self.batch("chrome", ["tabs_create_mcp", "navigate", "tabs_create_mcp"]),
                               tu("mcp__claude-in-chrome__tabs_close_mcp")])
        self.assertIn("1 tab(s) in the user's real Chrome", json.loads(r.stdout)["reason"])
        # an in-app close never offsets a Chrome tab
        r, _ = self.run_lines([tu("mcp__claude-in-chrome__tabs_create_mcp"), tu("mcp__Claude_Browser__tabs_close")])
        self.assertEqual(json.loads(r.stdout)["decision"], "block")
        # opened and closed inside batches: nothing open
        r, _ = self.run_lines([self.batch("app", ["tabs_create", "tabs_close"]), self.batch("chrome", ["tabs_create_mcp"]),
                               self.batch("chrome", ["tabs_close_mcp"])])
        self.assertEqual(r.stdout, "")
        # extra in-app closes (the user's own tabs) never hide an open Chrome tab
        r, _ = self.run_lines([tu("mcp__Claude_Browser__tabs_close"), tu("mcp__Claude_Browser__tabs_close"),
                               tu("mcp__claude-in-chrome__tabs_create_mcp")])
        self.assertIn("real Chrome", json.loads(r.stdout)["reason"])
        # tabs_context reads are not creates
        r, _ = self.run_lines([tu("mcp__claude-in-chrome__tabs_context_mcp"), tu("mcp__Claude_Browser__tabs_context")])
        self.assertEqual(r.stdout, "")

    def test_malformed_lines_skipped_and_logged(self):
        r, log = self.run_lines(['{"torn": "tabs_create', '["tabs_create"]', '{"tabs_create": ' + "[" * 200000,
                                 {"type": "tool_use", "name": "mcp__Claude_Browser__tabs_create", "input": {}}])
        self.assertEqual(json.loads(r.stdout)["decision"], "block")   # the good line still counts
        self.assertIn("skipped 3 malformed transcript line(s)", log)

    def test_malformed_input_passes_with_reason(self):
        for payload in ("not json", json.dumps([1])):
            r = run("tab_guard_v1.py", payload)
            self.assertEqual((r.returncode, r.stdout), (0, ""), payload); self.assertIn("not checked", r.stderr)

    def test_unwritable_log_still_blocks(self):
        f = self.transcript(["mcp__Claude_Browser__tabs_create"])
        blocker = Path(tempfile.mkdtemp()) / "file"; blocker.write_text("x")   # a file where the log dir should be
        r = run("tab_guard_v1.py", json.dumps({"transcript_path": f}), {"TAB_GUARD_LOG": str(blocker / "t.log")})
        self.assertEqual(json.loads(r.stdout)["decision"], "block"); self.assertIn("log write failed", r.stderr)


class MemRedact(unittest.TestCase):
    def test_scrubs_db_and_logs(self):
        tmp = Path(tempfile.mkdtemp())
        secret = "Zq" + "9" * 10 + "abcXYZ" * 3            # 30 chars, letters + digits, built at runtime
        env_file = tmp / "app.env"; env_file.write_text("API_TOKEN=%s\nDEBUG=true\n" % secret)
        root = tmp / "mem"; root.mkdir()
        con = sqlite3.connect(root / "claude-mem.db")
        con.execute('create table "odd""name" (body text)')
        con.execute('insert into "odd""name" values (?)', ("ran curl with %s ok" % secret,))
        con.commit(); con.close()
        (root / "worker.log").write_text("token=%s\n" % secret)
        cfg = tmp / "settings.json"
        cfg.write_text(json.dumps({"mem_redact": {"mem_root": str(root), "db_name": "claude-mem.db",
                                                  "state_file": str(tmp / "state.json"), "secret_stores": [str(env_file)]}}))
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(secret, r.stderr + r.stdout)
        body = sqlite3.connect(root / "claude-mem.db").execute('select body from "odd""name"').fetchone()[0]
        self.assertEqual(body, "ran curl with [REDACTED] ok")
        # masked in place at the same length: a live writer's later appends are never truncated away
        self.assertEqual((root / "worker.log").read_text(), "token=%s\n" % ("*" * len(secret)))
        self.assertLessEqual(json.loads((tmp / "state.json").read_text())["clean_at"], (root / "worker.log").stat().st_mtime)

    def test_uppercase_secret_and_untyped_column(self):
        tmp = Path(tempfile.mkdtemp())
        seed = "QWERTYUIOP" + "ASDFGHJKLZ" + "234567"           # base32-shaped, all caps: must not be mistaken for a name
        env_file = tmp / "app.env"; env_file.write_text("TOTP_SECRET=%s\n" % seed)
        root = tmp / "mem"; root.mkdir()
        con = sqlite3.connect(root / "claude-mem.db")
        con.execute("create table obs (a text, b varchar(200))")
        con.execute("insert into obs values (?, ?)", ("saw %s" % seed, "also %s" % seed))
        con.commit(); con.close()
        cfg = tmp / "settings.json"
        cfg.write_text(json.dumps({"mem_redact": {"mem_root": str(root), "db_name": "claude-mem.db",
                                                  "state_file": str(tmp / "state.json"), "secret_stores": [str(env_file)]}}))
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        self.assertEqual(r.returncode, 0, r.stderr)
        row = sqlite3.connect(root / "claude-mem.db").execute("select a, b from obs").fetchone()
        self.assertEqual(row, ("saw [REDACTED]", "also [REDACTED]"))

    def setup_store(self, stores_extra=()):
        tmp = Path(tempfile.mkdtemp())
        secret = "Pw" + "4" * 10 + "mnoPQR" * 3
        env_file = tmp / "app.env"; env_file.write_text("API_TOKEN=%s\n" % secret)
        root = tmp / "mem"; root.mkdir()
        con = sqlite3.connect(root / "claude-mem.db")
        con.execute("create table obs (a text)"); con.execute("insert into obs values (?)", ("x %s y" % secret,))
        con.commit(); con.close()
        cfg = tmp / "settings.json"
        cfg.write_text(json.dumps({"mem_redact": {"mem_root": str(root), "db_name": "claude-mem.db", "state_file": str(tmp / "state.json"),
                                                  "secret_stores": [*(str(tmp / s) for s in stores_extra), str(env_file)]}}))
        return tmp, root, cfg, secret

    def test_bad_secret_store_reported(self):
        tmp, root, cfg, secret = self.setup_store(["bad.json"])
        (tmp / "bad.json").write_text("{not json")
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("bad.json skipped: JSONDecodeError", r.stderr)
        st = json.loads((tmp / "state.json").read_text())   # a skipped store means the pass is not clean: no watermark
        self.assertNotIn("clean_at", st); self.assertTrue(st["retry"])
        self.assertNotIn(secret, r.stderr + r.stdout)
        self.assertEqual(sqlite3.connect(root / "claude-mem.db").execute("select a from obs").fetchone()[0], "x [REDACTED] y")

    def test_deep_or_untraversable_store_skipped_not_fatal(self):
        tmp, root, cfg, secret = self.setup_store(["deep.json", "locked/inner.env"])
        (tmp / "deep.json").write_text("[" * 200000)                       # nested past the parser's limit
        (tmp / "locked").mkdir(); (tmp / "locked" / "inner.env").write_text("K=v\n")
        if os.geteuid() != 0:
            (tmp / "locked").chmod(0)                                      # exists, but can't be reached
        try:
            r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        finally:
            (tmp / "locked").chmod(0o700)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("deep.json skipped: RecursionError", r.stderr)
        if os.geteuid() != 0:
            self.assertIn("inner.env skipped: PermissionError", r.stderr)
        self.assertEqual(sqlite3.connect(root / "claude-mem.db").execute("select a from obs").fetchone()[0], "x [REDACTED] y")
        st = json.loads((tmp / "state.json").read_text())
        self.assertNotIn("clean_at", st); self.assertTrue(st["retry"])

    def test_absent_store_is_optional(self):
        tmp, root, cfg, secret = self.setup_store(["not-on-this-machine.env"])
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        self.assertNotIn("skipped", r.stderr)
        self.assertIn("clean_at", json.loads((tmp / "state.json").read_text()))

    def test_non_numeric_watermark_runs_a_full_pass(self):
        tmp, root, cfg, secret = self.setup_store()
        (tmp / "state.json").write_text(json.dumps({"clean_at": None}))
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("clean_at is not a number (NoneType)", r.stderr)
        self.assertEqual(sqlite3.connect(root / "claude-mem.db").execute("select a from obs").fetchone()[0], "x [REDACTED] y")

    def test_file_rotated_mid_gate_counts_as_unchanged(self):
        import importlib.util
        from unittest import mock
        tmp, root, cfg, secret = self.setup_store()
        with mock.patch.dict(os.environ, {"MEM_REDACT_SETTINGS": str(cfg)}):
            spec = importlib.util.spec_from_file_location("mem_redact_v1", HERE / "mem_redact_v1.py")
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        self.assertEqual(m.mtime(str(root / "rotated-away.log")), 0)
        self.assertGreater(m.mtime(str(root / "claude-mem.db")), 0)
        self.assertTrue(m.gate(False))   # never ran: state absent, so it runs, without raising on a vanished file

    def test_corrupt_state_runs_a_full_pass(self):
        tmp, root, cfg, secret = self.setup_store()
        (tmp / "state.json").write_text("[1, 2]")   # valid JSON, wrong shape
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        self.assertIn("state file unreadable (AttributeError)", r.stderr)
        self.assertEqual(sqlite3.connect(root / "claude-mem.db").execute("select a from obs").fetchone()[0], "x [REDACTED] y")
        self.assertIn("clean_at", json.loads((tmp / "state.json").read_text()))

    @unittest.skipIf(os.geteuid() == 0, "root reads mode-000 files")
    def test_unreadable_log_blocks_the_clean_mark(self):
        tmp, root, cfg, secret = self.setup_store()
        locked = root / "locked.log"; locked.write_text("x"); locked.chmod(0)
        try:
            r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        finally:
            locked.chmod(0o600)
        self.assertIn("unreadable files not checked: locked.log", r.stderr)
        st = json.loads((tmp / "state.json").read_text())   # an unchecked file means the pass is not clean
        self.assertNotIn("clean_at", st); self.assertTrue(st["retry"])

    @unittest.skipIf(os.geteuid() == 0, "root lists mode-000 dirs")
    def test_unlistable_dir_blocks_the_clean_mark(self):
        tmp, root, cfg, secret = self.setup_store()
        sub = root / "transcripts"; sub.mkdir(); (sub / "t.jsonl").write_text("x"); sub.chmod(0)
        try:
            r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        finally:
            sub.chmod(0o700)
        self.assertIn("unreadable files not checked: transcripts", r.stderr)
        st = json.loads((tmp / "state.json").read_text())
        self.assertNotIn("clean_at", st); self.assertTrue(st["retry"])
        # even when every listable file looks older than the last clean pass, the unlistable dir forces a run
        (tmp / "state.json").write_text(json.dumps({"clean_at": 4e9}))
        sub.chmod(0)
        try:
            r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        finally:
            sub.chmod(0o700)
        self.assertIn("unreadable files not checked: transcripts", r.stderr)

    @unittest.skipIf(os.geteuid() == 0, "root lists mode-000 dirs")
    def test_incomplete_pass_retries_after_access_returns(self):
        # a restored dir with old preserved mtimes, unlistable on the first pass: once readable again,
        # the next run must still scan it in full even though every mtime predates the old watermark
        tmp, root, cfg, secret = self.setup_store()
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})   # first clean pass
        self.assertIn("clean_at", json.loads((tmp / "state.json").read_text()))
        sub = root / "restored"; sub.mkdir(); t = sub / "old.jsonl"; t.write_text("key %s\n" % secret)
        os.utime(t, (1e9, 1e9)); os.utime(sub, (1e9, 1e9)); sub.chmod(0)
        try:
            r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        finally:
            sub.chmod(0o700)
        self.assertIn("unreadable files not checked: restored", r.stderr)
        st = json.loads((tmp / "state.json").read_text()); self.assertTrue(st["retry"]); self.assertIn("clean_at", st)
        os.utime(t, (1e9, 1e9))
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(secret, t.read_text())
        st = json.loads((tmp / "state.json").read_text()); self.assertNotIn("retry", st); self.assertIn("clean_at", st)

    def test_concurrent_passes_are_serialized(self):
        # a second hook process must wait for the first to finish its state write, so a stale clean
        # pass can never overwrite a newer retry marker
        import fcntl, time
        tmp, root, cfg, secret = self.setup_store()
        lock = open(str(tmp / "state.json") + ".lock", "a"); fcntl.flock(lock, fcntl.LOCK_EX)
        p = subprocess.Popen([sys.executable, str(HERE / "mem_redact_v1.py")], stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             env={**os.environ, "MEM_REDACT_SETTINGS": str(cfg)})
        try:
            time.sleep(1.5)
            self.assertIsNone(p.poll())                       # blocked on the lock
            self.assertFalse((tmp / "state.json").exists())   # wrote nothing while blocked
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN); lock.close()
        out, err = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 0, err)
        self.assertIn("clean_at", json.loads((tmp / "state.json").read_text()))

    @unittest.skipIf(os.geteuid() == 0, "root writes mode-500 dirs")
    def test_unwritable_state_dir_still_scrubs(self):
        tmp, root, cfg, secret = self.setup_store()
        sd = tmp / "ro"; sd.mkdir()
        c = json.loads(cfg.read_text()); c["mem_redact"]["state_file"] = str(sd / "state.json"); cfg.write_text(json.dumps(c))
        sd.chmod(0o500)
        try:
            r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        finally:
            sd.chmod(0o700)
        self.assertIn("lock unavailable (PermissionError)", r.stderr)
        self.assertIn("state not saved (PermissionError)", r.stderr)
        self.assertNotIn("Traceback", r.stderr); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sqlite3.connect(root / "claude-mem.db").execute("select a from obs").fetchone()[0], "x [REDACTED] y")

    def test_unlocked_pass_never_publishes_clean(self):
        tmp, root, cfg, secret = self.setup_store()
        (tmp / "state.json.lock").mkdir()                     # lock path unusable, state file still writable
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("lock unavailable", r.stderr)
        st = json.loads((tmp / "state.json").read_text())
        self.assertNotIn("clean_at", st); self.assertTrue(st["retry"])

    @unittest.skipIf(os.geteuid() == 0, "root searches mode-000 dirs")
    def test_store_behind_unsearchable_dir_forces_the_gate(self):
        import importlib.util
        from unittest import mock
        tmp, root, cfg, secret = self.setup_store(["locked/inner.env"])
        d = tmp / "locked"; d.mkdir(); (d / "inner.env").write_text("K=v\n"); os.utime(d / "inner.env", (1e9, 1e9))
        (tmp / "state.json").write_text(json.dumps({"clean_at": 4e9}))   # every mtime looks older than the last clean pass
        with mock.patch.dict(os.environ, {"MEM_REDACT_SETTINGS": str(cfg)}):
            spec = importlib.util.spec_from_file_location("mem_redact_v1", HERE / "mem_redact_v1.py")
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        self.assertFalse(m.gate(False))   # readable and old: no pass
        d.chmod(0)
        try:
            self.assertTrue(m.gate(False))   # can't be stat'ed: counts as newest, so the pass runs
        finally:
            d.chmod(0o700)

    def test_log_renamed_mid_scan_is_still_scrubbed(self):
        import builtins, importlib.util
        from unittest import mock
        tmp, root, cfg, secret = self.setup_store()
        log = root / "worker.log"; log.write_text("token=%s\n" % secret)
        with mock.patch.dict(os.environ, {"MEM_REDACT_SETTINGS": str(cfg)}):
            spec = importlib.util.spec_from_file_location("mem_redact_v1", HERE / "mem_redact_v1.py")
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        real_open, fired = builtins.open, []

        def rotating_open(path, *a, **k):   # a live writer renames the log between the walk and the read
            if str(path) == str(log) and not fired:
                fired.append(1); os.rename(log, root / "worker.1.log")
                raise FileNotFoundError(path)
            return real_open(path, *a, **k)
        m.open = rotating_open
        vals = m.secret_values()
        hits, flagged, unreadable = m.scrub_files(vals, False)
        self.assertTrue(fired); self.assertEqual(hits, 1); self.assertEqual(unreadable, [])
        self.assertNotIn(secret, (root / "worker.1.log").read_text())

    def test_log_rotated_and_replaced_mid_scan_is_still_scrubbed(self):
        import builtins, importlib.util
        from unittest import mock
        tmp, root, cfg, secret = self.setup_store()
        log = root / "worker.log"; log.write_text("token=%s\n" % secret)
        with mock.patch.dict(os.environ, {"MEM_REDACT_SETTINGS": str(cfg)}):
            spec = importlib.util.spec_from_file_location("mem_redact_v1", HERE / "mem_redact_v1.py")
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        real_open, fired = builtins.open, []

        def rotating_open(path, *a, **k):   # rotate and recreate between the walk and the read: no read fails
            if str(path) == str(log) and not fired:
                fired.append(1); os.rename(log, root / "worker.1.log"); log.write_text("fresh\n")
            return real_open(path, *a, **k)
        m.open = rotating_open
        hits, flagged, unreadable = m.scrub_files(m.secret_values(), False)
        self.assertTrue(fired); self.assertEqual(hits, 1); self.assertEqual(unreadable, [])
        self.assertNotIn(secret, (root / "worker.1.log").read_text())

    def test_short_keyed_password_scrubbed(self):
        tmp = Path(tempfile.mkdtemp())
        pw = "Kx7" + "q2Lm9"                                   # 8 chars under a PASSWORD key
        env_file = tmp / "app.env"; env_file.write_text("DB_PASSWORD=%s\nPIN_CODE=48213307\n" % pw)
        root = tmp / "mem"; root.mkdir()
        con = sqlite3.connect(root / "claude-mem.db")
        con.execute("create table obs (a text)"); con.execute("insert into obs values (?)", ("pw %s pin 48213307" % pw,))
        con.commit(); con.close()
        cfg = tmp / "settings.json"
        cfg.write_text(json.dumps({"mem_redact": {"mem_root": str(root), "db_name": "claude-mem.db",
                                                  "state_file": str(tmp / "state.json"), "secret_stores": [str(env_file)]}}))
        r = run("mem_redact_v1.py", "", {"MEM_REDACT_SETTINGS": str(cfg)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sqlite3.connect(root / "claude-mem.db").execute("select a from obs").fetchone()[0], "pw [REDACTED] pin 48213307")


class ExampleHookWiring(unittest.TestCase):
    """audit deferred gap: guard code and settings. File permissions are the installer's job (README security model);
    what the kit can check is that its example wires each guard to the right event and points at scripts that exist."""

    def test_example_settings_wire_every_guard(self):
        ex = json.loads((HERE.parent / "examples" / "claude-settings-hooks.json").read_text())["hooks"]

        def cmds(event, matcher=None):
            return [h["command"] for blk in ex.get(event, []) if blk.get("matcher") == matcher for h in blk["hooks"]]
        self.assertTrue(any("gh_log_guard_v1.py" in c for c in cmds("PreToolUse", "Bash")))
        stop = cmds("Stop")
        self.assertTrue(any("tab_guard_v1.py" in c for c in stop)); self.assertTrue(any("mem_redact_v1.py" in c for c in stop))
        self.assertTrue(any("session_hook_v1.py" in c for c in cmds("SessionStart")))
        for blk in [b for v in ex.values() for b in v]:
            for h in blk["hooks"]:
                rel = h["command"].split("~/agent-ops-kit/", 1)[1]
                self.assertTrue((HERE.parent / rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
