"""Tests for scripts/check_summary.py, run by `mise run lint`.

Each test feeds the script a log in the shape of Ansible's default callback
and checks the job summary and exit status that a reader of the run sees.
Run them with `python -m unittest discover -s scripts/tests`.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile
import textwrap
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "check_summary.py"

RECAP_CLEAN = """\
PLAY RECAP *********************************************************************
pve01                      : ok=12   changed=0    unreachable=0    failed=0    skipped=3    rescued=0    ignored=0
pve02                      : ok=12   changed=0    unreachable=0    failed=0    skipped=3    rescued=0    ignored=0
"""


def run(log: str, exit_code: int | str = 0, *args: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "check.log"
        path.write_text(textwrap.dedent(log))
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--exit-code", str(exit_code), *args, str(path)],
            capture_output=True,
            text=True,
            check=False,
        )


class CleanCheckTests(unittest.TestCase):
    def test_clean_check_passes_and_says_no_drift(self):
        result = run("PLAY [Baseline] ***\n\n" + RECAP_CLEAN)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No Drift", result.stdout)
        self.assertIn("pve01", result.stdout)
        self.assertIn("pve02", result.stdout)


DRIFT_LOG = """\
PLAY [Baseline] ****************************************************************

TASK [Gathering Facts] *********************************************************
ok: [pve01]
ok: [pve02]

TASK [chrony : Write the chrony configuration] *********************************
--- before: /etc/chrony/chrony.conf
+++ after: /etc/chrony/chrony.conf
@@ -1 +1 @@
-server old.example.org iburst
+server pool.example.org iburst
changed: [pve02]
ok: [pve01]

TASK [ssh : Write the authorized keys] *****************************************
changed: [pve02] => (item=root)

RUNNING HANDLER [ssh : Restart sshd] *******************************************
changed: [pve02]

PLAY RECAP *********************************************************************
pve01                      : ok=3    changed=0    unreachable=0    failed=0    skipped=0    rescued=0    ignored=0
pve02                      : ok=4    changed=3    unreachable=0    failed=0    skipped=0    rescued=0    ignored=0
"""


class DriftTests(unittest.TestCase):
    def test_changed_host_fails_and_names_its_tasks(self):
        result = run(DRIFT_LOG)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Drift on pve02: 3 tasks changed", result.stdout)
        self.assertIn("chrony : Write the chrony configuration", result.stdout)
        self.assertIn("ssh : Write the authorized keys", result.stdout)
        self.assertIn("ssh : Restart sshd", result.stdout)
        self.assertNotIn("Drift on pve01", result.stdout)

    def test_summary_leaves_the_diff_in_the_log(self):
        result = run(DRIFT_LOG)
        self.assertNotIn("example.org", result.stdout)
        self.assertNotIn("item=root", result.stdout)


UNREACHABLE_LOG = """\
PLAY [Preflight] ***************************************************************

TASK [preflight : Read the Cluster status] *************************************
fatal: [pve01]: UNREACHABLE! => changed=false
  msg: 'Failed to connect to the host via ssh: ssh: connect to host 192.168.1.214 port 22: No route to host'
  unreachable: true
ok: [pve02]

PLAY RECAP *********************************************************************
pve01                      : ok=0    changed=0    unreachable=1    failed=0    skipped=0    rescued=0    ignored=0
pve02                      : ok=1    changed=0    unreachable=0    failed=0    skipped=0    rescued=0    ignored=0
"""

FAILED_LOG = """\
PLAY [ZFS] *********************************************************************

TASK [zfs : Read the spare disks] **********************************************
fatal: [pve02]: FAILED! => changed=false
  msg: optional check that may fail
...ignoring

TASK [zfs : Create the pool] ***************************************************
changed: [pve02]
fatal: [pve01]: FAILED! => changed=false
  msg: 'no spare disk on pve01: secret detail'

PLAY RECAP *********************************************************************
pve01                      : ok=2    changed=0    unreachable=0    failed=1    skipped=0    rescued=0    ignored=0
pve02                      : ok=3    changed=1    unreachable=0    failed=0    skipped=0    rescued=0    ignored=1
"""


class FailedCheckTests(unittest.TestCase):
    def test_unreachable_host_fails_and_says_unreachable(self):
        result = run(UNREACHABLE_LOG, 4)
        self.assertEqual(result.returncode, 1)
        self.assertIn("check failed on pve01: unreachable", result.stdout)
        self.assertNotIn("No route", result.stdout)
        self.assertNotIn("Drift on", result.stdout)

    def test_failed_task_names_the_task_and_not_its_message(self):
        result = run(FAILED_LOG, 2)
        self.assertEqual(result.returncode, 1)
        self.assertIn("check failed on pve01: task failed", result.stdout)
        self.assertIn("zfs : Create the pool", result.stdout)
        self.assertNotIn("secret detail", result.stdout)

    def test_ignored_failure_is_not_a_failed_check(self):
        result = run(FAILED_LOG, 2)
        self.assertNotIn("check failed on pve02", result.stdout)
        self.assertNotIn("Read the spare disks", result.stdout)
        self.assertIn("Drift on pve02: 1 task changed", result.stdout)

    def test_failed_loop_item_names_the_task(self):
        # ansible-core 2.22 prints only "failed: [host] (item=...)" for a loop.
        log = """\
        TASK [zfs : Create the datasets] ***********************************************
        failed: [pve01] (item=tank/vm) =>
            ansible_loop_var: item
            msg: secret detail
        failed: [pve01] (item=tank/ct) =>
            msg: secret detail

        TASK [zfs : Read optional state] ***********************************************
        failed: [pve01] (item=a) =>
            msg: ignored
        ...ignoring

        PLAY RECAP *********************************************************************
        pve01                      : ok=1    changed=0    unreachable=0    failed=1    skipped=0    rescued=0    ignored=1
        """
        result = run(log, 2)
        self.assertEqual(result.returncode, 1)
        self.assertIn("check failed on pve01: task failed", result.stdout)
        self.assertEqual(result.stdout.count("zfs : Create the datasets"), 1)
        self.assertNotIn("Read optional state", result.stdout)
        self.assertNotIn("secret detail", result.stdout)

    def test_failure_says_later_nodes_may_be_unchecked(self):
        result = run(FAILED_LOG, 2)
        self.assertIn("serial: 1", result.stdout)


class NoResultTests(unittest.TestCase):
    def test_log_without_a_recap_fails_and_gives_the_exit_code(self):
        log = "ERROR! the playbook: ansible/site.yml could not be found\n"
        result = run(log, 1)
        self.assertEqual(result.returncode, 1)
        self.assertIn("check failed: the playbook ended before its recap (exit code 1)", result.stdout)
        self.assertNotIn("could not be found", result.stdout)

    def test_check_that_did_not_finish_fails(self):
        result = run("PLAY [Baseline] ***\n", "")
        self.assertEqual(result.returncode, 1)
        self.assertIn("check failed: the check did not run to the end", result.stdout)

    def test_missing_log_fails_without_a_traceback(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--exit-code", "", "/nonexistent/check.log"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("check failed: the check did not run to the end", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_nonzero_exit_with_a_clean_recap_fails(self):
        result = run(RECAP_CLEAN, 2)
        self.assertEqual(result.returncode, 1)
        self.assertIn("check failed: ansible-playbook exited with code 2", result.stdout)
        self.assertNotIn("No Drift", result.stdout)


if __name__ == "__main__":
    unittest.main()
