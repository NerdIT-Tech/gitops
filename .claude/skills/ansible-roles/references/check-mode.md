---
source: roles/README.adoc
rules: ROLE-21
---

# Check mode and idempotency in roles

Detail for rule ROLE-21.
Testing idempotency is in `ansible-lifecycle` (TST-06); writing idempotent tasks in general is in `ansible-coding-style`.

## The two requirements

- **Check mode:** the role does not fail under `--check`, and reports changed only where a real run would change something. This applies to the first run on a fresh host too. If the role cannot support check mode, say so in the README and explain why.
- **Idempotency:** a second run with the same inputs on the same host changes nothing and reports nothing changed. Other tools, such as ticketing integrations, trust the changed count.

## Pitfalls and fixes

### `command` and `shell` always report changed

Set `changed_when` from the result:

```yaml
- name: Ensure the foo schema is current
  ansible.builtin.command: foo-migrate --apply
  register: __foo_migrate
  changed_when: "'applied' in __foo_migrate.stdout"
```

### Registered variables are missing in check mode

A `command` task is skipped in check mode, so its registered variable is never set.
Later tasks then fail, or, worse, read a stale value from an earlier run of the role in the same play, because variables are global.

Fixes:

- Read data with an idempotent module. Instead of `command: cat /etc/foo.conf`, use `ansible.builtin.slurp` and decode with `b64decode`.
- For a read-only command, run it in check mode too and mark it unchanged:

```yaml
- name: Read the current foo version
  ansible.builtin.command: foo --version
  register: __foo_version
  check_mode: false
  changed_when: false
```

### Commands that make changes

If the tool has a dry-run flag, use it in check mode and derive `changed_when` from its output:

```yaml
- name: Apply foo settings
  ansible.builtin.command: >-
    foo-apply {{ '--dry-run' if ansible_check_mode else '' }}
  register: __foo_apply
  check_mode: false
  changed_when: __foo_apply.stdout is search('would change|changed')
```

### Tools installed earlier in the same role

In check mode the install task does not run, so a later task that calls the tool fails on a fresh host, yet works after a real run.
Either accept that check mode on a first run is unsupported, and document it, or guard those tasks so they skip when the tool is absent.
Upstream links the Molecule discussion of whether first-run check mode is worth supporting, and a guarding pattern from the `linux-system-roles` timesync role.
