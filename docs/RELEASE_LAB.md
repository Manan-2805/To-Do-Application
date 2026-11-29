# Disposable KinD release lab

The owner approved GitHub-hosted KinD for the personal repository. Each successful development candidate triggers `KinD Release Testing` on a fresh Ubuntu 24.04 runner. The repository requires no self-hosted runner, runner group, long-lived kubeconfig, registry PAT, or local deployment secret. Keep the development laptop to one container per project. [GitHub runner security](https://docs.github.com/en/actions/reference/security/secure-use) · [KinD](https://kind.sigs.k8s.io/)

## Setup and trust

1. Use `development` as the default branch. Enable GitHub Actions and allow the pinned actions in the three release workflows. The build uses a job-scoped package write token. It links both GHCR packages to the repository so the KinD test job can pull them with `packages: read`. The package visibility can stay private.
2. Merge a passing development PR. The candidate workflow builds and scans both images then attests a record containing their digests and the exact run attempt. The lab downloads only that attempt's record and verifies its GitHub attestation before provisioning a cluster.
3. The provisioning script checks the hosted runner environment, installs checksum-verified KinD, kubectl and Helm from their official releases, and creates one loopback-only cluster. It installs Traefik and Metrics Server and provisions synthetic PostgreSQL, Redis and LocalStack resources plus a restricted registry pull identity. The public app image never receives GitHub credentials.
4. The lab runs with read-only GitHub permissions. A separate hosted signing job checks the lab result and signs a second record binding measurements to both digests. After a successful lab, open the main PR and follow the [release procedure](../CI_CD.md).
5. The cluster, private backups and short-lived registry token stay on the runner and disappear with its VM. GitHub keeps sanitized workload measurements and aggregate timings for 30 days.

## What the lab measures

- PostgreSQL, Redis and LocalStack through readiness, startup and restart checks. The cutover script samples frontend and backend liveness when there is a prior route. A fresh cluster starts without a route, so the report will record zero transition samples. This run verifies first activation. A two-release rehearsal with a previous healthy slot is required to measure cutover continuity.
- A PostgreSQL dump and restore before migration and again after the test workload. Each temporary restore is checked against the source schema and task row count where present. Dumps exclude LocalStack objects and PostgreSQL roles. Recovering a separate long-lived environment would require those dependencies as well.
- Complete Chromium Playwright tests. The four-user, 45-second Locust workload requires 20 requests, zero failures and p95 at or below 750 ms. The 16-user, 90-second readiness stress requires 500 requests, at most 3% failures, p95 at or below 2 seconds, and an additional ready backend replica. The script checks resources and Prometheus request and latency metrics over an internal port-forward.
- A failed activation removes the candidate route from a new cluster. When a previous healthy route exists, the shared rollout code restores it and leaves the database schema forward. Fixture tests exercise both an unhealthy standby and a failure after the route switch.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Missing or outdated candidate | Check that the hosted candidate completed from the current protected development tip. Rerun the candidate after correcting the failure so it produces fresh evidence for the new attempt. |
| GHCR pull denied | Check package linkage and grant this repository Actions read access to both packages. Confirm both artifacts identify the images by digest. |
| Cluster or metrics startup timeout | Open the cluster provisioning log in Actions. Confirm the expected Linux AMD64 runner, chart download and Metrics Server availability. |
| Browser, load or HPA failure | Open the lab log and inspect the sanitized timing, replica and resource files. An unsuccessful or expired lab attempt blocks main. |
| Restore or migration fails | Inspect the lab backup or migration step. Correct incompatible migration logic and rerun the candidate. A route rollback leaves migrated data intact. |
| Need to rehearse blue-green with prior data | Use a separate isolated test machine or a disposable hosted workflow with two releases. Keep the workstation setup unchanged. |

A local cluster can still be used for a manual demonstration on a separate machine after both signed records are available. See `scripts/deploy-release.sh` for the explicit context and loopback URL arguments.
