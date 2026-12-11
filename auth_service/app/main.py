from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import engine, redis_client
from app.graphql.schema import graphql_router
from app.middleware.error_handling import ErrorHandlingMiddleware
from app.middleware.logging import LoggingMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.routes import pages
from app.utils.logger import get_logger, setup_logging

setup_logging()
log = get_logger("auth_service")


@asynccontextmanager
async def lifespan(_: FastAPI):
    log.info("auth_service starting")
    yield
    await engine.dispose()
    await redis_client.aclose()


app = FastAPI(title="Auth Service", debug=settings.DEBUG, lifespan=lifespan, docs_url=None, redoc_url=None)

# add_middleware: last added = outermost
app.add_middleware(ErrorHandlingMiddleware)
app.add_middleware(LoggingMiddleware)
app.add_middleware(RequestIDMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

app.include_router(graphql_router, prefix="/graphql")
app.include_router(pages.router)
