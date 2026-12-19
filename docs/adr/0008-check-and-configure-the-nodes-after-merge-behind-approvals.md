# Check and configure the Nodes after merge, behind approvals

CI runs Configuration on the Runner ([ADR 0006](0006-reach-the-cluster-from-ci-through-a-self-hosted-runner.md)) only after a merge to `main`. A human approves the check, reads its diff, and then approves the configure run. The flow reuses the pattern of [ADR 0007](0007-plan-and-apply-provisioning-on-the-runner-behind-approvals.md), with main-pinned reusable workflows and environment approval as the only trigger, and departs from it where Ansible differs from OpenTofu.

**No check on pull requests.** Ansible has no read-only mode. Even `--check` logs in to the Nodes as root with the CI SSH key and `PROXMOX_ROOT_PASSWORD`, and it still runs custom modules from `library/`, filter plugins, and tasks marked `check_mode: false`. A pull request check would run unmerged code as root on the Nodes. Pull requests get only the secret-free gate, which includes `mise run lint`. Check runs under `homelab-apply`, as ADR 0005 already states, and that environment admits only `main`.

**Two approvals per run.** `ansible-configure.yml` runs on a push to `main` that touches `ansible/**`, and on `workflow_dispatch`. It calls main-pinned reusable workflows on the Runner as two jobs:

1. The check job waits for `homelab-apply` approval, then runs `--check --diff`. Its diff is Ansible's only preview.
1. The configure job waits for a second `homelab-apply` approval, then runs the same commit.

Check is a hard gate: if any host fails, the workflow fails and configure never becomes approvable. If `main` has moved on by the time configure is approved, the configure job fails with a message that names the newer run, so an older commit never rolls the Nodes back.

**A fixed scope.** `main`'s reusable workflow hard-codes `--limit nodes --skip-tags cluster,qdevice`. A pull request can't widen it, for the following reasons:

- The Runner reaches only Node ports 22 and 8006, so it can't reach the QDevice host.
- Join and QDevice setup are one-time Bootstrap work that stays in the devcontainer.
- CI never runs `runner.yml` (ADR 0006).

A push runs every Node, one at a time, as the plays' `serial: 1` defines. Because each batch is one host, a failed Node stops the play before the next Node. A `workflow_dispatch` run takes a `limit` input that is a choice of `all`, `pve01`, or `pve02`, never free text.

**No reboots, upgrades, or firewall switch from CI.** The workflow never sets `reboot_allow`, `upgrade_run`, or `firewall_enable_switch`, and it rejects extra variables. So CI can't reboot a Node, including the Runner's Node, and can't reboot both Nodes at once. A Node that needs a reboot logs "needs a reboot but is not rebooted", and the owner reboots it from the devcontainer. Nothing in the playbook stops, moves, or migrates a Guest, so an Unmanaged Guest is safe. The reboot role's own guard, which refuses while Guests run or while a reboot would cost quorum, still applies to hand runs.

**Separate concurrency groups.** Configure uses the `ansible-configure` group and apply keeps `tofu-apply`. A GitHub concurrency group holds at most one pending run and replaces it when a newer run arrives, even with `cancel-in-progress: false`. A shared group could therefore drop a pending apply in favor of a pending configure. CI Configuration targets only the Nodes and Provisioning manages only Guests, and CI never reboots, so the two can safely overlap. Within `ansible-configure`, the newest pending run replacing an older one is correct, because Ansible converges to the newest commit.

**Logs stay free of secrets.** The check diff goes to the job log only, never to a pull request comment. Any task that handles a secret sets `no_log: true`, and any template or copy that carries a secret sets `diff: false`. Reviewers enforce this rule. CI never runs Ansible with `-v` or higher, and `ANSIBLE_DISPLAY_ARGS_TO_STDOUT` stays off.

**Least privilege.** Both Runner jobs get only `permissions: contents: read`. Ansible needs no AWS access, so the jobs get no `id-token`. Check times out after 20 minutes and configure after 45. Neither job retries. To recover from a failure, fix forward or rerun with `workflow_dispatch`.

**Alternatives considered:**

- A check on each pull request push, like `Plan`. It needs root secrets in an environment that admits branches, and approving it would mean reading every line of the pull request's Ansible.
- One approval for check and configure together. The owner would approve configure without seeing the diff.
- One concurrency group shared with apply. It would keep the two apart, but at the cost of dropped pending runs, or of `queue: max`, which has open reports of queued runs that stall.
- Chaining configure after every apply. The two tools manage different objects, so the chain adds waiting and approvals without adding safety.
- Letting CI reboot one Node at a time with `serial: 1`. A reboot of the Runner's Node kills the job that runs it, and the guard would refuse anyway while the Runner runs.

**Consequences:**

- Each Configuration change takes two approvals after merge. A pull request shows no check diff before merge.
- Reboots, upgrades, firewall enablement, Join, QDevice setup, and the Runner's own configuration stay in the devcontainer, so the devcontainer keeps `configure`.
- The ZFS play fails in check on pve01 until it has a pool. Create the pool before CI configure goes live; don't skip the play.
- infra-terraform must add the configure reusable workflows to the Runner group allowlist.
