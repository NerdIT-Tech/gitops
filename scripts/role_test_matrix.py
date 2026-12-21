#!/usr/bin/env python3
"""Print the roles whose Role tests a run needs, as a JSON list.

The role-tests workflow calls this script to build its matrix. It reads the
changed paths, one per line, on standard input:

- A change to a role that has a scenario runs that role's scenario.
- A change to a shared input runs every scenario.
- Any other change runs nothing, and the script prints [].

With --all, it ignores standard input and prints every role that has a
scenario. Scheduled and dispatched runs use --all.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROLES_DIR = "ansible/roles"

# A change to any of these runs every scenario. Keep this list in step with
# the shared Role test setup.
SHARED_PREFIXES = (
    ".config/molecule/",
    "ansible/filter_plugins/",
    "ansible/library/",
)
SHARED_FILES = frozenset(
    {
        "pyproject.toml",
        "uv.lock",
        "ansible/requirements.yml",
        "ansible/ansible.cfg",
        ".github/workflows/role-tests.yml",
        "scripts/role_test_matrix.py",
    }
)


def scenario_roles(root: pathlib.Path = REPO_ROOT) -> list[str]:
    """Return the sorted names of the roles that have a default scenario."""
    pattern = "*/molecule/default/molecule.yml"
    return sorted(path.parents[2].name for path in (root / ROLES_DIR).glob(pattern))


def select_roles(changed: list[str], scenarios: list[str], *, run_all: bool = False) -> list[str]:
    """Return the sorted roles, out of `scenarios`, that `changed` needs."""
    if run_all or any(is_shared(path) for path in changed):
        return sorted(scenarios)
    selected = set()
    for path in changed:
        parts = pathlib.PurePosixPath(path).parts
        if len(parts) > 3 and "/".join(parts[:2]) == ROLES_DIR and parts[2] in scenarios:
            selected.add(parts[2])
    return sorted(selected)


def is_shared(path: str) -> bool:
    return path in SHARED_FILES or path.startswith(SHARED_PREFIXES)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--all", action="store_true", help="select every role that has a scenario")
    args = parser.parse_args()
    changed = [] if args.all else [line.strip() for line in sys.stdin if line.strip()]
    print(json.dumps(select_roles(changed, scenario_roles(), run_all=args.all)))


if __name__ == "__main__":
    main()
