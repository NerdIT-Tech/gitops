---
source: testing/README.adoc
rules: TST-01..TST-07
---

# Testing Ansible content

Detail for rules TST-01 to TST-07.
Security testing is in [security.md](security.md). Writing idempotent code is in `ansible-roles` (ROLE-21).

## TST-01: shift left

Run each test at the earliest stage that can run it. Each stage should be faster than the next:

| Stage | Target time |
|---|---|
| Local development | under 1 second |
| Pre-commit | under 30 seconds |
| CI | under 5 minutes |
| Integration | under 15 minutes |
| Production-like validation | as needed |

A syntax error caught by a hook costs seconds; caught in production, hours.

The pyramid:

- **Base (most tests, fastest):** `yamllint`, `ansible-lint`, `ansible-playbook --syntax-check`.
- **Middle:** pytest for plugins and modules; Molecule for roles.
- **Top (fewest, slowest):** integration and end-to-end tests.

## TST-02: ansible-lint production profile

The `production` profile is the strictest. It catches missing FQCNs, unnamed tasks, deprecated modules, and unsafe patterns that looser profiles allow.

```bash
ansible-lint --profile production
ansible-lint --fix              # apply automatic fixes
ansible-lint --generate-ignore  # adopt gradually: record current violations
```

Or set it once in `.ansible-lint`: `profile: production`.

## TST-03: Molecule for every role

Each role gets one or more [Molecule](https://ansible.readthedocs.io/projects/molecule/) scenarios that apply it in a throwaway container.
`molecule test` runs: dependency, cleanup, destroy, syntax, create, prepare, converge, idempotence, verify, destroy.

```bash
molecule test                 # full sequence, default scenario
molecule test -s debian       # one scenario
molecule converge             # iterate: apply the role
molecule verify               # check the result
molecule destroy              # clean up
```

```yaml
# molecule/default/molecule.yml
dependency:
  name: galaxy
driver:
  name: podman
platforms:
  - name: instance
    image: docker.io/geerlingguy/docker-debian12-ansible@sha256:<digest>  # pin, never :latest
    pre_build_image: true
provisioner:
  name: ansible
  playbooks:
    converge: converge.yml
    verify: verify.yml
verifier:
  name: ansible
```

## TST-04: one scenario per supported platform

Package names, service names, paths, and config syntax differ between OS families. A role that works on one may fail silently on another.

```text
roles/web_server/molecule/
├── default/   # primary platform
├── rhel/
└── ubuntu/
```

```bash
for scenario in molecule/*/; do molecule test -s "$(basename "$scenario")"; done
```

## TST-05: pytest for Python code

Custom modules, filters, and lookups are software. Test them with pytest: arrange, act, assert; no test depends on another.

```python
# tests/unit/plugins/filter/test_upper_filter.py
import pytest
from ansible_collections.example.tools.plugins.filter.upper import FilterModule


def test_upper_filter_uppercases_text():
    upper = FilterModule().filters()["upper_strict"]
    assert upper("test") == "TEST"


def test_upper_filter_rejects_empty_input():
    upper = FilterModule().filters()["upper_strict"]
    with pytest.raises(ValueError):
        upper("")
```

```bash
pytest tests/unit/ -v --cov=plugins --cov-report=term
```

## TST-06: verify idempotency

Run twice; the second run must show `changed=0`. Molecule's idempotence step does this for roles; for playbooks outside Molecule, do it by hand.
Non-idempotent automation restarts services needlessly and makes check mode useless.
Writing idempotent code and testing for it are separate duties; you need both.

## TST-07: descriptive test names

The name is the first thing a failure shows.
Good: `test_role_creates_config_directory`, `test_filter_handles_empty_input`.
Bad: `test1`, `test_stuff`.
