import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
env = os.environ.get

SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-secret")
DEBUG = env("DEBUG", "True") == "True"
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = ["corsheaders"]

MIDDLEWARE = [
    "gateway.utils.request_id.RequestIDMiddleware",
    "gateway.middleware.error_handling.ErrorHandlingMiddleware",
    "gateway.middleware.logging.LoggingMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "gateway.middleware.rate_limiting.RateLimitMiddleware",
    "gateway.middleware.authentication.AuthenticationMiddleware",
]

ROOT_URLCONF = "config.urls"
DATABASES: dict = {}          # the gateway is stateless; data lives in auth/blog services
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024

# ---- downstream services
AUTH_SERVICE_URL = env("AUTH_SERVICE_URL", "http://auth_service:8000")
BLOG_SERVICE_URL = env("BLOG_SERVICE_URL", "http://blog_service:8002")
UPSTREAM_TIMEOUT = float(env("UPSTREAM_TIMEOUT", "20"))

# ---- redis (rate limit + token blacklist/version lookups shared with auth_service)
REDIS_URL = env("REDIS_URL", "redis://localhost:6379/0")
RATE_LIMIT_PER_MINUTE = int(env("RATE_LIMIT_PER_MINUTE", "120"))

# ---- JWT (must match auth_service; used by AuthenticationMiddleware)
JWT_SECRET_KEY = env("JWT_SECRET_KEY", "")
JWT_ALGORITHM = env("JWT_ALGORITHM", "HS256")
JWT_ISSUER = env("JWT_ISSUER", "my-app")
JWT_AUDIENCE = env("JWT_AUDIENCE", "my-users")

# ---- CORS (browser talks to the gateway with cookies)
CORS_ALLOWED_ORIGINS = [o.strip() for o in env("CORS_ORIGINS", "http://localhost:9000").split(",") if o.strip()]
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = ["accept", "authorization", "content-type", "x-csrf-token", "x-request-id", "apollo-require-preflight"]
CORS_EXPOSE_HEADERS = ["x-request-id"]

LOG_DIR = env("LOG_DIR", str(BASE_DIR / "logs"))
SERVICE_NAME = "api_gateway"
LOGGING_CONFIG = None   # we configure logging ourselves (gateway.utils.logger)
