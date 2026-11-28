# CI, images and local deployment

Pull requests run on GitHub-hosted runners with read-only permissions. They do not publish packages. `Build, Scan and Push` is the existing required check name. On a PR it builds and scans local images. `Run Heavy Tests` applies migrations in a disposable database and enforces 90% backend coverage. Keep the personal deployment machine disconnected from repository runners.

After a trusted push to `development`, the hosted release workflow builds each candidate once, publishes per-run candidate tags to GHCR, scans and exercises both immutable digests, and attests `release.json` after all checks pass. Candidate tags alone are insufficient for promotion. No workflow deploys automatically.

## Local image smoke

Install the locked backend and frontend tools, then build and verify a pair:

```sh
docker build -t todosphere/backend:local backend
docker build -t todosphere/frontend:local frontend
BACKEND_IMAGE=todosphere/backend:local FRONTEND_IMAGE=todosphere/frontend:local \
  bash scripts/check-stack.sh
```

The stack uses its own loopback ports, database, Redis and LocalStack bucket and tears down the resources it creates. Set `CHECK_PERFORMANCE=1` to add Lighthouse and a short Locust workload. Set `CHECK_STRESS=1` for a separate read-only readiness stress run. Use the lockfile-matched Chromium. Smoke runs need all dependencies healthy even though the API can serve core work when optional dependencies are degraded.

Run the production containers with the optional LocalStack and Prometheus overlay in one Compose project. Initialize local configuration first and supply synthetic S3 credentials for LocalStack.

```sh
STORAGE_PROVIDER=s3 S3_ENDPOINT_URL=http://localstack:4566 S3_ACCESS_KEY=test S3_SECRET_KEY=test \
  docker compose -f docker-compose.prod.yml -f docker-compose.infra.yml up --build --wait
```

Prometheus is available at `http://127.0.0.1:9090`. Its `up{job="todosphere-backend"}` query should return 1. Both Compose variants allow a different loopback port via `TODOSPHERE_WEB_PORT` and `TODOSPHERE_API_PORT`.

## KinD manual promotion

Create a dedicated KinD cluster using `k8s/kind-config.yml`, which maps Traefik's NodePort 30080 to loopback port 8080. The rehearsal uses Traefik chart 43.0.0 with `k8s/ingress/traefik-values.yml` and Metrics Server 0.8.1. A self-signed kubelet lab may require Metrics Server's insecure TLS option within that disposable cluster. Keep the KinD node on loopback.

Create `todosphere` and provision two Kubernetes Secrets through your normal secret entry method. `todosphere-secrets` supplies `DB_PASSWORD` for PostgreSQL, the application `DATABASE_URL`, distinct JWT keys and LocalStack's synthetic S3 credential parameters. `todosphere-migration` supplies `DATABASE_URL` for the DDL role. Use separate roles for a persistent deployment. Configure a read-only registry identity if the candidate package is private. Then:

```sh
bash scripts/bootstrap-kind.sh kind-todosphere
bash scripts/deploy-release.sh kind-todosphere release.json http://127.0.0.1:8080
```

Download `release.json` from the successful protected development run. The deploy command needs a GitHub CLI with `gh attestation verify`, jq and kubectl. It checks the signer and run, applies one migration Job before changing standby, verifies both release headers, then changes one ingress route. Post-switch failure restores the previous route. Neither promotion nor routing recovery changes Git history.

If the operator process stops unexpectedly, check the named context, the release journal, the observed ingress and the previous image pair. If it left the deploy lock behind, confirm the original process is gone before removing that lock. Re-running the command reconciles an interrupted route change before staging more work. Failed migration Jobs require explicit inspection. Application rollback keeps the forward-compatible database schema.

Cloudflare Tunnel is optional. Enable public mode only after the actual HTTPS origin, proxy trust chain, non-public service exposure and deployment checks are verified. The default documentation covers the loopback demo.
