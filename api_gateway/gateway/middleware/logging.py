import time

from asgiref.sync import markcoroutinefunction

from gateway.utils.logger import get_logger

log = get_logger("access")


def client_ip(request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR", "-")


class LoggingMiddleware:
    async_capable, sync_capable = True, False

    def __init__(self, get_response):
        self.get_response = get_response
        markcoroutinefunction(self)

    async def __call__(self, request):
        start = time.perf_counter()
        response = await self.get_response(request)
        log.info("%s %s -> %s (%.1f ms) ip=%s", request.method, request.path, response.status_code,
                 (time.perf_counter() - start) * 1000, client_ip(request))
        return response
