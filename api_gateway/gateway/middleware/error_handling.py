from asgiref.sync import markcoroutinefunction
from django.http import JsonResponse

from gateway.utils.logger import get_logger, request_id_ctx

log = get_logger("errors")


class ErrorHandlingMiddleware:
    """Anything that escapes Django/GraphQL becomes a clean JSON 500 (never a stack trace, even with DEBUG=True)."""
    async_capable, sync_capable = True, False

    def __init__(self, get_response):
        self.get_response = get_response
        markcoroutinefunction(self)

    @staticmethod
    def _json_500():
        return JsonResponse({"errors": [{"message": "Internal server error", "extensions": {"code": "INTERNAL"}}],
                             "request_id": request_id_ctx.get()}, status=500)

    async def __call__(self, request):
        try:
            response = await self.get_response(request)
        except Exception:
            log.exception("unhandled error on %s %s", request.method, request.path)
            return self._json_500()
        # Django converts exceptions of inner middleware into its own 500 page (a stack trace when DEBUG=True):
        # replace that HTML with the same clean JSON error. Django already logged the traceback.
        if response.status_code == 500 and "json" not in response.get("Content-Type", ""):
            return self._json_500()
        return response
