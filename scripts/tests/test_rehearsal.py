"""Tests for the Rehearsal build script and workflow, run by `mise run lint`.

They cover what a Rehearsal can't show cheaply: the throwaway inventory and the
`changed=0` check of `scripts/rehearsal/rehearsal.sh`, and the gate shape of
`rehearsal.yml`. They never boot a VM. The Rehearsal itself is the test of the
build. Run them with `python -m unittest discover -s scripts/tests`.
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import tempfile
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "rehearsal" / "rehearsal.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "rehearsal.yml"


def rehearsal(*args: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env={**os.environ, **env},
        check=False,
    )


class ThrowawayInventory(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = pathlib.Path(self.tmp.name)
        result = rehearsal("inventory", REHEARSAL_DIR=str(self.work))
        self.assertEqual(result.returncode, 0, result.stderr)
        listed = subprocess.run(
            ["ansible-inventory", "-i", str(self.work / "inventory"), "--list"],
            capture_output=True,
            text=True,
            check=True,
            cwd=ROOT / "ansible",
        )
        self.inventory = json.loads(listed.stdout)
        self.hostvars = self.inventory["_meta"]["hostvars"]

    def test_has_the_groups_of_the_node_and_qdevice_inventories(self) -> None:
        self.assertEqual(sorted(self.inventory["nodes"]["hosts"]), ["pve01", "pve02"])
        self.assertEqual(self.inventory["seed"]["hosts"], ["pve01"])
        self.assertEqual(self.inventory["qdevice"]["hosts"], ["qdevice01"])
        self.assertIn("seed", self.inventory["nodes"]["children"])

    def test_points_every_host_at_the_bridge(self) -> None:
        addresses = {host: v["ansible_host"] for host, v in self.hostvars.items()}
        self.assertEqual(
            addresses,
            {"pve01": "10.99.0.11", "pve02": "10.99.0.12", "qdevice01": "10.99.0.13"},
        )

    def test_loads_the_real_group_vars(self) -> None:
        # From ansible/inventory/group_vars, not from the throwaway inventory.
        self.assertEqual(self.hostvars["pve01"]["ansible_user"], "root")
        self.assertEqual(self.hostvars["pve02"]["hostname_domain"], "canady.cloud")
        self.assertIn("preflight_seed_node", self.hostvars["pve01"])

    def test_gives_each_nested_host_a_mirror_of_two_virtio_disks(self) -> None:
        for host in ("pve01", "pve02"):
            with self.subTest(host=host):
                self.assertEqual(self.hostvars[host]["zfs_layout"], "mirror")
                self.assertEqual(
                    self.hostvars[host]["zfs_disks"],
                    ["/dev/disk/by-id/virtio-zfs0", "/dev/disk/by-id/virtio-zfs1"],
                )

    def test_never_reads_the_proxmox_api_inventory(self) -> None:
        self.assertNotIn("runner", self.inventory)


class IdempotenceCheck(unittest.TestCase):
    RECAP = """
PLAY RECAP *********************************************************************
pve01                      : ok=80   changed={a}    unreachable=0    failed=0    skipped=20   rescued=0    ignored=0
pve02                      : ok=78   changed={b}    unreachable=0    failed=0    skipped=22   rescued=0    ignored=0
qdevice01                  : ok=9    changed=0    unreachable=0    failed=0    skipped=1    rescued=0    ignored=0
"""

    def check(self, text: str) -> subprocess.CompletedProcess[str]:
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as log:
            log.write(text)
        self.addCleanup(os.unlink, log.name)
        return rehearsal("assert-idempotent", log.name)

    def test_passes_when_every_host_reports_changed_0(self) -> None:
        result = self.check(self.RECAP.format(a=0, b=0))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_fails_and_names_the_host_that_changed(self) -> None:
        result = self.check(self.RECAP.format(a=0, b=2))
        self.assertEqual(result.returncode, 1)
        self.assertIn("pve02", result.stdout)
        self.assertNotIn("pve01 ", result.stdout)

    def test_fails_when_the_log_has_no_recap(self) -> None:
        result = self.check("ERROR! the playbook could not be parsed\n")
        self.assertEqual(result.returncode, 1)


def recap_line(host: str, ok: int = 1, changed: int = 0, unreachable: int = 0, failed: int = 0) -> str:
    return (
        f"{host:<26} : ok={ok:<4} changed={changed:<4} unreachable={unreachable:<4} "
        f"failed={failed:<4} skipped=0    rescued=0    ignored=0   \n"
    )


# The shape of a real site.yml log with the default callback: serial plays
# print their header again for each batch.
BEFORE_JOIN = """
PLAY [Baseline] ****************************************************************

