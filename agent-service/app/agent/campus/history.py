"""Short-lived conversation pairs scoped to a customer's fulfillment context."""

import json
import time
from threading import Lock

from ...config import settings
from ...redis_client import get_redis_client
from .schemas import CampusRequest

_HISTORY_TTL = 900
_history: dict[str, tuple[float, list[dict]]] = {}
_history_lock = Lock()


def _history_key(req: CampusRequest) -> str:
    # Conversation history is scoped to the user's fulfillment context.
    return f"{settings.rate_limit_key_prefix}:campus-history:v1:{req.userId}:{req.campusId}:{req.addressId}:{req.fulfillmentMode}"


def _conversation(req: CampusRequest, addition: list[dict] | None = None) -> list[dict]:
    key = _history_key(req)
    if settings.rate_limit_backend == "redis":
        store = get_redis_client()
        if addition:
            with store.pipeline(transaction=True) as pipe:
                pipe.rpush(key, *(json.dumps(value, ensure_ascii=False) for value in addition))
                pipe.ltrim(key, -6, -1)
                pipe.expire(key, _HISTORY_TTL)
                pipe.execute()
        values = [json.loads(value) for value in store.lrange(key, -6, -1)]
    else:
        with _history_lock:
            now = time.monotonic()
            for old in [k for k, (expires, _) in _history.items() if expires <= now]:
                del _history[old]
            values = _history.get(key, (0, []))[1]
            if addition:
                if len(_history) >= 256 and key not in _history:
                    del _history[next(iter(_history))]
                values = (values + addition)[-6:]
                _history[key] = (now + _HISTORY_TTL, values)
    # Preserve complete user/assistant pairs and leave room for tool schemas and
    # fresh data inside the existing prompt budget.
    while values and len(json.dumps(values, ensure_ascii=False).encode("utf-8")) > 10000:
        values = values[2:]
    return values
