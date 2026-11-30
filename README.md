# TodoSphere

TodoSphere is a full-stack task manager built with React, FastAPI, and PostgreSQL. It combines everyday task tracking with a reproducible release pipeline you can follow from a GitHub issue to a verified container image.

## What you can do

- Create, search, and organize tasks with due dates, time tracking, and late-completion history.
- Review activity and dashboard statistics, customize time display, and export Excel or PDF reports.
- Add private image attachments and manage them from the task. Demo storage can use the local filesystem or LocalStack.
- Sign in with rotating, per-session refresh tokens and sign out of the current session.

## Quick start

Use Python 3.12, GNU Make, and Docker with the Compose plugin. From the repository root on a host that can run the full Compose stack:

```sh
python3 scripts/init-local-env.py
make up-build
docker compose ps
```

Open [TodoSphere](http://127.0.0.1:8080) and sign up. The first command writes a private, ignored `.env` and refuses to overwrite one. Keep an existing configuration with its matching database volume.

| Task | Command |
| --- | --- |
| List available commands | `make help` |
| View application logs | `make logs` |
| Add sample data to the development database | `make seed` |
| Open the API documentation | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) |
| Check application readiness | [http://127.0.0.1:8000/health/ready](http://127.0.0.1:8000/health/ready) |
| Stop the development services and keep their data | `docker compose stop` |

Compose uses several containers. Use hosted CI or a separate test host for the full stack if your workstation has a one-container limit.

## Verify a change

Use uv and Node 24 with npm. Install the locked environments and run the checks from the root:

```sh
(cd backend && uv sync --locked --python 3.12)
(cd frontend && npm ci)
make check
(cd frontend && npm run test:unit)
uv run --locked --project backend pre-commit install
```

The hosted PR workflow runs the full backend suite against disposable PostgreSQL and Redis instances and enforces **90% backend coverage**. The same suite is available through `make test` on a host permitted to run those containers. See the service guides for individual commands. [Backend guide](backend/README.md) · [Frontend guide](frontend/README.md)

## Architecture

```mermaid
flowchart LR
    Browser --> Web[React and same-origin proxy]
    Web --> API[FastAPI]
    API --> PG[(PostgreSQL)]
    API --> Redis[(Redis)]
    API --> Storage[Filesystem or LocalStack]
    API --> Metrics[Prometheus metrics]
```

PostgreSQL owns tasks, audit records, sessions, and attachment metadata. Redis supports caching and rate limiting. The frontend shares one in-flight session refresh, and the API checks ownership before serving tasks or files.

A PR to `development` runs hosted quality and integration checks. Merging builds and scans the final images, publishes them to GHCR, and qualifies that exact pair in disposable KinD. The `main` PR verifies signed build and lab evidence. The lab exercises migrations, browser flows, database restore, load, and HPA. The deployment scripts also support blue-green routing and rollback. [CI and release guide](CI_CD.md) · [KinD lab guide](docs/RELEASE_LAB.md)

## Demo walkthrough

1. Sign up and create a task with a future deadline. Start it to record the beginning of work.
2. Attach an image, open it from the task list, and complete the task. Inspect the audit entry.
3. Change the timezone and display format, then export a report.
4. In GitHub Actions, compare the source SHA and image digests in the candidate and KinD evidence for a release.

The documented deployment target is a local demo or a disposable hosted lab. LocalStack exercises the S3 interface. A real AWS deployment, public HTTPS, and production capacity require separate verification.
