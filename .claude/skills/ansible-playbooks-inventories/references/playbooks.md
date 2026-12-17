---
source: playbooks/README.adoc
rules: PB-01..PB-04
---

# Playbooks: simple, tagged with care, quiet

Detail for rules PB-01 to PB-04.

## PB-01: a playbook is a list of roles

Code in roles is reusable; code in playbooks is not.
With the type and function structure (STR-01 in `ansible-structure`), a new type playbook is the existing roles in a new combination, and fixes land in one place: the role.

```yaml
---
- name: Configure web servers
  hosts: web
  gather_facts: false
  become: false
  roles:
    - base_os
    - web_server
    - monitoring_agent
```

## PB-02: roles or tasks, not both

A play can have `pre_tasks`, `roles`, `tasks`, and `post_tasks`.
When a play has both `roles` and `tasks`, readers cannot easily tell the order.

- Only static imports needed: use `roles`.
- Dynamic inclusion needed: use only `tasks`, with `include_role` or `import_role`.
- Very simple plays may use `tasks` with no roles.

## PB-03: tags

Allow two kinds of tags:

1. A tag per role, named after the role, to run or skip one role. Useful while developing.
2. Purpose tags (`deploy`, `configure`) that achieve something meaningful alone.

A user must never need a sequence of tags to get a useful result. A tag that is unsafe alone can destroy things.
Document each tag and what it does.

With `import_role`, tags on the task apply to every task in the role:

```yaml
- name: Configure the stack
  hosts: all
  gather_facts: false
  tasks:
    - name: Import role1
      ansible.builtin.import_role:
        name: role1
      tags: [role1, deploy]

    - name: Import role2
      ansible.builtin.import_role:
        name: role2
      tags: [role2, deploy, configure]

    - name: Import role3
      ansible.builtin.import_role:
        name: role3
      tags: [role3, configure]
```

With `include_role`, you must also `apply` the tags to the role's tasks, which is harder to read:

```yaml
    - name: Include role1
      ansible.builtin.include_role:
        name: role1
        apply:
          tags: [role1, deploy]
      tags: [role1, deploy]
```

Prefer `import_role` when you tag roles.

## PB-04: debug verbosity

Debug output helps during development and later troubleshooting, but clutters normal runs.

```yaml
- name: Show the computed config
  ansible.builtin.debug:
    var: __foo_config
    verbosity: 2
```

This prints only with `-vv` or more.
