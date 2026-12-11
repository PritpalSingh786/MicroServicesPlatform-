import asyncio
import uuid

from graphql import GraphQLError
from pydantic import BaseModel, ValidationError
from starlette.requests import HTTPConnection


class AppError(GraphQLError):
    """Expected business error -> returned to the client with extensions.code."""

    def __init__(self, message: str, code: str = "BAD_REQUEST", fields: dict | None = None):
        ext = {"code": code}
        if fields:
            ext["fields"] = fields
        super().__init__(message, extensions=ext)


def _camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(w.title() for w in rest)


def validate(model: type[BaseModel], data: dict):
    """Run pydantic validation and convert failures into an AppError with per-field messages."""
    try:
        return model(**data)
    except ValidationError as e:
        fields = {_camel(str(err["loc"][-1])): err["msg"].removeprefix("Value error, ") for err in e.errors()}
        raise AppError("Validation failed", "VALIDATION_ERROR", fields)


def client_ip(conn: HTTPConnection) -> str | None:
    fwd = conn.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()[:64]
    return conn.client.host if conn.client else None


def parse_uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except (ValueError, TypeError):
        raise AppError("Invalid user ID", "BAD_REQUEST")


async def run_blocking(fn, *args):
    return await asyncio.to_thread(fn, *args)
