
import os
import redis
from langchain_community.chat_message_histories import RedisChatMessageHistory

REDIS_URL = os.getenv(
    "REDIS_URL",
    "redis://localhost:6379/0"
)

def redis_client():
    client = redis.Redis.from_url(
        REDIS_URL,
        decode_responses=True
    )
    client.ping()
    return client


def get_history(session_id: str):
    return RedisChatMessageHistory(
        session_id=session_id,
        url=REDIS_URL,
        key_prefix="travel_chat:"
    )


def remember_trip_for_session(session_id: str, trip_id: int):
    client = redis_client()
    client.set(
        f"travel_session_trip:{session_id}",
        str(trip_id),
        ex=60 * 60 * 24 * 7
    )


def get_trip_for_session(session_id: str):
    value = redis_client().get(
        f"travel_session_trip:{session_id}"
    )
    return int(value) if value else None
