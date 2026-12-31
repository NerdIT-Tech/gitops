"""Tests for the CI Configuration scope (ADR 0008), run by `mise run lint`.

They check the fixed scope that `scripts/ci-ansible.sh` gives every Runner job.
They never run a playbook: the script prints its command when CI_ANSIBLE_DRY_RUN
is set. Run them with `python -m unittest discover -s scripts/tests`.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "ci-ansible.sh"
WORKFLOWS = ROOT / ".github" / "workflows"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "CI_ANSIBLE_DRY_RUN": "1"}
    return subprocess.run(
        [str(SCRIPT), *args], capture_output=True, text=True, env=env, check=False
    )


class CiAnsibleScope(unittest.TestCase):
    def test_check_all_runs_every_node_with_the_fixed_scope(self) -> None:
        result = run("check", "all")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip(),
            "ansible-playbook ansible/site.yml --limit nodes"
            " --skip-tags cluster,qdevice --check --diff",
        )

    def test_configure_one_node_runs_without_check(self) -> None:
        result = run("configure", "pve02")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip(),
            "ansible-playbook ansible/site.yml --limit pve02"
            " --skip-tags cluster,qdevice",
        )

    def test_rejects_extra_arguments(self) -> None:
        for extra in (
            ["-e", "reboot_allow=true"],
            ["--extra-vars", "upgrade_run=true"],
            ["-e@vars.yml"],
            ["-v"],
            ["--tags", "cluster"],
        ):
            with self.subTest(extra=extra):
                result = run("configure", "all", *extra)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")

    def test_rejects_an_unknown_mode(self) -> None:
        result = run("apply", "all")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_rejects_a_limit_outside_the_choice(self) -> None:
        for limit in ("", "qdevice", "runner", "nodes,runner", "pve0*", "all:!pve01"):
            with self.subTest(limit=limit):
                result = run("check", limit)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")


def load_workflow(name: str) -> dict:
    # YAML 1.1 reads the bare key `on` as True, so this repo quotes it.
    return yaml.safe_load((WORKFLOWS / name).read_text())


def run_steps(workflow: dict) -> list[str]:
    return [
        step["run"]
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
        if "run" in step
    ]


class AnsibleConfigureWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        self.caller = load_workflow("ansible-configure.yml")
        self.check = load_workflow("ansible-check.yml")
        self.configure = load_workflow("ansible-configure-nodes.yml")

    def test_dispatch_takes_only_a_limit_choice(self) -> None:
        inputs = self.caller["on"]["workflow_dispatch"]["inputs"]
        self.assertEqual(list(inputs), ["limit"])
        self.assertEqual(inputs["limit"]["type"], "choice")
        self.assertEqual(inputs["limit"]["options"], ["all", "pve01", "pve02"])

    def test_push_runs_only_on_ansible_changes_to_main(self) -> None:
        push = self.caller["on"]["push"]
        self.assertEqual(push, {"branches": ["main"], "paths": ["ansible/**"]})

    def test_calls_main_pinned_reusable_workflows(self) -> None:
        jobs = self.caller["jobs"]
        self.assertEqual(
            jobs["check"]["uses"],
            "NerdIT-Tech/gitops/.github/workflows/ansible-check.yml@main",
        )
        self.assertEqual(
            jobs["configure"]["uses"],
            "NerdIT-Tech/gitops/.github/workflows/ansible-configure-nodes.yml@main",
        )
        self.assertEqual(jobs["configure"]["needs"], "check")
        for job in jobs.values():
            self.assertEqual(set(job["with"]), {"limit"})
            self.assertNotIn("secrets", job)

    def test_least_privilege_and_one_concurrency_group(self) -> None:
        self.assertEqual(self.caller["concurrency"]["group"], "ansible-configure")
        self.assertFalse(self.caller["concurrency"]["cancel-in-progress"])
        for workflow in (self.caller, self.check, self.configure):
            self.assertEqual(workflow["permissions"], {"contents": "read"})
            for job in workflow["jobs"].values():
                self.assertEqual(job["permissions"], {"contents": "read"})

    def test_runner_jobs_wait_for_homelab_apply_with_their_timeouts(self) -> None:
        for workflow, timeout in ((self.check, 20), (self.configure, 45)):
            self.assertEqual(list(workflow["on"]["workflow_call"]["inputs"]), ["limit"])
            (job,) = workflow["jobs"].values()
            self.assertEqual(job["runs-on"], ["self-hosted", "homelab"])
            self.assertEqual(job["environment"], "homelab-apply")
            self.assertEqual(job["timeout-minutes"], timeout)
            self.assertNotIn("continue-on-error", job)

    def test_runner_jobs_run_ansible_only_through_the_fixed_scope(self) -> None:
        for workflow, mode in ((self.check, "check"), (self.configure, "configure")):
            runs = run_steps(workflow)
            self.assertIn(
                f'scripts/ci-ansible.sh {mode} "$LIMIT"',
                "\n".join(runs),
            )

    def test_workflows_never_widen_the_scope(self) -> None:
        names = ("ansible-configure.yml", "ansible-check.yml", "ansible-configure-nodes.yml")
        text = "".join((WORKFLOWS / name).read_text() for name in names)
        for forbidden in (
            "ansible-playbook",
            "extra-vars",
            "reboot_allow",
            "upgrade_run",
            "firewall_enable_switch",
            "ANSIBLE_DISPLAY_ARGS_TO_STDOUT",
            "id-token",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)


class AnsibleDriftWorkflow(unittest.TestCase):
    """The daily Drift check of ADR 0010."""

    def setUp(self) -> None:
        self.caller = load_workflow("ansible-drift.yml")
        self.drift = load_workflow("ansible-drift-check.yml")

    def test_runs_daily_off_the_hour_and_on_dispatch_without_inputs(self) -> None:
        on = self.caller["on"]
        self.assertEqual(on["schedule"], [{"cron": "12 9 * * *"}])
        self.assertIsNone(on["workflow_dispatch"])
        self.assertEqual(set(on), {"schedule", "workflow_dispatch"})

    def test_calls_the_main_pinned_reusable_workflow_without_inputs(self) -> None:
        (job,) = self.caller["jobs"].values()
        self.assertEqual(
            job["uses"],
            "NerdIT-Tech/gitops/.github/workflows/ansible-drift-check.yml@main",
        )
        self.assertNotIn("with", job)
        self.assertNotIn("secrets", job)
        self.assertIsNone(self.drift["on"]["workflow_call"])

    def test_runner_job_uses_homelab_drift_with_least_privilege(self) -> None:
        (job,) = self.drift["jobs"].values()
        self.assertEqual(job["runs-on"], ["self-hosted", "homelab"])
        self.assertEqual(job["environment"], "homelab-drift")
        self.assertEqual(job["timeout-minutes"], 20)
        self.assertEqual(job["concurrency"], {"group": "ansible-drift", "cancel-in-progress": False})
        self.assertNotIn("continue-on-error", job)
        for workflow in (self.caller, self.drift):
            self.assertEqual(workflow["permissions"], {"contents": "read"})
            for each in workflow["jobs"].values():
                self.assertEqual(each["permissions"], {"contents": "read"})

    def test_checks_every_node_through_the_fixed_scope(self) -> None:
        self.assertIn("scripts/ci-ansible.sh check all", "\n".join(run_steps(self.drift)))

    def test_summary_step_always_runs_and_tells_drift_from_failure(self) -> None:
        (job,) = self.drift["jobs"].values()
        (step,) = [s for s in job["steps"] if "check_summary.py" in s.get("run", "")]
        self.assertEqual(step["if"], "always()")
        self.assertIn("GITHUB_STEP_SUMMARY", step["run"])

    def test_workflows_never_widen_the_scope_or_open_issues(self) -> None:
        names = ("ansible-drift.yml", "ansible-drift-check.yml")
        text = "".join((WORKFLOWS / name).read_text() for name in names)
        for forbidden in (
            "ansible-playbook",
            "extra-vars",
            "reboot_allow",
            "upgrade_run",
            "firewall_enable_switch",
            "ANSIBLE_DISPLAY_ARGS_TO_STDOUT",
            "id-token",
            "issues",
            "pull-requests",
            "ansible-configure",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)


class RoleTestsWorkflow(unittest.TestCase):
    """The Role tests gate in docs/test-suite.md."""

    def setUp(self) -> None:
        self.workflow = load_workflow("role-tests.yml")

    def test_each_matrix_job_runs_every_scenario_of_its_role(self) -> None:
        job = self.workflow["jobs"]["scenario"]
        self.assertEqual(job["timeout-minutes"], 20)
        (step,) = [s for s in job["steps"] if "molecule test" in s.get("run", "")]
        self.assertEqual(step["working-directory"], "ansible/roles/${{ matrix.role }}")
        self.assertEqual(step["run"], "uv run --locked molecule test --all")

    def test_the_required_check_needs_the_matrix_jobs(self) -> None:
        job = self.workflow["jobs"]["role-tests"]
        self.assertEqual(job["name"], "role-tests")
        self.assertIn("scenario", job["needs"])
        self.assertEqual(job["if"], "always()")


if __name__ == "__main__":
    unittest.main()
