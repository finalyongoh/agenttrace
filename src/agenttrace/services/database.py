from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, LiteralString

import psycopg
from psycopg.rows import dict_row

logger = logging.getLogger(__name__)


class PsycopgSqlConnection:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def execute(
        self, sql: LiteralString, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        with psycopg.Connection[dict[str, Any]].connect(
            self._database_url, row_factory=dict_row
        ) as conn:
            return _execute(conn, sql, params)

    @contextmanager
    def transaction(self) -> Iterator[_TransactionConnection]:
        with psycopg.Connection[dict[str, Any]].connect(
            self._database_url, row_factory=dict_row
        ) as conn:
            yield _TransactionConnection(conn)


def _execute(
    connection: psycopg.Connection[dict[str, Any]],
    sql: LiteralString,
    params: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall() if cursor.description is not None else []


class _TransactionConnection:
    def __init__(self, connection: psycopg.Connection[dict[str, Any]]) -> None:
        self._connection = connection

    def execute(
        self, sql: LiteralString, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        return _execute(self._connection, sql, params)


# Validate only the schema consumed by AgentTrace. Backend Flyway owns all DDL.
_REQUIRED_COLUMNS = {
    "repositories": {
        "id",
        "github_id",
        "full_name",
        "owner",
        "name",
        "stars",
        "forks",
        "watchers",
        "open_issues",
        "archived",
        "fork",
        "agent_score",
        "is_agent_related",
        "created_at",
        "updated_at",
    },
    "repository_snapshots": {"snapshot_id", "repository_id", "commit_sha", "captured_at"},
    "analysis_jobs": {
        "job_id",
        "analysis_id",
        "repository_id",
        "snapshot_id",
        "analysis_version",
        "status",
        "error_message",
        "created_at",
        "updated_at",
        "started_at",
        "heartbeat_at",
        "request_payload",
    },
    "agenttrace_repository_analyses": {
        "analysis_id",
        "repository_id",
        "snapshot_id",
        "analysis_version",
        "status",
        "agent_type",
        "result_json",
        "model_name",
        "prompt_version",
        "analysis_completed_at",
        "created_at",
        "updated_at",
    },
    "content_indices": {
        "index_id",
        "snapshot_id",
        "chunking_version",
        "embedding_model",
        "embedding_dimension",
        "index_version",
        "status",
        "error_message",
        "created_at",
        "updated_at",
    },
    "analysis_reports": {
        "report_id",
        "analysis_id",
        "lang",
        "title",
        "body_markdown",
        "created_at",
        "updated_at",
    },
    "source_chunks": {
        "chunk_id",
        "snapshot_id",
        "file_path",
        "content",
        "start_line",
        "end_line",
        "symbol",
        "content_hash",
        "chunk_type",
        "embedding",
        "created_at",
    },
}
_REQUIRED_UNIQUE_KEYS = {
    ("repositories", frozenset({"id"})),
    ("repository_snapshots", frozenset({"snapshot_id"})),
    ("analysis_jobs", frozenset({"job_id"})),
    (
        "agenttrace_repository_analyses",
        frozenset({"repository_id", "snapshot_id", "analysis_version"}),
    ),
    ("analysis_reports", frozenset({"analysis_id", "lang"})),
    (
        "content_indices",
        frozenset(
            {
                "snapshot_id",
                "chunking_version",
                "embedding_model",
                "embedding_dimension",
                "index_version",
            }
        ),
    ),
    ("source_chunks", frozenset({"chunk_id"})),
}


def init_database(database_url: str) -> None:
    """Validate the migrated schema without creating or altering database objects."""
    connection = PsycopgSqlConnection(database_url)
    problems: list[str] = []
    if not connection.execute("SELECT extname FROM pg_extension WHERE extname = 'vector'"):
        problems.append("missing vector extension")
    columns = connection.execute("""
        SELECT c.relname AS table_name, a.attname AS column_name,
               format_type(a.atttypid, a.atttypmod) AS column_type
        FROM pg_attribute a
        JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = current_schema() AND c.relkind IN ('r', 'p')
          AND a.attnum > 0 AND NOT a.attisdropped
    """)
    actual_columns = {
        (row["table_name"], row["column_name"]): row["column_type"] for row in columns
    }
    for table, names in _REQUIRED_COLUMNS.items():
        missing = sorted(name for name in names if (table, name) not in actual_columns)
        if missing:
            problems.append(f"{table}: missing columns {', '.join(missing)}")
    for key, expected in {
        ("source_chunks", "embedding"): "vector(1536)",
        ("agenttrace_repository_analyses", "result_json"): "jsonb",
        ("analysis_jobs", "request_payload"): "jsonb",
    }.items():
        if key in actual_columns and actual_columns[key] != expected:
            problems.append(f"{'.'.join(key)} must have type {expected}")
    hash_type = actual_columns.get(("source_chunks", "content_hash"))
    if hash_type is not None:
        width = hash_type.removeprefix("character varying(").removesuffix(")")
        if hash_type not in {"text", "character varying"} and not (
            width.isdigit() and int(width) >= 120
        ):
            problems.append("source_chunks.content_hash must support at least 120 characters")
    unique_rows = connection.execute("""
        SELECT c.relname AS table_name, array_agg(a.attname ORDER BY k.ordinality) AS columns
        FROM pg_index i
        JOIN pg_class c ON c.oid = i.indrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        CROSS JOIN LATERAL unnest(i.indkey) WITH ORDINALITY AS k(attnum, ordinality)
        JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = k.attnum
        WHERE n.nspname = current_schema() AND i.indisunique AND i.indisvalid
          AND i.indimmediate AND i.indpred IS NULL AND i.indexprs IS NULL
          AND k.ordinality <= i.indnkeyatts
        GROUP BY c.relname, i.indexrelid
    """)
    unique_keys = {(row["table_name"], frozenset(row["columns"])) for row in unique_rows}
    for table, names in sorted(_REQUIRED_UNIQUE_KEYS, key=lambda key: key[0]):
        if (table, names) not in unique_keys:
            problems.append(f"{table}: missing unique key ({', '.join(sorted(names))})")
    if problems:
        raise RuntimeError(
            "AgentTrace database schema is incompatible: "
            + "; ".join(problems)
            + ". Start the backend with ./gradlew bootRun to apply Flyway migrations before AgentTrace; "
            "startup never creates or alters shared tables."
        )
    logger.info("Validated the migrated AgentTrace database schema.")
