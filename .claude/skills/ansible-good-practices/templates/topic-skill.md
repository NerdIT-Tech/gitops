---
name: ansible-<topic>
description: <What the skill covers, from which upstream sections, and the trigger phrases: "Use when writing, changing, or reviewing ...">
---

<!-- Copy to .claude/skills/ansible-<topic>/SKILL.md; the relative links resolve from there. -->

# Ansible <topic>: Red Hat good practices

<One sentence: what this skill is for.>
Source: [Good Practices for Ansible](../ansible-good-practices/SOURCE.md), section <upstream section>.
For a review across topics, start at `ansible-good-practices`.

## Rules

<One line per rule, imperative, with its reason in one clause. Prefix IDs per upstream section (ROLE-, PB-, INV-, and so on). Never renumber.
Group rules under a heading per reference file. In the reference, give each rule a heading that starts with its ID, so `grep -n 'XXX-01' references/` finds it.>

### <Group>

Detail: [references/<file>.md](references/<file>.md)

- **XXX-01** <Rule.> <Why, in one clause.>

## In this repo

<Where this repo's AGENTS.md, CONTEXT.md, or ADRs override or narrow a rule. Overrides win.>

## Check

1. Run `mise run lint`.
2. <Topic-specific checks, as commands or yes/no questions tied to rule IDs.>
3. Report findings in the format in `ansible-good-practices`.

## References

- [references/<file>.md](references/<file>.md): <what it holds>. Read when <condition>.
