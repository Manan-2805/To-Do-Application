from redis.asyncio import Redis, from_url

from src.core.config import settings


redis_client: Redis | None = None


def get_redis_client() -> Redis:
    """Retrieve or initialize the async Redis client."""
    global redis_client
    if redis_client is None:
        redis_client = from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_timeout=0.5,
            socket_connect_timeout=0.5,
            max_connections=32,
        )
    return redis_client
