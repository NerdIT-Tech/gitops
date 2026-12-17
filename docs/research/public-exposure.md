# What a public repo exposes from plan, check, and logs

Research for issue #24 (map #21). It feeds #30, "What is the Provisioning plan/apply flow?".
Checked on 2026-12-17 against OpenTofu 1.13 docs, `bpg/proxmox` v0.125.2 source,
ansible-core 2.22.1 (the version in `uv.lock`), and GitHub docs.

## Answer

The `NerdIT-Tech/gitops` repo is public. A PR comment is readable by anyone
without signing in, and it stays until someone deletes it. Any signed-in GitHub
user can read Actions logs and download artifacts for 1 to 90 days. GitHub masks
secrets only in logs and job summaries. Nothing masks a PR comment.

A human-readable `tofu plan` posted as a sticky comment is acceptable. OpenTofu
prints `(sensitive value)` for sensitive attributes. The saved plan file is not
acceptable unencrypted. It holds the full configuration, the input variables,
and every value in cleartext. OpenTofu can encrypt plan files with a `plan {}`
block in `TF_ENCRYPTION`, and that block is separate from the `state {}` block.

`ansible-playbook --check --diff` with this repo's roles prints file diffs and,
at `-v`, command output. None of it is secret today. The task keyword `no_log: true`
hides the whole result, diff included. `diff: false` hides only the diff.

## Who can see what on a public repo

| Output | Who can see it | How long |
| --- | --- | --- |
| PR comment, and its edit history | Anyone on the internet. "Public repositories are accessible to everyone on the internet." [gh-repos] "Anyone with read access to a repository can view a comment's edit history." [gh-edits] | Until deleted. Edits keep the original and the last 99 versions. Authors and anyone with write access can delete content from the history. [gh-edits] |
| Actions run logs | Any signed-in GitHub user: "You must be logged in to a GitHub account to view workflow run information, including for public repositories." [gh-logs] | 90 days by default. A public repo can set 1 to 90 days. [gh-retention] Write access can delete a run's logs. [gh-logs] |
| Job summaries (`GITHUB_STEP_SUMMARY`) | Same as logs | Same as logs. Remove one only by deleting the whole run. [gh-commands] |
| Actions artifacts | Any signed-in GitHub user. Downloads need read access [gh-download], and the artifact URL needs a signed-in user [upload-artifact]. On a public repo every user has read access. | Repo default, 1 to 90 days on a public repo. `retention-days` on `actions/upload-artifact` sets it per artifact, minimum 1. [upload-artifact] Write access can delete an artifact sooner. |

Two GitHub rules shape where the plan can run:

- Fork PRs get no secrets: "secrets are not passed to the runner when a
  workflow is triggered from a forked repository", and `GITHUB_TOKEN` is read-only. [gh-events]
  A fork PR therefore cannot plan against the Cluster. Don't work around
  this with `pull_request_target` plus a checkout of the PR head; GitHub warns
  against exactly that. [gh-secure]
- "self-hosted runners should almost never be used for public repositories",
  because "any user can open pull requests against the repository and compromise the environment." [gh-secure]
  This matters for the runner location: a runner that reaches the Proxmox API
  must not run fork PR code.

## Masking in GitHub Actions

- `::add-mask::VALUE` stops a value from being "printed in the log", and the value
  is "treated as a secret and will be redacted on the runner". Register it
  before the value is printed. [gh-commands]
- Job summaries "automatically mask any secrets". [gh-commands]
- Redaction is best effort: "automatic redaction is not guaranteed". Secrets in
  JSON, XML, or YAML blobs, and encoded or derived values, can slip through
  unless each form is registered. [gh-secure]
- After masking a value, "you won't be able to set that value as an output". [gh-commands]
- GitHub documents masking for logs and summaries only. A PR comment body that
  a workflow posts, for example from `steps.plan.outputs.stdout`, is published
  as-is. Treat the comment as unmasked.
- If a secret reaches a log: "delete the log and rotate the secret". [gh-secure]

## OpenTofu plan output and plan files

