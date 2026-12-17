---
name: ansible-structure
description: Red Hat good practices for structuring and naming Ansible content and for writing collections and Python plugins. Covers the landscape, type, function, and component hierarchy (what becomes a workflow, playbook, role, or task file), naming for repositories, playbook files, branches and commits, collection layout, variables, README, and license, and plugin and module code (docs, docstrings, type hints, pytest, module_utils, error messages). Use when deciding where new Ansible code goes, splitting or merging roles, naming files or repos, creating a collection, or writing a custom module, filter, or plugin.
---

# Ansible structure, naming, collections, and plugins: Red Hat good practices

Use this skill to decide where Ansible content goes, what to call it, and how to package and write collections and plugins.
Source: [Good Practices for Ansible](../ansible-good-practices/SOURCE.md), Part I and the collections and plugins sections of Part II.
For a review across topics, start at `ansible-good-practices`.

## Rules

### Structure

Detail: [references/structures.md](references/structures.md)

- **STR-01** Map content to four levels: a _landscape_ (everything deployed together) is a workflow or a playbook that imports type playbooks; a _type_ is one playbook, and every host has exactly one type; a _function_ is a role; a _component_ is a task file inside the function role. A shared, consistent structure is what makes other people's code reusable.
- **STR-02** Promote a component to its own role when it grows too big for one task file, or when another type needs it.
- **STR-03** Write one playbook per type. Never ship numbered playbooks that must run in a given order.
- **STR-04** Bend these rules for good reasons, not from ignorance, and agree each exception with the team.

### Naming

Detail: [references/naming.md](references/naming.md)

- **NAM-01** Make names descriptive, consistent, and concise. Use one separator style per context and one YAML extension (`.yml`). Abbreviate only with widely known short forms (`dev`, `prod`, `config`, `ee`).
- **NAM-02** Name repositories `{purpose}-{type}`: lowercase, hyphens, under 50 characters.
- **NAM-03** Name playbook files verb-first (`deploy-webapp.yml`, `backup-database.yml`); a `pb_` prefix is optional. Name variable files after the category they hold.
- **NAM-04** Name branches `{type}/{description}` (`feature/add-ntp-role`, `fix/inventory-syntax`) and write commit subjects as conventional commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`).
- **NAM-05** Never use dashes in role or collection names: collections reject them. Use underscores.
- **NAM-06** Name AAP resources lowercase with underscores and an organization prefix. The per-type patterns live in `ansible-aap-config` (AAP-09).

### Collections

Detail: [references/collections.md](references/collections.md)

- **COL-01** Group roles into collections at the type or landscape level, not one collection per role. Collections are the unit of distribution and of execution environments.
- **COL-02** For a setting shared across a collection, give each role its own prefixed default that reads the collection-wide variable (`alpha_no_log: "{{ mycollection_no_log | default(true) }}"`). Roles stay reusable outside the collection, and each role keeps its own default. Document collection-wide variables in the collection README.
- **COL-03** Put a README in the collection root: purpose, a link to the license, supported `ansible-core` versions, and required Python libraries or SDKs. Generate plugin docs from the code.
- **COL-04** Put a `LICENSE` or `COPYING` file in the collection root. Note any file with a different license in that file's header.

### Plugins and modules

Detail: [references/plugins.md](references/plugins.md)

- **PLG-01** Follow the Ansible module and developer guides and PEP 8. Give each file and function a comment that states its intent.
- **PLG-02** Document every plugin, of every type: inputs, outputs, and usage examples.
- **PLG-03** Write Sphinx (reST) docstrings for every class and function, public and private: params, returns, raises, yields.
- **PLG-04** Add Python type hints.
- **PLG-05** Write unit tests with pytest, not unittest.
- **PLG-06** Pick one style for hand-written argument specs (one nested dictionary, or several composed ones) and use it across the collection.
- **PLG-07** Keep each plugin's entry file small. Move reusable code to `module_utils/` (modules) or `plugin_utils/` (other plugins).
- **PLG-08** Scaffold new plugins with `ansible.plugin_builder`.
- **PLG-09** Make error messages specific. Use `fail_json` with the values that failed, `warn` and `deprecate` for non-fatal notices, and `Display` with a verbosity level for detail.

## In this repo

- Ansible does Configuration only. OpenTofu does Provisioning ([ADR 0001](../../../docs/adr/0001-split-provisioning-and-configuration-by-ownership.md)). The upstream example's "virtual machine" function role belongs in `tofu/`, never in an Ansible role.
- Types map to inventory groups: the `nodes` group, and the `tag<name>` groups that OpenTofu tags create for Guests. The landscape is `ansible/site.yml`.
- Use the vocabulary in [CONTEXT.md](../../../CONTEXT.md): Node, Guest, Cluster, not host, VM, or environment, in names and docs.
- NAM-03 conflicts with CS-01 in `ansible-coding-style`: one says hyphens in file names, the other snake_case. Follow what files in `ansible/` already use. If nothing sets it yet, ask the user and record the choice in `AGENTS.md`.
- NAM-04: the git history uses plain imperative subjects, not conventional commits. Follow the history unless the user adopts conventional commits.

## Check

1. Run `mise run lint`.
2. Does each new file sit at the level STR-01 gives it, and does each host get exactly one type playbook?
3. Do role and collection names use underscores only (NAM-05)?
4. For a collection: do `README.md` and `LICENSE` exist at its root (COL-03, COL-04)?
5. For Python: does `pytest` pass on the plugin's unit tests (PLG-05)?
6. Report findings in the format in `ansible-good-practices`.

## References

- [references/structures.md](references/structures.md): the four-level hierarchy with a worked example. Read when placing new content or splitting a role.
- [references/naming.md](references/naming.md): naming patterns with good and bad examples. Read when naming a repo, file, or branch.
- [references/collections.md](references/collections.md): collection variables, README, and license. Read when creating or packaging a collection.
- [references/plugins.md](references/plugins.md): Python plugin conventions with examples. Read when writing a module, filter, lookup, or other plugin.
