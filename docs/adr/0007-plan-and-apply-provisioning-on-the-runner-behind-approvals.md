# Plan and apply Provisioning on the Runner behind environment approvals

CI plans and applies Provisioning on the Runner ([ADR 0006](0006-reach-the-cluster-from-ci-through-a-self-hosted-runner.md)). Every plan and every apply waits for a human to approve a GitHub environment. The flow follows infra-terraform's frozen plan (its ADR 0002) and departs from it only where OpenTofu, this public repository, and the Runner need it.

**Where jobs run.** The Runner group admits only reusable workflows on `main`, so each caller names `NerdIT-Tech/gitops/.github/workflows/<name>.yml@main`, never a local path:

- `tofu-pr.yml` runs on every pull request. A hosted job detects OpenTofu changes, the Runner job calls the main-pinned `tofu-plan` workflow, and a hosted job reports the required `Plan` check. A skipped reusable-workflow call reports under a different check name, so the hosted job keeps the name stable.
- `tofu-apply.yml` runs on a push to `main` that touches OpenTofu paths, and on `workflow_dispatch`. It calls the main-pinned `tofu-apply` workflow on the Runner.

A pull request that edits `tofu-plan.yml` is planned by `main`'s copy. Fork pull requests and Dependabot pull requests get no environment secrets, so `Plan` fails for them with a message. The owner plans a Dependabot pull request by pushing a commit to its branch.

**Approval is the trigger.** Each push queues a plan job that waits for `homelab-plan` approval. A newer push cancels the older pending run. There is no `/plan` command and no S3 plan lock (infra-terraform ADR 0010). The ruleset's up-to-date rule catches plans that go stale, and so does the frozen-plan apply, which fails instead of replanning. A `workflow_dispatch` apply plans fresh and fixes a stale plan.

The environments have these protection rules:

| Environment | Required reviewer | Deployment branches | Prevent self-review | Admin bypass | Wait timer |
| --- | --- | --- | --- | --- | --- |
| `homelab-plan` | Owner | All | Off | Off | None |
| `homelab-apply` | Owner | `main` only | Off | Off | None |

**The frozen plan.** A merge applies the merged pull request's saved plan, found with `resolve-pr`. Apply never replans a stale plan. Concurrency follows infra-terraform: applies share the `tofu-apply` group and are never cancelled, and pull request plans use `tofu-plan-<ref>` with `cancel-in-progress`. Apply waits up to five minutes for the state lock (`-lock-timeout=5m`). A plan times out after 15 minutes. A guards check makes the change filter cover every apply path. A successful apply deletes the sticky plan comment.

**Encryption comes from `main`.** OpenTofu encrypts state and the saved plan with the `aws_kms` key provider, with `enforced = true` on `state {}` and `plan {}`. The configuration comes from `TF_ENCRYPTION`, which `main`'s reusable workflow sets in CI and the mise tasks set in the devcontainer. It isn't an `encryption {}` block in `tofu/`. The plan artifact keeps `retention-days: 5`. Only scripts read `tofu show -json`; its output never reaches a log, comment, or artifact. The owner migrates state to `aws_kms` from the devcontainer before CI plans anything.

**Destroy guard.** Any `delete` or replace of any resource fails `Plan` unless the pull request has the `allow-destroy` label. The apply job checks the exact plan it applies the same way, and a direct push or dispatch can't opt in. A change to a Runner resource always fails, with no label override (ADR 0006). The guard prints only resource addresses.

**Least privilege.** The Runner's plan job runs pull request code, so it gets only `contents: read` and `id-token: write`. It uploads the plan text as an artifact, and a hosted job with `pull-requests: write`, which runs no pull request code, posts the sticky comment. The jobs run `tofu` through `mise`. Of the shared actions in NerdIT-Tech/.github, they use only `resolve-pr`, because every action that runs the CLI installs and calls Terraform.

**Alternatives considered:**

- The `/plan` comment and S3 plan lock from infra-terraform. Every plan already needs an approval, so the command would add a second human action, an `issue_comment` workflow with a write token, and stuck-lock cleanup, only to show a rare race sooner.
- An `encryption {}` block committed in `tofu/`. A pull request could turn off `enforced` and upload a cleartext plan as soon as the owner approves its plan.
- `pull-requests: write` on the plan job, as infra-terraform does. Pull request code would hold a token that writes to the repository.
- Waiting for the shared actions to support OpenTofu. Nothing in this flow needs them.

**Consequences:**

- The owner approves every plan, including after each push. Read the diff before you approve: approval lets the pull request's code run in the homelab.
- Two pull requests that change OpenTofu can both plan. The second to merge fails at apply if the first changed state; a `workflow_dispatch` apply recovers.
- Dependency pull requests never automerge.
- In CI, the apply job loads the CI SSH key into an `ssh-agent` for bpg's `ssh { agent = true }`. The first CI plan shows whether a plan needs SSH too.
- infra-terraform must add both reusable workflows to the Runner group allowlist, set the environment rules, trust the environments' OIDC subjects, require an up-to-date branch and `Plan`, and create the `allow-destroy` label.
