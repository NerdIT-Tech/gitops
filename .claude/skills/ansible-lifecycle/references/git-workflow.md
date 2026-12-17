---
source: git_workflow/README.adoc
rules: GIT-01..GIT-09
---

# Git workflow and versioning

Detail for rules GIT-01 to GIT-09.
Branch and commit naming is in `ansible-structure` (NAM-04).

## GIT-01: trunk-based development

All work targets `main` through short-lived branches merged by pull request after review and CI.
Long-lived environment branches drift apart, cause merge conflicts, and hide what each environment runs.
Environments are promoted with tags and release manifests, not branches.

```bash
git switch main && git pull
git switch -c feature/add-ntp-role
# work, test, push, open a pull request, merge, delete the branch
```

## GIT-02: short-lived branches

Hours to days, not weeks. Large changes become several small pull requests.
If a feature is unfinished but its code should merge, hide it behind a feature flag.
Long branches collect conflicts, make reviews large, and delay integration.

## GIT-03: versioning scheme

| Scheme | Format | Best for |
|---|---|---|
| SemVer | `MAJOR.MINOR.PATCH` | Collections and libraries others consume: the major number signals breaking changes |
| CalVer | `YY.M.D-N` | Internal platforms with frequent releases: the version says when it shipped, and nobody debates bumps |

Pick one and use it for Git tags, collections, execution environments, and AAP project references alike.
For a collection, CalVer must be PEP 440-compatible: no leading zeros (`26.1.6`, not `26.01.06`).

Examples: CalVer `26.1.6-0` (release), `26.1.6-1` (same-day hotfix); SemVer `1.1.0` (feature), `2.0.0` (breaking).

## GIT-04: immutable, annotated release tags

A tag that moves destroys the record of what was deployed when.
Never `git tag -d`, retag, or `git push --force` a release tag.
Use annotated tags whose message lists changes, test results, and the rollback target:

```bash
git tag -a 26.1.5-0 -m "Release 2026-01-05

Features:
- Add ntp role

Testing:
- Molecule scenarios pass

Rollback: redeploy 26.1.4-0"
git push origin 26.1.5-0
```

To fix a release, tag a new version (`26.1.5-1`); never reuse `26.1.5-0`.

## GIT-05: one tag through every environment

Deploy `26.1.5-0` to dev, then QA, then prod, unchanged.
Per-environment tags (`26.1.5-dev`, `26.1.5-prod`) cannot guarantee prod runs what QA tested.
Track which tag runs where in the release manifest (CI-07).

## GIT-06: no mutable references in production

Production projects, execution environments, and images use a version tag or digest, never `latest` or `main`.
With a mutable reference, production changes whenever someone pushes, with no test or approval.

```yaml
controller_projects:
  - name: ops_automation_prod
    scm_branch: "26.1.5-0"          # not: main
controller_execution_environments:
  - name: ops_automation_ee_26.1.5-0
    image: "quay.io/example/ee:26.1.5-0"   # not: :latest
```

## GIT-07: one version across components

A release `26.1.5-0` means AAP config tag, collection version, and execution environment tag are all `26.1.5-0`.
A collection built at `26.1.4-0` inside an EE tagged `26.1.5-1` is a classic source of incidents.

## GIT-08: protect `main`

- No direct commits; changes arrive only by pull request.
- One or more approving reviews.
- All CI checks pass (pre-commit, ansible-lint, Molecule).
- No force pushes and no deletion.

## GIT-09: document breaking changes

Renamed variables, removed features, and changed behavior go at the top of the tag message, marked as breaking, and in `CHANGELOG.md` with migration steps.
Without a SemVer major bump to signal them, the notes are the only warning operators get before they promote.
