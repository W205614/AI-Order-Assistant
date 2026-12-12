"""Shared Redis connection pool for the Agent process."""

from threading import Lock

import redis

from .config import settings


_client: redis.Redis | None = None
_lock = Lock()


def get_redis_client() -> redis.Redis:
    global _client
    with _lock:
        if _client is None:
            tls = {}
            if settings.redis_url.startswith("rediss://"):
                tls = {
                    "ssl_ca_certs": settings.redis_ssl_ca_certs or None,
                    "ssl_cert_reqs": "required",
                    "ssl_check_hostname": True,
                }
            _client = redis.Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
                username=settings.redis_username or None,
                password=settings.redis_password or None,
                **tls,
            )
        return _client


def close_redis_client() -> None:
    global _client
    with _lock:
        if _client is not None:
            _client.close()
            _client = None
