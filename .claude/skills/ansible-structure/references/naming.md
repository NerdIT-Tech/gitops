---
source: naming_conventions/README.adoc
rules: NAM-01..NAM-06
---

# Naming: repositories, files, branches, commits

Detail for rules NAM-01 to NAM-06.
Names for variables, tasks, and templates are in `ansible-coding-style` (CS-01 to CS-07) and `ansible-roles` (ROLE-06).

## NAM-01: descriptive, consistent, concise

Consistent names lower the effort to read, search, and onboard.
Choose one convention per context and keep it:

| Context | Separator | Example |
|---|---|---|
| Repository | hyphen | `homelab-iac` |
| Playbook file | hyphen (see the conflict note in the skill) | `configure-nodes.yml` |
| Git branch | hyphen after the type | `feature/add-ntp-role` |
| AAP resource | underscore | `ops_configure_nodes_all` |

Use `.yml` everywhere; do not mix in `.yaml`.
Abbreviate only with short forms everyone knows: `aap`, `ee`, `config`, `dev`, `prod`, `qa`.

Bad: `HomelabIAC` (mixed case repo), `Configure Nodes` (spaces in an AAP name), `configure_nodes.yml` next to `deploy-app.yml` (mixed separators).

## NAM-02: repositories

Pattern `{purpose}-{type}`, lowercase, hyphens, under 50 characters.
Good: `automation-playbooks`, `aap-config-as-code`, `automation-ee-base`.
Bad: `AutomationPlaybooks`, `my_playbooks`.

## NAM-03: playbook and variable files

Playbooks: `{verb}-{noun}.yml`, so a file listing tells you what each one does.
Good: `deploy-webapp.yml`, `patch-systems.yml`, `backup-database.yml`.
Bad: `webapp.yml`, `database.yml`.

Some teams prefix playbooks with `pb_` (`pb_deploy-webapp.yml`) so tools can select playbooks among many YAML files.

Name variable files after the category they contain: `credentials.yml`, `organizations.yml`.

## NAM-04: branches and commits

Branches: `{type}/{description}`: `feature/add-webserver-role`, `fix/inventory-syntax-error`, `hotfix/security-patch`.
Bad: `new-feature`, `my-branch`.

Commits: conventional commits, `{type}: {description}`.
Good: `feat: add ntp role with molecule tests`, `fix: correct ssh timeout`.
Bad: `added stuff`, `fixes`, `update`.

Structured names let tools build changelogs and releases.

## NAM-05: no dashes in role or collection names

Collection and role names must be valid Python identifiers.
A role named `base-os` breaks once you package it in a collection. Name it `base_os`.

## NAM-06: AAP resources

All AAP resource names are lowercase with underscores and carry a short organization prefix (`eng_`, `ops_`), so ownership is visible and names do not collide.
The per-type patterns are in `ansible-aap-config`, rule AAP-09.
