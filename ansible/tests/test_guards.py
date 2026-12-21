"""Tests for scripts/ansible_guards.py, the Layer 1 guards in `mise run lint`.

Each test builds a small Ansible tree that follows every rule, breaks one rule,
and runs the guard on it. Run them with
`python -m unittest discover -s ansible/tests`.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile
import textwrap
import unittest

GUARDS = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "ansible_guards.py"

GOOD_SITE = """\
---
- name: First
  hosts: nodes
  any_errors_fatal: true
  roles:
    - role: alpha

- name: Second
  hosts: nodes
  any_errors_fatal: true
  roles:
    - role: stop_on_failure
      tags: [always]
    - role: beta
"""

GOOD_REQUIREMENTS = """\
---
collections:
  - name: community.proxmox
    version: 2.1.0
"""


class GuardTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        for role in ("alpha", "beta", "stop_on_failure"):
            self.write(f"roles/{role}/meta/argument_specs.yml", "---\nargument_specs: {}\n")
        self.write("requirements.yml", GOOD_REQUIREMENTS)
        self.write("site.yml", GOOD_SITE)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, relative: str, content: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(content))

    def run_guards(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(GUARDS), str(self.root)],
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_fails_with(self, *fragments: str) -> None:
        result = self.run_guards()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        for fragment in fragments:
            self.assertIn(fragment, result.stderr)

    def test_a_tree_that_follows_every_rule_passes(self):
        result = self.run_guards()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_role_without_argument_specs_fails(self):
        (self.root / "roles/beta/meta/argument_specs.yml").unlink()
        self.assert_fails_with("beta", "argument_specs")

    def test_a_collection_without_a_version_fails(self):
        self.write(
            "requirements.yml",
            """\
            ---
            collections:
              - name: community.proxmox
                version: 2.1.0
              - name: community.general
            """,
        )
        self.assert_fails_with("community.general", "version")

    def test_a_collection_with_a_version_range_fails(self):
        for version in (">=2.1.0", "*", "2.1.0,<3", "!=2.0.0"):
            with self.subTest(version=version):
                self.write(
                    "requirements.yml",
                    f"---\ncollections:\n  - name: community.proxmox\n    version: '{version}'\n",
                )
                self.assert_fails_with("community.proxmox", "version")

    def test_a_site_play_without_any_errors_fatal_fails(self):
        self.write("site.yml", GOOD_SITE.replace("  any_errors_fatal: true\n  roles:\n    - role: stop", "  roles:\n    - role: stop"))
        self.assert_fails_with("Second", "any_errors_fatal")

    def test_a_site_play_with_any_errors_fatal_false_fails(self):
        first_play = "true\n  roles:\n    - role: alpha"
        self.write("site.yml", GOOD_SITE.replace(first_play, "false\n  roles:\n    - role: alpha"))
        self.assert_fails_with("First", "any_errors_fatal")

    def test_a_collection_given_as_a_bare_name_fails(self):
        self.write("requirements.yml", "---\ncollections:\n  - community.proxmox\n")
        self.assert_fails_with("community.proxmox", "version")


    def test_a_later_site_play_without_the_stop_guard_fails(self):
        self.write("site.yml", GOOD_SITE.replace("    - role: stop_on_failure\n      tags: [always]\n", ""))
        self.assert_fails_with("Second", "stop_on_failure")

    def test_a_stop_guard_that_is_not_first_fails(self):
        self.write(
            "site.yml",
            GOOD_SITE.replace(
                "    - role: stop_on_failure\n      tags: [always]\n    - role: beta\n",
                "    - role: beta\n    - role: stop_on_failure\n      tags: [always]\n",
            ),
        )
        self.assert_fails_with("Second", "stop_on_failure")

    def test_a_stop_guard_without_the_always_tag_fails(self):
        self.write("site.yml", GOOD_SITE.replace("tags: [always]", "tags: [stop]"))
        self.assert_fails_with("Second", "always")
