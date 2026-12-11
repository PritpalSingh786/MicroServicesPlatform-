import uuid

from asgiref.sync import markcoroutinefunction

from gateway.utils.logger import request_id_ctx

HEADER = "X-Request-ID"


def current_request_id() -> str:
    return request_id_ctx.get()


class RequestIDMiddleware:
    """Reuse the incoming X-Request-ID (e.g. from nginx) or create one; forwarded to every downstream call."""
    async_capable, sync_capable = True, False

    def __init__(self, get_response):
        self.get_response = get_response
        markcoroutinefunction(self)

    async def __call__(self, request):
        rid = request.headers.get(HEADER) or uuid.uuid4().hex
        token = request_id_ctx.set(rid)
        try:
            response = await self.get_response(request)
        finally:
            request_id_ctx.reset(token)
        response[HEADER] = rid
        return response
