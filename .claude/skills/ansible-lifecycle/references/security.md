---
source: security/README.adoc
rules: SEC-01..SEC-10
---

# Security

Detail for rules SEC-01 to SEC-10.
AAP credential objects (SEC-05) are in `ansible-aap-config` (AAP-10).

## SEC-01: no secrets in Git

No password, token, private key, or other secret may appear in plain text in any tracked file: playbooks, variables, templates, scripts, or configs.
Git history keeps a committed secret after you delete it; every clone and fork has it. Fixing that means rewriting history and still rotating the secret.

Ways to supply secrets:

- An environment variable read at run time: `lookup('ansible.builtin.env', 'API_TOKEN')`.
- A file or value encrypted in the repository (`ansible-vault`, or SOPS).
- An external secret manager through a lookup plugin.
- AAP credential objects.

```yaml
# Good
vars:
  api_token: "{{ lookup('ansible.builtin.env', 'API_TOKEN') }}"
# Bad
vars:
  api_token: "<the token itself, in plain text>"
```

## SEC-02: automated secret detection

People miss secrets in review. Scan automatically, in pre-commit and in CI, and fail on any hit:

- `detect-secrets` matches secret patterns in code.
- `gitleaks` scans the working tree and Git history.

```bash
gitleaks detect            # history
gitleaks protect --staged  # what you are about to commit
detect-secrets scan --all-files
```

## SEC-03: push protection

| Layer | Runs | Bypass |
|---|---|---|
| Pre-commit hook | Before a local commit | Yes, with `--no-verify` |
| Push protection | Server-side, during `git push` | Only by explicit, audited override |
| CI scanning | After the push | No, but the secret is already in history |

Only push protection stops a secret before it reaches the server.
Turn on GitHub push protection or GitLab secret push protection at organization level.

## SEC-04: least privilege

| Account or pipeline | Needs | Must not have |
|---|---|---|
| Pull-request validation | Read code, run tests | Deploy rights, secrets |
| Dev deployment | Deploy to dev, dev secrets | QA or prod access |
| Prod deployment | Deploy to prod, prod secrets | Write access to dev or QA |

Scope AAP service accounts to specific organizations and resources.
A compromised account can reach only what it was given.

## SEC-06: rotation

Long-lived credentials leak eventually. Rotate on a schedule, automatically where you can, with a documented procedure where you cannot.

| Credential | Rotate |
|---|---|
| API tokens | every 90 days |
| Service account passwords | every 90 days |
| AAP admin credentials | every 90 days |
| CI/CD tokens | every 90 days |
| SSH keys | yearly |

## SEC-07: image scanning and SBOMs

Execution environment images bundle OS packages, Python libraries, and collections, any of which may carry known vulnerabilities.
Scan every image before deploying it, and generate an SBOM for each release.

```bash
syft quay.io/example/ee:26.1.5-0 -o spdx-json > sbom.json
trivy image --severity CRITICAL,HIGH quay.io/example/ee:26.1.5-0
grype quay.io/example/ee:26.1.5-0 --fail-on high
pip-audit -r requirements.txt
```

| Environment | Fail on | Policy |
|---|---|---|
| Development | nothing | Warn |
| QA | High | Warn and track |
| Production | High and Critical | Block the deployment |

## SEC-08: Git as the audit trail

When all configuration is code and every change is a reviewed pull request, Git records who changed what, when, and why. Compliance frameworks (SOC 2, PCI DSS, HIPAA) ask for exactly that.
Manual UI changes, in AAP or elsewhere, leave no such record. Configuration as code is a security control, not only a convenience.

```bash
git log --oneline -- ansible/inventory/
git log --since="30 days ago" --pretty=format:'%h|%an|%ad|%s' --date=iso
```

## SEC-09: network segmentation

Isolate dev, QA, and prod from each other; allow only explicit traffic, such as a deploy pipeline reaching its target.
An intruder in dev cannot pivot to prod, and a dev playbook cannot hit prod hosts by mistake.
Use network policies, firewall rules, VPC or subnet separation, or separate AAP instances or organizations.

## SEC-10: periodic reviews

Permissions creep as people join, leave, and change roles.

| Review | Cadence |
|---|---|
| Service account permissions | Quarterly |
| Active credentials (stale or unused) | Quarterly |
| AAP RBAC | Quarterly |
| Who can trigger production deployments | Twice a year |
| Security scan results | Weekly |
