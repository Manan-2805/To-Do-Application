import asyncio
import hashlib
import ipaddress
import time
from collections.abc import Awaitable, Callable

from fastapi import Request
from redis.exceptions import RedisError

from src.core.config import settings
from src.core.exceptions import TodoSphereException
from src.core.redis_cache import get_redis_client


_local_counts: dict[str, int] = {}
_local_minute: int = 0


def client_address(request: Request) -> str:
    if request.client is None:
        return "unknown"
    peer = request.client.host
    if not settings.TRUSTED_PROXY_CIDRS:
        return peer
    try:
        address = ipaddress.ip_address(peer)
        if any(address in network for network in settings.TRUSTED_PROXY_CIDRS):
            return str(ipaddress.ip_address(request.headers.get("x-real-ip", "")))
    except ValueError:
        pass
    return peer


def limit_requests(scope: str, limit: int) -> Callable[[Request], Awaitable[None]]:
    async def check(request: Request) -> None:
        global _local_minute
        if settings.APP_ENV == "test":
            return
        minute = int(time.time()) // 60
        identity = hashlib.sha256(client_address(request).encode()).hexdigest()
        key = f"limit:{scope}:{minute}:{identity}"
        try:
            async with asyncio.timeout(1):
                async with get_redis_client().pipeline() as pipe:
                    pipe.incr(key)
                    pipe.expire(key, 120)
                    count, _ = await pipe.execute()
        except (RedisError, TimeoutError) as exc:
            if settings.APP_ENV == "public":
                raise TodoSphereException(
                    "Rate limiting is temporarily unavailable.", "UNAVAILABLE", 503
                ) from exc
            if _local_minute != minute:
                _local_counts.clear()
                _local_minute = minute
            if key not in _local_counts and len(_local_counts) >= 512:
                raise TodoSphereException(
                    "Local rate limit capacity reached.", "TOO_MANY_REQUESTS", 429
                ) from exc
            count = _local_counts[key] = _local_counts.get(key, 0) + 1
        if count > limit:
            raise TodoSphereException(
                "Rate limit exceeded. Try again in a minute.", "TOO_MANY_REQUESTS", 429
            )

    return check