TASK [Gathering Facts] *********************************************************
ok: [pve01]

PLAY [Baseline] ****************************************************************

TASK [Gathering Facts] *********************************************************
ok: [pve02]

PLAY [Reboot] ******************************************************************

TASK [reboot : Reboot the Node] ************************************************
changed: [pve01]

PLAY [Reboot] ******************************************************************

TASK [reboot : Reboot the Node] ************************************************
changed: [pve02]
"""

PVE01_JOIN_BATCH = """
PLAY [Join] ********************************************************************

TASK [Gathering Facts] *********************************************************
ok: [pve01]

TASK [cluster : Create the Cluster on the seed Node] ***************************
changed: [pve01]
"""

PVE02_JOIN_BATCH = """
PLAY [Join] ********************************************************************

TASK [Gathering Facts] *********************************************************
"""

PVE02_UNREACHABLE = """fatal: [pve02]: UNREACHABLE! =>
    changed: false
    msg: 'Task failed: Failed to connect to the host via ssh: ssh: connect to host 10.99.0.12
        port 22: No route to host'
    unreachable: true

NO MORE HOSTS LEFT *************************************************************

PLAY RECAP *********************************************************************
""" + recap_line("pve01", ok=60, changed=30) + recap_line("pve02", ok=40, changed=20, unreachable=1) + "\n"


class Interruption(unittest.TestCase):
    """`rehearsal.sh interrupt` cuts pve02's link when pve01's Join batch ends."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        work = pathlib.Path(self.tmp.name)
        self.log = work / "apply.log"
        self.calls = work / "sudo-calls"
        # A stand-in for sudo that records what it would run.
        stubs = work / "bin"
        stubs.mkdir()
        sudo = stubs / "sudo"
        sudo.write_text(f'#!/bin/sh\necho "$@" >> "{self.calls}"\n')
        sudo.chmod(0o755)
        self.env = {**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}"}
        # The run that the watcher follows.
        self.run = subprocess.Popen(["sleep", "60"])
        self.addCleanup(self.stop, self.run)

    @staticmethod
    def stop(process: subprocess.Popen[str]) -> None:
        process.kill()
        process.wait()
        if process.stdout:
            process.stdout.close()

    def watch(self) -> subprocess.Popen[str]:
        watcher = subprocess.Popen(
            [str(SCRIPT), "interrupt", str(self.log), str(self.run.pid)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=self.env,
        )
        self.addCleanup(self.stop, watcher)
        return watcher

    def write(self, text: str) -> None:
        with self.log.open("a") as log:
            log.write(text)

    def cuts(self) -> list[str]:
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def test_cuts_pve02_only_after_pve01s_join_batch_ends(self) -> None:
        watcher = self.watch()
        self.write(BEFORE_JOIN + PVE01_JOIN_BATCH)
        with self.assertRaises(subprocess.TimeoutExpired):
            watcher.wait(timeout=2)
        self.assertEqual(self.cuts(), [])
        self.write(PVE02_JOIN_BATCH)
        self.assertEqual(watcher.wait(timeout=10), 0, watcher.stdout.read())
        self.assertEqual(self.cuts(), ["ip link set tap-pve02 down"])

    def test_fails_without_a_cut_when_the_run_ends_before_join(self) -> None:
        watcher = self.watch()
        self.write(BEFORE_JOIN + "\nPLAY RECAP ****\n" + recap_line("pve01", failed=1) + recap_line("pve02"))
        self.assertEqual(watcher.wait(timeout=10), 1)
        self.assertEqual(self.cuts(), [])

    def test_fails_without_a_cut_when_the_run_dies_without_a_recap(self) -> None:
        watcher = self.watch()
        self.write(BEFORE_JOIN)
        self.stop(self.run)
        self.assertEqual(watcher.wait(timeout=10), 1)
        self.assertEqual(self.cuts(), [])


class InterruptedRunCheck(unittest.TestCase):
    """`rehearsal.sh assert-interrupted` checks the first, interrupted run."""

    INTERRUPTED = BEFORE_JOIN + PVE01_JOIN_BATCH + PVE02_JOIN_BATCH + PVE02_UNREACHABLE

    # What site.yml prints after Join once stop_on_failure ends the run: the
    # ZFS play gathers facts, the guard fails pve01, and the later plays
    # print their headers with no host left.
    STOPPED_BY_THE_GUARD = """fatal: [pve02]: UNREACHABLE! =>
    changed: false
    unreachable: true

PLAY [ZFS] *********************************************************************

TASK [Gathering Facts] *********************************************************
ok: [pve01]

TASK [stop_on_failure : Validating arguments against arg spec 'main' - Stop the run when an earlier play failed a host] ***
ok: [pve01]

TASK [stop_on_failure : Fail when an earlier play failed a host] ***************
[ERROR]: Task failed: Action failed: An earlier play failed on pve02, so the run stops here.
fatal: [pve01]: FAILED! =>
    assertion: ansible_play_hosts | length == ansible_play_hosts_all | length
    changed: false

NO MORE HOSTS LEFT *************************************************************

PLAY [QDevice] *****************************************************************

TASK [stop_on_failure : Fail when an earlier play failed a host] ***************
fatal: [qdevice01]: FAILED! =>
    changed: false

PLAY [Firewall] ****************************************************************

PLAY [Firewall] ****************************************************************

PLAY RECAP *********************************************************************
""" + recap_line("pve01", ok=61, changed=30, failed=1) + recap_line("pve02", ok=40, changed=20, unreachable=1) + "\n"

    def check(self, text: str, status: int) -> subprocess.CompletedProcess[str]:
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as log:
            log.write(text)
        self.addCleanup(os.unlink, log.name)
        return rehearsal("assert-interrupted", log.name, str(status))

    def test_passes_when_the_run_stops_at_join_with_pve02_unreachable(self) -> None:
        result = self.check(self.INTERRUPTED, 4)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_passes_when_stop_on_failure_ends_the_run_after_join(self) -> None:
        text = BEFORE_JOIN + PVE01_JOIN_BATCH + PVE02_JOIN_BATCH + self.STOPPED_BY_THE_GUARD
        result = self.check(text, 2)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_fails_when_a_task_after_the_guard_runs_on_pve01(self) -> None:
        leak = """
TASK [zfs : Create the pool] ***************************************************
changed: [pve01]

NO MORE HOSTS LEFT"""
        text = BEFORE_JOIN + PVE01_JOIN_BATCH + PVE02_JOIN_BATCH + self.STOPPED_BY_THE_GUARD
        result = self.check(text.replace("\nNO MORE HOSTS LEFT", leak, 1), 2)
        self.assertEqual(result.returncode, 1)
        self.assertIn("zfs : Create the pool", result.stdout)

    def test_fails_when_the_run_does_not_stop(self) -> None:
        result = self.check(self.INTERRUPTED, 0)
        self.assertEqual(result.returncode, 1)
        self.assertIn("exited 0", result.stdout)

    def test_fails_when_a_play_after_join_runs_on_pve01(self) -> None:
        later = """
PLAY [ZFS] *********************************************************************

TASK [zfs : Create the pool] ***************************************************
changed: [pve01]
"""
        text = BEFORE_JOIN + PVE01_JOIN_BATCH + PVE02_JOIN_BATCH + later + PVE02_UNREACHABLE
        result = self.check(text, 4)
        self.assertEqual(result.returncode, 1)
        self.assertIn("ZFS", result.stdout)

    def test_fails_when_the_run_stops_before_join(self) -> None:
        result = self.check(BEFORE_JOIN + PVE02_UNREACHABLE, 4)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Reboot", result.stdout)

    def test_fails_unless_the_recap_shows_pve02_unreachable(self) -> None:
        text = self.INTERRUPTED.replace("unreachable=1", "unreachable=0")
        result = self.check(text, 2)
        self.assertEqual(result.returncode, 1)
        self.assertIn("pve02", result.stdout)

    def test_fails_when_the_log_has_no_recap(self) -> None:
        result = self.check(BEFORE_JOIN + PVE01_JOIN_BATCH, 1)
        self.assertEqual(result.returncode, 1)


class RehearsalWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        # YAML 1.1 reads the bare key `on` as True, so this repo quotes it.
        self.workflow = yaml.safe_load(WORKFLOW.read_text())
        self.jobs = self.workflow["jobs"]

    def test_triggers(self) -> None:
        on = self.workflow["on"]
        self.assertEqual(on["pull_request"], None)
        self.assertEqual(on["schedule"], [{"cron": "36 9 * * 1"}])
        self.assertIn("workflow_dispatch", on)

    def test_concurrency_follows_the_gate_table(self) -> None:
        self.assertEqual(
            self.workflow["concurrency"],
            {
                "group": "${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}",
                "cancel-in-progress": "${{ github.event_name == 'pull_request' }}",
            },
        )

    def test_timeouts_follow_the_gate_table(self) -> None:
        timeouts = {name: job["timeout-minutes"] for name, job in self.jobs.items()}
        self.assertEqual(timeouts["changes"], 5)
        self.assertEqual(timeouts["clean"], 60)
        self.assertEqual(timeouts["main-first"], 90)
        self.assertEqual(timeouts["rehearsal"], 5)
        self.assertEqual(timeouts["interrupted"], 90)

    def test_summary_always_reports_on_pull_requests(self) -> None:
        summary = self.jobs["rehearsal"]
        self.assertEqual(summary["name"], "rehearsal")
        self.assertIn("always()", summary["if"])
        self.assertIn("github.event_name == 'pull_request'", summary["if"])
        self.assertIn("clean", summary["needs"])
        self.assertIn("main-first", summary["needs"])
        self.assertIn("changes", summary["needs"])

    def test_main_first_runs_on_pull_requests_only(self) -> None:
        condition = self.jobs["main-first"]["if"]
        self.assertIn("github.event_name == 'pull_request'", condition)
        self.assertNotIn("!=", condition)
        self.assertIn("needs.changes.outputs.rehearse == 'true'", condition)

    def test_main_first_applies_main_then_the_pull_request(self) -> None:
        names = [step["name"] for step in self.jobs["main-first"]["steps"]]
        order = [
            "Build the nested hosts and the QDevice",
            "apply `main`",
            "Apply the pull request's site.yml with every hand-only switch on",
            "Rerun site.yml, which must report changed=0",
            "Verify with cluster-check.yml",
        ]
        self.assertEqual([n for n in names if n in order], order)
        rerun = self.step("main-first", "Rerun site.yml, which must report changed=0")
        self.assertIn("assert-idempotent", rerun["run"])

    def test_main_first_checks_out_only_the_base_configuration(self) -> None:
        checkout = self.step("main-first", "Check out the base SHA's Configuration")
        self.assertEqual(checkout["with"]["ref"], "${{ github.event.pull_request.base.sha }}")
        self.assertEqual(
            checkout["with"]["sparse-checkout"].split(),
            ["/ansible/", "/pyproject.toml", "/uv.lock", "/.python-version"],
        )

    def test_only_apply_main_uses_the_base_checkout(self) -> None:
        # A failure in main's Configuration then always shows in this step.
        apply = self.step("main-first", "apply `main`")
        self.assertIn('uv sync --locked --project "$BASE"', apply["run"])
        self.assertIn("ANSIBLE_COLLECTIONS_PATH", apply["env"])
        self.assertIn('REHEARSAL_ANSIBLE_DIR="$BASE/ansible"', apply["run"])
        self.assertIn('"$BASE/ansible/site.yml"', apply["run"])
        for step in self.jobs["main-first"]["steps"]:
            if step["name"] != "apply `main`":
                with self.subTest(step=step["name"]):
                    self.assertNotIn("BASE", str(step))

    def test_main_first_never_saves_the_image_cache(self) -> None:
        # The clean Rehearsal saves it; two saves of one key would race.
        for step in self.jobs["main-first"]["steps"]:
            self.assertFalse(step.get("uses", "").startswith("actions/cache/save@"))
            self.assertFalse(step.get("uses", "").startswith("actions/cache@"))

    def step(self, job: str, name: str) -> dict:
        return next(s for s in self.jobs[job]["steps"] if s["name"] == name)

    def test_interrupted_runs_only_on_schedule_and_dispatch(self) -> None:
        condition = self.jobs["interrupted"]["if"]
        self.assertIn("github.event_name == 'schedule'", condition)
        self.assertIn("github.event_name == 'workflow_dispatch'", condition)
        self.assertNotIn("pull_request", condition)

    def test_interrupted_runs_in_parallel_with_clean_in_its_own_group(self) -> None:
        job = self.jobs["interrupted"]
        self.assertNotIn("needs", job)
        self.assertNotIn("interrupted", self.jobs["rehearsal"]["needs"])
        self.assertEqual(
            job["concurrency"],
            {"group": "${{ github.workflow }}-interrupted", "cancel-in-progress": False},
        )

    def test_interrupted_cuts_pve02_checks_the_stop_and_recovers(self) -> None:
        runs = [step.get("run", "") for step in self.jobs["interrupted"]["steps"]]
        # The order the gate table gives: cut, check the stop, bring the link
        # back, a full run, a rerun with changed=0, then cluster-check.yml.
        expected = [
            "rehearsal.sh up",
            "rehearsal.sh interrupt",
            "rehearsal.sh assert-interrupted",
            "rehearsal.sh link pve02 up",
            "ansible/site.yml",
            "rehearsal.sh assert-idempotent",
            "ansible/cluster-check.yml",
        ]
        script = "\n".join(runs)
        at = 0
        for part in expected:
            found = script.find(part, at)
            self.assertNotEqual(found, -1, f"{part!r} is missing or out of order")
            at = found + len(part)
        self.assertNotIn("kill", script)

    def test_no_secrets_no_environment_no_retries(self) -> None:
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})
        self.assertNotIn("secrets.", WORKFLOW.read_text())
        for name, job in self.jobs.items():
            with self.subTest(job=name):
                self.assertNotIn("environment", job)
                self.assertNotIn("continue-on-error", job)
                self.assertTrue(job["runs-on"].startswith("ubuntu-"), job["runs-on"])

    def test_actions_are_pinned_to_a_commit(self) -> None:
        for name, job in self.jobs.items():
            for step in job.get("steps", []):
                uses = step.get("uses")
                if uses and not uses.startswith("./"):
                    with self.subTest(job=name, uses=uses):
                        self.assertRegex(uses, r"@[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
