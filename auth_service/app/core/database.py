from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

_pool = {} if settings.DATABASE_URL.startswith("sqlite") else {"pool_size": 10, "max_overflow": 20}
engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True, **_pool)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True, health_check_interval=30)


class Base(DeclarativeBase):
    pass


@asynccontextmanager
async def session_scope():
    """One DB session per resolver call: commit on success, rollback on error."""
    async with SessionLocal() as db:
        try:
            yield db
            await db.commit()
        except Exception:
            await db.rollback()
            raise
