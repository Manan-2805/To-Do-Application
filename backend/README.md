# TodoSphere API

The FastAPI backend owns authentication, tasks, audits, exports, and attachments. It stores application data in PostgreSQL, uses Redis for caching and rate limits, and supports filesystem and S3-compatible storage.

## Run the API

Follow the [root quick start](../README.md) to create the local configuration and start its dependencies. From the repository root on a Compose host:

```sh
make up-build
make logs-backend
make seed
```

Use the API directly at [http://127.0.0.1:8000](http://127.0.0.1:8000). In local mode, [OpenAPI](http://127.0.0.1:8000/docs) lists the full request and response schemas. `/health/live` checks the process. `/health/ready` reports database, Redis, and storage status. Prometheus scrapes the internal `/metrics` endpoint.

## Run quality checks

Use Python 3.12 and uv. From `backend/`:

```sh
uv sync --locked --python 3.12
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy src
uv run --locked bandit -c pyproject.toml -r src
uv run --locked pip-audit
```

The supported demo and hosted tests run on Linux, with the OS timezone database available to Python. Use Linux containers on Windows for the complete date and timezone behavior.

Run the complete test harness on GitHub Actions or a Docker test host. It starts fresh PostgreSQL and Redis containers, applies Alembic, and enforces 90% coverage. Supply a pytest filter after the command for a focused run.

```sh
uv run --locked python scripts/test_backend.py
uv run --locked python scripts/test_backend.py -k concurrency
```

## Database and service operations

Run these commands from the repository root against the intended development stack:

| Task | Command |
| --- | --- |
| Apply checked-in migrations | `make migrate` |
| Show the current Alembic revision | `docker compose exec backend alembic current` |
| List migration history | `docker compose exec backend alembic history` |
| Generate and review a migration for a model change | `make migration name="describe change"` |
| Open the PostgreSQL shell | `make db-shell` |
| Open the Redis shell | `make redis-shell` |
| Open an API container shell | `make shell-backend` |

The release pipeline runs one migration Job for each pair of image digests. Keep changes compatible with the previous application version during cutover. [Release lab and recovery](../docs/RELEASE_LAB.md)

## Configuration and behavior

Set `DATABASE_URL` and distinct JWT signing keys through private configuration. The root local setup generates those values. Redis uses `REDIS_URL`. Select `STORAGE_PROVIDER=local` for a filesystem demo or see the [release lab](../docs/RELEASE_LAB.md) for LocalStack configuration.

The first transition to In Progress starts the clock. Done is terminal, and repeat completion requests preserve the original timestamps. Deadlines and event times are stored in UTC. A deleted task immediately loses attachment access, with retained files cleaned up after up to seven days. Logout revokes the refresh family. An existing access token stays valid until its short expiry.
