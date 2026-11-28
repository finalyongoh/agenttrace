"""Exercise the actual worker, PostgreSQL persistence and callbacks together."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import pytest

from agenttrace.app import worker
from agenttrace.config import get_settings
from agenttrace.services.analysis_jobs import DurableAnalysisWorker, PostgresAnalysisJobStore
from agenttrace.services.content_indices import PostgresAnalysisPersistenceStore
from agenttrace.services.database import PsycopgSqlConnection


@pytest.fixture
def worker_boundaries(postgres_url: str, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    monkeypatch.setenv("AGENTTRACE_EXTERNAL_INGEST_ENABLED", "true")
    get_settings.cache_clear()
    callbacks: list[dict[str, Any]] = []
    inputs: list[dict[str, Any]] = []

    def ingest(full_name):
        return {
            "repository": {"full_name": full_name},
            "readme": "Offline worker fixture",
            "file_tree": ["README.md"],
        }

    class GraphBoundary:
        def invoke(self, state):
            inputs.append(state["analysis_request"])
            directory = Path("tmp/agenttrace") / state["run_id"]
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "temporary.txt").write_text("must be removed")
            return {
                "callback_payload": {
                    "status": "COMPLETED",
                    "result_json": {"agent_type": "AGENT_FRAMEWORK"},
                    "analysis_report": {
                        "lang": "ko",
                        "title": "Worker integration",
                        "body_markdown": "# 저장 확인",
                    },
                }
            }

    def callback(url, *, json, timeout):
        callbacks.append(json)
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr("agenttrace.api.analysis.fetch_repo_digest", ingest)
    monkeypatch.setattr(worker, "build_graph", lambda **kwargs: GraphBoundary())
    monkeypatch.setattr(httpx, "post", callback)
    yield callbacks, inputs
    get_settings.cache_clear()


def queue_job(database: PsycopgSqlConnection) -> tuple[PostgresAnalysisJobStore, str, str, str]:
    repository_id, snapshot_id = str(uuid4()), str(uuid4())
    database.execute(
        "INSERT INTO repositories (id, full_name) VALUES (%(id)s, 'acme/runtime')",
        {"id": repository_id},
    )
    database.execute(
        "INSERT INTO repository_snapshots (snapshot_id, repository_id, commit_sha) VALUES (%(snapshot)s, %(repo)s, 'committed-sha')",
        {"snapshot": snapshot_id, "repo": repository_id},
    )
    store = PostgresAnalysisJobStore(database)
    requested = store.request_analysis(
        repository_id=repository_id, snapshot_id=snapshot_id, analysis_version="worker-v1"
    )
    assert requested.job_id is not None
    return store, requested.job_id, repository_id, snapshot_id


def test_real_worker_persists_report_completes_job_and_cleans_temporary_files(
    database, worker_boundaries
):
    callbacks, _ = worker_boundaries
    store, job_id, repository_id, _ = queue_job(database)
    outcome = DurableAnalysisWorker(store, worker.worker_runner).run_once()
    assert outcome["status"] == "completed", outcome
    status = store.get_status(repository_id=repository_id, job_id=job_id)
    assert status is not None and status["status"] == "completed"
    report = store.get_report(
        repository_id=repository_id, analysis_id=status["analysisId"], lang="ko"
    )
    assert report is not None and report["bodyMarkdown"] == "# 저장 확인"
    assert callbacks[-1]["analysis_id"] == status["analysisId"]
    assert callbacks[-1]["status"] == "COMPLETED"
    assert not (Path("tmp/agenttrace") / job_id).exists()


def test_worker_uses_database_analysis_id_when_upsert_reuses_a_result(database, worker_boundaries):
    callbacks, _ = worker_boundaries
    store, job_id, repository_id, snapshot_id = queue_job(database)
    retained_id = str(uuid4())
    PostgresAnalysisPersistenceStore(database).persist_analysis(
        analysis={
            "analysis_id": retained_id,
            "repository_id": repository_id,
            "snapshot_id": snapshot_id,
            "analysis_version": "worker-v1",
            "status": "completed",
            "agent_type": "Unknown",
            "result_json": {},
            "model_name": None,
            "prompt_version": None,
        },
        report={"analysis_id": retained_id, "lang": "ko", "title": "old", "body_markdown": "old"},
    )
    outcome = DurableAnalysisWorker(store, worker.worker_runner).run_once()
    assert outcome["status"] == "completed", outcome
    assert outcome["result"]["analysis_id"] == retained_id
    status = store.get_status(repository_id=repository_id, job_id=job_id)
    assert status is not None and status["analysisId"] == retained_id
    assert callbacks[-1]["analysis_id"] == retained_id


def test_trigger_preserves_supplied_commit_url_and_files_for_the_real_worker(
    database, worker_boundaries, monkeypatch
):
    from fastapi.testclient import TestClient

    from agenttrace.app.main import create_app

    _, inputs = worker_boundaries
    store, _, repository_id, snapshot_id = queue_job(database)
    database.execute("DELETE FROM analysis_jobs")
    monkeypatch.setattr("agenttrace.api.analysis.analysis_job_store", store)
    response = TestClient(create_app()).post(
        f"/api/v1/repositories/{repository_id}/analysis",
        json={
            "snapshotId": snapshot_id,
            "commitSha": "submitted-immutable-sha",
            "githubUrl": "https://github.com/request/selected",
            "sourceFiles": [{"path": "README.md", "content": "Supplied local input"}],
        },
    )
    assert response.status_code == 202
    result = DurableAnalysisWorker(store, worker.worker_runner).run_once()
    assert result["status"] == "completed", result
    assert inputs[-1]["snapshot"]["commit_sha"] == "submitted-immutable-sha"
    assert inputs[-1]["repository"]["github_url"] == "https://github.com/request/selected"
    assert inputs[-1]["source_files"][0]["content"] == "Supplied local input"


def test_parallel_requests_create_only_one_runnable_job(database):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    store, _, repository_id, snapshot_id = queue_job(database)
    database.execute("DELETE FROM analysis_jobs")
    database.execute(
        "CREATE FUNCTION slow_queue_insert() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN PERFORM pg_sleep(0.2); RETURN NEW; END $$"
    )
    database.execute(
        "CREATE TRIGGER slow_queue_insert BEFORE INSERT ON analysis_jobs FOR EACH ROW EXECUTE FUNCTION slow_queue_insert()"
    )
    barrier = Barrier(2)

    def submit(_):
        barrier.wait(timeout=5)
        return store.request_analysis(
            repository_id=repository_id, snapshot_id=snapshot_id, analysis_version="concurrent-v1"
        )

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            requests = list(pool.map(submit, range(2)))
        assert requests[0].job_id == requests[1].job_id
        assert database.execute("SELECT count(*) AS count FROM analysis_jobs")[0]["count"] == 1
    finally:
        database.execute("DROP TRIGGER slow_queue_insert ON analysis_jobs")
        database.execute("DROP FUNCTION slow_queue_insert()")


def test_failed_graph_notifies_backend_marks_job_failed_and_cleans_files(
    database, worker_boundaries, monkeypatch
):
    callbacks, _ = worker_boundaries
    store, job_id, repository_id, _ = queue_job(database)

    class FailedGraph:
        def invoke(self, state):
            directory = Path("tmp/agenttrace") / state["run_id"]
            directory.mkdir(parents=True)
            (directory / "partial.txt").write_text("incomplete")
            raise RuntimeError("controlled pipeline failure")

    monkeypatch.setattr(worker, "build_graph", lambda **kwargs: FailedGraph())
    result = DurableAnalysisWorker(store, worker.worker_runner).run_once()
    assert result["status"] == "failed", result
    status = store.get_status(repository_id=repository_id, job_id=job_id)
    assert status is not None and status["status"] == "failed"
    assert callbacks[-1]["status"] == "FAILED"
    assert "controlled pipeline failure" in str(callbacks[-1])
    assert not (Path("tmp/agenttrace") / job_id).exists()
