import time

from starlette.middleware.base import BaseHTTPMiddleware

from app.utils.logger import get_logger

log = get_logger("access")


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        log.info("%s %s -> %s (%.1f ms) ip=%s", request.method, request.url.path, response.status_code,
                 (time.perf_counter() - start) * 1000, request.client.host if request.client else "-")
        return response
