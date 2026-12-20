# Detect Drift nightly, without an approval

CI checks `main`'s Configuration against the Nodes once a day, with no human approval, to find Drift. The run uses a new `homelab-drift` environment. It departs from [ADR 0008](0008-check-and-configure-the-nodes-after-merge-behind-approvals.md), where every check waits for a `homelab-apply` approval.

**Why no approval.** The approvals in ADR 0008 exist so that a human reads the code before root runs it on the Nodes. A scheduled workflow runs only the default branch, so a Drift run never runs code that wasn't already reviewed and merged. An approval on a nightly run is only a reminder to click, and a run that nobody approves expires after 30 days.

**The `homelab-drift` environment.** It admits only `main`, has no required reviewer, and holds only what check needs: the Ansible check token, the CI SSH key, and `PROXMOX_ROOT_PASSWORD`. The owner sets each value by hand with `gh secret set --env`, as ADR 0005 describes, and rotates them with the other copies.

**The run.** `ansible-drift.yml` runs on a daily schedule at 09:12 UTC and on `workflow_dispatch`. The time sits off the hour because GitHub can delay or drop scheduled runs at the start of the hour. It calls a main-pinned reusable workflow on the Runner ([ADR 0006](0006-reach-the-cluster-from-ci-through-a-self-hosted-runner.md)). That workflow runs `--check --diff` with the same fixed scope as ADR 0008: `--limit nodes --skip-tags cluster,qdevice`, no extra variables, and the plays' `serial: 1`. The job gets only `permissions: contents: read`, times out after 20 minutes, and doesn't retry. The schedule goes live when the workflow lands. It doesn't wait for CI configure or for a ZFS pool on pve01.

**The result.** A "changed" result on any host fails the run. A failed or unreachable host also fails the run. The job summary tells the two apart, for example "Drift on pve02: 3 tasks changed" or "check failed on pve01: unreachable", and lists only host and task names. The diff stays in the job log, under the log rules in ADR 0008. GitHub emails the owner when a scheduled run fails. No job opens an issue or comment.

**Its own concurrency group.** Drift uses the `ansible-drift` group, so a nightly run never replaces a pending configure run in `ansible-configure`.

**Alternatives considered:**

- A scheduled check under `homelab-apply`. Each run waits for the owner, so it reminds instead of detecting, and unapproved runs expire.
- No schedule. Drift shows only in the check before each configure, so a quiet week hides it.
- A hosted job that keeps a sticky "Drift" issue open. It adds an `issues: write` token and a parser for Ansible output. [File an issue from a failed Drift run with an agent](https://github.com/NerdIT-Tech/gitops/issues/56) tracks it.
- Sharing `ansible-configure`. A nightly run could replace a pending configure.

**Consequences:**

- Root credentials sit in an environment that any workflow on `main` can use without a human. Branch protection on `main` is the only guard.
- Until pve01 has a ZFS pool, its ZFS play fails in check, so each nightly run is red with "check failed on pve01".
- Because of `serial: 1`, a failed Node stops the play, which hides Drift on any Node after it.
- A Drift run that overlaps a configure run can report false Drift once.
- GitHub turns off scheduled workflows in a public repository after 60 days with no repository activity. After a quiet stretch, the owner turns the workflow back on.
- Drift of Provisioning, such as a scheduled `tofu plan`, is outside this decision.
- infra-terraform must add the Drift reusable workflow to the Runner group allowlist. The owner creates `homelab-drift` and its secrets.
