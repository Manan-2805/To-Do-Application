# TodoSphere API

The FastAPI application lives in `src/main.py`. Use the root Compose instructions to create credentials and start PostgreSQL, Redis and the API. Open `/health/live` for process health and `/health/ready` for migrated database readiness and dependency status. Metrics are served from the backend's private `/metrics` route.

```sh
uv sync --locked --python 3.12
uv run --locked ruff check .
uv run --locked mypy src
uv run --locked python scripts/test_backend.py
```

The integration runner requires Docker and creates uniquely named, disposable resources. Each database is migrated with Alembic. Set no production credentials for tests. The same script is used in CI.

HS256 access and refresh tokens use distinct required signing keys. JWT refresh rotation and logout serialize changes per session family. A recent duplicate refresh can retry without revoking a valid successor. A later reuse revokes only its family.

New attachment records hold opaque IDs and private storage references. The same interface backs the filesystem or LocalStack. Removal revokes access immediately. A deleted task's attachment is retained for up to seven days before scheduled cleanup. Legacy storage references require owner review before importing them into the new attachment model, particularly where an S3 filename may have been shared.
