import logging

import anyio
from fastapi import APIRouter, Request
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from atlas_api import queries
from atlas_api.core.errors import ServiceUnavailableError
from atlas_api.db.migrate import expected_head
from atlas_api.schemas import Health

router = APIRouter(tags=["system"])
log = logging.getLogger("atlas_api")
# Own thread limiter: health must answer even when every default worker thread is busy (spec 019.5).
_HEALTH_THREADS = anyio.CapacityLimiter(2)


def _saturated(engine: Engine) -> bool:
    pool = engine.pool
    in_use = getattr(pool, "checkedout", lambda: 0)()
    limit = getattr(pool, "size", lambda: 0)() + getattr(pool, "_max_overflow", 0)
    return bool(limit) and in_use >= limit


@router.get("/health")
async def health(request: Request) -> Health:
    """Never queues behind a busy pool: if every connection is in use it answers db="error" at
    once (the DB may be fine, but this process cannot reach it right now)."""
    engine: Engine = request.app.state.engine
    if _saturated(engine):
        log.warning("health: connection pool saturated")
        return Health(status="ok", db="error")

    def ping() -> None:
        with Session(engine) as s:
            queries.ping(s)

    try:
        await anyio.to_thread.run_sync(ping, limiter=_HEALTH_THREADS)
        return Health(status="ok", db="ok")
    except SQLAlchemyError:
        log.exception("health: database check failed")
        return Health(status="ok", db="error")  # contract: status stays "ok", db tells the truth


@router.get("/ready", include_in_schema=False)
async def ready(request: Request) -> dict[str, str]:
    """Readiness: 200 only when the DB answers AND its schema is at the Alembic head this release ships.
    /health stays liveness (frozen contract: status is always "ok"). A failed startup migration is logged and the API
    keeps serving (main.py), so this is where it shows up. Not in the public contract (docs/plano-evolucao.md §5.2)."""
    engine: Engine = request.app.state.engine
    if _saturated(engine):
        raise ServiceUnavailableError("connection pool saturated")

    def schema_version() -> str | None:
        with engine.connect() as c:
            return c.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()

    try:
        current = await anyio.to_thread.run_sync(schema_version, limiter=_HEALTH_THREADS)
    except SQLAlchemyError:
        log.exception("ready: database check failed")
        raise ServiceUnavailableError("database check failed") from None
    if current != expected_head():
        raise ServiceUnavailableError(f"schema at {current}, this release expects {expected_head()}")
    return {"status": "ready"}
