"""Real PostgreSQL/pgvector contracts; no application startup or LLM calls."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

from psycopg.conninfo import make_conninfo

from agenttrace.services.analysis_jobs import PostgresAnalysisJobStore
from agenttrace.services.content_indices import (
    PostgresAnalysisPersistenceStore,
    PostgresContentIndexStore,
)
from agenttrace.services.database import PsycopgSqlConnection, init_database


def seed_snapshot(database: PsycopgSqlConnection) -> tuple[str, str]:
    repository_id, snapshot_id = str(uuid.uuid4()), str(uuid.uuid4())
    database.execute("INSERT INTO repositories (id) VALUES (%(id)s)", {"id": repository_id})
    database.execute(
        "INSERT INTO repository_snapshots (snapshot_id, repository_id, commit_sha) "
        "VALUES (%(snapshot_id)s, %(repository_id)s, '0123456789abcdef')",
        {"snapshot_id": snapshot_id, "repository_id": repository_id},
    )
    return repository_id, snapshot_id


def test_job_claims_are_exclusive_across_connections(database: PsycopgSqlConnection) -> None:
    repository_id, snapshot_id = seed_snapshot(database)
    store = PostgresAnalysisJobStore(database)
    first = store.request_analysis(
        repository_id=repository_id, snapshot_id=snapshot_id, analysis_version="integration-v1"
    )
    duplicate = store.request_analysis(
        repository_id=repository_id, snapshot_id=snapshot_id, analysis_version="integration-v1"
    )
    assert duplicate.job_id == first.job_id
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda _: store.claim_next_job(), range(2)))
    claimed = [claim for claim in claims if claim is not None]
    assert len(claimed) == 1
    assert str(claimed[0]["job_id"]) == first.job_id
    assert claimed[0]["status"] == "RUNNING"
    assert store.refresh_heartbeat(str(first.job_id)) is not None
    failed = store.fail_job(job_id=str(first.job_id), error_message="integration failure")
    assert failed is not None and failed["status"] == "FAILED"


def test_content_chunks_and_pgvector_round_trip(database: PsycopgSqlConnection) -> None:
    _, snapshot_id = seed_snapshot(database)
    store = PostgresContentIndexStore(database)
    first = store.request_index(
        snapshot_id=snapshot_id,
        chunking_version="v1",
        embedding_model="test",
        embedding_dimension=1536,
        index_version="v1",
    )
    duplicate = store.request_index(
        snapshot_id=snapshot_id,
        chunking_version="v1",
        embedding_model="test",
        embedding_dimension=1536,
        index_version="v1",
    )
    assert first is not None and duplicate is not None
    assert first["index_id"] == duplicate["index_id"]
    claimed = store.claim_next_build()
    assert claimed is not None and claimed["status"] == "BUILDING"
    chunks = [
        {
            "chunk_id": "chunk-1",
            "file_path": "src/main.py",
            "content": "original",
            "start_line": 1,
            "end_line": 1,
            "symbol": "main",
            "content_hash": "a" * 100,
            "chunk_type": "code",
        }
    ]
    store.upsert_chunks(snapshot_id, chunks)
    chunks[0]["content"] = "updated"
    store.upsert_chunks(snapshot_id, chunks)
    database.execute(
        "UPDATE source_chunks SET embedding = %(embedding)s::vector WHERE chunk_id = 'chunk-1'",
        {"embedding": "[" + ",".join(["0"] * 1536) + "]"},
    )
    rows = database.execute(
        "SELECT content, vector_dims(embedding) AS dimensions FROM source_chunks"
    )
    assert rows == [{"content": "updated", "dimensions": 1536}]


def test_analysis_report_persists_and_reuses_completed_analysis(
    database: PsycopgSqlConnection,
) -> None:
    repository_id, snapshot_id = seed_snapshot(database)
    analysis_id = str(uuid.uuid4())
    persistence = PostgresAnalysisPersistenceStore(database)
    analysis = dict(
        analysis_id=analysis_id,
        repository_id=repository_id,
        snapshot_id=snapshot_id,
        analysis_version="integration-v1",
        status="completed",
        agent_type="Unknown",
        result_json={"summary": "integration"},
        model_name=None,
        prompt_version=None,
    )
    report = dict(analysis_id=analysis_id, lang="ko", title="Integration", body_markdown="# 원본")
    persistence.persist_analysis(analysis=analysis, report=report)
    report["body_markdown"] = "# Updated 결과"
    persistence.persist_analysis(analysis=analysis, report=report)
    store = PostgresAnalysisJobStore(database)
    cached = store.request_analysis(
        repository_id=repository_id, snapshot_id=snapshot_id, analysis_version="integration-v1"
    )
    assert cached.is_cached and cached.analysis_id == analysis_id
    stored = store.get_report(repository_id=repository_id, analysis_id=analysis_id, lang="ko")
    assert stored is not None and stored["bodyMarkdown"] == "# Updated 결과"


def test_schema_validation_succeeds_for_read_only_role(
    database: PsycopgSqlConnection, postgres_url: str
) -> None:
    database.execute("CREATE ROLE integration_reader LOGIN PASSWORD 'integration_reader'")
    database.execute("ALTER ROLE integration_reader SET default_transaction_read_only = on")
    try:
        init_database(
            make_conninfo(postgres_url, user="integration_reader", password="integration_reader")
        )
    finally:
        database.execute("DROP ROLE integration_reader")


def test_postgres_api_trigger_leaves_single_job_for_worker(
    database: PsycopgSqlConnection, monkeypatch
) -> None:
    from fastapi import BackgroundTasks
    from fastapi.testclient import TestClient

    from agenttrace.app.main import create_app

    repository_id, snapshot_id = seed_snapshot(database)
    monkeypatch.setattr(
        "agenttrace.api.analysis.analysis_job_store", PostgresAnalysisJobStore(database)
    )
    scheduled = []
    monkeypatch.setattr(
        BackgroundTasks, "add_task", lambda self, *args, **kwargs: scheduled.append(args)
    )
    client = TestClient(create_app())
    payload = {
        "snapshotId": snapshot_id,
        "commitSha": "0123456789abcdef",
        "githubUrl": "https://github.com/test/repo",
    }
    first = client.post(f"/api/v1/repositories/{repository_id}/analysis", json=payload)
    duplicate = client.post(f"/api/v1/repositories/{repository_id}/analysis", json=payload)
    assert first.status_code == duplicate.status_code == 202
    assert first.json()["jobId"] == duplicate.json()["jobId"]
    assert first.json()["status"] == "queued"
    assert set(first.json()) == {"jobId", "analysisId", "status", "isCached", "requestedAt"}
    assert database.execute("SELECT status FROM analysis_jobs") == [{"status": "QUEUED"}]
    assert scheduled == []
