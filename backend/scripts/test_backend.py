"""Run the backend suite against containers owned by this invocation."""

import contextlib
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path


def docker(*args: str, capture: bool = True) -> str:
    result = subprocess.run(
        ("docker", *args), check=True, capture_output=capture, text=True, timeout=120
    )
    return result.stdout.strip() if capture else ""


@contextlib.contextmanager
def service(image: str, port: int, *opts: str):
    container = docker(
        "run",
        "--detach",
        "--rm",
        "--label",
        "todosphere.disposable-test=true",
        "-p",
        f"127.0.0.1::{port}",
        *opts,
        image,
    )
    try:
        endpoint = docker("port", container, f"{port}/tcp")
        yield container, endpoint.rsplit(":", 1)[1]
    finally:
        docker("stop", "--time", "5", container)


def provision_postgres(container: str, database: str, sentinel: str) -> None:
    docker(
        "exec",
        container,
        "sh",
        "-ec",
        "for attempt in $(seq 1 60); do pg_isready -h 127.0.0.1 -U postgres && exit 0; sleep 1; done; exit 1",
    )
    docker(
        "exec",
        "-e",
        f"PGAPPNAME={sentinel}",
        container,
        "psql",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "postgres",
        "-d",
        database,
        "-c",
        "CREATE TABLE test_harness_identity (run_id text NOT NULL)",
        "-c",
        "INSERT INTO test_harness_identity SELECT current_setting('application_name')",
    )


def main() -> int:
    run_id = secrets.token_hex(16)
    password = secrets.token_hex(24)
    database = f"todosphere_test_{run_id}"
    root = Path(__file__).resolve().parents[1]
    with (
        service(
            "postgres:16.16-alpine",
            5432,
            "--tmpfs",
            "/var/lib/postgresql/data",
            "-e",
            f"POSTGRES_PASSWORD={password}",
            "-e",
            f"POSTGRES_DB={database}",
        ) as (postgres, db_port),
        service("redis:7.4.12-alpine", 6379, "--tmpfs", "/data") as (_, redis_port),
        tempfile.TemporaryDirectory(prefix="todosphere-test-") as uploads,
    ):
        provision_postgres(postgres, database, run_id)
        env = {
            **os.environ,
            "TODOSPHERE_TEST_RUN_ID": run_id,
            "TODOSPHERE_TEST_DB_URL": (
                f"postgresql+asyncpg://postgres:{password}@127.0.0.1:{db_port}/{database}"
            ),
            "TODOSPHERE_TEST_REDIS_URL": f"redis://127.0.0.1:{redis_port}/0",
            "TODOSPHERE_TEST_UPLOADS": uploads,
        }
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests",
                "--cov=src",
                "--cov-report=term-missing",
                *sys.argv[1:],
            ],
            cwd=root,
            env=env,
            check=False,
        )
        return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
