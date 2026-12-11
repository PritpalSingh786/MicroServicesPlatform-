from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.utils.logger import get_logger, request_id_ctx

log = get_logger("errors")


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """Last line of defence for anything that escapes GraphQL / routes."""

    async def dispatch(self, request, call_next):
        try:
            return await call_next(request)
        except Exception:
            log.exception("unhandled error on %s %s", request.method, request.url.path)
            return JSONResponse({"errors": [{"message": "Internal server error", "extensions": {"code": "INTERNAL"}}],
                                 "request_id": request_id_ctx.get()}, status_code=500)