- **Plan file (`-out`).** It "_does_ contain your full configuration" and
  "all of the plan options including the input variables", and values
  "may be saved in cleartext in the plan file unless plan encryption is enabled."
  OpenTofu says to "treat saved plan files as potentially-sensitive artifacts or enable plan encryption." [tofu-plan]
- **JSON.** "When using the `-json` command-line flag, any sensitive values in
  OpenTofu state will be returned in plain text." This covers `tofu show -json`
  of a plan. `-show-sensitive` also reveals them. [tofu-show]
- **Human plan output.** OpenTofu hides values of sensitive variables and outputs
  in plan and apply output. [tofu-vars] [tofu-outputs] Provider attributes
  marked sensitive print as `(sensitive value)` too. Everything else prints in full.
- **State.** Sensitive values are still in state "in cleartext". [tofu-vars]
- **Ephemeral variables.** OpenTofu does not store them in state. "Only the
  variable names will be saved in the plan." [tofu-vars] Ephemeral outputs and
  write-only attributes keep values out of state and plan. [tofu-outputs]
- **Plan encryption.** "OpenTofu supports encrypting state and plan files at rest." The
  encryption block has separate `state {}` and `plan {}` targets. Both can come
  from the `TF_ENCRYPTION` environment variable, which this repo already uses.
  `enforced = true` refuses to write unencrypted data. The only method is AES-GCM.
  The PBKDF2 key provider wants a passphrase of at least 16 characters. [tofu-enc]
  The page does not cover plan stdout; encryption protects the file, not
  the printed plan.

Check without reading the Secrets file: `tofu/backend.tf` says `TF_ENCRYPTION`
configures state encryption. Whether it also has a `plan {}` block with
`enforced = true` is unknown here. The answer to #30 must decide it. The CI job
that applies the saved plan needs the same key.

## What a bpg/proxmox plan would show

`tofu/` declares the provider (`bpg/proxmox` 0.125.2) and no resources yet. The
provider reads its endpoint and token from `PROXMOX_VE_ENDPOINT` and
`PROXMOX_VE_API_TOKEN`; provider configuration does not appear in plan output.
The provider marks `api_token`, `password`, and the SSH `password` and
`private_key` sensitive. [bpg-src `fwprovider/provider.go`]

For the resources Guests will likely use, the v0.125.2 schema marks these as sensitive:

| Resource | Sensitive (prints `(sensitive value)`) | Not sensitive (prints in full) |
| --- | --- | --- |
| `proxmox_virtual_environment_vm` | `initialization.user_account.password` | `user_account.keys` (public SSH keys), user name, IP config, MAC addresses, VM ID, node name, storage and bridge names, tags, description |
| `proxmox_virtual_environment_container` | `initialization.user_account.password` | Same as the VM |
| `proxmox_virtual_environment_file` | nothing | `source_raw.data`: a cloud-init snippet prints in full |
| `proxmox_cloudinit_bootstrap` | seed file contents | |
| `proxmox_virtual_environment_user` | `password` | |
| `proxmox_virtual_environment_user_token` | `value` (the token secret) | token ID, user, privileges |
| `proxmox_virtual_environment_certificate` | `private_key` | certificate |

Sources: `proxmoxtf/resource/vm/vm.go`, `proxmoxtf/resource/container/container.go`,
`proxmoxtf/resource/file.go`, `fwprovider/nodes/cloudinitbootstrap/resource.go`,
`proxmoxtf/resource/user.go`, `fwprovider/access/resource_user_token.go`,
`proxmoxtf/resource/certificate.go`. [bpg-src]

Write-only attributes exist only for the OpenID realm `client_key_wo`, the ACME
DNS plugin, and the metrics server `influx_token_wo`. A VM password set in OpenTofu
therefore lands in state and in the plan file. Only the printed plan hides it.

The non-sensitive fields expose the Cluster's layout: Node names, Guest names and
IDs, LAN addresses, and storage names. The repo already publishes the Node
addresses in `ansible/inventory/group_vars/all.yml`, so a plan comment adds
little. The one real risk is a secret inside a value the provider does not mark
sensitive, such as a password or token written into `source_raw.data`.

