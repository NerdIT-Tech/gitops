---
source: collections/README.adoc
rules: COL-01..COL-04
---

# Collections: scope, shared variables, README, license

Detail for rules COL-01 to COL-04.
Upstream marks this section as not yet fully reviewed.

## COL-01: scope a collection at the type or landscape level

A collection gathers the roles for one type or one landscape (see STR-01 in [structures.md](structures.md)).
Publishing collections instead of single roles makes distribution simpler, and execution environments are built from collections.

## COL-02: collection-wide variables through role defaults

A setting that applies to every role in a collection, such as a controller user name or a `no_log` switch, would collide if each role read one global name directly.
Instead, define an implicit collection variable and have each role map it to its own prefixed default.
The collection variable is not defined anywhere in code; document it in the collection README.

```yaml
# roles/alpha/defaults/main.yml in collection "mycollection"
alpha_job_name: some text
# Collection-wide settings, mapped to role-prefixed names
alpha_controller_username: "{{ mycollection_controller_username }}"
alpha_no_log: "{{ mycollection_no_log | default(true) }}"
```

```yaml
# roles/beta/defaults/main.yml
beta_job_name: some other text
beta_controller_username: "{{ mycollection_controller_username }}"
beta_no_log: "{{ mycollection_no_log | default(false) }}"
```

`mycollection_controller_username` has no default, so the inventory must set it.
`mycollection_no_log` has a different default per role, and a user can still override `beta_no_log` for one role only.
Role variables keep the naming rule ROLE-06 in `ansible-roles`.

## COL-03: collection README

At the collection root, include:

- The purpose of the collection.
- A link to the license file.
- Usage requirements: supported `ansible-core` versions and required libraries or SDKs.

Generate the plugin documentation in the README from the plugin code, for example with `collection_prep`, so docs and code cannot drift.
Longer guides go in `docs/docsite/rst/` as reStructuredText.

## COL-04: license file

Put the license in the collection root as `LICENSE` or `COPYING`: the full text or a link to the canonical text.
If a file, such as a module utility, has a different license from the collection, state it in that file's header.
