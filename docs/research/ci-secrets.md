# Can CI get its secrets without static keys?

Research for [#23](https://github.com/NerdIT-Tech/gitops/issues/23), part of map [#21](https://github.com/NerdIT-Tech/gitops/issues/21). It feeds the decision in [#27](https://github.com/NerdIT-Tech/gitops/issues/27) ("What is the CI secrets model?"). Researched on 2026-12-17.

## Answer

Partly. Two of the four credentials can go fully keyless, and the other two can't:

| Credential | Keyless? | Best mechanism |
| --- | --- | --- |
| S3 state access | Yes | GitHub OIDC to the existing `gitops-plan` and `gitops-apply` IAM roles. The roles need three fixes first (see [S3 state access](#s3-state-access)). |
| State-encryption passphrase (`TF_ENCRYPTION`) | Yes | Replace the PBKDF2 passphrase with OpenTofu's `aws_kms` key provider. Both roles call KMS through OIDC, so no passphrase is left to store. |
| Proxmox API tokens | No | Proxmox has no workload-identity exchange. Use separate, privilege-separated tokens with an expiry date: a read-only one for plan and check, and a write one for apply and configure. Deliver them through OIDC (a SOPS file with an AWS KMS recipient, or Secrets Manager), not as stored GitHub secrets. |
| SSH key for Configuration | Not without a signer | Short-lived OpenSSH user certificates need a CA signing service, which the homelab doesn't run. Until it does, use a dedicated CI key, not the owner's Vault key. Restrict it with `from=` and deliver it like the Proxmox tokens. |

The strongest fit for this repo is to **add an AWS KMS key as a second SOPS recipient of the Secrets file**. The devcontainer keeps decrypting with the age key from the Vault (ADR 0002). CI assumes an IAM role through OIDC and decrypts with KMS, so `sops exec-env` works unchanged in both places and the Secrets file stays the single source of truth. To separate plan from apply, split the Secrets file into a plan file and an apply file, each encrypted to a different KMS key that only the matching role can use.

The other two credentials, the `PROXMOX_ROOT_PASSWORD` used to join Nodes and the Proxmox tokens, stay static secrets whatever the delivery. OIDC only controls who can fetch them, for how long, and with what audit trail.

## What exists today

### This repo

- `tofu/backend.tf` uses the S3 backend: bucket `nerdit-tech-terraform-state`, key `homelab/terraform.tfstate`, `use_lockfile = true`. Static `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` come from the Secrets file. State encryption comes from `TF_ENCRYPTION`, also in the Secrets file, because the passphrase must not be committed.
- `tofu/providers.tf` reads `PROXMOX_VE_ENDPOINT` and `PROXMOX_VE_API_TOKEN` (the OpenTofu token). It configures no SSH.
- Ansible reads a second token (`PROXMOX_URL`, `PROXMOX_USER`, `PROXMOX_TOKEN_ID`, `PROXMOX_TOKEN_SECRET`) and `PROXMOX_ROOT_PASSWORD`. Per ADR 0004 and `docs/bootstrap.md`, the Ansible token is **not read-only**: it holds `Sys.Modify` on `/` and `Datastore.Allocate` on `/storage`.
- Configuration connects as `ansible_user: root` (`ansible/inventory/group_vars/all.yml`).
- Every `mise` task wraps its command in `sops exec-env secrets/secrets.enc.yaml`. The age key comes from the Vault into `/run/age` (ADR 0002).
- The repo has no `.github/workflows` yet.

### GitHub settings for `NerdIT-Tech/gitops` (read with `gh api`)

- One environment, `homelab`, with **no protection rules and no deployment branch policy**.
- Environment secrets left over from the earlier repo: `PROXMOX_API_TOKEN`, `PROXMOX_SSH_PRIVATE_KEY`, `SSH_PRIVATE_KEY`. Environment variables: `PROXMOX_ENDPOINT`, `PROXMOX_NODE`, `PROXMOX_SSH_USERNAME`, `SSH_PUBLIC_KEY`. Repo secret: `PORKBUN_API_SECRET`.
- The OIDC subject claim is immutable: `sub_claim_prefix` is `repo:NerdIT-Tech@194043185/gitops@1317707257`.

### The role pair in `NerdIT-Tech/infra-terraform`

- [ADR-0004](https://github.com/NerdIT-Tech/infra-terraform/blob/main/docs/adr/0004-ci-role-trust.md): CI reaches AWS through GitHub OIDC only. Each repo gets a read-only `<repo>-plan` and a read-write `<repo>-apply` role from `modules/aws/tf-iams`. Subjects use `repo:NerdIT-Tech@*/<repo>@*:...`.
- `modules/aws/tf-iams/main.tf`: the plan role trusts `:pull_request`, `:ref:refs/heads/<plan_refs>` (default `main`), and `:environment:<plan_environment>` if set. The apply role trusts `:environment:<apply_environment>` and, if set, `apply_refs`. The plan role gets `s3:GetObject` on the state keys and the apply role gets `GetObject` and `PutObject`. Both can read and write the `.tflock` and `.planlock` objects. Both can list key names in the shared bucket (a known widening, ADR-0010).
- `repositories.tf`, entry `gitops`: `state_keys = ["gitops/omada/terraform.tfstate"]`, `plan_environment = "homelab"`, `apply_environment = "homelab"`, and `environments = { homelab = {} }`. The comments describe the earlier repo's `terraform-pr.yml`, which #14 replaced.
- [ADR-0003](https://github.com/NerdIT-Tech/infra-terraform/blob/main/docs/adr/0003-state-and-trust-root.md): the bucket uses SSE-S3, not SSE-KMS. The tripwire says to revisit that "if the bucket ever holds state with sensitive values". This repo's state is encrypted client-side by OpenTofu, which covers that case.
- The `github-repository` module can set an environment's `reviewer_users`, `reviewer_teams`, `prevent_self_review`, `wait_timer`, and `deployment_branches`, so the fixes below are all config in `repositories.tf`.

## S3 state access

**Mechanism.** `aws-actions/configure-aws-credentials` with `id-token: write` assumes the role through `AssumeRoleWithWebIdentity`. The session lasts one hour by default ([configure-aws-credentials](https://github.com/aws-actions/configure-aws-credentials)). GitHub calls these "short-lived, well-scoped access tokens" and recommends them for cloud access ([Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use)).

**Subject claims.** GitHub uses `repo:ORG/REPO:environment:NAME` when a job references an environment. It uses `:pull_request` or `:ref:refs/heads/BRANCH` "only if the job doesn't reference an environment". Repos that opt in to immutable subjects use `repo:OWNER@OWNER-ID/REPO@REPO-ID:...` ([OIDC reference](https://docs.github.com/en/actions/reference/security/oidc)). The module's `@*` patterns match the gitops prefix above.

**Fork pull requests.** For a `pull_request` from a fork, GitHub changes "any write permissions to read only" ([Workflow syntax, permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). `id-token: write` is required to request the token ([OIDC reference](https://docs.github.com/en/actions/reference/security/oidc)), so a fork PR can't assume the plan role. Secrets aren't passed to fork runs either ([Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)).

**Three problems in the current role config.** All three are changes in `infra-terraform/repositories.tf` (#32):

1. **Wrong state key.** The roles cover `gitops/omada/terraform.tfstate`, but this repo's backend uses `homelab/terraform.tfstate`. Either set `state_keys = ["homelab/terraform.tfstate"]` or move the backend key under `gitops/` to match the bucket's per-repo convention (ADR-0003: "each under its own state key").
2. **Plan can assume apply.** `plan_environment` and `apply_environment` are both `homelab`. A plan job that declares `environment: homelab` presents `...:environment:homelab`, which the apply role's trust policy accepts. ADR-0004 names this risk: "Giving a plan job the apply environment would give it the apply role's subject." Fix: give the plan job no environment (it then presents `:pull_request` or `:ref:`), or a separate environment such as `homelab-plan`.
3. **The apply environment has no gate.** `homelab` has no reviewers and no branch policy. Any branch whose workflow declares `environment: homelab` gets the apply role and the environment secrets. GitHub withholds environment secrets "until one of the required reviewers approves it", and can restrict deployment to protected branches ([Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)). Required reviewers are available for public repos on every plan. Set `reviewer_users`, `prevent_self_review` if more than one person can approve, and `deployment_branches = { protected_branches = true }`.

**Assessment.**

- **Blast radius if leaked:** a session of up to one hour, limited to one state key (read for plan, read and write for apply). State contents stay ciphertext unless the encryption key also leaks.
- **Rotation:** none needed. Every job gets new credentials.
- **Plan and apply separation:** by role and subject, once problem 2 is fixed.
- **ADR 0002:** consistent. CI holds no key at all.

The static IAM user in the Secrets file is then needed only by the devcontainer. Retiring it is a separate question for #33.

## State-encryption passphrase

OpenTofu's key providers are PBKDF2, AWS KMS, GCP KMS, Azure Key Vault, OpenBao, and External ([State and plan encryption](https://opentofu.org/docs/language/state/encryption/)).

| Option | Static secret? | Blast radius if leaked | Rotation | Plan and apply | ADR 0002 |
| --- | --- | --- | --- | --- | --- |
| `pbkdf2` passphrase as a GitHub environment secret | Yes, a second copy outside the Secrets file | Decrypts every past and present state version for anyone who can read the bucket | By hand: add the new key, keep the old one as `fallback`, and apply once to re-encrypt | None. Both jobs need the same passphrase. | Not a Vault key, but a copy that drifts from the Secrets file |
| `pbkdf2` passphrase fetched through OIDC (SOPS with a KMS recipient, Secrets Manager, or SSM) | Yes, but CI stores no copy | Same as above | Same as above | None | Consistent |
| `aws_kms` key provider | **No** | Nothing to leak. Decryption needs a live IAM session with `kms:Decrypt`. | KMS automatic key rotation. OpenTofu wraps a fresh data key per file. | Both roles need `kms:GenerateDataKey` and `kms:Decrypt`. Write separation stays in S3. | Consistent |
| `openbao` key provider | No (needs `BAO_TOKEN` or a JWT login) | Depends on the OpenBao policy | OpenBao transit key rotation | Possible with two policies | Needs an OpenBao server, which the homelab doesn't run |

How `aws_kms` works:

- OpenTofu "generates a fresh data encryption key for each state or plan file and wraps it with the key you reference". `key_spec` is `AES_256`. Its authentication options are "identical to the S3 backend", so the OIDC session from `configure-aws-credentials` works as is ([State and plan encryption](https://opentofu.org/docs/language/state/encryption/)).
- The source of `Provide()` calls `GenerateDataKey` on every run, and `Decrypt` when the file already has key metadata ([`aws_kms/provider.go`](https://github.com/opentofu/opentofu/blob/main/internal/encryption/keyprovider/aws_kms/provider.go)). The plan role therefore needs `kms:GenerateDataKey` as well as `kms:Decrypt`. That doesn't let plan write state, because `s3:PutObject` is still denied.
- A KMS key costs $1 a month. The first 20,000 requests a month are free ([AWS KMS pricing](https://aws.amazon.com/kms/pricing/)).
- The key ARN isn't secret, so the `encryption` block can move from `TF_ENCRYPTION` into `tofu/` code. That removes the reason `backend.tf` gives for the environment variable.
- Set `enforced = true` so OpenTofu refuses to write unencrypted state. The docs recommend it for environment-based configuration ([State and plan encryption](https://opentofu.org/docs/language/state/encryption/)).
- Migrate by configuring the current PBKDF2 method as the `fallback`. OpenTofu tries the fallback when it can't read a file with the new method, and always writes with the new method.
- The devcontainer then needs AWS credentials with the same two KMS permissions. The static IAM user in the Secrets file can get them, or #33 can decide on something else.

**Plan files.** Plan files have their own `plan {}` block ([State and plan encryption](https://opentofu.org/docs/language/state/encryption/)). If CI uploads a saved plan as an artifact, as infra-terraform's flow does ([infra-terraform ADR-0002](https://github.com/NerdIT-Tech/infra-terraform/blob/main/docs/adr/0002-plan-gated-apply.md)), the plan file holds provider-supplied values in clear text unless the `plan` block encrypts it. Anyone who can read a public repo can download its artifacts, so this matters for #24.

## Proxmox API tokens

Proxmox VE documents API tokens as its non-interactive authentication. I found no documented way to exchange a GitHub OIDC token for a Proxmox session, so a token stays a static secret. What can shrink is its scope and lifetime ([User Management](https://pve.proxmox.com/wiki/User_Management)):

- **Privilege separation.** With separated privileges, the default for new tokens, "effective permissions are calculated by intersecting user and token permissions", and a token "can never have permissions on any given path that their associated user does not have".
- **Expiry.** A token can carry an expiry date: "The authentication code refuses requests once the deadline has passed." A cluster token policy can require expiry dates and cap the lifetime (`max-lifetime`, in seconds).
- **Rotation.** The secret is shown once. "Tokens can always be deleted and recreated", or the secret can be regenerated if the policy allows it, and "the old secret stops working".
- **Read-only role.** `PVEAuditor` "has read only access". `Sys.Audit`, `VM.Audit`, and `Datastore.Audit` are the view privileges.

**Plan and apply separation.** Four tokens map onto the two tools and two phases:

| Token | Phase | Role |
| --- | --- | --- |
| OpenTofu plan | `tofu plan` (refresh only) | `PVEAuditor` on `/`, plus `SDN.Audit`. The bpg provider says to keep `SDN.Audit` or bridges disappear from reads ([bpg/proxmox docs](https://github.com/bpg/terraform-provider-proxmox/blob/main/docs/index.md)). |
| OpenTofu apply | `tofu apply` | The current least-privilege OpenTofu role. |
| Ansible check | `--check --diff`, inventory | `PVEAuditor`. Check mode only reads, but each custom module must honour check mode before any API write. |
| Ansible configure | Configuration | The ADR 0004 set: `Sys.Audit`, `Sys.Modify` on `/`, `Datastore.Allocate` on `/storage`, `VM.Audit`. |

A leaked read-only token exposes Guest and Node configuration but can't change anything. A leaked write token can do whatever its role allows until it expires or is regenerated.

**Keep SSH out of Provisioning in CI.** The bpg provider needs SSH to a Node only for snippet uploads, some file types, disk imports from a local path, and container `idmap`. Some operations work only as `root@pam` ([bpg/proxmox docs](https://github.com/bpg/terraform-provider-proxmox/blob/main/docs/index.md)). `providers.tf` uses none of them today. The leftover `PROXMOX_SSH_PRIVATE_KEY` environment secret belongs to the earlier repo and isn't needed.

**`PROXMOX_ROOT_PASSWORD`.** The Cluster join uses this password. It is all-powerful and static, and no mechanism here makes it short-lived. Fetch it only in the configure job, and change it after any suspected leak.

## SSH key for Configuration

Today Configuration connects as `root`, including in check mode. The SSH key therefore gives root on every Node whether the job is `check` or `configure`, and the SSH layer has no plan and apply split.

**Short-lived SSH certificates.** OpenSSH can sign a user key with a CA key (`ssh-keygen -s`), with a key ID for logs and revocation (`-I`), principals (`-n`), a validity window (`-V`, for example `+30m`), and options such as `source-address` ([ssh-keygen(1)](https://man.openbsd.org/ssh-keygen)). `sshd` accepts certificates from CAs listed in `TrustedUserCAKeys` for the users in the certificate's principals. `AuthorizedPrincipalsFile` can narrow that, and `RevokedKeys` can revoke ([sshd_config(5)](https://man.openbsd.org/sshd_config)).

- **Blast radius if leaked:** a certificate valid for minutes, from one source address.
- **Rotation:** automatic, by expiry.
- **Plan and apply separation:** possible with different principals, for example a non-root principal for check.
- **ADR 0002:** consistent. The owner's key stays in the Vault, and `TrustedUserCAKeys` is ordinary Configuration.
- **The catch: CI needs a signer it can reach without a static credential.** Options:
  - An OpenBao SSH secrets engine. Its JWT auth can verify tokens through an OIDC discovery URL and `bound_claims` ([OpenBao JWT auth](https://openbao.org/docs/auth/jwt/)), so a GitHub OIDC token could log in. I didn't verify it against GitHub's issuer. It means running and securing OpenBao.
  - A custom signer, for example on the self-hosted runner (#26).

  Either one is new infrastructure.

**Without a signer.**

- Generate a dedicated CI key pair. Don't copy the owner's Vault key into CI, which would break ADR 0002.
- Install the public key through Configuration with `from="<runner address>"` in `authorized_keys`, so a leaked key is useless off the runner.
- Deliver the private key through OIDC, as described in the next section.
- Rotate it by hand: replace the key, then remove the old one from `authorized_keys`.
- For check mode, consider a non-root user with `become`. That is a Configuration design question for #31.

## Delivery mechanisms compared

These options deliver the static values (Proxmox tokens, root password, SSH key, and the passphrase if it stays).

| Mechanism | Static credential in GitHub? | Blast radius if CI is compromised | Rotation | Plan and apply separation | Single source of truth | ADR 0002 | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GitHub environment secrets | Yes, each value | Each environment's values. "Any user with write access to your repository has read access to all secrets" ([Secure use](https://docs.github.com/en/actions/reference/security/secure-use)). | By hand with `gh secret set`, in step with the Secrets file | One environment per phase, gated by reviewers and branch policy | No. A second copy that drifts. | Copies, but no Vault keys | Free |
| An age key in a GitHub secret, then `sops exec-env` | Yes, a key that decrypts everything | **The whole Secrets file**, including git history, since the ciphertext is in a public repo | Generate a new key, `sops updatekeys`, then `sops rotate` | None with one file | Yes | Breaks it if the Vault key is copied. A separate CI age key is a new long-lived key outside the Vault. | Free |
| **SOPS with an AWS KMS recipient, through OIDC** | **No** | What the role's KMS key decrypts, for a one-hour session | KMS key rotation. `sops updatekeys` and `sops rotate` when recipients change. | One file and one KMS key per phase. Only the matching role gets `kms:Decrypt`. | Yes | Consistent. The devcontainer keeps age from the Vault. | $1 a month per KMS key |
| AWS Secrets Manager through OIDC | No | What the role's `GetSecretValue` covers, for one hour | Values by hand, or Lambda rotation (no Proxmox rotator exists) | IAM per role | No, unless it replaces the Secrets file | Consistent | $0.40 a secret a month, plus $0.05 per 10,000 API calls ([pricing](https://aws.amazon.com/secrets-manager/pricing/)) |
| SSM Parameter Store (SecureString) through OIDC | No | Same as Secrets Manager | By hand | IAM per role and per path | No, unless it replaces the Secrets file | Consistent | Standard parameters free ([pricing](https://aws.amazon.com/systems-manager/pricing/)) |
| Bitwarden Secrets Manager | Yes, a machine access token | Everything the token's project holds | Token by hand | One token per project | Moves the source to Bitwarden | ADR 0002 rejected a machine token | Not evaluated |

Notes on the SOPS and KMS option:

- With several master keys, SOPS encrypts the data key "such that if any of the master keys is available, the file can be decrypted" ([Key groups](https://getsops.io/docs/usage/identities/key-groups/)). Adding a KMS key beside the age key changes nothing for the devcontainer.
- A KMS entry can name a role to assume (`<KMS ARN>+<ROLE ARN>`). The role needs KMS `Encrypt` and `Decrypt` ([AWS KMS identity](https://getsops.io/docs/usage/identities/amazon-aws-kms/)). With OIDC, the default credential chain already holds the role session, so the entry doesn't need a role.
- After removing a recipient, run `updatekeys` and then `rotate`. The rotate step generates a new data key and re-encrypts all values ([Key management](https://getsops.io/docs/usage/key-management/)). Old ciphertext in git history still opens with the old data key. Change any secret that a removed key could reach.
- The AWS Secrets Manager action exports values as masked environment variables. Its role needs `GetSecretValue` on the secrets and `ListSecrets` ([Use Secrets Manager secrets in GitHub jobs](https://docs.aws.amazon.com/secretsmanager/latest/userguide/retrieving-secrets_github.html)). It works, but it creates a second store.

## Facts for #27

1. **Keyless now:** S3 state access through the existing `gitops-plan` and `gitops-apply` roles. Three changes in infra-terraform first:
   - Set the state key to `homelab/terraform.tfstate`, or move the backend key under `gitops/`.
   - Stop sharing `homelab` between plan and apply.
   - Give the apply environment required reviewers and a protected-branch policy.
2. **Keyless with a small change:** state encryption. Swap PBKDF2 for `aws_kms` with a PBKDF2 `fallback` for migration. Add `kms:GenerateDataKey` and `kms:Decrypt` to both roles through `extra_plan_policies` and `extra_apply_policies`. Encrypt plan files too, and set `enforced = true`.
3. **Static but deliverable without a stored key:** Proxmox tokens, `PROXMOX_ROOT_PASSWORD`, and the CI SSH key. SOPS with a KMS recipient keeps the Secrets file as the single source of truth and keeps `sops exec-env` the same in the devcontainer and CI. Split the file by phase:
   - The plan file holds the read-only tokens. Its KMS key is decryptable by both roles.
   - The apply file holds the write tokens, the root password, and the SSH key. Its KMS key is decryptable by the apply role only.
4. **Avoid:** an age key in a GitHub secret. It decrypts everything, forever, from a public repo's history, and it either copies a Vault key or creates a new long-lived key outside the Vault.
5. **Proxmox scoping:** four privilege-separated tokens (OpenTofu plan and apply, Ansible check and configure), each with an expiry date. A cluster token policy can enforce the maximum lifetime.
6. **SSH:** short-lived certificates need a signer (OpenBao or similar) that doesn't exist yet. Until then, use a dedicated CI key restricted with `from=`. Check mode still runs as root unless #31 adds a non-root path.
7. **Clean up:** the `homelab` environment's `PROXMOX_API_TOKEN`, `PROXMOX_SSH_PRIVATE_KEY`, and `SSH_PRIVATE_KEY`, and the repo secret `PORKBUN_API_SECRET`, appear to be leftovers from the earlier repo. Delete any that no workflow needs, and rotate the values if they are still live.
8. **Unverified:**
   - Whether `tofu plan` with the bpg provider needs more than `PVEAuditor` and `SDN.Audit`. Test with a real plan.
   - OpenBao JWT auth against GitHub's issuer.
   - The exact shape of `job_workflow_ref` under immutable subjects. infra-terraform's `tf-iams` already flags this.
