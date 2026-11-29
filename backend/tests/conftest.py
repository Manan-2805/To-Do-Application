"""Strict isolation between pytest and developer database configuration."""

import os
import re
import secrets
import subprocess
import sys
import tempfile
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool


uploads = tempfile.TemporaryDirectory(prefix="todosphere-pytest-")
os.environ.update(
    APP_ENV="test",
    DATABASE_URL="postgresql+asyncpg://unused@127.0.0.1:1/unused",
    JWT_ACCESS_SECRET=secrets.token_urlsafe(48),
    JWT_REFRESH_SECRET=secrets.token_urlsafe(48),
    REDIS_URL=os.environ.get("TODOSPHERE_TEST_REDIS_URL", "redis://127.0.0.1:1/0"),
    STORAGE_PROVIDER="local",
    UPLOAD_DIR=uploads.name,
)


def test_database_config() -> tuple[str, str]:
    run_id = os.environ.get("TODOSPHERE_TEST_RUN_ID", "")
    dsn = os.environ.get("TODOSPHERE_TEST_DB_URL", "")
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise RuntimeError("Run PostgreSQL integration via scripts/test_backend.py.")
    url = make_url(dsn)
    if (
        url.drivername != "postgresql+asyncpg"
        or url.host != "127.0.0.1"
        or not url.port
        or url.database != f"todosphere_test_{run_id}"
        or url.query
    ):
        raise RuntimeError("Refusing database outside the disposable test harness.")
    return dsn, run_id


@pytest_asyncio.fixture(scope="session")
async def session_factory():
    dsn, run_id = test_database_config()
    engine = create_async_engine(dsn, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            identity = await conn.scalar(
                text("SELECT run_id FROM test_harness_identity")
            )
            if identity != run_id:
                raise RuntimeError("Disposable database identity failed verification.")
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=Path(__file__).resolve().parents[1],
            env={**os.environ, "DATABASE_URL": dsn},
            check=True,
        )
        yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(session_factory) -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        # Cascades to sessions, tasks and audit records according to the migrated schema.
        await session.execute(
            text("TRUNCATE TABLE users, audit_logs, attachments CASCADE")
        )
        await session.commit()
        yield session


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    from src.database import get_db
    from src.dependencies.database import get_db_session
    from src.main import app

    async def override_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_session
    app.dependency_overrides[get_db] = override_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            yield ac
    finally:
        app.dependency_overrides.clear()
