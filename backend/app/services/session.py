import json

from app.config import get_settings
from app.services.redis_client import get_redis, prefixed_key

SESSION_COOKIE = "sentinel_session"


async def create_session(user_id: str) -> str:
    from app.core.security import generate_session_id

    session_id = generate_session_id()
    redis = get_redis()
    await redis.setex(
        prefixed_key(f"session:{session_id}"),
        get_settings().session_ttl_seconds,
        user_id,
    )
    return session_id


async def get_user_id_from_session(session_id: str | None) -> str | None:
    if not session_id:
        return None
    redis = get_redis()
    return await redis.get(prefixed_key(f"session:{session_id}"))


async def delete_session(session_id: str) -> None:
    redis = get_redis()
    await redis.delete(prefixed_key(f"session:{session_id}"))


async def store_oauth_state(state: str, payload: dict) -> None:
    redis = get_redis()
    await redis.setex(prefixed_key(f"oauth_state:{state}"), 600, json.dumps(payload))


async def pop_oauth_state(state: str) -> dict | None:
    redis = get_redis()
    key = prefixed_key(f"oauth_state:{state}")
    raw = await redis.get(key)
    if raw is None:
        return None
    await redis.delete(key)
    return json.loads(raw)