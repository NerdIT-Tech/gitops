---
source: coding_style/README.adoc
rules: CS-01..CS-20
---

# Naming, YAML, and Jinja2

Detail for rules CS-01 to CS-20.

## CS-01 to CS-07: naming

- **CS-01** Names must be valid Python identifiers. A dash or dot in a variable or key name is confusing in Jinja (`foo.bar-baz` is subtraction) and may stop working: Ansible has dropped invalid names before.
- **CS-02** Use long, readable names. `object[_feature]_action` sorts related roles and playbooks together: `nginx_tls_configure`, `nginx_tls_renew`.
- **CS-03** Numbers (`01_base.yml`) assume an order that future reuse will not respect.
- **CS-04, CS-05** Name every play, block, and task, in the imperative: `Ensure chrony is running`, not `chrony`.
- **CS-06** If you must abbreviate, use capitals: `Configure DNS`.
- **CS-07** `when: not webserver_disabled` is a double negative. Name it `webserver_enabled`.

## CS-08: indentation

Two spaces. Indent list items under their key:

```yaml
example_list:
  - one
  - two
```

Not:

```yaml
example_list:
- one
- two
```

## CS-09: long lines

Teams usually cap lines at 120 to 150 characters; ansible-lint's YAML rule defaults lower. Wrap instead of adding `# noqa`.

Folded strings: use `>-`. Plain `>` appends a newline, which silently breaks values such as file names.

```yaml
- name: Run a long command
  ansible.builtin.command: >-
    foo-admin --config /etc/foo/foo.conf
    --verbose --timeout 30
  changed_when: false
```

`and`-ed conditions: use a list.

```yaml
when:
  - foo_config is defined
  - foo_enabled | bool
```

Jinja ignores whitespace and newlines inside `{{ }}`, so break long expressions:

```yaml
- name: Wrap a long expression
  ansible.builtin.set_fact:
    __foo_hosts: "{{ groups['web'] |
      map('extract', hostvars, 'ansible_host') |
      list }}"
```

In `when`, `that`, `failed_when`, and `changed_when`, write bare Jinja with no `{{ }}`.

If the key is already long or deeply indented, open with `"{{` and start the expression on the next line.

For long values that must not gain spaces, such as URLs, end each line with `\` inside a double-quoted string; YAML joins the parts with no space:

```yaml
url: "https://{{ foo_host }}:\
  {{ foo_port }}\
  {{ foo_path }}"
```

To avoid repeating a long sub-expression, compute it once in a task-level variable:

```yaml
- name: Set derived values
  ansible.builtin.set_fact:
    foo_first: "{{ __digest | first }}"
    foo_count: "{{ __digest | length }}"
  vars:
    __digest: "{{ foo_long_variable_name | some_filter }}"
```

## CS-10: syntax check

Every role and playbook must pass `ansible-playbook --syntax-check` at minimum.

## CS-11: YAML arguments

```yaml
- name: Print a message
  ansible.builtin.debug:
    msg: This is the way.
```

Never `ansible.builtin.debug: msg="not this way"`.

## CS-12: booleans

Use `true` and `false`. YAML 1.2 allows only these; `yes`, `no`, `True`, and `False` are YAML 1.1 extensions that would need a migration later.

## CS-13: comments

Let the task name say what a task does. Document variables where they are defined, in `defaults/` and `vars/`.

## CS-14: Jinja spacing

`{{ variable_name }}` and `{{ variable_name | default('x') }}`, with one space inside each delimiter.

## CS-15: file extension

Use `.yml`, as `ansible-galaxy role init` does.

## CS-16: quoting

- Double quotes for YAML strings; single quotes for string literals inside Jinja: `"{{ foo | default('bar') }}"`.
- No quotes for keyword-like values: `state: present`.
- Quotes for text users read: `name: "Ensure the web server is running"`, `msg: "..."`, `description: "..."`.

## CS-17: YAML over JSON

JSON is valid YAML, but readers expect YAML. Use JSON only for generated files or when it is clearly easier to read.

## CS-18, CS-19: templates

- Split a long Jinja template along its logical sections and include the parts as needed.
- Templates make text. To build or transform structured data, write a filter plugin in Python, which has the tools for it, and keep tasks readable.

## CS-20: `!unsafe` for literal braces

Ansible evaluates any string containing `{{` as a template. Strings meant literally, such as regexes, PromQL, or another tool's templates, need protection:

```yaml
vars:
  prometheus_query: !unsafe "rate(http_requests_total{job='api'}[5m])"
  grafana_title: !unsafe "{{ server }}"
  grafana_title_alt: "{{ '{{ server }}' }}"
```

For a single expression, Jinja quoting (the last line) also works. Prefer `!unsafe` when the string has several brace pairs.
