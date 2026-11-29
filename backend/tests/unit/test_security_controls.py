import secrets
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import ValidationError
from redis.exceptions import ConnectionError as RedisConnectionError
from starlette.requests import Request

from src.core.config import Settings, settings
from src.core.exceptions import TodoSphereException
from src.core.rate_limit import client_address, limit_requests


@pytest.mark.parametrize("invalid", ["equal", "weak", "untrusted_origin"])
def test_signing_settings_fail_closed(invalid):
    first = secrets.token_urlsafe(48)
    values = {
        "JWT_ACCESS_SECRET": first,
        "JWT_REFRESH_SECRET": secrets.token_urlsafe(48),
        "DATABASE_URL": "postgresql+asyncpg://invalid@127.0.0.1:1/unused",
    }
    if invalid == "equal":
        values["JWT_REFRESH_SECRET"] = first
    elif invalid == "weak":
        values["JWT_REFRESH_SECRET"] = "x" * 64
    else:
        values["APP_ENV"] = "public"
        values["CORS_ORIGINS"] = ["http://example.com"]
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)


def make_request(peer="127.0.0.1", forwarded=b"192.0.2.15"):
    return Request(
        {
            "type": "http",
            "headers": [(b"x-real-ip", forwarded)],
            "client": (peer, 12345),
        }
    )


def test_untrusted_peer_cannot_override_client_ip(monkeypatch):
    from ipaddress import ip_network

    monkeypatch.setattr(settings, "TRUSTED_PROXY_CIDRS", [ip_network("10.8.0.0/24")])
    assert client_address(make_request()) == "127.0.0.1"
    assert client_address(make_request("10.8.0.17")) == "192.0.2.15"
    assert client_address(make_request("10.8.0.17", b"wrong")) == "10.8.0.17"


async def test_redis_limit_and_public_failure(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "public")
    api = limit_requests("test-rate-limit", 2)
    pipeline = MagicMock()
    pipeline.__aenter__ = AsyncMock(return_value=pipeline)
    pipeline.__aexit__ = AsyncMock(return_value=False)
    pipeline.execute = AsyncMock(
        side_effect=[[2, True], [3, True], RedisConnectionError()]
    )
    with patch("src.core.rate_limit.get_redis_client") as client:
        client.return_value.pipeline.return_value = pipeline
        await api(make_request())
        with pytest.raises(TodoSphereException) as hit:
            await api(make_request())
        assert hit.value.status_code == 429
        with pytest.raises(TodoSphereException) as offline:
            await api(make_request())
        assert offline.value.status_code == 503


async def test_local_fallback_is_still_limited(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "local")
    api = limit_requests("local-fallback", 1)
    with patch(
        "src.core.rate_limit.get_redis_client", side_effect=RedisConnectionError
    ):
        await api(make_request())
        with pytest.raises(TodoSphereException) as limited:
            await api(make_request())
        assert limited.value.status_code == 429