## What `ansible-playbook --check --diff` prints

The `mise run check` task runs `ansible-playbook ansible/site.yml --check --diff`,
with the default callback and YAML result format.

- "Diff mode is most common in modules that manipulate files (for example, the
  template module)". "Because the `--diff` option can reveal sensitive information,
  you can disable it for a task by specifying `diff: false`." [ans-check]
- Here, `template`, `copy`, and `lineinfile` print before-and-after file
  content: Chrony, fail2ban, firewall (`cluster.fw`, `<node>.fw`), SSH drop-ins,
  APT sources, `/etc/hostname`, `/etc/hosts`, and the root `authorized_keys`
  and `known_hosts` lines in the `cluster` role. These hold addresses, rules,
  and public keys. None holds a secret.
- `slurp` returns file content base64-encoded, and `command` returns stdout. The
  default callback prints a result's details only with `-v` or on failure. The
  repo slurps `corosync.conf`, `sshd_config`, `/etc/hostname`, the root
  `authorized_keys`, and public keys; none is secret. In check mode, the 14
  tasks with `check_mode: false` still run and still produce output. [ans-check]
- `debug` messages print node names and states.
- The task keyword `no_log: true` replaces the whole result. In ansible-core
  2.22.1 only `_ansible_no_log`, `attempts`, `changed`, `deprecations`,
  `exception`, `retries`, and `warnings` survive, plus the message "the output
  has been hidden due to the fact that 'no_log: true' was specified for this
  result". `diff` is not kept, so `no_log` also hides the diff.
  [`ansible/_internal/_task.py`, `PRESERVE` and `as_result_dict`]
- `no_log` "does not affect debugging output" (`ANSIBLE_DEBUG`). [ans-log] [ans-faq]
- ansible-core 2.22 also masks registered secrets as `$REDACTED$`. It registers
  module options marked `no_log`, vault values, prompted passwords, plugin options
  marked `secret: true`, and values passed through `register_secret`. Masking is
  "best effort", matches exact strings only, and skips fact and inventory caches. [ans-mask]
  The Proxmox inventory plugin marks `password` and `token_secret` `secret: true`,
  so the Ansible token is masked. A value read with the `env` lookup elsewhere is
  not registered on its own.
- No task in the repo sets `no_log` or `diff: false` today. Nothing needs it yet.
  A future task that templates a secret needs both, or `register_secret`.
- `want_facts: true` in `inventory/proxmox.yml` puts each Guest's Proxmox config into
  `proxmox_*` host variables. Ansible prints them only if a task dumps them or a
  fact cache is published.

## What must never reach public output

1. An unencrypted saved plan file, as an artifact or anywhere else.
2. `tofu show -json`, `-show-sensitive`, or state output.
3. `TF_LOG` provider logs. The provider talks to the API with the token, and
   GitHub masks only values it knows as secrets.
4. The Secrets file, the age key, `TF_ENCRYPTION`, or any `PROXMOX_*`, `AWS_*`
   value from `sops exec-env`. Each value from the Secrets file that a step uses
   needs `::add-mask::` before anything prints it.
5. Any secret in a resource attribute that `bpg/proxmox` does not mark sensitive,
   for example cloud-init `source_raw.data`.
6. Ansible `-vvv` or `ANSIBLE_DEBUG` output, and fact or inventory caches.

## Mitigations

| Mitigation | Covers | Does not cover |
| --- | --- | --- |
| Post plan stdout (`-no-color`), not the plan file or JSON | Sensitive attributes print `(sensitive value)` | Secrets in non-sensitive attributes |
| A summary comment (resource counts plus addresses) instead of full output | Attribute values | Resource names and addresses |
| `plan {}` encryption with `enforced = true` in `TF_ENCRYPTION` | Plan artifact at rest | Printed plan text |
| `retention-days: 1` to `5` on the plan artifact; set repo log retention low | Exposure time | Exposure inside the window |
| `::add-mask::` on every Secrets file value in each job | Logs and summaries | PR comments; transformed values |
| `sensitive = true` variables and outputs; ephemeral variables | Plan and apply text; ephemeral values stay out of state and plan | State and plan file for non-ephemeral values |
| `no_log: true` / `diff: false` / `register_secret` on Ansible tasks | Task results / diffs / exact secret strings | `ANSIBLE_DEBUG`; caches |
| No secrets for fork PRs; no self-hosted runner for fork PRs | Secret theft through PR code | Nothing on its own |

