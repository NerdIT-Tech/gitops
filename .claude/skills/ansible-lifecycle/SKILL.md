---
name: ansible-lifecycle
description: Red Hat good practices for the Ansible automation lifecycle. Covers git workflow (trunk-based main, short branches, SemVer or CalVer, immutable annotated tags, one tag promoted everywhere, no latest or branch references, synchronized versions, protected main, breaking-change notes), testing (shift-left pyramid, ansible-lint production profile, Molecule scenarios, multi-platform tests, pytest, idempotency runs, test names), CI/CD (pre-commit, same checks in CI, fast pipelines, CI versus CD, quality gates, PR checks, release manifests, rollback plans), and security (no secrets in Git, secret scanning, push protection, least privilege, rotation, image scanning and SBOMs, Git audit trail, segmentation, access reviews). Use when branching, tagging, releasing, writing tests or pipelines, adding pre-commit hooks, handling secrets, or reviewing security of Ansible content.
---

# Ansible lifecycle, testing, and security: Red Hat good practices

Use this skill for everything around the code: Git, versions, tests, pipelines, and secrets.
Source: [Good Practices for Ansible](../ansible-good-practices/SOURCE.md), Part IV.
For a review across topics, start at `ansible-good-practices`.

## Rules

### Git workflow and versioning

Detail: [references/git-workflow.md](references/git-workflow.md)

- **GIT-01** Develop on one `main` branch through short-lived branches and pull requests. No long-lived `dev`, `qa`, or `prod` branches; promote with tags.
- **GIT-02** Keep branches alive hours to days. Split large changes into small pull requests.
- **GIT-03** Pick one versioning scheme for all components: SemVer for content others consume, CalVer (`YY.M.D-N`) for internal platforms where release date matters. CalVer for collections must be PEP 440-compatible.
- **GIT-04** Never move, delete, or force-push a release tag. Use annotated tags that note changes, test status, and how to roll back. Fix a bad release with a new tag.
- **GIT-05** Promote one unchanged tag through every environment. Never create per-environment tags.
- **GIT-06** Never reference `latest`, `main`, or any mutable reference in production: use a version tag or a digest.
- **GIT-07** Release all components (Git tag, collection, execution environment, AAP config) under one version identifier.
- **GIT-08** Protect `main`: pull requests only, one or more approvals, required CI checks, no force pushes or deletion.
- **GIT-09** Document breaking changes in the tag message and in `CHANGELOG.md`, with migration steps.

### Testing

Detail: [references/testing.md](references/testing.md)

- **TST-01** Test as early as possible: local, then pre-commit, then CI, then integration. Most tests at the fast base (lint, syntax), fewest at the slow top (end to end).
- **TST-02** Run ansible-lint with the `production` profile, in pre-commit and in CI.
- **TST-03** Give every role at least one Molecule scenario: create, converge, idempotence, verify, destroy.
- **TST-04** Add a Molecule scenario for each OS family a role supports.
- **TST-05** Unit-test custom modules, filters, and lookups with pytest: arrange, act, assert; independent tests.
- **TST-06** Prove idempotency: a second run reports `changed=0`.
- **TST-07** Name tests after the behavior and expected outcome: `test_filter_rejects_empty_input`.

### CI/CD and promotion

Detail: [references/cicd.md](references/cicd.md)

- **CI-01** Install pre-commit hooks for YAML syntax, linting, secret detection, and whitespace in every automation repo.
- **CI-02** Run the same hooks in CI: local hooks can be skipped with `--no-verify`.
- **CI-03** Keep pull-request pipelines under five minutes: caching, parallel jobs, path filters, matrices.
- **CI-04** Keep testing (CI, no production credentials) separate from building and releasing (CD, approved code only).
- **CI-05** Set explicit quality gates per promotion stage, ending with a security scan, approval, and a rollback plan before production.
- **CI-06** Check pull requests automatically for size, title format, sensitive file changes, docs updates, and conflicts.
- **CI-07** Keep a release manifest recording every component's exact version or digest and where each is deployed.
- **CI-08** Write the rollback plan before promoting to production.

### Security

Detail: [references/security.md](references/security.md)

