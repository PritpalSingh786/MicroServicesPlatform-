"""WebSocket pass-through for GraphQL subscriptions: browser -> /ws/graphql -> auth_service /graphql (graphql-transport-ws)."""
import asyncio

from django.conf import settings
from websockets.asyncio.client import connect

from gateway.utils.logger import get_logger

log = get_logger("ws_proxy")
WS_PATH = "/ws/graphql"


async def ws_proxy(scope, receive, send):
    if scope["path"] != WS_PATH:
        await receive()  # websocket.connect
        return await send({"type": "websocket.close", "code": 4404})
    upstream_url = settings.AUTH_SERVICE_URL.replace("http", "ws", 1) + "/graphql"
    await receive()  # websocket.connect
    try:
        async with connect(upstream_url, subprotocols=scope.get("subprotocols") or None, open_timeout=10) as up:
            await send({"type": "websocket.accept", "subprotocol": up.subprotocol})

            async def client_to_upstream():
                while (msg := await receive())["type"] == "websocket.receive":
                    await up.send(msg["text"] if msg.get("text") is not None else msg["bytes"])

            async def upstream_to_client():
                async for msg in up:
                    await send({"type": "websocket.send", "text" if isinstance(msg, str) else "bytes": msg})

            tasks = [asyncio.create_task(client_to_upstream()), asyncio.create_task(upstream_to_client())]
            _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
    except Exception as exc:  # upstream down / refused the handshake
        log.warning("websocket proxy closed: %s", exc)
    try:
        await send({"type": "websocket.close", "code": 1000})
    except RuntimeError:  # already closed by the client
        pass