## Facts for #30

- The sticky comment can carry `tofu plan -no-color` output. Code review must
  confirm that no secret sits in a non-sensitive attribute, and cloud-init
  snippets are the main risk.
- The plan artifact must be encrypted with a `plan {}` block and `enforced = true`.
  Give it `retention-days` of a few days. The apply job decrypts it with the same
  `TF_ENCRYPTION`.
- Never run `tofu show -json` into a log. A destroy guard that parses JSON must
  read it from a pipe, as infra-terraform's `check-no-destroy.py` does, and print
  only resource addresses.
- infra-terraform's flow uploads `tfplan` unencrypted with `retention-days: 5`.
  Terraform has no plan encryption, so any signed-in user can download that
  file. Don't copy the step without adding encryption.
- Fork PRs cannot plan, since they get no secrets. The `Plan` check must report
  a clear skip for them.
- Mask every Secrets file value in each job before any step prints.

## Sources

- [gh-repos] GitHub Docs, About repositories: <https://docs.github.com/en/repositories/creating-and-managing-repositories/about-repositories>
- [gh-edits] GitHub Docs, Tracking changes in a comment: <https://docs.github.com/en/communities/moderating-comments-and-conversations/tracking-changes-in-a-comment>
- [gh-logs] GitHub Docs, Using workflow run logs: <https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs>
- [gh-retention] GitHub Docs, Managing GitHub Actions settings for a repository: <https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository>
- [gh-download] GitHub Docs, Downloading workflow artifacts: <https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts>
- [gh-commands] GitHub Docs, Workflow commands: <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands>
- [gh-secure] GitHub Docs, Secure use reference: <https://docs.github.com/en/actions/reference/security/secure-use>
- [gh-events] GitHub Docs, Events that trigger workflows: <https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows>
- [upload-artifact] actions/upload-artifact README: <https://github.com/actions/upload-artifact>
- [tofu-plan] OpenTofu, Command: plan: <https://opentofu.org/docs/cli/commands/plan/>
- [tofu-show] OpenTofu, Command: show: <https://opentofu.org/docs/cli/commands/show/>
- [tofu-vars] OpenTofu, Input variables: <https://opentofu.org/docs/language/values/variables/>
- [tofu-outputs] OpenTofu, Output values: <https://opentofu.org/docs/language/values/outputs/>
- [tofu-enc] OpenTofu, State and plan encryption: <https://opentofu.org/docs/language/state/encryption/>
- [bpg-src] bpg/terraform-provider-proxmox at v0.125.2 (commit 531bba1): <https://github.com/bpg/terraform-provider-proxmox/tree/v0.125.2>
- [ans-check] Ansible docs, Validating tasks: check mode and diff mode: <https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html>
- [ans-log] Ansible docs, Logging Ansible output: <https://docs.ansible.com/ansible/latest/reference_appendices/logging.html>
- [ans-faq] Ansible docs, FAQ, "How do I keep secret data in my playbook?": <https://docs.ansible.com/ansible/latest/reference_appendices/faq.html#keep-secret-data>
- [ans-mask] Ansible docs, Masking secrets in Ansible output (ansible-documentation source, `playbooks_secret_masking.rst`): <https://github.com/ansible/ansible-documentation/blob/devel/docs/docsite/rst/playbook_guide/playbooks_secret_masking.rst>
- ansible-core 2.22.1 source, `lib/ansible/_internal/_task.py`: <https://github.com/ansible/ansible/blob/v2.22.1/lib/ansible/_internal/_task.py>
- infra-terraform, `.github/workflows/terraform-pr.yml` and `docs/adr/0002-plan-gated-apply.md`; NerdIT-Tech/.github `terraform-plan` action.
