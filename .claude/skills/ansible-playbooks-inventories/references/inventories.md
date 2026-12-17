---
source: inventories/README.adoc
rules: INV-01..INV-06
---

# Inventories and variables

Detail for rules INV-01 to INV-06.

## INV-01: single sources of truth

A single source of truth (SSOT) is where a piece of data is created and maintained.
You may have several SSOTs, one per kind of data, but they must not overlap or conflict.
Typical SSOTs:

- **Technical:** where the devices live anyway, such as a hypervisor, cloud API, or management system. It gives IPs, OS type, and other technical data.
- **Managed:** a CMDB or similar, which gives organizational data (owner, location) and planned technical data.
- **The inventory itself:** only for data that exists nowhere else.

Combine them with [inventory plugins](https://docs.ansible.com/ansible/latest/plugins/inventory.html).
You maintain the least data possible and never contradict the rest of your IT.

## INV-02: As-Is versus To-Be

- **As-Is:** discovered from the running environment. In Ansible, facts.
- **To-Be:** managed in a tool, describing the desired state. In Ansible, variables.

Automation makes As-Is match To-Be. If it reads As-Is where it should read To-Be, it sees no difference and does nothing.
Example: a VM's memory exists twice, as configured in the hypervisor (As-Is) and as wanted in the CMDB or inventory (To-Be). Use the To-Be value to decide what to change.
Whether a value is To-Be depends on the environment: a cloud-assigned IP is As-Is only; a statically planned IP is To-Be.
Many CMDBs fail because they mix the two with no rule for keeping either current.

## INV-03: inventory as a directory

Start with a directory and grow it:

```text
inventory/
├── cloud.yml              # inventory plugin config
├── groups_and_hosts       # hosts and groups only, no variables
├── group_vars/
│   ├── all/
│   │   └── ansible.yml    # connection, user, become
│   └── web/
│       ├── web_server.yml # named after the role it steers
│       └── base_os.yml
└── host_vars/
    └── web1.example.com/
        ├── ansible.yml
        └── web_server.yml
```

- It is the simple way to combine several sources without passing `-i` many times.
- Many small files mean fewer Git merge conflicts.
- The tree shows what is where, which helps new maintainers.
- A role's `defaults/main.yml` can be copied into `group_vars/<group>/<role>.yml` and edited.
- The hosts-and-groups file may be INI (easy to read and to edit with `lineinfile`, as long as it holds no variables). Avoid naming it `hosts`, which people confuse with `/etc/hosts`. Listing every host under `[all]` makes sure none is forgotten.
- Variable file names do not matter to Ansible (`ansible-inventory --list` never shows them). The convention is for humans.
- For many related variables, add a subdirectory: `host_vars/sat1/satellite/content_views.yml`.

## INV-04: loop through the inventory, not a host list

Anti-pattern: a manager host carries a variable listing the VMs to create, and a task loops over it.

Why it is worse:

1. A hand-made list is harder to maintain than inventory, and the hosts usually have to be in the inventory anyway, so data is duplicated.
2. Groups give variable inheritance for free; a list does not.
3. Ansible parallelizes and throttles across hosts, not across loop items.
4. `--limit` works on hosts and groups, not on list items.

Do this instead: put each target host in the inventory with its own variables, put the manager's name in a group variable, and run the play on the targets, delegating the API call:

```yaml
# group_vars/managed_by_a/provision.yml
manager_hostname: manager_a
# host_vars/host1/provision.yml
provision_value: uno
```

```yaml
- name: Provision hosts through their manager
  hosts: managed_by_a:managed_by_b
  gather_facts: false
  tasks:
    - name: Call the manager API for this host
      ansible.builtin.uri:
        url: "https://{{ manager_hostname }}/api/hosts"
        method: POST
        body_format: json
        body:
          name: "{{ inventory_hostname }}"
          value: "{{ provision_value }}"
      delegate_to: localhost
```

If you cannot avoid a list, at least read per-host data through `hostvars[item]['provision_value']` instead of copying it.

## INV-05: fewer variable types

Avoid play vars, `vars_files`, and `include_vars` in plays: they blur code and data. Prefer inventory variables.
Use block and task vars only when runtime needs them: loops, temporary values, or nested structures too complex to define at once.

The remaining types, in rising precedence, and why each sits there:

1. **Role defaults** (`defaults/main.yml`): defaults; anything overrides them.
2. **Inventory vars** (group, then host): the desired state.
3. **Facts:** the current state. No variable should share a fact's name (INV-02), so their precedence rarely matters.
4. **Role vars** (`vars/main.yml`): the role's constants. They should not collide with inventory vars.
5. **Scoped vars** (block, task): local, internal, collision-free.
6. **Runtime vars** (`register`, `set_fact`): the state of the run; they override almost everything above.
7. **Role and include params:** out of order and surprising; avoid.
8. **Extra vars:** override everything, even runtime vars.

All share one namespace. Keeping names from colliding is the author's job.
AAP job template and workflow variables count as extra vars.

## INV-06: desired state lives in inventory, not extra vars

Inventory sits in tracked storage (Git or a database); extra vars vanish with the job.
A year later nobody can tell whether a VM got its memory size from the inventory or from a one-off `-e`.

Fine uses of extra vars:

- A safety switch on a destructive playbook: `confirm_rebuild: true`, checked before a VM is destroyed and rebuilt.
- Faking a fact to test code paths, such as setting `ansible_memtotal_mb` to a huge value.
- Revealing hidden output while troubleshooting: `no_log: "{{ hide_secrets | default(true) }}"`, run with `-e hide_secrets=false`.
