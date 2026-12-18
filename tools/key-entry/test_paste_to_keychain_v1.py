import os, subprocess, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paste_to_keychain_v1 as P


class T(unittest.TestCase):
    def test_names(self):
        self.assertTrue(P.valid_name("agent-ops-openrouter"))
        for bad in ("", "a b", "a;rm", "x\"y", "a" * 129, "-s$(id)", "-U"):
            self.assertFalse(P.valid_name(bad), bad)

    def test_prompt_cannot_break_out_of_applescript(self):
        s = P.dialog_script('evil" & do shell script "id', 't')
        self.assertIn('\\"', s)
        self.assertNotIn('evil" &', s)

    def test_clean_value(self):
        self.assertEqual(P.clean_value(" abc\n"), "abc")
        for bad in ("", "  ", 'a"b', "a'b", "a\\b"):
            self.assertIsNone(P.clean_value(bad))

    def test_control_chars_refused(self):
        self.assertIsNone(P.clean_value("abc\x00def"))
        self.assertIsNone(P.clean_value("abc\x7fdef"))

    def test_bad_name_refused_before_any_dialog(self):
        self.assertEqual(P.main(["bad name"]), 2)


    # --- audit deferred gap: `-U` replaces an existing item of an agent-chosen service ---

    def run_main(self, argv, dialog_out="Zx81" + "valueQ9w", dialog_rc=0):
        calls = []

        def fake_run(cmd, **kw):
            calls.append((cmd, kw.get("input")))
            out = dialog_out if cmd[0].endswith("osascript") else ""
            return subprocess.CompletedProcess(cmd, dialog_rc if cmd[0].endswith("osascript") else 0, out, "")
        with mock.patch.object(P.subprocess, "run", fake_run), mock.patch.object(P.sys, "platform", "darwin"), \
                mock.patch("builtins.print"):
            rc = P.main(argv)
        return rc, calls

    def test_replace_targets_only_the_named_service_and_value_stays_off_argv(self):
        value = "Zx81" + "valueQ9w"
        rc, calls = self.run_main(["agent-ops-demo", "acct1"], dialog_out=value + "\n")
        self.assertEqual(rc, 0)
        (dlg, _), (sec, stdin) = calls
        self.assertIn("agent-ops-demo", dlg[-1])              # the human sees which service the paste replaces
        self.assertEqual(sec, ["/usr/bin/security", "-i"])     # the value never reaches any argv
        self.assertTrue(all(value not in " ".join(c) for c, _ in calls))
        self.assertEqual(stdin, 'add-generic-password -U -s agent-ops-demo -a acct1 -w "%s"\n' % value)

    def test_flag_shaped_or_odd_service_refused_before_any_dialog(self):
        for bad in (["--", "-U"], ["--", "-s"], ["svc", "--", "-a"], ["svc name"], ["svc;id"]):
            rc, calls = self.run_main(bad)
            self.assertEqual((rc, calls), (2, []), bad)

    def test_cancel_or_skip_changes_nothing(self):
        rc, calls = self.run_main(["agent-ops-demo"], dialog_rc=1)
        self.assertEqual(rc, 1); self.assertEqual(len(calls), 1)     # no security call after a cancel
        rc, calls = self.run_main(["agent-ops-demo"], dialog_out="\n")
        self.assertEqual(rc, 1); self.assertEqual(len(calls), 1)     # Skip returns "": nothing replaced

if __name__ == "__main__":
    unittest.main()
