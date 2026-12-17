---
name: ansible-roles
description: Red Hat good practices for writing Ansible roles. Covers role design (function not implementation, entry-point interface, loose coupling), variable naming and prefixes, defaults versus vars, argument_specs validation, providers, multiple distributions and versions (vars/ files, first_found tasks, role_path, ansible_facts bracket form), templates, README contents, group names as parameters, sub-task name prefixes, check mode, idempotency, semantic versioning, and packaging in collections. Use when creating, changing, or reviewing a role or anything under roles/.
---

# Ansible roles: Red Hat good practices

Use this skill to design, write, or review an Ansible role.
Source: [Good Practices for Ansible](../ansible-good-practices/SOURCE.md), section "Roles good practices".
For a review across topics, start at `ansible-good-practices`. YAML and task style rules are in `ansible-coding-style`.

## Rules

### Design and interface

Detail: [references/design.md](references/design.md)

- **ROLE-01** Design a role around the function it delivers, not the software behind it: one `timesync` role picks chrony or ntpd itself. Split roles only when implementations diverge too far. Give each role one guaranteed outcome.
- **ROLE-02** Give consumers a functional interface, so they never need internal role or task file names. An entry-point role lets you change internals without breaking playbooks.
- **ROLE-03** Put content shared by several roles in one reusable role (often `common`). Keep roles loosely coupled and arranged as a hierarchy.
- **ROLE-04** Start new roles from a skeleton (`ansible-galaxy role init`, or a team skeleton) so every role has the same tree.
- **ROLE-05** Tag releases with semantic versions in strict `X.Y.Z` form. Stay on `0.y.z` until the interface is stable.
- **ROLE-22** Package roles in a collection: one distribution unit, shared plugins, and a namespace.

### Naming inside a role

Detail: [references/design.md](references/design.md)

- **ROLE-06** Prefix every default, argument, module, and tag with the role name (`ntp_servers`, not `servers`). Prefix internal variables, including `register` and `set_fact` results, with two underscores (`__ntp_conf_path`). Ansible has no namespaces, and role variables outlive the role.
- **ROLE-19** In sub-task files, start task names with a short file marker: `sub | Ensure X`. Logs then show which file a task came from.

### Platforms and providers

Detail: [references/platforms.md](references/platforms.md)

- **ROLE-07** For a function with several implementations, accept `<role>_provider`. If it is unset, keep the provider already running; if none runs, pick the OS default. Export `<role>_provider_os_default`.
- **ROLE-08** Never test distribution or version inside tasks. Put per-platform values in `vars/` files.
- **ROLE-09** Load platform variables from `tasks/set_vars.yml`, least to most specific (`os_family`, `distribution`, `distribution_major_version`, `distribution_version`), loading only files that exist. Gather the minimal facts first if they are missing.
- **ROLE-10** Run platform tasks once for the most specific match: `include_tasks` with `lookup('first_found')`, most to least specific, with a `default.yml` or `skip: true`.
- **ROLE-11** Put each provider's tasks in its own file and include it by the provider variable.
- **ROLE-12** Include files by absolute path under `{{ role_path }}` whenever the name holds a variable. Otherwise Ansible may find a file in the calling role.
- **ROLE-13** Read facts as `ansible_facts['distribution']`, never the injected `ansible_distribution`.

### Variables, templates, and docs

Detail: [references/variables-and-docs.md](references/variables-and-docs.md)

- **ROLE-14** Start each template with `{{ ansible_managed | comment }}`. Never write timestamps into managed files. Keep `backup: true`. State at the top of the README which files the role replaces instead of edits.
- **ROLE-15** Declare every input in `defaults/main.yml` and document it. If no safe default exists, list it commented out so the role fails when it is unset. Put constants and large lists in `vars/main.yml`, and never put user-facing defaults there. Do not use the `default()` filter for role inputs.
- **ROLE-16** Write a README for every role: an example playbook, the argument specs, user-facing capabilities, the unit of automation, the outcome, rollback abilities, and whether it is idempotent and atomic.
- **ROLE-17** In docs, use fully qualified role names and documentation-only addresses (RFC 5737, RFC 7042, RFC 3849).
- **ROLE-18** Do not hard-code inventory group names. Take a host list or the group name as a role input.
- **ROLE-20** Define `meta/argument_specs.yml` so the role validates its inputs and fails fast.

### Check mode and idempotency

Detail: [references/check-mode.md](references/check-mode.md)

- **ROLE-21** Make the role pass check mode and report no change when nothing would change. A second run with the same inputs must change nothing. Give every `command` or `shell` task `changed_when`, and make read-only tasks run in check mode. If check mode cannot work, say why in the README.

## In this repo

- Roles configure Nodes and Guests. They never create or destroy Proxmox objects; that is OpenTofu's job ([ADR 0001](../../../docs/adr/0001-split-provisioning-and-configuration-by-ownership.md)).
- ROLE-17 also protects privacy: never put real homelab addresses, host names, or token IDs in role docs or examples.
- ROLE-18: target Guests through the `tag<name>` groups that OpenTofu tags create, passed in as a role input, not as a group name hard-coded in the role.
- ROLE-21 is how agents test here: an agent may run `mise run check` (`--check --diff`) but never `mise run configure`. A role that breaks check mode cannot be verified by an agent.
- Secrets reach roles as environment lookups from `sops exec-env`. See `ansible-lifecycle`, section "In this repo".

## Check

1. Run `mise run lint` (yamllint and ansible-lint).
2. Run `mise run check`. It must succeed, and its diff must show only intended changes (ROLE-21). It needs the age key: if `/run/age/keys.txt` is missing, ask the user to run `mise run unlock`.
3. Search for unprefixed inputs: every top-level key in `defaults/main.yml` starts with `<role>_` (ROLE-06).
4. Search tasks for `ansible_distribution`, `ansible_os_family`, and `when:` tests on distribution (ROLE-08, ROLE-13).
5. Do `README.md` and `meta/argument_specs.yml` exist and match `defaults/main.yml` (ROLE-15, ROLE-16, ROLE-20)?
6. Report findings in the format in `ansible-good-practices`.

## References

- [references/design.md](references/design.md): design, interface, naming, versioning, and packaging with examples. Read when creating a role or changing its interface.
- [references/platforms.md](references/platforms.md): the `set_vars.yml`, `first_found`, and provider patterns. Read when a role must support more than one distribution, version, or implementation.
- [references/variables-and-docs.md](references/variables-and-docs.md): defaults versus vars, templates, README contents, group names, argument specs. Read when adding inputs, templates, or docs.
- [references/check-mode.md](references/check-mode.md): check mode and idempotency pitfalls and fixes. Read when a task uses `command`, `shell`, or `register`.
