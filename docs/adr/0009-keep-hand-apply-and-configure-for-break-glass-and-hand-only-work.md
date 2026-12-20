# Keep hand apply and configure for break-glass and hand-only work

CI applies Provisioning ([ADR 0007](0007-plan-and-apply-provisioning-on-the-runner-behind-approvals.md)) and configures the Nodes ([ADR 0008](0008-check-and-configure-the-nodes-after-merge-behind-approvals.md)). The devcontainer keeps `mise run apply`, `configure`, and `runner-configure`, but only for two kinds of work:

- **Hand-only work.** This is the work that CI never does: any change to the Runner, reboots, upgrades, `firewall_enable_switch`, Join, QDevice setup, and the one-time runbook steps, such as a hostname rename or ZFS pool creation. The owner runs it from the devcontainer as routine.
- **Break-glass.** Any other apply or configure runs by hand only when the pipeline can't run it, for example when the Runner or its Node is down, GitHub or AWS OIDC fails, or a state lock is stuck.

**The tasks run only merged code.** `apply`, `configure`, and `runner-configure` fetch `origin/main` and refuse to run unless the checkout is clean and `HEAD` equals it. `apply` has no override. If the pipeline is down, the required `Plan` check can't pass either, so the owner merges the fix with infra-terraform's break-glass account (its ADR 0008) and then applies from `main`. Every hand apply therefore leaves a reviewed commit on `main`.

The one exception is a branch test of Configuration. Until real Configuration tests exist, running a role from a branch is the only way to try it before merge. With `BRANCH_TEST=1`, `configure` and `runner-configure` accept a branch, but only with a `--limit` that names exactly one Node or the Runner. `check` stays unguarded.

**Runner changes merge in Runner-only pull requests.** This decision amends the destroy guard in ADR 0007. A pull request whose plan changes only Runner resources passes `Plan`, and its sticky comment says to apply it by hand after merge. A plan that mixes Runner and other changes fails `Plan`, so a refused apply never strands other changes. After merge, the CI apply job still refuses the plan and fails with a message that names the hand step. `main` shows a failed apply until the owner runs `mise run apply`.

**Each break-glass run leaves a record.** The owner opens an issue with the `break-glass` label. It names what ran, why the pipeline couldn't run it, and the commit. After the pipeline recovers, a `workflow_dispatch` plan, or a check after a configure, must show no changes, and then the owner closes the issue. Hand-only work needs no issue.

**A hand configure never overlaps a CI configure.** OpenTofu's state lock already serializes hand and CI applies, but Ansible has no lock. While a hand configure runs, the owner doesn't approve a pending `ansible-configure` run, and waits for a run in progress to finish first. Only the owner can approve the CI run, so this rule is in the runbook, not in code.

**Credentials stay as they are.** The Secrets file keeps the same Proxmox token values as the `homelab-plan` and `homelab-apply` environments ([ADR 0005](0005-give-ci-its-secrets-through-github-environments.md)) and the owner's static IAM key. The SSH keys stay in the Vault.

**Agents keep `plan` and `check`.** ADR 0008 keeps Ansible check off pull requests, because nobody watches that run of unmerged code as root. An agent's local `check` is different: it runs only after the owner runs `unlock` in that devcontainer, and the owner reads its diff live. Agents never set `BRANCH_TEST` and never work around the guards.

**Alternatives considered:**

- Hand apply and configure as a routine path next to CI. A hand run skips the reviewed frozen plan, the destroy guard, and the record that the CI run leaves.
- Remove `apply` from the devcontainer except for Runner resources. Runner changes need the full task anyway, so this protects nothing.
- A break-glass override on the `apply` guard. infra-terraform's break-glass account already covers a pipeline outage, and an override would let unmerged code reach state.
- A CI apply job that skips a Runner plan with a notice. A skip is easy to miss, and the change would stay unapplied.
- Merging every Runner change with the break-glass account. Routine work would depend on an account that is meant for emergencies.
- The owner's own Proxmox tokens, separate from CI's. The Proxmox task log would show who acted, but with one maintainer, that gain doesn't cover a second set of tokens to rotate.
- A code guard that checks for a running `ansible-configure` workflow. It would add GitHub authentication to the task to catch an overlap that needs the owner's own approval.

**Consequences:**

- Build work must add the `main` guard and `BRANCH_TEST` to the mise tasks, the Runner-only rule to the `Plan` guard, and the `break-glass` label to the repository.
- AGENTS.md must state why agents may run `check` locally, and that agents never set `BRANCH_TEST`. `docs/first-run.md` and `docs/runbook-cluster.md` must say to run hand-only steps from a clean `main`, and must state the overlap rule.
- A runbook step that needs a variable change, such as `cluster_name`, now merges before it runs.
- A Runner change always takes two steps: merge, then a hand apply.
