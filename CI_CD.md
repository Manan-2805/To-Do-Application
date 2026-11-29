# CI, candidate images and releases

This is the target pipeline on the remediation branch. The live default branch still runs its older workflows until the replacement is merged. Use the [CI/CD report](docs/FINAL_CI_CD_REPORT.md) for verification status and the [runner guide](docs/RELEASE_LAB.md) for the local stage.

```mermaid
flowchart LR
    Issue[GitHub issue] --> Branch[Feature or fix branch]
    Branch --> PR[PR to development]
    PR --> CI[Hosted quality and integration checks]
    CI --> Dev[Merge to development]
    Dev --> Candidate[Hosted checks, image builds and Trivy]
    Candidate --> Registry[GHCR digests and signed candidate record]
    Registry --> Local[Restricted runner and isolated KinD]
    Local -->|Failure| Rollback[Restore previous app routing]
    Local -->|Success| Evidence[Hosted signature on lab results]
    Evidence --> Gate[Lightweight PR gate for main]
    Gate --> Release[Merge, tag and publish release manually]
```

## From issue to release

1. Open a GitHub issue with acceptance checks. Create a feature or fix branch from current `development`. Link the issue as `Refs #123` so merging to development leaves it open.
2. Install the locked backend and frontend tools as described in the [README](README.md). Install the hook with `uv run --locked --project backend pre-commit install`. It formats or lints staged files, checks staged whitespace, and scans staged secrets using Gitleaks. It uses an installed scanner or the existing Docker scanner image. Re-stage formatter changes. Run `make check` before opening the PR. The full `make test` target starts PostgreSQL and Redis containers. Run it on hosted CI or on the dedicated test machine.
3. Open a PR to `development`. GitHub-hosted jobs run read-only quality, security, frontend build and PostgreSQL/Redis integration checks. They enforce 90% backend coverage and cancel obsolete PR runs. The two existing check names are retained for branch-protection compatibility. The job labelled `Build, Scan and Push` now builds the frontend bundle, checks dependencies and scans secrets. Docker builds and publication happen only in the trusted release workflow.
4. Merge with a merge commit. On the resulting `development` SHA, hosted Actions repeats the quality gates against that exact commit. It builds both Linux AMD64 production images, blocks high/critical Trivy findings, then pushes the scanned images to GHCR. The `candidate-<sha>-<run>-<attempt>` tags are for lookup. The attested `release.json` identifies the images by digest and records the workflow attempt. It proves candidacy.
5. The hosted preflight checks the completed upstream attempt, attestation, and current development tip before queueing the restricted lab job. The runner pulls both digests into KinD, checks a PostgreSQL restore, runs the migration Job once per image pair, and verifies standby health before switching traffic. It runs Chromium, bounded Locust load and stress, HPA and Prometheus endpoint checks. A failed trial restores previous app routing where available. After a successful trial a hosted job signs `testing.json`. It binds the test report to both digests and the upstream run.
6. Open the main PR only after the lab run succeeds. The trusted base workflow reads GitHub API metadata and verifies both signed records for the exact same-repo development head. It rejects missing, failed, expired, replaced or mismatched evidence. It builds and deploys nothing. Once the gate passes, merge with a merge commit and manually tag that main commit and create the GitHub release. Record the verified development SHA, both digests, and both Actions links in the release notes. Close the issue after the release.
7. To keep the next release PR up to date with main, merge the prior main merge commit into a synchronization branch from development and open a PR back to development. A merge commit preserves the tested ancestry. The synchronization PR can travel with the next change.

## Branch protection and notifications

Apply the following after the relevant workflow and check contexts are observable on GitHub. The initial main PR requires an owner-reviewed bootstrap because `pull_request_target` uses the trusted base branch definition.

| Setting | development | main |
| --- | --- | --- |
| Require PR and resolve conversations | Yes | Yes |
| Required checks from GitHub Actions | `Build, Scan and Push`, `Run Heavy Tests` | `Verify release evidence` |
| Require up-to-date branch | Yes | Yes |
| Required approvals for solo repository | 0 | 0 |
| Administrator and other bypasses | Disable | Disable |
| Force pushes and deletion | Disable | Disable |

Use merge commits at repository level. Keep default workflow permissions read-only and fork workflows limited to read-only tokens without secrets. Keep the persistent runner disconnected from the personal repository. Merge the replacement to development first. If the owner chooses and provisions a workflow-restricted organization runner group, require successful evidence before the one-time main bootstrap. Confirm the new main gate attaches to the PR, blocks a wrong source and a missing result, and passes a correctly evidenced candidate before enforcing the check. GitHub rules and account settings require owner access. [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

In GitHub notification settings, select **On GitHub** or **Email** under **System → Actions** and enable failure-only notifications. Watch the repository and use its Actions page for job logs and 30-day lab artifacts. Notification delivery depends on GitHub's subscription and actor rules. [GitHub Actions notifications](https://docs.github.com/en/subscriptions-and-notifications/how-tos/managing-github-actions-notifications)

## Maintenance

- Deploy only the immutable digest pair. Keep the old application schema-compatible with each migration. Use additive DDL first and postpone dropping or rewriting data until the old image is outside the rollback window.
- Retain the active and rollback image pairs and all manually released digests. Review obsolete versions with `bash scripts/list-obsolete-candidates.sh OWNER/REPO kind-todosphere-ci`. It only reports versions older than 45 days whose tags all trace to failed or cancelled hosted candidate attempts. It excludes any digest referenced by a lab deployment or migration Job, and retains every successfully built, uncertain, untagged or release-tagged version. Recheck the live cluster and release records before manually deleting a listed **version** in GHCR. [GitHub package deletion and restoration](https://docs.github.com/en/packages/learn-github-packages/deleting-and-restoring-a-package)
- Use the [runner guide](docs/RELEASE_LAB.md) for database snapshot verification, offline handling, interrupted recovery, and local lab thresholds. A routing rollback leaves the migrated database schema in place.
- Keep the development laptop to one container per project. Reuse the existing container for smoke checks. Run Compose stack rehearsals, disposable database tests, and KinD on hosted CI or a separate test machine. Main requires the signed lab result.
