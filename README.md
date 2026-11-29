# TodoSphere

TodoSphere is a portfolio task manager with a React frontend, FastAPI API, PostgreSQL, Redis and an attachment provider for local files or S3-compatible storage. Docker Compose supports local development. KinD demonstrates Kubernetes migrations, blue-green routing and HPA. Prometheus exposes basic service metrics.

## Run locally

Install Docker with Compose and Python 3.12 or later. From a fresh checkout:

```sh
python3 scripts/init-local-env.py
docker compose up --build --wait
```

Open http://127.0.0.1:8080. Sign up, create a task, start or complete it, attach an image, and check Dashboard and Audits. The setup script creates a private ignored configuration and refuses to overwrite an existing one. Existing volumes may require their original PostgreSQL password. The default stack listens on loopback.

Work starts when a task first enters In Progress. A direct completion records identical start and finish times. Repeating completion preserves the first timestamps and duration. Missed work can finish late or reopen with a new future deadline. Reports preserve the original deadline for on-time comparisons. Times are stored in UTC and displayed in the browser's timezone.

Attachments are limited to 5 MiB and support PNG, JPEG and WebP. The task owner can view, download, replace or remove files. Refresh tokens are scoped to individual device sessions. Logout revokes that refresh family, and already issued access tokens can remain valid until their short expiry.

## Verify

Use a supported Node 24 release and uv. Install from the locked manifests and run:

```sh
(cd backend && uv sync --locked --python 3.12)
(cd frontend && npm ci && npx --no-install playwright install chromium)
make check
make test
```

The backend integration harness creates disposable PostgreSQL and Redis instances, applies Alembic, and enforces 90% coverage. The tests verify a unique database identity before resetting tables. Component tests run through Vitest.

Start changes with a GitHub issue and branch manually from development. See the [CI and release guide](CI_CD.md) for pre-commit setup, hosted checks, digest promotion and the main gate. The [runner guide](docs/RELEASE_LAB.md) covers the isolated KinD stage and its organization runner requirement. See the [audit](docs/PROJECT_AUDIT.md) and [implementation report](docs/FINAL_IMPLEMENTATION_REPORT.md) for measured results and open limitations.

LocalStack is the verified S3-compatible target when its smoke tests pass. A real AWS account and public HTTPS deployment require separate verification. Blue-green, availability and capacity claims are limited to recorded rehearsals.
