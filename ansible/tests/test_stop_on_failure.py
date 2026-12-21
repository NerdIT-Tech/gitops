"""Tests for the stop_on_failure role, the guard that ends a site.yml run.

`any_errors_fatal: true` ends only the play where a host fails: when the last
batch of a `serial: 1` play fails, the next play still runs on the hosts of the
earlier batches. stop_on_failure, first in every play after the first, fails
every host of a play when an earlier play failed a host.

Each test runs a real ansible-playbook against local hosts, shaped like
site.yml: a serial play, then two later plays. Run them with
`python -m unittest discover -s ansible/tests`.
"""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import tempfile
import textwrap
import unittest

ANSIBLE_DIR = pathlib.Path(__file__).resolve().parents[1]

INVENTORY = """\
nodes:
  hosts:
    pve01:
    pve02:
qdevice:
  hosts:
    qdevice01:
all:
  vars:
    ansible_connection: local
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
"""

# In Join, the last batch, pve02, fails when failed_host names it, and is
# unreachable (SSH to a closed port) when unreachable_host names it.
PLAYBOOK = """\
---
- name: Join
  hosts: nodes
  any_errors_fatal: true
  gather_facts: false
  serial: 1
  vars:
    ansible_connection: "{{ 'ssh' if inventory_hostname == unreachable_host | default('') else 'local' }}"
    ansible_host: 127.0.0.1
    ansible_port: 1
  tasks:
    - name: Reach the host
      ansible.builtin.ping:

    - name: Join the Cluster
      ansible.builtin.fail:
        msg: Join failed.
      when: inventory_hostname == failed_host | default('')

- name: ZFS
  hosts: nodes
  any_errors_fatal: true
  gather_facts: false
  roles:
    - role: stop_on_failure
      tags: [always]
    - role: marker
      tags: [zfs]

- name: QDevice
  hosts: qdevice:nodes
  any_errors_fatal: true
  gather_facts: false
  roles:
    - role: stop_on_failure
      tags: [always]
    - role: marker
      tags: [qdevice]
"""

MARKER_TASKS = """\
---
- name: Mark that the play ran
  ansible.builtin.debug:
    msg: "ran on {{ inventory_hostname }}"
"""


class StopOnFailure(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        work = pathlib.Path(self.tmp.name)
        (work / "inventory.yml").write_text(INVENTORY)
        (work / "playbook.yml").write_text(PLAYBOOK)
        marker = work / "roles" / "marker" / "tasks"
        marker.mkdir(parents=True)
        (marker / "main.yml").write_text(MARKER_TASKS)
        self.work = work

    def play(self, *args: str) -> tuple[int, str]:
        result = subprocess.run(
            ["ansible-playbook", "-i", "inventory.yml", "playbook.yml", *args],
            capture_output=True,
            text=True,
            cwd=self.work,
            env={
                **os.environ,
                "ANSIBLE_ROLES_PATH": f"{ANSIBLE_DIR / 'roles'}:{self.work / 'roles'}",
                "ANSIBLE_STDOUT_CALLBACK": "default",
                "ANSIBLE_NOCOLOR": "1",
            },
            check=False,
        )
        return result.returncode, result.stdout + result.stderr

    @staticmethod
    def marked(output: str) -> list[str]:
        """Return the hosts where the marker role ran."""
        return sorted(set(re.findall(r'"?msg"?: "?ran on (\w+)', output)))

    def test_a_normal_run_passes_every_play(self) -> None:
        status, output = self.play()
        self.assertEqual(status, 0, output)
        self.assertEqual(self.marked(output), ["pve01", "pve02", "qdevice01"])

    def test_an_unreachable_host_in_the_last_batch_stops_every_later_play(self) -> None:
        # Without the guard, Ansible counts pve02 as both failed and
        # unreachable, misses that the whole batch failed, and runs ZFS on pve01.
        status, output = self.play("-e", "unreachable_host=pve02")
        self.assertNotEqual(status, 0, output)
        self.assertIn("UNREACHABLE", output)
        self.assertEqual(self.marked(output), [], output)
        self.assertIn("An earlier play failed on pve02", output)

    def test_a_failed_host_in_the_last_batch_stops_every_later_play(self) -> None:
        status, output = self.play("-e", "failed_host=pve02")
        self.assertNotEqual(status, 0, output)
        self.assertEqual(self.marked(output), [], output)

    def test_a_limit_does_not_fire_the_guard(self) -> None:
        status, output = self.play("--limit", "pve01")
        self.assertEqual(status, 0, output)
        self.assertEqual(self.marked(output), ["pve01"])

    def test_check_mode_with_skipped_tags_does_not_fire_the_guard(self) -> None:
        # What Drift runs: --check on the Nodes, without cluster and qdevice.
        status, output = self.play("--check", "--limit", "nodes", "--skip-tags", "cluster,qdevice")
        self.assertEqual(status, 0, output)
        self.assertEqual(self.marked(output), ["pve01", "pve02"])

    def test_the_guard_still_runs_when_tags_select_one_role(self) -> None:
        status, output = self.play("--tags", "zfs", "-e", "failed_host=pve02")
        # Join's task has no zfs tag, so nothing fails and the guard passes.
        self.assertEqual(status, 0, output)
        self.assertIn("stop_on_failure", output)


if __name__ == "__main__":
    unittest.main()
