---
source: roles/README.adoc
rules: ROLE-01..ROLE-06, ROLE-19, ROLE-22
---

# Role design, interface, naming, and distribution

Detail for rules ROLE-01 to ROLE-06, ROLE-19, and ROLE-22.
Upstream based this section on the OASIS meta-standards.

## ROLE-01: design for the function

Name and scope the role after what it achieves, not the software it installs.
A time synchronization role decides internally whether to use chrony or ntpd and how to configure servers; the user only asks for time sync.
When implementations differ too much to hide, as with postfix and sendmail mail servers, write separate roles.
Limit each role to one outcome it can guarantee.

## ROLE-02: a functional interface

Consumers should not need to know role names, task file names, or the order roles run in.
An entry-point role takes a description of the work and calls the internal roles itself.

Prefer:

```yaml
- name: Perform several actions
  hosts: all
  gather_facts: false
  tasks:
    - name: Run the requested actions
      ansible.builtin.include_role:
        name: mycollection.run
      vars:
        actions:
          - name: thing_1
            vars:
              thing_1_var_1: 1
          - name: thing_2
            vars:
              thing_2_var_1: 1
```

Avoid playbooks that call `mycollection.thing_1` with `tasks_from: thing_1.yml`, then `thing_2`: the user must track internals and order, and any refactor breaks their playbook.

## ROLE-03: shared content and coupling

Hard dependencies on other roles or on variables a role does not own make it fragile: a change elsewhere breaks it.
Put shared content in one reusable role (`common` is the usual name inside a collection), and arrange roles as a parent-child tree.

## ROLE-04: start from a skeleton

Create roles from a skeleton with standard boilerplate, so every role has the same tree and the same enforced conventions.

## ROLE-05: versioning

Tag releases with semantic versions.
Galaxy and Automation Hub accept only strict `X.Y.Z[ab][W]` with integer X, Y, Z.
Use `0.y.z` until the interface is declared stable.

## ROLE-06: names inside a role

- Prefix every default and argument with the role name: `foo_packages`, not `packages`.
- Prefix modules shipped in the role too: `foo_module`. Importing a role exposes its modules to the whole playbook.
- Prefix internal variables, which users should not set, with two underscores: `__foo_config_path`. This includes `register` and `set_fact` results, because they stay in the namespace after the role ends.
- Prefix tags with the role name, or a distinctive, descriptive prefix.
- Never use dashes in role names; collections reject them.

Ansible has no variable namespaces. The prefix is the namespace.

## ROLE-19: prefix names in sub-task files

When `tasks/main.yml` includes `tasks/sub.yml`, name tasks in `sub.yml` like this:

```yaml
- name: sub | Ensure the config directory exists
  ansible.builtin.file:
    path: /etc/foo
    state: directory
    mode: "0755"
```

The log shows `TASK [foo : sub | Ensure the config directory exists]`, so you can find the file without rerunning at `-vv`.

## ROLE-22: package roles in a collection

A collection ships many roles as one unit, lets roles share plugins instead of copying them into each role's `library/`, and gives the roles a namespace.
See the Ansible guide on [migrating roles to collections](https://docs.ansible.com/ansible/devel/dev_guide/migrating_roles.html).
