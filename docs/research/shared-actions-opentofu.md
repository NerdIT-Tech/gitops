# Do NerdIT-Tech/.github's Terraform actions work with OpenTofu?

Research for issue #25 (map #21). Date: 2026-12-17.

## Answer

Only some of them. The actions that touch only S3 or the GitHub API work
with OpenTofu, because they never run a Terraform binary:

- `terraform-release-lock`
- `terraform-plan-lock-acquire`, `-check` and `-release`
- `resolve-pr`
- `semantic-pull-request` and `reusable-semantic-pr-title.yml`

Every action that runs the Terraform CLI breaks. The actions hard-code the
`terraform` command, and all but `terraform-plan` first install HashiCorp
Terraform with `hashicorp/setup-terraform`, with a required
`terraform-version` input. They would run HashiCorp Terraform against
OpenTofu code and OpenTofu-encrypted state, not the `tofu` that `mise.toml`
pins.

The smallest upstream fix is in `terraform-init`, `terraform-fmt`,
`terraform-validate` and `terraform-plan`. Make `terraform-version` optional,
so that an empty value skips the install step, and add a `binary` input that
defaults to `terraform`. Then pass both inputs through `terraform-init-s3`
and `terraform-lint-scan`. The details are in
[Smallest upstream change](#smallest-upstream-change).

Separately, the AWS side isn't ready. The `gitops` CI roles in
infra-terraform may read only `gitops/omada/terraform.tfstate`, not this
repo's `homelab/terraform.tfstate`.

## Sources

Read at these commits. I ran nothing from either clone.

- `NerdIT-Tech/.github` at `8748a9c` (main), plus the release tags.
  - `.github/actions/<name>/action.yml`
  - `.github/actions/terraform-plan-lock-*/plan-lock.sh`
  - `.github/actions/README.md`
  - `.github/workflows/reusable-semantic-pr-title.yml`
  - `.release-please-config.json` and `.release-please-manifest.json`
  - Issue NerdIT-Tech/.github#42.
- `NerdIT-Tech/infra-terraform` at `da83124` (main).
  - `.github/workflows/terraform-pr.yml`, `terraform-apply.yml`,
    `terraform-plan-command.yml` and `conventional-commits.yml`
  - `.github/actions/terraform-job/action.yml`
  - `docs/adr/0007-shared-composite-actions.md` and `docs/adr/0010-plan-lock.md`
  - `repositories.tf`, which holds the `gitops` CI role scope.
- OpenTofu:
  - [S3 backend](https://opentofu.org/docs/language/settings/backends/s3/)
  - [State and plan encryption](https://opentofu.org/docs/language/state/encryption/)
  - [`lockFileSuffix = ".tflock"` in the S3 backend source](https://github.com/opentofu/opentofu/blob/v1.10.0/internal/backend/remote-state/s3/client.go)
    (line 38; line 637 builds the lock path as the state path plus the suffix)
  - [setup-opentofu README](https://github.com/opentofu/setup-opentofu)
- This repo: `tofu/backend.tf`, `tofu/versions.tf`,
  `tofu/.terraform.lock.hcl` and `mise.toml`.

## Facts that decide the answer

1. **The CLI actions install HashiCorp Terraform.** `terraform-init`,
   `terraform-fmt` and `terraform-validate` each start with
   `hashicorp/setup-terraform@dfe3c3f…` (v4.0.1). `terraform-version` is
   `required: true` in all three, and in `terraform-init-s3` and
   `terraform-lint-scan`, which call them. Nothing lets a caller skip the
   install.
2. **They run the command `terraform` by name.** For example, they run
   `terraform init "${args[@]}"`, `terraform fmt …`,
   `terraform validate -no-color -json` and `terraform plan "${args[@]}"`.
   `terraform-plan` installs nothing and uses whatever `terraform` is on
   `PATH`.
3. **The install wins on `PATH`.** setup-terraform adds its directory to
   `PATH` in every action that installs it. So a `terraform` shim for `tofu`
   that the caller adds earlier is shadowed for the rest of those steps.
   (This is inferred from how Actions prepends `PATH` entries; I didn't test
   it.)
4. **Terraform can't read this repo's state.** `TF_ENCRYPTION` is an
   OpenTofu feature, and OpenTofu merges it with any `encryption` block in
   code. It can encrypt both state and plan files. The OpenTofu docs don't
   discuss Terraform compatibility. Terraform has no state encryption, so
   `terraform plan` against the encrypted `homelab/terraform.tfstate` can't
   decode it. (This is an inference; I didn't test it.)
5. **The provider lock is for OpenTofu's registry.**
   `tofu/.terraform.lock.hcl` pins `registry.opentofu.org/bpg/proxmox`.
   Terraform resolves `bpg/proxmox` to `registry.terraform.io`, so its
   `init` would download a different provider artifact and add a lock entry.
   `validate` would then check this repo with the wrong tool.
6. **The plan comment depends on the wrapper.** `terraform-plan`'s `stdout`
   output, and so the sticky PR comment, comes from setup-terraform's
   wrapper script. A plain `tofu` that mise installs has no wrapper, so the
   comment would say `(no output captured)`. setup-opentofu has an
   equivalent `tofu_wrapper` with `stdout`, `stderr` and `exitcode` outputs.
   However, it wraps the command `tofu`, not `terraform`.
7. **The S3 lock object name matches.** With `use_lockfile`, OpenTofu stores
   the lock "right next to" the state, at the state path plus `.tflock`.
   That's the same object `terraform-release-lock` deletes:
   `s3://<bucket>/<state-key>.tflock`. This holds for the default workspace.
   Other workspaces live under `env:/<workspace>/<key>`.
8. **`-backend-config` flags are harmless here.** `terraform-init-s3` always
   passes `bucket`, `key`, `region` and `use_lockfile`. `backend.tf` already
   sets all of them, plus `encrypt = true`. Matching values are harmless. The
   `state-key` default, `terraform.tfstate`, is wrong for this repo and must
   be set to `homelab/terraform.tfstate`.
9. **The AWS roles don't cover this repo's state.** `terraform-init-s3`
   assumes an AWS role over OIDC and requires `role-to-assume`. In
   infra-terraform's `repositories.tf`, the `gitops` entry has plan and apply
   roles scoped to `state_keys = ["gitops/omada/terraform.tfstate"]`, with
   the `homelab` environment. This repo's state key isn't in that list.
   Locally, this repo uses static AWS keys from the Secrets file instead.

## Per action

| Action | Verdict | Why |
| --- | --- | --- |
| `terraform-lint-scan` | Breaks | Requires `terraform-version`, and its fmt, init and validate steps install and run HashiCorp Terraform (facts 1, 2, 5). The tflint and Trivy steps are tool-agnostic. `tflint-version` defaults to `latest`, so pass `0.66.0` to follow the pin rule. |
| `terraform-fmt`, `terraform-init`, `terraform-validate` | Break | Same reasons (facts 1 and 2). |
| `tflint` | Works with inputs | It doesn't run Terraform. Pass `tflint-version: 0.66.0` and `working-directory: tofu`. |
| `terraform-init-s3` | Breaks | It runs `terraform init` through `terraform-init`, which can't read OpenTofu-encrypted state (facts 1 and 4). The backend part would work with `state-key: homelab/terraform.tfstate` (fact 8). It also needs an OIDC role that can reach this key (fact 9). |
| `terraform-plan` | Breaks as is; works only with a shim | It runs `terraform plan`. It would work only if `terraform` on `PATH` is `tofu`, `TF_ENCRYPTION` is in the job env, and no setup-terraform step ran earlier in the job (fact 3). Without a wrapper, the comment is empty (fact 6). The comment header also says "Terraform Plan". |
| `terraform-release-lock` | Works with inputs | It runs only `aws s3 rm s3://<bucket>/<key>.tflock`, which matches OpenTofu's lock object (fact 7). Pass `state-key: homelab/terraform.tfstate`. It needs the AWS CLI and credentials in the job env. |
| `terraform-plan-lock-acquire`, `-check`, `-release` | Work with inputs | They use only `aws s3api` and `jq`, on `<state-key>.planlock`, with S3 conditional writes. Pass `state-key: homelab/terraform.tfstate`. The credentials must be allowed to read, write and delete that key, and the roles need `s3:ListBucket` so a missing lock reads as 404 (infra-terraform ADR-0010). Message text says "Terraform-changing PR", which is cosmetic. |
| `resolve-pr` | Works as is | It runs `actions/checkout` and the GitHub API only. |
| `semantic-pull-request` and `reusable-semantic-pr-title.yml` | Work with inputs | They don't touch Terraform. The defaults are `requireScope: true` and `subjectPattern: "^#[0-9]+.*$"`, so every title would need a scope and a leading `#<issue>`. Set `scopes`, or relax both. The caller must grant `pull-requests: write`. infra-terraform also grants `statuses: write`. |

## Smallest upstream change

To make the CLI actions tool-agnostic, change four files and pass the new
inputs through two wrappers:

1. In `terraform-init`, `terraform-fmt` and `terraform-validate`:
   - Make `terraform-version` optional, with a default of `""`.
   - Guard the setup-terraform step with
     `if: inputs.terraform-version != ''`.
   - Add a `binary` input that defaults to `terraform`.
   - Replace each `terraform …` with `"$TF_BIN" …`, passing the binary
     through `env` as the actions already do for other inputs.
2. In `terraform-plan`, add the same `binary` input. Capture stdout itself,
   with `tee` to a file and a random heredoc delimiter into
   `$GITHUB_OUTPUT`, so the `stdout` output and the comment don't depend on
   a wrapper.
3. In `terraform-init-s3` and `terraform-lint-scan`, pass `binary` and the
   optional `terraform-version` through.

With those changes, this repo can install tools with mise
(`jdx/mise-action`), call the actions with `binary: tofu` and no
`terraform-version`, and put `TF_ENCRYPTION` and the AWS credentials in the
job env. The defaults keep infra-terraform's behavior unchanged, so this is
a minor release (`v1.1.0`), not a new major.

A `tool: terraform|opentofu` input that switches between setup-terraform and
setup-opentofu is an alternative. It's more work upstream and installs a
second copy of `tofu` next to mise's, so I don't recommend it.

The following gaps aren't upstream action changes:

- **AWS roles:** add `homelab/terraform.tfstate`, with its `.tflock` and
  `.planlock` objects, to the `gitops` entry's `state_keys` in
  infra-terraform. Or decide that CI keeps static keys and skips
  `terraform-init-s3`.
- **Plan files:** if `TF_ENCRYPTION` also encrypts plans, an apply job that
  downloads the plan artifact needs the same `TF_ENCRYPTION`.

## Tags and versioning

- **Floating tags:** each action is released on its own by release-please,
  with tags `<action>/vX.Y.Z` and a floating `<action>/v1`
  (`.github/actions/README.md`). At `8748a9c`, every floating `v1` tag points
  at that action's latest release:
  - `terraform-lint-scan` and `terraform-init-s3`: 1.0.2
  - `terraform-init`, `terraform-fmt`, `terraform-plan`,
    `terraform-release-lock` and `tflint`: 1.0.1
  - `terraform-validate` and `resolve-pr`: 1.0.0
  - `semantic-pull-request`: 1.0.2
  - The three plan-lock actions: 1.1.0
- **resolve-pr:** a `resolve-pr/v1` tag now exists. infra-terraform ADR-0007
  still pins `resolve-pr/v1.0.0` "until a `resolve-pr/v1` tag exists".
- **Skipped tags:** release automation has skipped tags before
  (NerdIT-Tech/.github#42). A release PR's title was edited to pass the
  title lint, and release-please then aborted every run. As a result,
  `terraform-lint-scan/v1.0.1` was never tagged automatically, and someone
  created it and moved `v1` by hand. ADR-0007's advice stands: a higher tag
  isn't proof that a fix landed, so read the file at the tag.
- **Unreleased changes on main:** main has unreleased changes to
  `terraform-lint-scan`, `terraform-init-s3`, `terraform-validate` and
  `resolve-pr`. The released `v1` tags of `terraform-lint-scan` and
  `terraform-init-s3` call their siblings by the fully qualified
  `NerdIT-Tech/.github/.github/actions/<name>@<name>/v1`. Main switches
  them to the self-repository `$/.github/actions/<name>` form.
  `reusable-semantic-pr-title.yml` records that a `$/` reference made
  callers in other repos fail at startup on 2026-12-06. Check that the next
  `terraform-lint-scan` and `terraform-init-s3` releases work from another
  repo before you float onto them.
- **No tag for the PR-title workflow:** `reusable-semantic-pr-title.yml` is
  in `.release-please-config.json` but not in the manifest, and no
  `reusable-semantic-pr-title/*` tag exists. Its header says to pin
  `@reusable-semantic-pr-title/v0`, a tag that doesn't exist.
  infra-terraform pins it by commit SHA (`683ca1a…`). Do the same until a
  tag exists.
