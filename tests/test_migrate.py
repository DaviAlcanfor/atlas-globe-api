"""Startup migrations (migrate.py): idempotent, leaves the DB at Alembic head."""
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, text

from atlas_api.db.migrate import MIGRATIONS, upgrade_to_head


def test_upgrade_to_head_is_idempotent(engine: Engine) -> None:
    upgrade_to_head(engine)
    upgrade_to_head(engine)  # second replica: nothing to do, lock released
    head = ScriptDirectory(str(MIGRATIONS)).get_current_head()
    with engine.connect() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == head


def test_ready_needs_the_schema_this_release_ships(api_client, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Readiness (plano §5.2): ready at head; 503 problem+json when the DB is behind (e.g. a startup migration failed)."""
    r = api_client.get("/v1/ready")
    assert r.status_code == 200 and r.json() == {"status": "ready"} and "etag" not in r.headers
    monkeypatch.setattr("atlas_api.routers.health.expected_head", lambda: "a-newer-revision")
    r = api_client.get("/v1/ready")
    assert r.status_code == 503 and r.headers["content-type"].startswith("application/problem+json")
    assert api_client.get("/v1/health").json()["status"] == "ok"  # liveness does not depend on the schema
