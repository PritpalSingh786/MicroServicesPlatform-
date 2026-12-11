import json
from collections.abc import AsyncGenerator

import strawberry

from app.core.database import redis_client
from app.dependencies.auth import verify_access_token
from app.graphql.types import LogoutEvent
from app.utils.constants import LOGOUT_CHANNEL
from app.utils.helpers import AppError


@strawberry.type
class Subscription:
    @strawberry.subscription
    async def logout_notification(self, token: str) -> AsyncGenerator[LogoutEvent, None]:
        """Pure GraphQL-over-WebSocket (graphql-transport-ws) + Redis pub/sub. No socket.io."""
        payload = await verify_access_token(token)
        if not payload.get("device_id"):
            raise AppError("Token has no device", "UNAUTHENTICATED")
        channel = LOGOUT_CHANNEL.format(user_id=payload["user_id"], device_id=payload["device_id"])
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(channel)
        try:
            yield LogoutEvent(type="CONNECTED", message="WebSocket connected successfully", action="none")
            async for msg in pubsub.listen():
                if msg["type"] == "message":
                    yield LogoutEvent(**json.loads(msg["data"]))
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()
