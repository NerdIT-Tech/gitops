---
name: ansible-playbooks-inventories
description: Red Hat good practices for Ansible playbooks, inventories, and variables. Covers keeping playbooks to a list of roles, not mixing roles and tasks sections, tag design, debug verbosity, single sources of truth and dynamic inventory plugins, As-Is (facts) versus To-Be (variables), inventory as a structured directory with group_vars and host_vars, looping over inventory hosts instead of host lists, limiting variable types and precedence, and inventory variables over extra vars. Use when writing or reviewing a playbook, adding tags, editing inventory, group_vars, or host_vars, or deciding where a variable should live.
---

# Ansible playbooks and inventories: Red Hat good practices

Use this skill to write playbooks and to decide where data and variables live.
Source: [Good Practices for Ansible](../ansible-good-practices/SOURCE.md), sections "Playbooks" and "Inventories and variables".
For a review across topics, start at `ansible-good-practices`.

## Rules

### Playbooks

Detail: [references/playbooks.md](references/playbooks.md)

- **PB-01** Keep playbooks simple: ideally a list of roles. Logic goes in roles or modules, where it can be reused, and new type playbooks are then just new role lists.
- **PB-02** Use either the `roles` section or the `tasks` section (with `import_role` or `include_role`), not both. Their execution order is not obvious.
- **PB-03** Use tags only in two ways: one tag per role, named after the role, and purpose tags that do something meaningful alone. Never create a tag that is useless or destructive on its own. Document every tag.
- **PB-04** Give `debug` tasks a `verbosity` so they stay quiet in normal runs.

### Inventories and variables

Detail: [references/inventories.md](references/inventories.md)

- **INV-01** Find the single source of truth (SSOT) for each piece of data and pull it in with an inventory plugin. Keep in static inventory only what lives nowhere else. SSOTs must not overlap.
- **INV-02** Keep As-Is data (discovered: facts) apart from To-Be data (managed: variables). Confusing them makes automation believe the system already matches the desired state.
- **INV-03** Make the inventory a directory: a hosts-and-groups file with no variables, plugin configs, and `group_vars/<group>/` and `host_vars/<host>/` directories holding several files each. Name variable files after the role they steer; keep connection settings in `ansible.yml`.
- **INV-04** To act on many hosts, target them through the inventory, not a variable holding a list of hosts. You keep parallelism, throttling, `--limit`, and group inheritance.
- **INV-05** Restrict variable types to role defaults, inventory vars, facts, role vars, scoped vars, and runtime vars. Avoid play vars, `vars_files`, `include_vars` in plays, role and include params, and extra vars. Twenty-two precedence levels are too many to reason about.
- **INV-06** Describe the desired state in inventory variables, never in extra vars. Use extra vars only for troubleshooting, debugging, validation, and safety switches.

## In this repo

- The inventory is `ansible/inventory/`: `nodes.yml` lists Nodes statically, and `proxmox.yml` reads Guests from the Proxmox API with `community.proxmox.proxmox` (INV-03).
- INV-01: the Proxmox API is the SSOT for which Guests exist. OpenTofu writes Guest tags, and the plugin turns each tag into a `tag<name>` group. To target a new kind of Guest, add a tag in `tofu/`, not a host entry in Ansible.
- INV-02: Guest size (CPU, memory, disk) is To-Be in OpenTofu and As-Is in Proxmox facts. Ansible reads it and never corrects it; that would be Provisioning ([ADR 0001](../../../docs/adr/0001-split-provisioning-and-configuration-by-ownership.md)).
- INV-04: the upstream example provisions VMs from an inventory loop. Here OpenTofu provisions, so apply the rule to Configuration only.
- INV-06: `mise run check` and `mise run configure` take no extra vars. Keep it that way; put desired state in `group_vars`.
- Secrets reach the inventory as `lookup('ansible.builtin.env', ...)` from `sops exec-env`. Never write a secret value into `group_vars` or `host_vars`.

## Check

1. Run `mise run lint`.
2. Run `mise run check`. It resolves the inventory, including the Proxmox plugin, through `sops exec-env`. If you need to see the group graph, ask the user before you run `ansible-inventory` yourself: `AGENTS.md` allows only `lint`, `plan`, and `check` without asking.
3. Does each playbook use only `roles` or only `tasks` (PB-02)? Is every tag a role name or a documented purpose tag (PB-03)?
4. Do the hosts-and-groups files define any variables (INV-03)? Does any variable hold a list of host names used in a loop (INV-04)?
5. Report findings in the format in `ansible-good-practices`.

## References

- [references/playbooks.md](references/playbooks.md): role-list playbooks, tag patterns with `import_role` and `include_role`, debug verbosity. Read when writing a playbook or adding tags.
- [references/inventories.md](references/inventories.md): SSOTs, As-Is and To-Be, directory layout, the host-loop anti-pattern, and the simplified precedence order. Read when changing inventory or placing a variable.
