---
name: ansible-aap-config
description: Red Hat good practices for managing Ansible Automation Platform (AAP, formerly Tower or AWX controller) configuration as code with the infra.aap_configuration collection. Covers declaring all AAP objects in Git, the dispatch role and its order, environment group_vars layout, shared-resource files versus job-template bundles, secrets in CaC, pinning the collection, idempotency and check mode, applying through CI/CD, AAP resource naming patterns, and credential objects. Use when creating or reviewing an AAP configuration-as-code repository, job templates, workflows, credentials, or execution environment definitions.
---

# AAP configuration as code: Red Hat good practices

Use this skill to manage Ansible Automation Platform objects declaratively from Git.
Source: [Good Practices for Ansible](../ansible-good-practices/SOURCE.md), Part III, plus the AAP parts of "Naming conventions" and "Security".
For a review across topics, start at `ansible-good-practices`.

## Rules

Detail: [references/aap-config.md](references/aap-config.md)

- **AAP-01** Define every AAP object (organizations, teams, credentials, projects, inventories, job templates, workflows, execution environments, schedules, settings) as YAML in Git and apply it with `infra.aap_configuration`. Make no UI changes for anything code can express.
- **AAP-02** Apply configuration with the `infra.aap_configuration.dispatch` role, which orders objects by dependency. Do not call the per-object roles yourself.
- **AAP-03** Lay out the repository as an inventory: shared settings in `group_vars/all/`, per-environment settings in `group_vars/aap_dev/`, `aap_qa/`, `aap_prod/`.
- **AAP-04** Put shared resources (organizations, teams, credentials, inventories, schedules, labels) in one file per object type. Put tightly coupled resources (execution environment, project, job template) together in one job-template bundle file, so they change in one commit.
- **AAP-05** Never put a plain-text secret in a credential definition: use an environment lookup or an encrypted file.
- **AAP-06** Pin `infra.aap_configuration` to one exact version in `collections/requirements.yml`, never a range. Upgrade deliberately.
- **AAP-07** Prove idempotency (the second run shows `changed=0`) and preview production with `--check --diff` before applying.
- **AAP-08** Apply configuration from CI/CD pipelines on Git events, not by hand from a workstation.
- **AAP-09** Name AAP resources in lowercase with underscores and an organization prefix, following the per-type patterns in the reference.
- **AAP-10** Job templates reference credential objects by name; playbooks and variables never contain credential values.

## In this repo

This repo has no AAP: `mise` tasks run `ansible-playbook` directly against the one Cluster.
Use this skill only if AAP or AWX is added. In that case:

- It runs Configuration only; OpenTofu keeps Provisioning ([ADR 0001](../../../docs/adr/0001-split-provisioning-and-configuration-by-ownership.md)).
- AAP-05 secrets come from the Secrets file through `sops exec-env`, not Ansible Vault.
- AAP-06 matches the pin rule in `AGENTS.md`.
- AAP-03's per-environment groups shrink to one, because the Cluster is the only environment.

## Check

1. Run `mise run lint`.
2. Is `infra.aap_configuration` pinned to an exact version (AAP-06)?
3. Does any credential definition hold a literal secret (AAP-05, AAP-10)?
4. Do all resource names match the AAP-09 patterns?
5. Report findings in the format in `ansible-good-practices`.

## References

- [references/aap-config.md](references/aap-config.md): dispatch order, repository layout, bundle files, naming patterns, and examples. Read when building or changing an AAP configuration repository.
