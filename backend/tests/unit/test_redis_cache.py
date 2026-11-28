from unittest.mock import patch

from src.core import redis_cache


def test_redis_client_reuses_bounded_pool() -> None:
    with (
        patch.object(redis_cache, "redis_client", None),
        patch.object(redis_cache, "from_url") as connect,
    ):
        assert redis_cache.get_redis_client() is redis_cache.get_redis_client()
        connect.assert_called_once()
        assert connect.call_args.kwargs["socket_timeout"] == 0.5
