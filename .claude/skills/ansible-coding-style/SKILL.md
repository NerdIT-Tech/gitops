---
name: ansible-coding-style
description: Red Hat good practices for Ansible coding style in YAML, Jinja2, and tasks. Covers naming (snake_case, imperative task names, no numbering), YAML layout (two-space indent, indented lists, true/false, quoting, .yml), line wrapping with >- and Jinja, FQCN modules, command versus shell, bare variables with | bool, bracket notation, set_fact and variable scope, ignore_errors, handlers instead of "is changed", meta end_play, lineinfile versus template, copy versus template, .j2 names, package lists, type casting, and !unsafe. Use when writing or reviewing any Ansible YAML, task, handler, template, or Jinja2 expression.
---

# Ansible coding style: Red Hat good practices

Use this skill whenever you write or review Ansible YAML, tasks, or Jinja2.
Source: [Good Practices for Ansible](../ansible-good-practices/SOURCE.md), section "Coding style".
For a review across topics, start at `ansible-good-practices`.
Upstream advises starting with a small set of rules and adding more as needed; treat CS rules as defaults, not a gate.

## Rules

### Naming

Detail: [references/yaml-and-jinja.md](references/yaml-and-jinja.md)

- **CS-01** Use valid Python identifiers in `snake_case` for files, variables, arguments, and dictionary keys. Use no special characters but `_`.
- **CS-02** Choose descriptive names; do not abbreviate more than needed. The pattern `object[_feature]_action` sorts well.
- **CS-03** Do not number roles or playbooks.
- **CS-04** Name every play, task, and block.
- **CS-05** Write task names in the imperative: "Ensure the service is running".
- **CS-06** Avoid abbreviations; where unavoidable, write them in capitals.
- **CS-07** Use positive boolean names (`foo_enabled`, not `foo_disabled`) to avoid double negatives.

### YAML and Jinja2

Detail: [references/yaml-and-jinja.md](references/yaml-and-jinja.md)

- **CS-08** Indent two spaces, and indent list items under their key.
- **CS-09** Split long lines: `>-` for folded strings (not `>`, which adds a newline), a list for `and`-ed `when` conditions, and line breaks inside Jinja.
- **CS-10** Make every playbook and role pass `ansible-playbook --syntax-check`.
- **CS-11** Write module arguments as YAML mappings, never `key=value`.
- **CS-12** Write booleans as `true` and `false`, never `yes`, `no`, `True`, or `False`.
- **CS-13** Prefer descriptive task names to comments. Document variables in `defaults/` and `vars/`.
- **CS-14** Put one space inside Jinja delimiters: `{{ foo }}`, `{{ foo | default('x') }}`.
- **CS-15** Use the `.yml` extension, not `.yaml`.
- **CS-16** Quote YAML strings with double quotes and Jinja string literals with single quotes. Leave keyword-like values (`present`, `absent`) unquoted; quote user-facing text (names, descriptions, messages).
- **CS-17** Write YAML, not JSON, unless the file is generated or JSON is clearer.
- **CS-18** Split long Jinja templates into several templates along logical sections.
- **CS-19** Use templates for text, and filter plugins (Python) to build or transform structured data.
- **CS-20** Mark literal strings that contain `{{` or `{` with `!unsafe` so Jinja does not evaluate them.

### Tasks and modules

Detail: [references/tasks-and-modules.md](references/tasks-and-modules.md)

- **CS-21** Use fully qualified collection names (FQCN) for every module and plugin: `ansible.builtin.copy`.
- **CS-22** Make every task idempotent. Remember that variables evaluate lazily.
- **CS-23** Prefer a dedicated module to `command`, and `command` to `shell`. Justify every `command` or `shell` in a comment, and give it `changed_when` (and `check_mode` where needed).
- **CS-24** Add `| bool` to bare variables in `when`.
- **CS-25** Split large or deeply nested task files into smaller files.
- **CS-26** Read values with bracket notation: `item['key']`, not `item.key`.
- **CS-27** Never use `meta: end_play`; use `meta: end_host` if you must stop.
- **CS-28** Put any Jinja in a task name at the end of the name. Never template play names, and never use the loop variable in a looped task's name.
- **CS-29** Never override a role default, var, or input with `set_fact`; use a different name.
- **CS-30** Give variables the smallest scope that works. Avoid `set_fact`; prefer block and task vars.
- **CS-31** Treat `ignore_errors: true` as a smell, especially in tests, where it silences asserts.
- **CS-32** Use `match`, `search`, or `regex` instead of the Jinja `eq`, `equalto`, or `==` tests where old Jinja (before 2.10) must work.
- **CS-33** React to changes with handlers, not `when: result is changed`.
- **CS-34** Use `include_*` and `import_*` to share one `when` or loop across several tasks, or to split a large role into stages.
- **CS-35** Pass whole lists to modules that accept them (`name: "{{ foo_packages }}"`) instead of looping one item at a time.
- **CS-36** Use generic modules (`package`, `service`) when the task is the same everywhere; use the specific module (`apt`, `dnf`) when you must branch by platform anyway.
- **CS-37** Avoid `lineinfile`. Prefer a dedicated module, `ini_file`, `blockinfile`, or `template`, and justify any `lineinfile` in a comment.
- **CS-38** Use `template` for file pushes; keep `copy` for static files, binaries, and remote copies.
- **CS-39** Name templates after the destination file with `.j2` appended (`nginx.conf.j2`), without copying the destination's full path.
- **CS-40** Cast user-supplied numbers and booleans with `int`, `float`, or `bool` before comparing or doing arithmetic.

## In this repo

- `.yamllint` allows only `true` and `false` (CS-12 is enforced) and disables `line-length`. Wrap lines for readability (CS-09); the linter will not force it.
- There is no `.ansible-lint`, so ansible-lint runs its default profile. TST-02 in `ansible-lifecycle` recommends `production`.
- CS-01 conflicts with NAM-03 in `ansible-structure` on file names. See the note in that skill.
- CS-32 guards against Jinja before 2.10 on old controllers. This repo's controller is the devcontainer, whose Ansible version `mise.toml` pins, so the rule is optional here.
- Existing files follow the style: `ansible/site.yml` names its play and task and uses `ansible.builtin.ping`.

## Check

1. Run `mise run lint`. yamllint and ansible-lint catch most CS rules.
2. Search for `shell:` or `command:` without `changed_when` and a justifying comment nearby (CS-23).
3. Search for `lineinfile`, `set_fact`, `ignore_errors`, `meta: end_play`, and `is changed` and confirm each use is justified (CS-27, CS-29 to CS-31, CS-33, CS-37).
4. Report findings in the format in `ansible-good-practices`.

## References

- [references/yaml-and-jinja.md](references/yaml-and-jinja.md): naming, YAML layout, quoting, wrapping, templates, `!unsafe`. Read when the formatting or a Jinja expression is in question.
- [references/tasks-and-modules.md](references/tasks-and-modules.md): module choice, variables and scope, conditionals, files and templates, with examples. Read when writing or reviewing tasks.
