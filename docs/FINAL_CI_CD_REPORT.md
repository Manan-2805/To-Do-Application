# Final CI/CD implementation report

## Scope and repository state

Reviewed the latest published `audit/todosphere-final` at `a4bce2f`, live default `development` at `a60ed06`, and `main` at `976db3a` on 2026-11-29. This change is local to the remediation branch. No protected branch, GitHub setting, package, PR or issue was changed.

The development laptop is limited to one container per project, with no disposable local test stacks. Run workflow integration on GitHub-hosted runners and only enable automated KinD verification on a separate isolated testing machine. The disposable node created before this constraint was reiterated was stopped. The existing SheetMind container remained running.

## Implementation and file inventory

| Change | Files |
| --- | --- |
| Issue template and staged formatting, whitespace and secret checks | Added `.github/ISSUE_TEMPLATE/work-item.md` and `scripts/check-staged.sh`. Updated `.pre-commit-config.yaml`. |
| Hosted PR checks, 90% coverage and shared exact-commit release quality gate | Updated `.github/workflows/pr-check.yml` and removed the redundant `.github/workflows/heavy-test.yml`. Existing development check names were retained. |
| Scan both images before registry publication and attest the candidate | Updated `.github/workflows/release-candidate.yml`. Added `scripts/publish-candidate.sh`. Updated the local Trivy target in `Makefile` to block high and critical findings. |
| Restricted runner, lab stage, separate attestation and lightweight main gate | Added `.github/workflows/local-release-test.yml` and `scripts/{load-lab-candidate,verify-main-release,release-evidence}.sh`. Replaced the source-only check in `.github/workflows/protect-main.yml`. |
| Lab workloads, database snapshot/restore and rollback | Added `scripts/check-kind-candidate.sh` and `scripts/check-lab-results.py`. Updated `scripts/{apply-release,deploy-release}.sh` and added startup probes to the four frontend/backend blue and green deployments under `k8s/`. |
| Validation and maintenance | Added `scripts/tests/{release-evidence,release-rollout}.sh` and `scripts/list-obsolete-candidates.sh`. Updated `.gitignore` for generated lab evidence. Cleanup is a read-only shortlist followed by explicit version review in GHCR. |
| Docs | Updated `README.md`, `CI_CD.md`, `docs/GIT_AND_CI_REFERENCE.md` and `docs/CHANGELOG_AI.md`. Added `docs/RELEASE_LAB.md` and this report. |

Application code, locked dependency versions and Dependabot grouping remain as reviewed.

## Release and settings

The flow is issue → manual branch → hosted PR → protected development merge → hosted build, scan, GHCR and candidate attestation → restricted KinD test → hosted result attestation → main evidence gate → manual merge, tag, release and issue closure. The [CI guide](../CI_CD.md) includes the diagram, required settings, notifications, branch synchronization and bootstrap steps. The [runner guide](RELEASE_LAB.md) includes isolation, prerequisites, exact workflow access, queue age limits and recovery.

The live protection API required one approving review on both branches, strict status checks, administrator enforcement, and blocked force pushes and deletions. Development required `Build, Scan and Push` and `Run Heavy Tests`. Main had no required check contexts. Conversation resolution was disabled. GitHub reported zero repository runners. The desired solo rules require zero approvals, required PRs and applicable GitHub Actions checks, resolved conversations and no bypass. Activate those rules after their bootstrap checks are visible and with owner approval.

The current personal repository cannot enforce selected workflow access through an organization runner group. Preflight fails closed until ownership, the default branch and the enablement variable agree with the runner setup. The first main release also needs a reviewed bootstrap because its trusted verifier runs from the current main base. Live GitHub branch-rule behavior, artifact signatures, runner isolation and GHCR publication/promotion still need end-to-end verification. [GitHub runner group policy](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access)

## Verification

| Check | Actual result |
| --- | --- |
| `make check` | Exit 0 with tooling access. Ruff, Mypy, Bandit, ESLint, Prettier, TypeScript/build and dependency audits passed. pip-audit and npm audit reported zero known findings on the locked install. |
| `make test` | Exit 0 before the laptop scope correction. 62 backend tests passed in 14.20 s against disposable PostgreSQL and Redis. Backend coverage was 91.75% against the 90% gate. Four frontend tests passed. |
| `actionlint` 1.7.12, Bash parse checks, `pre-commit validate-config`, Ruff on the lab measurement script and `git diff --check` | Exit 0. |
| `bash scripts/tests/release-evidence.sh` | Exit 0. Accepted a matching signed-record fixture and rejected nine invalid cases, including stale source, superseded attempt, mismatched images, failed runs and signature failure. The GitHub API and signature response were fixtures. |
| `bash scripts/tests/release-rollout.sh` | Exit 0. The actual shell rollout logic exercised a healthy transition, failed standby, failed post-switch test and stale candidate with fixture Kubernetes and HTTP responses. |
| `make prod-build 'DC=docker compose -p todosphere-ci-verify'` | Exit 0. Production backend and frontend images built locally. |
| `make trivy-scan TRIVY_BACKEND_IMAGE=todosphere-ci-verify-backend:latest TRIVY_FRONTEND_IMAGE=todosphere-ci-verify-frontend:latest` | Trivy 0.70.0 output reported zero high or critical findings for both local images. Exit code was not recorded after the turn was interrupted. |
| Disposable KinD 0.33.0 rehearsal | Cluster, Traefik and Metrics Server started before the laptop scope correction. The node was stopped before the release rehearsal. The new lab Playwright, load/stress, availability, HPA, Prometheus, PostgreSQL restore, and rollback results are unverified on a live cluster. |

The existing [implementation report](FINAL_IMPLEMENTATION_REPORT.md) contains earlier KinD runtime measurements for the prior deployment implementation. The new workflow's limits require a fresh rehearsal on the eligible testing machine. The native notification preference, GHCR cleanup shortlist and real fork/branch-rule behavior also require live verification. Nothing here establishes production capacity or zero downtime.

## Pull requests and branches eligible for cleanup

GitHub returned 17 open PRs. After landing and verifying the replacement on development, these have a concrete closure reason. Recheck their current heads and owner decisions before acting.

- **#25** is superseded when the replacement is accepted. Its `8614173` head is already an ancestor of the remediation branch. Confirm issue #24's acceptance criteria before closing it after release.
- **#26, #27, #29** propose Buildx 4, Trivy action 0.36.0 and Checkout 7. The workflow already contains those pinned versions.
- **#28, #30** update actions removed from the replacement workflows.
- **#32, #38, #39** propose versions at or below the locked React Router 7.18.7, typescript-eslint 8.74.0 and Lighthouse 13.6.0.
- **#34** proposes Node 26 types. Retain the Node 24 types while the workflow targets Node 24. Revisit together with a runtime upgrade if needed.
- **#31, #35, #36, #37, #40, #41, #44** remain separate dependency decisions. Review version compatibility, advisory relevance and current releases under grouped Dependabot. This implementation made no package changes.

After owner-approved closure, the head branches of superseded PRs can be reviewed for deletion, including `feature/issue-24` once its PR and issue are resolved. Retain `audit/todosphere-final` until the replacement merge is accepted. Preserve `development` and `main`.
