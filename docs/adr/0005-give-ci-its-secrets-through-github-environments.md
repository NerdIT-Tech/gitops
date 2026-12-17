# Give CI its secrets through GitHub environments, keep the Secrets file out of git

CI gets AWS access through GitHub OIDC to the `gitops-plan` and `gitops-apply` roles, so it holds no AWS key. OpenTofu encrypts state and plan files with the `aws_kms` key provider and one KMS key that infra-terraform owns. Proxmox has no OIDC exchange, so CI gets the Proxmox tokens and the CI SSH key as GitHub environment secrets, split by phase:

- `homelab-plan` holds the read-only OpenTofu plan token and Ansible check token.
- `homelab-apply` holds the OpenTofu apply token, the Ansible configure token, `PROXMOX_ROOT_PASSWORD`, and the CI SSH key.

The owner sets each value by hand with `gh secret set --env`, never through Terraform, so no value reaches a state file. The secrets use the same variable names that `tofu/` and `ansible/` read locally.

The Secrets file stays the owner's copy. It has age as its only recipient and stays out of git. It holds the same tokens and the owner's static IAM key. All four Proxmox tokens are privilege-separated and expire after one year. The owner rotates them from a runbook and updates both copies.

**Alternatives considered:** committing the Secrets file to this public repo with an AWS KMS recipient for CI, which CI decrypts through OIDC. That keeps one copy and one code path, and CloudTrail audits every read. It was rejected because it publishes ciphertext of every past version and needs a second KMS key and a wrapper script. AWS SSM Parameter Store and an age key stored as a GitHub secret were also rejected.

**Consequences:**

- Each rotation updates two copies. A missed update fails loudly when the old token expires.
- Nothing audits reads of the GitHub secrets.
- No secret ciphertext is in public git.
- Ansible check in CI uses `homelab-apply`, because check mode still logs in as root.