- **SEC-01** Never commit a secret in plain text, anywhere, ever. History keeps it after you delete it.
- **SEC-02** Scan for secrets in pre-commit and in CI (gitleaks, detect-secrets), and fail the build on a hit.
- **SEC-03** Turn on server-side push protection on the Git host, organization-wide.
- **SEC-04** Give every account, pipeline, and credential the least privilege it needs.
- **SEC-05** In AAP, reference credential objects by name; see `ansible-aap-config` (AAP-10).
- **SEC-06** Rotate secrets on a schedule (API tokens and service passwords about every 90 days, SSH keys yearly), automatically where possible.
- **SEC-07** Scan execution environment images for vulnerabilities and generate an SBOM for each release, with severity thresholds per environment.
- **SEC-08** Make every configuration change through Git and pull requests, so Git is the audit trail.
- **SEC-09** Isolate environments on the network; allow only explicit cross-environment traffic.
- **SEC-10** Review service accounts, credentials, pipeline access, and RBAC on a schedule.

## In this repo

- There is one Cluster and no separate dev, QA, or prod environment. GIT-05, CI-05, CI-07, SEC-09, and the per-environment thresholds in SEC-07 have nothing to promote between; apply their intent (pin, review, plan the rollback) to the one Cluster.
- **Secrets (SEC-01):** secrets live in the Secrets file, encrypted with SOPS and age, and reach Ansible as environment variables through `sops exec-env` in the `mise` tasks. This repo does not use Ansible Vault. "Vault" here means Bitwarden, which holds the age key ([ADR 0002](../../../docs/adr/0002-keep-keys-in-the-vault-and-fetch-into-tmpfs.md)). Never read, decrypt to disk, or print the Secrets file or the age key.
- **SEC-02 and CI-02:** gitleaks runs in `.pre-commit-config.yaml` and in `mise run lint`. The `lint` workflow runs `mise run lint` on every pull request, so CI runs the same checks as a laptop.
- **CI-04:** every pull request must pass three required checks, on hosted runners with no secrets: `lint`, `role-tests` (Molecule scenarios), and `rehearsal` (the clean and main-first Rehearsals on throwaway Nodes). After merge, the Runner workflows check and configure the Cluster behind approvals, and check it for Drift daily. `docs/test-suite.md` is the gate table.
- **GIT-06:** `AGENTS.md` requires every version pinned and forbids `latest`. Pin tools in `mise.toml` and collections in `ansible/requirements.yml`. Upstream's Molecule example uses a `:latest` image; pin a tag or digest instead.
- **TST-02:** there is no `.ansible-lint`, so the default profile runs. Adding `profile: production` is a reasonable next step.
- **TST-03:** Molecule is pinned in `pyproject.toml`, with the shared base config in `.config/molecule/`. Each role with a scenario keeps it in `molecule/default/`. A role whose guards need proof that they stop a bad converge also has `molecule/refusals/`; before you add or change a refusal case, read [the test suite's refusal cases](../../../docs/test-suite.md#refusal-cases). Role tests run only in CI, in the `role-tests` workflow; there is no `mise` task for them.
- **TST-06:** agents verify with `mise run check` (`--check --diff`). A real second run is `mise run configure`, which only a human runs.
- **NAM-04 and GIT-01:** see `ansible-structure` for this repo's commit style.

## Check

1. Run `mise run lint`. It includes yamllint, ansible-lint, and gitleaks.
2. Search the diff for anything that looks like a secret value, and for `latest` or unpinned versions (SEC-01, GIT-06).
3. Does every new tool or collection have an exact version (GIT-06)?
4. For a role change: does a Molecule scenario or a `mise run check` diff show the change is idempotent (TST-03, TST-06)?
5. Report findings in the format in `ansible-good-practices`.

## References

- [references/git-workflow.md](references/git-workflow.md): branching, SemVer and CalVer, tag messages, promotion, branch protection. Read when branching, tagging, or releasing.
- [references/testing.md](references/testing.md): the test pyramid, ansible-lint, Molecule sequence and layout, pytest. Read when adding or changing tests.
- [references/cicd.md](references/cicd.md): hooks, pipelines, gates, manifests, rollback. Read when building or changing a pipeline.
- [references/security.md](references/security.md): secret handling, scanning layers, privilege, rotation and review cadences. Read when touching credentials or security controls.
