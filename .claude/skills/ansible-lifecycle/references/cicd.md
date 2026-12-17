---
source: cicd_and_promotion/README.adoc
rules: CI-01..CI-08
---

# CI/CD and promotion

Detail for rules CI-01 to CI-08.
Image scanning and SBOMs are in [security.md](security.md) (SEC-07).

## CI-01: pre-commit hooks

Hooks give the fastest feedback: problems never reach the repository, and CI is not flooded with failures.

```bash
pre-commit install
pre-commit run --all-files
pre-commit autoupdate    # then review and pin the new revisions
```

A typical Ansible hook set:

| Hook | Purpose |
|---|---|
| `yamllint` | YAML syntax and formatting |
| `ansible-lint` | Ansible good practices |
| `detect-secrets` or `gitleaks` | Block secrets |
| `check-yaml` | Basic YAML validity |
| `end-of-file-fixer` | Final newline |
| `trailing-whitespace` | Strip trailing spaces |

## CI-02: same checks in CI

Hooks can be skipped (`git commit --no-verify`) or missing on some workstations and web editors. CI is the gate nobody can skip.

```yaml
# .github/workflows/pre-commit.yml
name: pre-commit
on: [push, pull_request]
jobs:
  pre-commit:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@<pinned sha>
      - uses: actions/setup-python@<pinned sha>
      - run: pip install pre-commit==<pinned version>
      - run: pre-commit run --all-files --show-diff-on-failure
```

## CI-03: fast pipelines

Pull-request pipelines finish in under five minutes. Slow pipelines push people toward bigger, riskier, less frequent changes.

- Cache hook environments and dependencies, keyed on the config file hash.
- Run scenarios in parallel with a matrix and `fail-fast: false`.
- Trigger only on relevant paths (`roles/**`, `plugins/**`).

## CI-04: CI tests, CD releases

| CI: testing | CD: building and releasing | CD triggers |
|---|---|---|
| Pre-commit | Build and publish collections | Tag created |
| ansible-lint | Build execution environments | Merge to main |
| Unit and Molecule tests | Write release manifests | Manual approval |
| Security scans | Promote between environments | Pipeline trigger |

Testing needs code, not production credentials. Releasing needs registries and targets, and should run only on approved, merged, or tagged code. Separating them shrinks the attack surface.

## CI-05: quality gates per stage

- **Dev:** all CI tests pass; code review approved; deploy automatically.
- **QA:** dev validation done; QA lead approves.
- **Prod:** QA testing and sign-off; security scan clean; change approval (such as a CAB); change window booked; rollback plan written.

Without explicit gates, promotion becomes informal and incidents follow.

## CI-06: automated pull-request checks

Beyond linting, check:

- Size: flag very large pull requests.
- Title: conventional-commit format, for changelogs.
- Changed files: flag production configuration for extra review.
- Docs: code changes come with doc changes.
- Merge conflicts.

These catch mechanical problems before a reviewer spends time.

## CI-07: release manifests

Record, per release, the exact version of each component and where it runs:

```yaml
# releases/release-26.1.5-0.yml
version: "26.1.5-0"
created: "2026-01-05T10:00:00Z"
components:
  aap_configuration: {tag: "26.1.5-0", commit: "<sha>"}
  collections: {version: "26.1.5-0"}
  execution_environment: {tag: "26.1.5-0", digest: "sha256:<digest>"}
environments:
  dev: {deployed_at: "2026-01-05T09:00:00Z"}
  prod: {deployed_at: "2026-01-05T15:00:00Z", approved_by: "<change id>"}
```

A manifest answers "what runs in production now", makes rollback deterministic (deploy the previous manifest), and shows version mismatches at a glance.

## CI-08: rollback plan first

Before promoting to production, write down which version to return to, how to trigger the rollback, and how to check it worked.
Rolling back is itself a new release, so tags stay immutable (GIT-04):

```bash
git tag -a 26.1.6-0 -m "Roll back to the 26.1.5-0 state
Rolled back from: 26.1.5-1
Reason: <incident>
Approved by: <change id>"
```
