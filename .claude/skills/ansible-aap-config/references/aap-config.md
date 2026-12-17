---
source: aap_configuration/README.adoc, naming_conventions/README.adoc, security/README.adoc
rules: AAP-01..AAP-10
---

# AAP configuration as code

Detail for rules AAP-01 to AAP-10.

## AAP-01: everything declarative

Configuration as code (CaC) gives version history, rebuilds from scratch, the same config across environments, an audit trail, fast disaster recovery, and easier platform migrations.
UI changes drift, leave no record, and cannot be reproduced.

```yaml
# collections/requirements.yml
collections:
  - name: infra.aap_configuration
    version: "2.9.0"
```

```yaml
# playbook.yml
- name: Configure AAP
  hosts: aap_dev
  connection: local
  gather_facts: false
  tasks:
    - name: Apply the AAP configuration
      ansible.builtin.include_role:
        name: infra.aap_configuration.dispatch
```

## AAP-02: the dispatch role

`dispatch` reads the variables from `group_vars` and `host_vars`, applies objects in dependency order, and stays idempotent.
Calling the per-object roles yourself in the wrong order fails with "object not found", for example a job template before its project.
Its order:

1. Organizations
2. Credential types
3. Credentials
4. Projects
5. Inventories
6. Job templates
7. Workflows
8. Schedules

## AAP-03: environment layout

```text
aap-config-as-code/
├── playbook.yml
├── inventory.yml
├── collections/requirements.yml
├── group_vars/
│   ├── all/                 # shared by every environment
│   │   ├── organizations.yml
│   │   ├── teams.yml
│   │   ├── credential_types.yml
│   │   └── labels.yml
│   ├── aap_dev/
│   │   ├── credentials.yml
│   │   ├── inventories.yml
│   │   ├── projects.yml
│   │   └── job_templates.yml
│   ├── aap_qa/
│   └── aap_prod/
└── README.md
```

Environment groups override `all` through normal variable precedence, and a pipeline targets one environment with `--limit`:

```bash
ansible-playbook playbook.yml -i inventory.yml -l aap_prod --check --diff
ansible-playbook playbook.yml -i inventory.yml -l aap_dev
```

## AAP-04: type files and job-template bundles

| Kind | Objects | File |
|---|---|---|
| Shared, reused by many templates | Organizations, teams, credentials, inventories, schedules, labels | One per type: `credentials.yml` defines `controller_credentials_all` |
| Tightly coupled, versioned together | Execution environment, project, job template | One bundle per template: `jt_eng_deploy_webapp.yml` |

Shared objects in one place are not duplicated. A bundle keeps a new EE version, its project, and its template in the same commit.

```yaml
# group_vars/all/jt_eng_deploy_webapp.yml
controller_execution_environments_eng_deploy_webapp:
  - name: eng_automation_ee_26.1.6-0
    image: "quay.io/example/eng-ee@sha256:<digest>"
    credential: eng_registry_svc_builder_quay_io
controller_projects_eng_deploy_webapp:
  - name: eng_webapp_deploy_playbooks
    scm_url: "https://git.example.com/eng/webapp-deploy-playbooks.git"
    credential: eng_scm_git_github_main
    organization: engineering
controller_templates_eng_deploy_webapp:
  - name: eng_deploy_webapp_canary
    project: eng_webapp_deploy_playbooks
    inventory: eng_webservers_app
    playbook: deploy-webapp.yml
    execution_environment: eng_automation_ee_26.1.6-0
    credentials:
      - eng_machine_ansible_linux_prod
```

## AAP-05: secrets in CaC

A CaC repository is read by many teams; a committed secret is visible to all of them and stays in history.

```yaml
controller_credentials:
  - name: eng_machine_ansible_linux_dev
    credential_type: Machine
    inputs:
      username: ansible
      ssh_key_data: "{{ lookup('ansible.builtin.env', 'SSH_PRIVATE_KEY_DEV') }}"
```

Or encrypt the whole file. See `ansible-lifecycle`, SEC-01 to SEC-03.

## AAP-06: pin the collection exactly

```yaml
collections:
  - name: infra.aap_configuration
    version: "2.9.0"     # not omitted, not ">=2.0.0"
```

New versions change behavior, add required parameters, and deprecate options. Upgrade on purpose, after testing.

## AAP-07: idempotency and check mode

Apply, then apply again: the second run must report `changed=0`.
A non-idempotent CaC playbook can duplicate objects, overwrite unrelated settings, or fail on rerun, and production AAP runs live jobs.
Preview production with `--check --diff` first.

## AAP-08: apply through pipelines

Pipelines (GitHub Actions, Tekton, Jenkins) apply CaC on pushes and tags, so every change passes the same validation, tests, and approvals. Manual runs skip them.

```yaml
- name: Apply AAP configuration
  run: |
    ansible-galaxy collection install -r collections/requirements.yml
    ansible-playbook playbook.yml -i inventory.yml -l "aap_${TARGET_ENVIRONMENT}"
```

## AAP-09: resource naming

Lowercase only, underscores only, and a short organization prefix (`eng_`, `ops_`, `plat_`). An instance holds hundreds of objects from many teams; the prefix shows ownership and prevents collisions.

| Resource | Pattern | Example |
|---|---|---|
| Organization | full descriptive name | `engineering` |
| Team | `{org}_{purpose}` | `ops_oncall` |
| Credential | `{org}_{type}_{identity}_{target}` | `eng_machine_ansible_linux_prod` |
| Project | `{org}_{domain}_{purpose}_{type}` | `eng_webapp_deploy_playbooks` |
| Inventory | `{org}_{target}_{scope}` | `eng_webservers_app` |
| Job template | `{org}_{action}_{target}_{scope}` | `eng_deploy_webapp_canary` |
| Workflow template | `{org}_{workflow}_{scope}_{purpose}` | `eng_workflow_full_deployment` |
| Execution environment | `{org}_{purpose}_ee_{version}` | `eng_automation_ee_26.1.6-0` |
| Schedule | `{org}_{freq}_{jt_action}_{jt_target}_{variant}` | `ops_daily_backup_database_full` |

Including the identity in credential names keeps them unique: `ops_cloud_svc_backup_aws_prod` is the `svc_backup` user on the AWS prod account.
Bad: `Deploy Web Application`, `linux-servers`, `prod`.

## AAP-10: credential objects

AAP stores credentials encrypted, controls them with RBAC, and audits their use. Values in playbooks or variable files bypass all three.
Job templates list credentials by name:

```yaml
controller_templates:
  - name: eng_deploy_webapp_prod
    credentials:
      - eng_machine_ansible_linux_prod
      - eng_scm_git_github_main
```

Credential types include machine (SSH), source control, cloud, container registry, and vault.
