"""Job state changes, sent from the worker to the API through Redis pub/sub."""

import json
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Any

import redis
import redis.asyncio

from app.core.config import settings

logger = logging.getLogger(__name__)


def _channel(file_id: uuid.UUID | str) -> str:
    return f"file-events:{file_id}"


@lru_cache
def _publisher() -> redis.Redis:
    return redis.Redis.from_url(
        settings.redis_url, socket_connect_timeout=2, socket_timeout=2
    )


def publish_job_event(file_id: uuid.UUID, event: dict[str, Any]) -> None:
    """Announce a new state. A lost notification must never fail the job."""
    try:
        _publisher().publish(_channel(file_id), json.dumps(event))
    except redis.RedisError:
        logger.warning("Could not publish the state of file %s", file_id)


class JobSubscription:
    def __init__(self, pubsub) -> None:
        self.pubsub = pubsub

    async def next_event(self, timeout: float) -> dict[str, Any] | None:
        """Wait for the next state, or return None if nothing came."""
        message = await self.pubsub.get_message(
            ignore_subscribe_messages=True, timeout=timeout
        )
        return json.loads(message["data"]) if message else None


@asynccontextmanager
async def subscribe_to_file(file_id: uuid.UUID) -> AsyncIterator[JobSubscription]:
    client = redis.asyncio.Redis.from_url(settings.redis_url)
    try:
        async with client.pubsub() as pubsub:
            await pubsub.subscribe(_channel(file_id))
            # Wait for Redis to confirm, so that no later event can be missed.
            await pubsub.get_message(timeout=5)
            yield JobSubscription(pubsub)
    finally:
        await client.aclose()


def get_subscriber():
    """FastAPI dependency, replaced in the tests."""
    return subscribe_to_file
