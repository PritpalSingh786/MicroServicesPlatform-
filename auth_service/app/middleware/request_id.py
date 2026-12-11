import uuid

from starlette.middleware.base import BaseHTTPMiddleware

from app.utils.constants import REQUEST_ID_HEADER
from app.utils.logger import request_id_ctx


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Reuse X-Request-ID from the gateway (or create one) and echo it back."""

    async def dispatch(self, request, call_next):
        rid = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        token = request_id_ctx.set(rid)
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)
        response.headers[REQUEST_ID_HEADER] = rid
        return response
