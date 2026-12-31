"""Unit tests for scripts/role_test_matrix.py, run by `mise run lint`.

The script picks which Role tests a pull request runs. Run these tests with
`python -m unittest discover -s scripts/tests`.
"""

from __future__ import annotations

import importlib.util
import pathlib
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "role_test_matrix.py"

spec = importlib.util.spec_from_file_location("role_test_matrix", SCRIPT)
matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(matrix)

SCENARIOS = ["fail2ban", "ssh"]


class SelectRolesTest(unittest.TestCase):
    def select(self, changed: list[str], run_all: bool = False) -> list[str]:
        return matrix.select_roles(changed, SCENARIOS, run_all=run_all)

    def test_docs_only_change_runs_no_scenario(self):
        self.assertEqual(self.select(["docs/test-suite.md", "README.md"]), [])

    def test_role_change_runs_only_that_role(self):
        self.assertEqual(self.select(["ansible/roles/ssh/tasks/main.yml"]), ["ssh"])

    def test_scenario_change_runs_that_role(self):
        changed = ["ansible/roles/fail2ban/molecule/default/verify.yml"]
        self.assertEqual(self.select(changed), ["fail2ban"])

    def test_refusals_scenario_change_runs_that_role(self):
        changed = ["ansible/roles/ssh/molecule/refusals/converge.yml"]
        self.assertEqual(self.select(changed), ["ssh"])

    def test_role_without_a_scenario_runs_nothing(self):
        self.assertEqual(self.select(["ansible/roles/chrony/tasks/main.yml"]), [])

    def test_role_name_prefix_does_not_match(self):
        self.assertEqual(self.select(["ansible/roles/sshx/tasks/main.yml"]), [])

    def test_each_shared_input_runs_every_scenario(self):
        for path in [
            ".config/molecule/config.yml",
            ".config/molecule/Containerfile",
            ".config/molecule/check.yml",
            "pyproject.toml",
            "uv.lock",
            "ansible/requirements.yml",
            "ansible/ansible.cfg",
            ".github/workflows/role-tests.yml",
            "scripts/role_test_matrix.py",
            "ansible/filter_plugins/network.py",
            "ansible/library/proxmox_thing.py",
        ]:
            with self.subTest(path=path):
                self.assertEqual(self.select([path]), SCENARIOS)

    def test_run_all_runs_every_scenario(self):
        self.assertEqual(self.select([], run_all=True), SCENARIOS)

    def test_result_is_sorted_and_unique(self):
        changed = [
            "ansible/roles/ssh/tasks/main.yml",
            "ansible/roles/fail2ban/tasks/main.yml",
            "ansible/roles/ssh/handlers/main.yml",
        ]
        self.assertEqual(self.select(changed), ["fail2ban", "ssh"])


class ScenarioRolesTest(unittest.TestCase):
    def test_finds_roles_with_a_default_scenario(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for role in ["ssh", "repos"]:
                scenario = root / "ansible/roles" / role / "molecule/default"
                scenario.mkdir(parents=True)
                (scenario / "molecule.yml").write_text("---\n")
            (root / "ansible/roles/chrony/tasks").mkdir(parents=True)
            self.assertEqual(matrix.scenario_roles(root), ["repos", "ssh"])

    def test_lists_a_role_with_a_second_scenario_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for name in ["default", "refusals"]:
                scenario = root / "ansible/roles/ssh/molecule" / name
                scenario.mkdir(parents=True)
                (scenario / "molecule.yml").write_text("---\n")
            self.assertEqual(matrix.scenario_roles(root), ["ssh"])


if __name__ == "__main__":
    unittest.main()
