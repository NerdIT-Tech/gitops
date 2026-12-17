---
source: roles/README.adoc
rules: ROLE-14..ROLE-18, ROLE-20
---

# Role variables, templates, and documentation

Detail for rules ROLE-14 to ROLE-18 and ROLE-20.

## ROLE-14: templates and managed files

- First line of each template: `{{ ansible_managed | comment }}`. The `comment` filter keeps multi-line values commented.
- Never add `Last modified: {{ now() }}` or similar. The file would change on every run and break change reporting.
- Keep `backup: true` on `template` and `copy` tasks unconditionally, until a user asks to make it configurable.
- At the top of the README, say which configuration files the role _replaces_ instead of edits.

## ROLE-15: defaults versus vars

| File | Holds | Precedence |
|---|---|---|
| `defaults/main.yml` | Every input the role accepts, each documented | Lowest: anything overrides it |
| `vars/main.yml` | Constants and large lists the role needs, such as required package names | High: hard to override, so no user-facing values |

- Do not embed large lists or magic values in tasks; name them in `vars/main.yml`.
- Declare every input in `defaults/main.yml`, so users find all inputs in one place. Document each one there and in the README.
- Do not use `{{ foo_x | default(...) }}` for role inputs; define the default in `defaults/main.yml`. `default()` is fine for optional keys inside a dictionary.
- If no safe default exists, list the input commented out. The role then fails when it is unset instead of doing something dangerous.

```yaml
# vars/main.yml: what the role always needs
foo_packages:
  - foo-server
  - foo-tools

# defaults/main.yml: what the user may add
# Extra packages to install alongside foo. Default: none.
foo_extra_packages: []
# Address foo listens on. Required: no safe default.
# foo_listen_address:
```

## ROLE-16: a README for every role

Place `README.md` in the role root. Include at least:

- Example playbooks that show the role in use.
- The input and output argument specifications.
- The user-facing capabilities.
- The unit of automation the role provides and its outcome.
- What the role can roll back.
- Whether it is idempotent (true or false), and whether it is atomic, if that applies.
- Credentials or other prerequisites the user needs.

## ROLE-17: documentation conventions

- Use fully qualified role names in examples: `my_namespace.my_collection.foo`.
- Use documentation-only addresses: IPv4 `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` (RFC 5737); MAC `00:00:5E:00:53:00`–`00:00:5E:00:53:FF` (RFC 7042); IPv6 `2001:db8::/32` (RFC 3849).

## ROLE-18: no hard-coded group names

Roles often use a group name to loop over a cluster's hosts or to check membership.
That ties code to one inventory layout: some inventory sources cannot produce the group name, and one inventory cannot describe two clusters, because group names are unique.
Pass the hosts, or the group name, as a role input instead, and set it at group level to avoid repeating it.

```yaml
# Inventory: one variable per cluster, set at group level
# group_vars/cluster_a/cluster.yml
cluster_group_name: cluster_a
```

```yaml
# Option 1: loop over the cluster's hosts, for example to write a config listing all of them
- name: List cluster members in the config
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ groups[cluster_group_name] }}"

# Option 2: act once per cluster, on its first host (fails if that host is down)
- name: Initialize the cluster once
  ansible.builtin.debug:
    msg: initialize
  when: inventory_hostname == groups[cluster_group_name][0]

# Option 3: act once per cluster on the first host that is up in this play
- name: Initialize the cluster once, on a reachable host
  ansible.builtin.debug:
    msg: initialize
  when: inventory_hostname == (groups[cluster_group_name] | intersect(ansible_play_hosts))[0]
```

The variable may have a documented default for simple cases.
Avoid these constructs when the use case allows; they are clumsy.

## ROLE-20: argument specs

Since Ansible 2.11, `meta/argument_specs.yml` adds a validation task at the start of the role. Bad input stops the role before it changes anything.

```yaml
argument_specs:
  main:
    short_description: Configure foo.
    options:
      foo_mode:
        description: Operating mode.
        type: str
        default: standalone
        choices: [standalone, cluster]
      foo_tls:
        description: TLS settings.
        type: dict
        required: true
        options:
          port:
            description: TLS port.
            type: int
          cert_path:
            description: Path to the certificate.
            type: str
```

See the [specification format](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html#specification-format).
