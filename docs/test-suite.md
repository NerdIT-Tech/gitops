# Configuration test suite: gates

This page is the gate table for the Configuration test suite. For each job, it gives the trigger, whether the job is a required check, its timeout, and its concurrency group. The decisions behind each row live in the tickets of [Map: Configuration test suite](https://github.com/NerdIT-Tech/gitops/issues/45). The table itself comes from [What is the final gate table?](https://github.com/NerdIT-Tech/gitops/issues/63).

When a decision changes, change this page in the same pull request.

## Layers

The suite has these layers:

- **`lint`**: `mise run lint`, including the Layer 1 guards from [What does Layer 1 still need?](https://github.com/NerdIT-Tech/gitops/issues/50) and the `any_errors_fatal` and `stop_on_failure` guards from [Which negative cases does a Rehearsal run?](https://github.com/NerdIT-Tech/gitops/issues/61). See [Failure policy in `site.yml`](#failure-policy-in-siteyml).
- **Role tests**: Molecule with Podman on hosted runners, from [Where do role tests run, and on which gate?](https://github.com/NerdIT-Tech/gitops/issues/52) and [Which roles get Molecule first?](https://github.com/NerdIT-Tech/gitops/issues/54). Four roles also have refusal cases, from [How does a Role test show that a guard assert stops a bad converge?](https://github.com/NerdIT-Tech/gitops/issues/92). See [Refusal cases](#refusal-cases).
- **Rehearsals**: the clean Rehearsal from [Is there a throwaway set of Nodes, where does it run, and what is it called?](https://github.com/NerdIT-Tech/gitops/issues/53), the main-first Rehearsal from [Does a Rehearsal apply main first, then the change?](https://github.com/NerdIT-Tech/gitops/issues/62), and the interrupted Rehearsal from [Which negative cases does a Rehearsal run?](https://github.com/NerdIT-Tech/gitops/issues/61).
- **Check and configure** on the Runner after merge, from [ADR 0008](adr/0008-check-and-configure-the-nodes-after-merge-behind-approvals.md).
- **Drift** on the Runner, daily, from [ADR 0010](adr/0010-detect-drift-nightly-without-approval.md).

## Failure policy in `site.yml`

One failed or unreachable host stops the whole `site.yml` run, for every host. Two settings together make that happen:

- Every play sets `any_errors_fatal: true`. It ends the play where a host fails.
- Every play after the first starts with the `stop_on_failure` role, tagged `always`. It fails every host of its play when an earlier play failed a host or found it unreachable.

`any_errors_fatal` alone doesn't stop the later plays. When a host is unreachable in the last batch of a `serial: 1` play, Ansible ends that play but runs the next play on the hosts of the earlier batches. The interrupted Rehearsal found this: with pve02 unreachable in Join, the ZFS and QDevice plays still ran on pve01. A failed task in the same place does stop the run, but the policy doesn't rely on that difference.

`stop_on_failure` compares `ansible_play_hosts` with `ansible_play_hosts_all`, so `--limit`, `--tags`, `--skip-tags`, and check mode don't make it fire. `mise run lint` fails when a play lacks either setting.

## Refusal cases

A refusal case is a Role test that gives a role bad input and checks that the role's guard stops the run before the role changes anything. These guards prevent a lockout, a broken `apt`, or a surprise rename.

### The `refusals` scenario

Each role with refusal cases has a second Molecule scenario, `molecule/refusals/`, next to its `default` scenario. The scenario runs this test sequence:

1. `destroy`
1. `syntax`
1. `create`
1. `prepare`
1. `converge`
1. `destroy`

The sequence has no `idempotence`, `verify`, or `side_effect` (check) step, because a converge that fails on purpose has nothing to repeat or verify. The scenario has no `verify.yml`. One container serves every case of the role.

The `fail2ban`, `hostname`, and `ssh` scenarios reuse the prepare playbook of their `default` scenario, through `ansible.playbooks.prepare` in `molecule.yml`. The `repos` scenario keeps its own `prepare.yml`, which leaves out the keyring download.

### How a case works

The scenario's converge runs the role once per case, each time inside its own `block` and `rescue`:

1. The `block` takes a SHA-256 checksum of each file that the role manages, then runs the role with the bad input.
1. The `rescue` checks that the failed task's name equals the guard's task name exactly. It doesn't check the message text, because messages get reworded.
1. The `rescue` takes the checksums again and checks that they match the first set. A file that doesn't exist counts as unchanged when it's still missing. A guard that fires after a change fails its case.
1. The `rescue` records the case's ID.

After the last case, a final assert compares the recorded IDs with the expected list, in case order. The scenario fails unless every case reached its `rescue` and passed its checks.

A case uses a role variable to set up its bad state where the role has one. A case that sets up its bad state only through role variables needs no cleanup. A case that changes the container instead makes the change in its `block` and undoes it in `always`, so the next case starts from the prepared state. Pick bad input that passes the role's `meta/argument_specs.yml`. Input that fails argument validation fails before the guard runs.

### The cases

The four roles have seven refusal cases:

| Role | Case |
|---|---|
| `ssh` | No authorized key |
| `ssh` | No `Include` line in `sshd_config` |
| `ssh` | A key that isn't installed for root |
| `fail2ban` | An empty ignore list |
| `repos` | A missing keyring |
| `hostname` | A rename inside a Cluster |
| `hostname` | A rename without `hostname_rename` |

The Cluster case points `hostname_corosync_config` at a stub under `/tmp` and leaves `/etc/pve` alone. The other `hostname` case points it at a path under `/tmp` that never exists.

The one-line empty-input guards in `chrony`, `runner`, and `qdevice` have no case.

### Gate

Refusal cases run on the same gate as the `default` scenario. Each role's matrix job runs `molecule test --all`, which runs every scenario of the role in the same job, under the required `role-tests` check. A change under `molecule/refusals/` selects its role, like any other change to the role. The 20-minute timeout covers both scenarios of a role.

## Gate table

All times are UTC. Timeouts are `timeout-minutes` values.

| Workflow | Job | Trigger | Required check | Timeout (minutes) | Concurrency |
|---|---|---|---|---|---|
| `lint.yml` | `lint` | Pull request, `workflow_dispatch` | `lint` | 10 | Per pull request, cancel superseded runs |
| `role-tests.yml` | Path filter | Pull request | No | 5 | Per pull request, cancel superseded runs |
| `role-tests.yml` | One job per role, which runs all of the role's scenarios | Pull request (changed roles, or all eight on a shared change); Monday 09:24; `workflow_dispatch` (all eight) | No | 20 each | Pull request: per pull request, cancel superseded runs. Schedule and dispatch: own group, never cancelled |
| `role-tests.yml` | Summary | Same as the scenarios | `role-tests` | 5 | Same as the scenarios |
| `rehearsal.yml` | Path filter | Pull request | No | 5 | Per pull request, cancel superseded runs |
| `rehearsal.yml` | Clean Rehearsal | Pull request; Monday 09:36; `workflow_dispatch` | No | 60 | Pull request: per pull request, cancel superseded runs. Schedule and dispatch: own group, never cancelled |
| `rehearsal.yml` | Main-first Rehearsal | Pull request only | No | 90 | Per pull request, cancel superseded runs |
| `rehearsal.yml` | Interrupted Rehearsal | Monday 09:36; `workflow_dispatch` | No | 90 | Own group, never cancelled |
| `rehearsal.yml` | Summary of the clean and main-first Rehearsals | Pull request | `rehearsal` | 5 | Per pull request, cancel superseded runs |
| `ansible-configure.yml` | Check, behind `homelab-apply` | Push to `main` that touches `ansible/**`; `workflow_dispatch` | No | 20 | `ansible-configure` |
| `ansible-configure.yml` | Configure, behind a second `homelab-apply` approval | After check | No | 45 | `ansible-configure` |
| `ansible-drift.yml` | Drift check, under `homelab-drift` | Daily 09:12; `workflow_dispatch` | No | 20 | `ansible-drift` |

A `workflow_dispatch` run of `rehearsal.yml` runs what the weekly schedule runs: the clean and interrupted Rehearsals in parallel.

## Required checks on `main`

The ruleset on `main` requires `lint`, `role-tests`, and `rehearsal`. Provisioning adds `Plan` ([ADR 0007](adr/0007-plan-and-apply-provisioning-on-the-runner-behind-approvals.md)), which this suite doesn't decide.

The ruleset also requires the branch to be up to date before merge. That rule makes the main-first Rehearsal's base SHA the tip of `main` at merge. The cost is that each merge makes other open pull requests update and rerun their checks, including a Rehearsal of up to 90 minutes. There's no merge queue and no `merge_group` trigger.

Each required check comes from a summary job that always reports, so a path filter never leaves a check pending:

- The summary job runs with `if: always()`.
- It passes when every job it needs succeeded or was skipped, which includes an empty matrix and a skip from the path filter.
- It fails when any job it needs reports `failure` or `cancelled`.

## Pull request gates

The `lint`, `role-tests`, and `rehearsal` gates run on every pull request:

- They use the default `pull_request` types (`opened`, `synchronize`, and `reopened`), so they also run on drafts.
- They run on hosted runners with no secrets and no environment, so fork pull requests run them as they are. The repository keeps GitHub's default approval for first-time contributors.
- Nothing in this suite runs on a push to `main` except check and configure.

## Concurrency

Each pull request workflow uses this concurrency group:

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
```

A newer push cancels the older run of the same pull request. Scheduled and dispatched runs fall into the `github.ref` group and are never cancelled, so a pull request never cancels a weekly run. The Runner workflows keep the groups that ADRs 0008 and 0010 set.

## Schedules

Each schedule starts a few minutes after the hour, because GitHub can delay or drop scheduled runs at the start of the hour under load:

| Schedule | Time (UTC) | Runs on |
|---|---|---|
| Drift | Daily 09:12 | The Runner |
| Role tests | Monday 09:24 | Hosted runners |
| Rehearsals (clean and interrupted) | Monday 09:36 | Hosted runners |

Drift uses the Runner and the other schedules use hosted runners, so they never compete for a runner. The stagger only spreads out the failure emails. GitHub turns off schedules in a public repository after 60 days with no repository activity. After a quiet stretch, turn them back on.

## Timeouts and failures

A job that runs over its timeout fails, and its summary check turns red. No job retries itself, and no job uses `continue-on-error`. To recover, rerun the failed jobs by hand. If the Proxmox VE installer turns out to be flaky in practice, open a ticket instead of adding a retry.

When a scheduled run fails, GitHub emails the owner. No job opens an issue or a comment.

The Rehearsal and Role test timeouts are estimates. At the timeout review, set each timeout to about twice the measured time, rounded up to 5 minutes, and update the gate table. Until then, the timeouts stay as they are. The check, configure, and Drift timeouts come from ADRs 0008 and 0010.

## Measured times

The following times come from pull request runs with a warm Actions cache. A cold cache adds about 40 seconds of downloads.

| Job | Whole job | Source |
|---|---|---|
| Clean Rehearsal | 10:16-13:01 | [#68](https://github.com/NerdIT-Tech/gitops/issues/68), [#70](https://github.com/NerdIT-Tech/gitops/issues/70), [#71](https://github.com/NerdIT-Tech/gitops/issues/71) |
| Main-first Rehearsal | 11:07-12:46 | [#70](https://github.com/NerdIT-Tech/gitops/issues/70), [#71](https://github.com/NerdIT-Tech/gitops/issues/71) |
| Interrupted Rehearsal | 10:56 | [#71](https://github.com/NerdIT-Tech/gitops/issues/71) |

In the clean Rehearsal from #68, the build took 4:26, the `site.yml` apply 5:40, and the rerun 0:52. The main-first run in #70 changed little on top of its base, so a pull request that changes more Configuration takes longer.

## Deviations

The built suite differs from the decisions in these ways:

- The `runner` scenario runs its container with `--privileged`, because the IPv6 handler runs `sysctl` and Podman mounts `/proc/sys` read-only. Podman runs rootless on the hosted runner, so the flag reaches only the container's own namespaces.
- The `chrony` scenario overrides the chrony unit to run `chronyd -x`, because a container lacks `CAP_SYS_TIME`. The test never shows that the shipped unit runs or that the clock syncs.
- The `repos` scenario fetches the Proxmox keyring from `enterprise.proxmox.com`, pinned by checksum, because `download.proxmox.com` returns 404 for it.
- The Rehearsal runner installs its apt packages (`qemu`, `xorriso`, and `chrony`) unpinned, from the hosted image's Ubuntu archive.
