from __future__ import annotations

from typing import Any

import pytest

from agenttrace.services.database import init_database


@pytest.fixture
def catalog() -> dict[str, list[dict[str, Any]]]:
    # Independently enumerated runtime SQL columns, rather than importing validator constants.
    columns = {
        "repositories": "id github_id full_name owner name stars forks watchers open_issues archived fork agent_score is_agent_related created_at updated_at",
        "repository_snapshots": "snapshot_id repository_id commit_sha captured_at",
        "analysis_jobs": "job_id analysis_id repository_id snapshot_id analysis_version request_payload status error_message created_at updated_at started_at heartbeat_at",
        "agenttrace_repository_analyses": "analysis_id repository_id snapshot_id analysis_version status agent_type result_json model_name prompt_version analysis_completed_at created_at updated_at",
        "content_indices": "index_id snapshot_id chunking_version embedding_model embedding_dimension index_version status error_message created_at updated_at",
        "analysis_reports": "report_id analysis_id lang title body_markdown created_at updated_at",
        "source_chunks": "chunk_id snapshot_id file_path content start_line end_line symbol content_hash chunk_type embedding created_at",
    }
    rows = [
        {"table_name": table, "column_name": column, "column_type": "text"}
        for table, names in columns.items()
        for column in names.split()
    ]
    for row in rows:
        if row["column_name"] == "embedding":
            row["column_type"] = "vector(1536)"
        elif row["column_name"] in {"result_json", "request_payload"}:
            row["column_type"] = "jsonb"
        elif row["column_name"] == "content_hash":
            row["column_type"] = "character varying(120)"
    unique_keys = [
        ("repositories", ["id"]),
        ("repository_snapshots", ["snapshot_id"]),
        ("analysis_jobs", ["job_id"]),
        ("agenttrace_repository_analyses", ["repository_id", "snapshot_id", "analysis_version"]),
        ("analysis_reports", ["analysis_id", "lang"]),
        (
            "content_indices",
            [
                "snapshot_id",
                "chunking_version",
                "embedding_model",
                "embedding_dimension",
                "index_version",
            ],
        ),
        ("source_chunks", ["chunk_id"]),
    ]
    return {
        "extensions": [{"extname": "vector"}],
        "columns": rows,
        "unique_keys": [
            {"table_name": table, "columns": columns} for table, columns in unique_keys
        ],
    }


@pytest.fixture
def install_catalog(monkeypatch):
    def install(catalog):
        class CatalogConnection:
            def __init__(self, database_url):
                pass

            def execute(self, sql, params=None):
                assert sql.lstrip().upper().startswith("SELECT"), "startup attempted schema DDL"
                if "pg_extension" in sql:
                    return catalog["extensions"]
                if "pg_index" in sql:
                    return catalog["unique_keys"]
                return catalog["columns"]

        monkeypatch.setattr("agenttrace.services.database.PsycopgSqlConnection", CatalogConnection)

    return install


def test_startup_accepts_complete_schema_using_read_only_queries(catalog, install_catalog):
    install_catalog(catalog)
    init_database("postgresql://unused")


@pytest.mark.parametrize(
    ("table", "column"),
    [("analysis_jobs", "heartbeat_at"), ("source_chunks", "content"), ("repositories", "id")],
)
def test_startup_reports_missing_runtime_column(catalog, install_catalog, table, column):
    catalog["columns"] = [
        row
        for row in catalog["columns"]
        if (row["table_name"], row["column_name"]) != (table, column)
    ]
    install_catalog(catalog)
    with pytest.raises(RuntimeError, match=f"{table}.*{column}") as exc:
        init_database("postgresql://unused")
    assert "Flyway" in str(exc.value)


def test_startup_requires_pgvector_extension(catalog, install_catalog):
    catalog["extensions"] = []
    install_catalog(catalog)
    with pytest.raises(RuntimeError, match="vector extension"):
        init_database("postgresql://unused")


@pytest.mark.parametrize(
    ("table", "column", "column_type", "message"),
    [
        ("source_chunks", "embedding", "vector(768)", r"source_chunks.embedding.*vector\(1536\)"),
        ("agenttrace_repository_analyses", "result_json", "json", "result_json.*jsonb"),
        ("source_chunks", "content_hash", "character varying(64)", "content_hash.*120"),
    ],
)
def test_startup_rejects_incompatible_storage_type(
    catalog, install_catalog, table, column, column_type, message
):
    for row in catalog["columns"]:
        if (row["table_name"], row["column_name"]) == (table, column):
            row["column_type"] = column_type
    install_catalog(catalog)
    with pytest.raises(RuntimeError, match=message):
        init_database("postgresql://unused")


def test_startup_requires_report_upsert_unique_key(catalog, install_catalog):
    catalog["unique_keys"] = [
        row for row in catalog["unique_keys"] if row["table_name"] != "analysis_reports"
    ]
    install_catalog(catalog)
    with pytest.raises(RuntimeError, match="analysis_reports.*analysis_id.*lang"):
        init_database("postgresql://unused")
