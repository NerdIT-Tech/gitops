#!/usr/bin/env python3
"""Layer 1 guards for the Ansible tree, run by `mise run lint`.

Usage: ansible_guards.py [ANSIBLE_DIR]   (default: ansible)

The guards fail when:

- a role under roles/ has no meta/argument_specs.yml;
- a collection in requirements.yml has no exact version;
- a play in site.yml doesn't set any_errors_fatal: true.

Each broken rule prints one line to stderr, and the exit code is 1.
"""

from __future__ import annotations

import pathlib
import re
import sys

import yaml


def missing_argument_specs(root: pathlib.Path) -> list[str]:
    return [
        f"{role.relative_to(root)}: no meta/argument_specs.yml"
        for role in sorted((root / "roles").iterdir())
        if role.is_dir() and not (role / "meta" / "argument_specs.yml").is_file()
    ]


# One exact SemVer version, with or without "==". Ranges, "*" and lists fail.
EXACT_VERSION = re.compile(r"^(==)?\d+\.\d+\.\d+([-+][0-9A-Za-z.+-]+)?$")


def load_yaml(path: pathlib.Path):
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def unpinned_collections(root: pathlib.Path) -> list[str]:
    errors = []
    for entry in (load_yaml(root / "requirements.yml") or {}).get("collections") or []:
        if not isinstance(entry, dict):
            entry = {"name": entry}
        version = str(entry.get("version", "")).strip()
        if not EXACT_VERSION.match(version):
            errors.append(
                f"requirements.yml: collection {entry.get('name')} has no exact version"
                f" (got {version or 'none'!r})"
            )
    return errors


def site_plays_without_any_errors_fatal(root: pathlib.Path) -> list[str]:
    return [
        f"site.yml: play {play.get('name', number)!r} doesn't set any_errors_fatal: true"
        for number, play in enumerate(load_yaml(root / "site.yml") or [], start=1)
        if "ansible.builtin.import_playbook" not in play
        and "import_playbook" not in play
        and play.get("any_errors_fatal") is not True
    ]


def main(argv: list[str]) -> int:
    root = pathlib.Path(argv[1] if len(argv) > 1 else "ansible")
    errors = (
        missing_argument_specs(root)
        + unpinned_collections(root)
        + site_plays_without_any_errors_fatal(root)
    )
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
