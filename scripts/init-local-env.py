"""Create a private local Compose configuration without echoing credentials."""

import argparse
import os
import secrets
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", default=Path(".env"))
    parser.add_argument("--database-host", default="db", choices=("db", "test-db"))
    args = parser.parse_args()
    password = secrets.token_urlsafe(32)
    with open(
        args.path,
        "x",
        encoding="utf-8",
        opener=lambda path, flags: os.open(path, flags, 0o600),
    ) as output:
        output.write(
            f"POSTGRES_PASSWORD={password}\n"
            f"DATABASE_URL=postgresql+asyncpg://postgres:{password}@{args.database_host}:5432/todosphere\n"
            f"JWT_ACCESS_SECRET={secrets.token_urlsafe(48)}\n"
            f"JWT_REFRESH_SECRET={secrets.token_urlsafe(48)}\n"
        )


if __name__ == "__main__":
    main()
