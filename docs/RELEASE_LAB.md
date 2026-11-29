# Isolated KinD release lab

The runner must be attached to a GitHub **organization runner group with selected workflow access**. The personal TodoSphere repository does not offer this enforcement. Keep its repository runner list empty. A job condition, a runner label, and a GitHub environment cannot restrict other workflow definitions from requesting a repository runner. An owner-approved organization setup is required before enabling the lab. [GitHub runner group access](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access) · [GitHub Actions security](https://docs.github.com/en/actions/reference/security/secure-use)

## Provisioning

1. Use a dedicated Linux AMD64 VM with the persistent lab cluster and synthetic data. Give the non-root Actions account access to its own Docker daemon and kubeconfig only. Treat Docker access as administrative access to that VM. Keep personal directories, SSH agents, VPNs, host mounts, production credentials, and unrelated services outside it. Restrict ingress to loopback and use outbound access to GitHub, GHCR and the locked package registries.
2. Install Docker, KinD, kubectl, Helm, jq, OpenSSL, GitHub CLI with `gh attestation verify`, uv, Python 3.12 and Node 24 on the VM. Use the locked project install and provision matching Chromium and its OS dependencies under the runner account. The job reruns `uv sync --locked` and `npm ci`. Set `TODOSPHERE_LAB_BACKUP_DIR` in the runner service environment to an existing private directory owned by that account with mode 0700 and available space. Set an appropriate retention policy for the lab volumes and backup files.
3. Create `todosphere-ci` with `kind create cluster --name todosphere-ci --config k8s/kind-config.yml`. Provision Traefik and Metrics Server in this dedicated cluster. The earlier rehearsal used Traefik chart 43.0.0 and Metrics Server 0.8.1. Use `k8s/ingress/traefik-values.yml` for the loopback NodePort mapping. A lab with self-signed kubelet certificates can use the Metrics Server insecure kubelet option inside this isolated cluster. Keep GHCR images public for anonymous KinD pulls or provision a registry pull identity scoped to the two images.
4. Create the `todosphere` namespace. Provision `todosphere-secrets` with PostgreSQL `DB_PASSWORD`, application `DATABASE_URL`, distinct JWT keys and synthetic LocalStack credentials. Provision `todosphere-migration` with the migration `DATABASE_URL`. Use the existing [local configuration examples](../README.md) and separate app and migration roles. Avoid printing or committing credentials. Run `bash scripts/bootstrap-kind.sh kind-todosphere-ci`. Add the explicit lab marker:

   ```sh
   kubectl --context kind-todosphere-ci -n todosphere create configmap todosphere-release-lab \
     --from-literal=purpose=isolated-test-only
   ```

5. Have the organization owner configure runner group `todosphere-release-lab` for this repository and selected workflow **`OWNER/REPO/.github/workflows/local-release-test.yml@refs/heads/development`** only. Register the Linux x64 runner in this group using the organization setup command. Restrict changes to protected development. If selected workflow access cannot be enforced for this repository and plan, leave the runner disconnected and the next switch disabled.
6. Before enabling, verify that unrelated workflows and a fork PR cannot assign the group. Then set repository Actions variable `TODOSPHERE_RESTRICTED_LAB=enabled`. The hosted preflight also checks organization ownership and `development` as the default branch. A successful fresh candidate should now start the lab job automatically. Use the [CI instructions](../CI_CD.md) for the main gate.

## What the lab measures

- The readiness probe verifies PostgreSQL, Redis and LocalStack. Rollout and restart checks cover startup, readiness and liveness. With a previous active slot, a loopback client samples the frontend and backend liveness before and through cutover. First activation records zero transition samples because there was no prior route.
- Chromium runs the complete Playwright suite. The four-user, 45-second load trial requires at least 20 requests, zero failures and p95 at or below 750 ms. The 16-user, 90-second readiness stress trial requires 500 requests, at most 3% request failures, p95 at or below 2 seconds, and at least one additional ready backend replica. It checks resource measurements and Prometheus request and latency metrics over an internal port-forward.
- Before migration, the job dumps the lab PostgreSQL database to private storage, restores into a randomly named temporary database, and compares the restored schema and task row count. It drops only that temporary database. The previous slot also exercises signup, login and task reads after migration. Dumps exclude LocalStack objects and PostgreSQL roles. A full environment recovery still needs those dependencies.
- The Actions artifacts include sanitized measurements, availability samples and aggregate Locust timings for diagnosis. The local runner does not have an attestation signing permission. A separate hosted job attests the successful lab result.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Hosted preflight rejects runner policy | Leave the runner disconnected until selected-workflow group access is available and verified. |
| Runner offline or job pending | Bring the isolated VM online or cancel an obsolete run in Actions. GitHub can keep a queued self-hosted job for up to 24 hours. The workflow rejects jobs over 90 minutes old or no longer at the development tip before touching the cluster. A cancelled, missing or skipped lab result blocks main. |
| Candidate fails after switching | Inspect the Actions job and the journal using `kubectl --context kind-todosphere-ci -n todosphere get configmap todosphere-release-journal -o yaml`. A failed trial restores previous routing. The schema stays forward. |
| Lost power or force-killed job | Inspect the journal and current ingress, and confirm the original deployment process is gone before removing the named deployment lock. The next guarded run reconciles an interrupted route change before staging a new candidate. |
| Restore or migration fails | Inspect the dedicated lab PostgreSQL and migration Job. Preserve the backup and failure evidence. A reviewed migration correction or a deliberate lab restore can recover the database. |
| Tests lack fresh evidence | Rerun the complete hosted candidate after resolving the cause. This creates a new attempt and artifact names. Old evidence cannot qualify the new attempt. |
| GHCR pull denied | Confirm anonymous package access or install a pull-only package identity in the lab namespace. Verify the digest pair, image platform and port mapping. |

[GitHub Actions queue limits](https://docs.github.com/en/actions/reference/limits)
