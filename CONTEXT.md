# Homelab IaC

Infrastructure as code for a single Proxmox homelab: OpenTofu creates the infrastructure and Ansible configures it.

## Language

**Cluster**:
The one Proxmox cluster this repo manages. It is the only environment.
_Avoid_: Environment, site, datacenter

**Node**:
A Proxmox host that belongs to the Cluster.
_Avoid_: Server, hypervisor, host

**Seed**:
The Node that creates the Cluster, that new Nodes join the Cluster through, and that registers the QDevice. It is the `seed` group in the Node inventory.
_Avoid_: Master, primary, leader

**Guest**:
A VM or LXC container that runs on a Node. OpenTofu creates it, unless it is an Unmanaged Guest.
_Avoid_: Instance, machine, workload

**Unmanaged Guest**:
A Guest that exists on a Node but that this repo does not create, change, or destroy. VM 102 on pve01 is the one today. OpenTofu never holds it in state, and Configuration never moves, stops, or reboots it.
_Avoid_: Legacy VM, pet

**Runner**:
The Guest that runs the CI jobs that touch the Cluster. It registers with GitHub as a self-hosted runner.
_Avoid_: Build agent, CI box, gha-runner

**Provisioning**:
OpenTofu creating or destroying Proxmox objects.
_Avoid_: Deploying, building

**Configuration**:
Ansible setting up Nodes and Guests.
_Avoid_: Provisioning, deploying

**Break-glass**:
A hand apply or configure from the devcontainer of work that CI normally does, run only because the pipeline can't run it. Work that CI never does, such as a reboot or a Runner change, is not break-glass.
_Avoid_: Emergency deploy, manual override, hotfix

**Drift**:
A difference between a Node and what `main`'s Configuration declares, shown as a "changed" result when `main` is checked. A pending reboot or upgrade is not Drift, because CI never does either.
_Avoid_: Config skew, out of sync

**Role test**:
A test of one Ansible role in a throwaway container on a GitHub-hosted runner, run on each pull request and weekly. It never reaches the Cluster, the Runner, or any secret, so a passing Role test says nothing about Proxmox behavior.
_Avoid_: Molecule test, integration test, CI check

**Rehearsal**:
A run of the whole Configuration against a throwaway copy of the Cluster's topology: two nested Proxmox VE hosts and a QDevice, built and destroyed in one job on a GitHub-hosted runner. It runs the hand-only steps that CI never runs on the Cluster. It never reaches the Cluster, the Runner, or any secret. Its nested hosts are not Nodes and are not part of the Cluster.
_Avoid_: Staging, test environment, sandbox, E2E test, test cluster

**Bootstrap**:
The one manual step per Node: installing the owner's public key for root with a key-copy command. Everything after it is Configuration.
_Avoid_: Provisioning, setup playbook, first run

**QDevice**:
The external host that casts the tie-break vote for the Cluster's two Nodes. It is not a Node and runs no Guests.
_Avoid_: Witness, arbiter, third node

**Secrets file**:
The owner's SOPS-encrypted copy of the Proxmox API tokens and the AWS key. It stays out of git. CI never reads it and gets its own copy through GitHub environments.
_Avoid_: Vault file, env file

**Vault**:
Bitwarden, the home of the age private key and the SSH keys. It is not Ansible Vault or HashiCorp Vault, and this repo uses neither.
_Avoid_: Keystore, password manager

**Host skills**:
The Claude Code skills in the user's `~/.claude/skills` on the host. The devcontainer sees them read-only.
_Avoid_: User skills, shared skills, skill sync

**Skills feature**:
The devcontainer feature that shares the Host skills with the devcontainer. It shares nothing else from `~/.claude`.
_Avoid_: Skills plugin, sync feature

**Project skills**:
The Claude Code skills in this repo's `.claude/skills/`, tracked in git. The `ansible-*` skills apply Red Hat's Good Practices for Ansible to this repo.
_Avoid_: Local skills, repo skills
