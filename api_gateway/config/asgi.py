import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django_app = get_asgi_application()

from gateway.utils.logger import setup_logging  # noqa: E402
from gateway.ws_proxy import ws_proxy  # noqa: E402

setup_logging()


async def application(scope, receive, send):
    if scope["type"] == "websocket":
        return await ws_proxy(scope, receive, send)
    return await django_app(scope, receive, send)
