---
source: structures/README.adoc
rules: STR-01..STR-04
---

# Structures: which Ansible construct serves which purpose

Detail for rules STR-01 to STR-04: the four-level hierarchy and how to apply it.

## Why agree on a structure

When one person writes a role where another writes a playbook, neither can reuse the other's work.
A shared structure keeps content readable for new and existing team members and lets pieces combine, the way stones cut to similar sizes build a wall.

## STR-01: the four levels

| Level | What it is | Ansible construct |
|---|---|---|
| Landscape | Everything you deploy at once: a three-tier app, a cluster, a cloud underlay | A controller or AWX workflow, or a playbook that imports type playbooks |
| Type | A kind of host. Each managed host has one and only one type | One playbook per type |
| Function | A capability a type is built from. Written once, reused by every type that needs it | A role |
| Component | A maintainable piece of a function | A `tasks/<component>.yml` file in the function role, included or imported from `tasks/main.yml` |

Functions exist for reuse. Components exist for readability.

### Worked example

A three-tier application is the landscape: one workflow deploys it all.

- Types: web front-end server, middleware server, database server. Each has one playbook.
- The middleware type combines the functions "base Linux OS" and "application server", each a role.
- The base OS role has components `tasks/dns.yml`, `tasks/ntp.yml`, `tasks/ssh.yml`.

A new "all-in-one test server" type is then a new playbook that lists the existing function roles. No code is copied.

## STR-02: promoting a component

If a component outgrows one task file, give it its own component role, included from the function role.
If a second type needs a component, it is a candidate to become a function.

## STR-03: one playbook per type

Each type is fully configured by one playbook.
Numbered playbooks with instructions to run them in order are a sign the type boundary is wrong.

## STR-04: exceptions

Apply the rules with judgment.
Whether "hardened OS" and "standard OS" are two functions or one with parameters, or whether SSH is a function or a component, is a team decision.
External collections will not follow your rules and may force you to bend them.
Break a rule because you know it and have a reason, and discuss the exception openly.
