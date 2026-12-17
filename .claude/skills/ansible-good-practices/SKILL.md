---
name: ansible-good-practices
description: Entry point for writing or reviewing Ansible content against Red Hat's Good Practices for Ansible (redhat-cop/automation-good-practices). Routes to the topic skills (structure and naming, roles, playbooks and inventories, coding style, lifecycle and security, AAP configuration as code) and defines the review procedure and finding format. Use when asked to review Ansible code, audit a playbook, role, inventory or collection, "check this against good practices", or when unsure which ansible-* skill applies.
---

# Ansible good practices: router and review

This skill routes Ansible work to the topic skill that covers it, and defines how to review against all of them.
The rules come from Red Hat's [Good Practices for Ansible](SOURCE.md), paraphrased.
They are _good_, not _best_, practices: break one on purpose, and write down why where it breaks.

## Route by task

| You are...                                                                                                                 | Load                            |
| -------------------------------------------------------------------------------------------------------------------------- | ------------------------------- |
| Deciding what is a playbook, a role, or a collection; naming repos, files, branches; writing collections or Python plugins | `ansible-structure`             |
| Writing or changing a role: interface, variables, platforms, providers, templates, check mode, README                      | `ansible-roles`                 |
| Writing a playbook, using tags, or laying out inventory and variables                                                      | `ansible-playbooks-inventories` |
| Writing any YAML, Jinja2, or task: naming, quoting, modules, line wrapping                                                 | `ansible-coding-style`          |
| Branching, versioning, testing (lint, Molecule, pytest), CI/CD, secrets, security                                          | `ansible-lifecycle`             |
| Managing Ansible Automation Platform (AAP) objects as code                                                                 | `ansible-aap-config`            |
| Choosing a module, role, or collection, or tempted to write a `command` or `shell` task                                    | `ansible-module-sourcing`       |

Most edits need `ansible-coding-style` plus one other skill.
Load only the skills the change touches.

## Review procedure

1. List the files in scope. For a branch, use `git diff --name-only main...HEAD -- ansible/`.
2. Map each file to its skills with the table above. A role touches `ansible-roles` and `ansible-coding-style`; an inventory file touches `ansible-playbooks-inventories`.
3. Read each loaded skill's `## In this repo` section first. Where it overrides a rule, the override wins.
4. Check each file against the rule IDs in the loaded skills. Open a skill's `references/` file only for a rule you need to apply in detail.
5. Run the checks the skills name. An agent may run `mise run lint` and `mise run check` without asking; never `mise run configure`.
6. Report findings in the format below, most severe first.

## Finding format

One row per finding. Cite the rule ID so the reader can look it up.

```markdown
| Rule    | Where                                 | Problem                      | Fix                     |
| ------- | ------------------------------------- | ---------------------------- | ----------------------- |
| ROLE-06 | ansible/roles/ntp/defaults/main.yml:3 | `servers` has no role prefix | Rename to `ntp_servers` |
```

Then a one-line verdict: `pass`, or `fail: <count> findings, <count> blocking`.
A finding is blocking when it breaks idempotency, check mode, or secret handling, or fails `mise run lint`.

## Principles behind the rules

The guide grounds its rules in the "Zen of Ansible": prefer clear, concise, simple, and declarative content; playbooks are not programs; serve the user; use convention over configuration; if it is hard to explain, it is a bad idea.
When no rule fits, decide by these.

## Maintain these skills

- [SOURCE.md](SOURCE.md): upstream repository, pinned commit, and how to refresh.
- [templates/topic-skill.md](templates/topic-skill.md): copy it to add a topic skill.
