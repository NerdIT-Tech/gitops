# Source: Red Hat Good Practices for Ansible

Where the ansible-* skills come from, the pinned upstream version, and how to refresh them.

- Repository: <https://github.com/redhat-cop/automation-good-practices>
- Published guide: <https://redhat-cop.github.io/automation-good-practices/>
- Pinned commit: `fb5fcd6f03c544909dbad352a352b421c41d7203` (2026-09-09)

The upstream repository has no license file.
These skills therefore paraphrase the guidelines and write their own examples instead of copying text.
Each reference file names the upstream `.adoc` file it covers in its `source:` frontmatter.

## Section map

| Upstream file | Skill | Reference |
|---|---|---|
| `structures/README.adoc` | `ansible-structure` | `references/structures.md` |
| `naming_conventions/README.adoc` | `ansible-structure` | `references/naming.md` |
| `collections/README.adoc` | `ansible-structure` | `references/collections.md` |
| `plugins/README.adoc` | `ansible-structure` | `references/plugins.md` |
| `roles/README.adoc` | `ansible-roles` | `references/design.md`, `references/platforms.md`, `references/variables-and-docs.md`, `references/check-mode.md` |
| `playbooks/README.adoc` | `ansible-playbooks-inventories` | `references/playbooks.md` |
| `inventories/README.adoc` | `ansible-playbooks-inventories` | `references/inventories.md` |
| `coding_style/README.adoc` | `ansible-coding-style` | `references/yaml-and-jinja.md`, `references/tasks-and-modules.md` |
| `git_workflow/README.adoc` | `ansible-lifecycle` | `references/git-workflow.md` |
| `testing/README.adoc` | `ansible-lifecycle` | `references/testing.md` |
| `cicd_and_promotion/README.adoc` | `ansible-lifecycle` | `references/cicd.md` |
| `security/README.adoc` | `ansible-lifecycle` | `references/security.md` |
| `aap_configuration/README.adoc` | `ansible-aap-config` | `references/aap-config.md` |

## Refresh

1. Clone upstream into an empty scratch directory.
2. Run `git diff <pinned>..<new> --stat -- '*.adoc'` to see which sections changed.
3. For each changed section, update the rules in the skill's `SKILL.md` and its reference, using the section map.
4. Keep rule IDs stable. Add new rules at the end of their prefix; mark removed rules `(withdrawn)` instead of renumbering.
5. Update the pinned commit above. It lives only here.
