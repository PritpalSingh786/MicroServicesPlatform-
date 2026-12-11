from django.http import JsonResponse
from django.urls import path
from django.views.decorators.csrf import csrf_exempt

from gateway.proxy import proxy_view


def health(_request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health", health),
    path("", csrf_exempt(proxy_view)),
    path("graphql", csrf_exempt(proxy_view)),
    path("graphql/", csrf_exempt(proxy_view)),
]
