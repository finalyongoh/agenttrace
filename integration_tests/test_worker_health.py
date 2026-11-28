from __future__ import annotations

from psycopg.conninfo import conninfo_to_dict, make_conninfo

from agenttrace.app.worker_health import clear_ready, is_ready, mark_ready
from agenttrace.config import get_settings
from agenttrace.services.database import PsycopgSqlConnection


def test_worker_health_with_read_only_ephemeral_database_role(
    postgres_url: str, tmp_path, monkeypatch
) -> None:
    database = PsycopgSqlConnection(postgres_url)
    database.execute("CREATE ROLE worker_health_reader LOGIN PASSWORD 'worker_health_reader'")
    database.execute("ALTER ROLE worker_health_reader SET default_transaction_read_only = on")
    monkeypatch.setenv("AGENTTRACE_WORKER_READY_FILE", str(tmp_path / "worker.ready"))
    connection_options = conninfo_to_dict(postgres_url)
    connection_options["user"] = "worker_health_reader"
    connection_options.pop("password", None)
    monkeypatch.setenv("DATABASE_URL", make_conninfo("", **connection_options))
    # libpq supplies the password from the environment, matching the managed local kit.
    monkeypatch.setenv("PGPASSWORD", "worker_health_reader")
    get_settings.cache_clear()
    try:
        assert not is_ready()
        mark_ready()
        assert is_ready()
        clear_ready()
        assert not is_ready()
    finally:
        clear_ready()
        get_settings.cache_clear()
        database.execute("DROP ROLE worker_health_reader")
