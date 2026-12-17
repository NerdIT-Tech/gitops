---
source: roles/README.adoc
rules: ROLE-07..ROLE-13
---

# Platforms and providers

Detail for rules ROLE-07 to ROLE-13: supporting several distributions, versions, and implementations in one role.

## ROLE-07: providers

A _provider_ is one of several implementations of the same function (chrony or ntpd for time sync).

- Accept an input `<role>_provider`.
- If it is unset, detect the provider already running and keep it. Switching a running provider surprises users.
- If none is running, choose by OS version.
- Set `<role>_provider_os_default` to the OS's preferred provider.

The last point lets users converge a mixed fleet without choosing values per OS:
`timesync_provider: "{{ timesync_provider_os_default }}"`. Lazy evaluation resolves it per host, and the user's playbook survives OS upgrades.

## ROLE-08: no distribution tests in tasks

Do not write `when: ansible_facts['distribution'] == 'Debian'` in tasks.
Put the values that differ (package names, service names, paths) in a `vars/` file per platform.
Adding a platform is then adding a file. Distribution values are "magic values" and belong in vars, as ROLE-15 says.

## ROLE-09: platform variables

Put this in `tasks/set_vars.yml` and include it as the first task of `tasks/main.yml`:

```yaml
- name: Ensure the facts this role uses are present
  ansible.builtin.setup:
    gather_subset: min
  when: __foo_required_facts | difference(ansible_facts.keys() | list) | length > 0

- name: Set platform and version specific variables
  ansible.builtin.include_vars: "{{ __foo_vars_file }}"
  loop:
    - "{{ ansible_facts['os_family'] }}.yml"
    - "{{ ansible_facts['distribution'] }}.yml"
    - "{{ ansible_facts['distribution'] }}_{{ ansible_facts['distribution_major_version'] }}.yml"
    - "{{ ansible_facts['distribution'] }}_{{ ansible_facts['distribution_version'] }}.yml"
  vars:
    __foo_vars_file: "{{ role_path }}/vars/{{ item }}"
  when: __foo_vars_file is file
```

```yaml
# tasks/main.yml
- name: Set platform and version specific variables
  ansible.builtin.include_tasks: set_vars.yml
```

- The list runs from least specific (`os_family`, such as `Debian`) to most specific (`Debian_12.5`). Later files override earlier ones.
- `is file` means you add only the files you need: set the common value in `vars/main.yml` and override it in `vars/Fedora.yml`.
- Symlink identical files (for example, two clones of the same release) instead of copying them.
- Some files load twice (on RHEL, `os_family` and `distribution` are both `RedHat`). That is harmless. If it matters, build the list in a variable and loop over `list | unique`.
- The setup task covers playbooks with `gather_facts: false` and gathers only what the role needs. Facts are expensive; consider a fact cache.
- Alternatively, require fact gathering in the README and `fail` with a clear message when facts are missing.

A separate `set_vars.yml` lets tests reuse the role's internal values instead of copying them:

```yaml
- name: Load the role's platform variables
  ansible.builtin.include_role:
    name: my.collection.foo
    tasks_from: set_vars.yml
    public: true

- name: Preinstall the role's packages in the test image
  ansible.builtin.package:
    name: "{{ __foo_packages }}"
    state: present
```

## ROLE-10: platform tasks

Platform-specific _tasks_ should run once, for the best match. Order the list from most to least specific:

```yaml
- name: Run platform specific setup
  ansible.builtin.include_tasks: "{{ lookup('ansible.builtin.first_found', __foo_ff) }}"
  vars:
    __foo_ff:
      files:
        - "{{ ansible_facts['distribution'] }}_{{ ansible_facts['distribution_version'] }}.yml"
        - "{{ ansible_facts['distribution'] }}_{{ ansible_facts['distribution_major_version'] }}.yml"
        - "{{ ansible_facts['distribution'] }}.yml"
        - "{{ ansible_facts['os_family'] }}.yml"
        - default.yml
      paths:
        - "{{ role_path }}/tasks/setup"
```

`first_found` fails when no file matches, so provide `tasks/setup/default.yml`, or add `skip: true` to the lookup parameters.
Use `include_tasks` or `include_vars` with `lookup('first_found')`, not `with_first_found`; the include takes the result directly, without a loop.

## ROLE-11: provider tasks

```yaml
- name: Include the tasks for the selected provider
  ansible.builtin.include_tasks: "{{ role_path }}/tasks/main_{{ storage_provider }}.yml"
```

Load provider variables the same way, from `vars/`. Defaults cannot be loaded by a variable.
Make sure a file exists for every supported provider.

## ROLE-12: absolute paths with role_path

Another role may include yours. A relative path with a variable in it, such as `include_vars: "{{ ansible_facts['distribution'] }}.yml"`, falls back to the _calling_ role's files when yours lacks a match.
Write `"{{ role_path }}/vars/..."` and `"{{ role_path }}/tasks/..."`. The same applies to templates whose path is a variable: make the path an internal variable built on `role_path`.

## ROLE-13: bracket fact notation

Write `ansible_facts['distribution']`.
The injected form `ansible_distribution` depends on fact injection and breaks if a variable of that name already exists. The Ansible docs use the bracket form.
