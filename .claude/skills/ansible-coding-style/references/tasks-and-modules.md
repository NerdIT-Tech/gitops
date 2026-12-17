---
source: coding_style/README.adoc
rules: CS-21..CS-40
---

# Tasks and modules

Detail for rules CS-21 to CS-40.

## CS-21: FQCN

Since Ansible 2.10, write `ansible.builtin.debug`, not `debug`.
Short names collide when two collections ship the same name, and break when modules move. The FQCN also tells the reader where the module comes from. ansible-lint's `production` profile enforces it.

## CS-22: idempotency and lazy evaluation

Every task must be safe to run twice. Role-level detail is in `ansible-roles` (ROLE-21).
Variables are evaluated when used, not when defined, so a variable built from another one reflects that one's value at the time of use.

## CS-23: module, then command, then shell

1. A dedicated module, if one exists.
2. `ansible.builtin.command`.
3. `ansible.builtin.shell`, only when you need shell features such as pipes or redirection.

Add a comment explaining why no module fits, and make the task honest about changes:

```yaml
# No module manages foo's cache; foo-cache is idempotent.
- name: Rebuild the foo cache
  ansible.builtin.command: foo-cache --rebuild
  register: __foo_cache
  changed_when: "'rebuilt' in __foo_cache.stdout"
```

## CS-24: bare variables in `when`

`when: foo_enabled` is a bare variable; a string `"false"` would be true. Write `when: foo_enabled | bool`.

## CS-25: split large task files

Long or deeply nested task files are hard to follow. Split them into files included from `main.yml`.

## CS-26: bracket notation

`item['key']`, not `item.key`.
Dot notation fails on keys with dashes and on keys that clash with Python dictionary methods (`count`, `copy`, `items`, `keys`, `title`, and others). Using one form everywhere is clearer.

## CS-27: `meta: end_play`

It stops the play for every host, not the current one. Use `meta: end_host` if you must stop a host.

## CS-28: templated names

Put Jinja at the end of a task name:

```yaml
- name: Manage the disk device {{ storage_device }}
```

Not `Manage {{ storage_device }}, the disk device`. ansible-lint requires this, and a user grepping for the logged name knows to drop the tail.
Better still, find a task's file and line with `ansible-playbook -vv`.

Variables in play names do not expand properly. Neither does the loop variable (`item`) in the name of a looped task. Do not use them there.

## CS-29: do not overwrite inputs with `set_fact`

A fact cannot be unset, and it overrides the role default or var in every later use of that role in the play.
Its precedence is also not the highest, so the override may silently not apply.
Write the computed value to a new name.

## CS-30: smallest scope

Facts are global for the whole run. Role vars are visible to the whole play when the role comes through `roles:` or `import_role:`.
Prefer task or block `vars:`. Use `set_fact` rarely.

## CS-31: `ignore_errors`

`ignore_errors: true` on a block ignores every assert in it, which makes tests pass vacuously.
Use `failed_when` with a precise condition, or `rescue`.

## CS-32: `match`, `search`, `regex` instead of `eq`

The Jinja tests `eq`, `equalto`, and `==` arrived in Jinja 2.10. Old controllers (EL7 with Ansible 2.9 from RPM, which uses Jinja 2.7) lack them.
If those platforms matter, use Ansible's tests, anchored for exact matches:

```yaml
param: "{{ items | rejectattr('type', 'search', '^bad_type$') | list }}"
```

Not `rejectattr('type', 'eq', 'bad_type')`. Users on pip-installed Ansible, EL8 or later, or AAP 2 execution environments are not affected.

## CS-33: handlers

Instead of `when: __foo_conf is changed`, `notify` a handler. Chain handlers if one change must trigger several steps.

## CS-34: include and import

Includes and imports are the closest thing to subroutines. Use them when:

- Several tasks share one `when`.
- Several tasks loop together over one list.
- One large role must run in stages and cannot be split into roles.

## CS-35: pass lists, do not loop

```yaml
- name: Ensure foo packages are installed
  ansible.builtin.package:
    name: "{{ foo_packages }}"
    state: present
```

Looping `package` over `item` is far slower. The same holds for every module that accepts a list.

## CS-36: generic or specific modules

`ansible.builtin.package` and `ansible.builtin.service` run unchanged on more systems than `dnf` or `systemd`.
But package names often differ by platform anyway. If you must branch by platform, the specific module (`apt`, `dnf`) gives you more features at no extra cost.

## CS-37: avoid `lineinfile`

Small mistakes with `lineinfile` break idempotency, and a series of line edits hides the file's real structure.
In order of preference:

1. A module for that file type: `community.general.ssh_config`, `community.general.nmcli`, and others.
2. `community.general.ini_file`, `ansible.builtin.blockinfile`, `community.general.xml`.
3. `ansible.builtin.template` for anything beyond a trivial change.

If you still use `lineinfile`, justify it in a comment.

## CS-38: template, not copy

Use `copy` for remote-to-remote copies, static files, and binaries.
For other files, use `template` even when nothing is templated yet; adding a variable later then needs no move.

## CS-39: template file names

`templates/example.conf.j2` renders `example.conf`.
The `.j2` suffix turns on Jinja highlighting; an editor can still highlight `*.html.j2` as HTML.
Keep the destination's name, but not its full path: `templates/sshd_config.j2`, not `templates/etc/ssh/sshd_config.j2`. Subdirectories for groups of similar files are fine; avoid deep trees.

## CS-40: cast user input

Values from users, especially extra vars, often arrive as strings: `-e foo_port=1` gives `"1"`, and `foo_port < 0` then fails with a type error.
Cast before numeric work: `foo_port | int < 0`, `foo_ratio | float + 0.1`, `foo_enabled | bool`.
This covers arithmetic, comparison, and unary minus or plus. Converting to a string needs no cast.
