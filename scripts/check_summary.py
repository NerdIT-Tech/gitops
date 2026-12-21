#!/usr/bin/env python3
"""Summarize an `ansible-playbook --check --diff` log for a GitHub job summary.

Usage: check_summary.py --exit-code CODE LOG >> "$GITHUB_STEP_SUMMARY"

LOG is the output of Ansible's default stdout callback, and CODE is the exit
code of ansible-playbook, or empty when the check didn't finish. The script
prints a Markdown summary that tells Drift (a "changed" result) from a failed
check (a failed or unreachable host). It names only hosts and tasks, so the
diff and error messages stay in the job log. It exits 1 on Drift or on a
failed check, and 0 when every host is clean.
"""

from __future__ import annotations

import argparse
import re
import sys

RECAP_HEADER = re.compile(r"^PLAY RECAP \*")
RECAP_LINE = re.compile(r"^(?P<host>\S+)\s+:\s+(?P<counts>(?:\w+=\d+\s*)+)$")
COUNT = re.compile(r"(\w+)=(\d+)")
TASK_HEADER = re.compile(r"^(?:TASK|RUNNING HANDLER) \[(?P<name>.*)\] \*+$")
# For example "changed: [pve02]", "changed: [pve02 -> localhost] => (item=x)",
# or "fatal: [pve01]: UNREACHABLE! => ...".
RESULT_LINE = re.compile(r"^(?P<status>ok|changed|fatal|failed): \[(?P<host>[^\]\s]+)")
# Ansible prints this line after a failure that the task ignores.
IGNORED = "...ignoring"
SERIAL_NOTE = (
    "The plays run with `serial: 1`, so a failed Node stops the play "
    "and Nodes after it may be unchecked. The diff and errors are in the job log."
)


def read_recap(lines: list[str]) -> dict[str, dict[str, int]] | None:
    recap = None
    for line in lines:
        if RECAP_HEADER.match(line):
            recap = {}
            continue
        if recap is not None:
            match = RECAP_LINE.match(line.strip())
            if match:
                counts = {k: int(v) for k, v in COUNT.findall(match["counts"])}
                recap[match["host"]] = counts
    return recap


def read_tasks(lines: list[str]) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Map each host to the names of its changed tasks and of its failed tasks."""
    changed: dict[str, list[str]] = {}
    failed: dict[str, list[str]] = {}
    task = None
    last_failure = None
    for line in lines:
        header = TASK_HEADER.match(line)
        if header:
            task = header["name"]
            continue
        if line.startswith(IGNORED) and last_failure:
            host, name = last_failure
            failed[host].remove(name)
            last_failure = None
            continue
        result = RESULT_LINE.match(line)
        if not (result and task):
            continue
        host, status = result["host"], result["status"]
        if status == "ok":
            continue
        if status == "changed":
            add(changed, host, task)
        else:
            # "fatal" ends a task; "failed" is one loop item, and a failed loop
            # may print no "fatal" line at all.
            add(failed, host, task)
            last_failure = (host, task)
    return changed, failed


def add(names_by_host: dict[str, list[str]], host: str, task: str) -> None:
    names = names_by_host.setdefault(host, [])
    if task not in names:
        names.append(task)


def tasks(count: int) -> str:
    return f"{count} task changed" if count == 1 else f"{count} tasks changed"


def summarize(lines: list[str], exit_code: str) -> tuple[str, bool]:
    out = ["## Drift check", ""]
    if not exit_code.strip():
        # Setup failed, or the check step was cancelled or timed out, before
        # the check step wrote its exit code.
        out.append("- check failed: the check did not run to the end. See the job log.")
        return "\n".join(out) + "\n", False
    recap = read_recap(lines)
    if not recap:
        out.append(
            f"- check failed: the playbook ended before its recap (exit code {exit_code}). See the job log."
        )
        return "\n".join(out) + "\n", False
    changed, failed = read_tasks(lines)
    any_failure = False
    any_drift = False
    for host, counts in recap.items():
        if counts.get("unreachable", 0):
            any_failure = True
            out.append(f"- check failed on {host}: unreachable")
        elif counts.get("failed", 0):
            any_failure = True
            out.append(f"- check failed on {host}: task failed")
            out.extend(f"  - `{name}`" for name in failed.get(host, []))
        if counts.get("changed", 0):
            any_drift = True
            out.append(f"- Drift on {host}: {tasks(counts['changed'])}")
            out.extend(f"  - `{name}`" for name in changed.get(host, []))
    if not any_failure and exit_code.strip() != "0":
        any_failure = True
        out.append(f"- check failed: ansible-playbook exited with code {exit_code}. See the job log.")
    if any_failure:
        out += ["", SERIAL_NOTE]
    if not (any_failure or any_drift):
        out.append(f"No Drift on {', '.join(recap)}.")
    return "\n".join(out) + "\n", not (any_failure or any_drift)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exit-code", required=True, help="exit code of ansible-playbook")
    parser.add_argument("log", help="path to the ansible-playbook output")
    args = parser.parse_args(argv)
    try:
        with open(args.log, encoding="utf-8", errors="replace") as handle:
            lines = handle.read().splitlines()
    except FileNotFoundError:
        # The check never started, so it wrote no log.
        lines = []
    text, clean = summarize(lines, args.exit_code)
    print(text)
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main())
