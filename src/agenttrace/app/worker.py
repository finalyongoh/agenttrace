from __future__ import annotations

import asyncio
import shutil
import signal
import time
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx

from agenttrace.agents.analysis.graph import build_graph
from agenttrace.api.analysis import AnalysisRequest, _compat_result_json, _failure_payload
from agenttrace.app.worker_health import clear_ready, mark_ready
from agenttrace.config import get_settings
from agenttrace.logging_config import get_logger, setup_logging
from agenttrace.services.analysis_jobs import DurableAnalysisWorker, PostgresAnalysisJobStore
from agenttrace.services.database import PsycopgSqlConnection, init_database

logger = get_logger(__name__)


async def run_analysis_pipeline(job: dict[str, Any]) -> dict[str, Any]:
    _t = time.perf_counter()
    run_id = str(UUID(str(job["job_id"])))
    analysis_id = str(job["analysis_id"]) if job.get("analysis_id") else run_id
    repo_id = str(job.get("repository_id", ""))
    log = logger.bind(run_id=run_id, analysis_id=analysis_id, repository_id=repo_id)
    log.info("잡 처리 시작")
    local_repo_dir = Path("tmp/agenttrace") / run_id
    settings = get_settings()
    request = AnalysisRequest(analysis_id=UUID(analysis_id))

    try:
        conn = PsycopgSqlConnection(settings.database_url)

        # New jobs retain accepted request inputs; older queue rows fall back to
        # their canonical repository/snapshot records.
        raw_request = job.get("request_payload")
        saved_request = raw_request if isinstance(raw_request, dict) else {}
        github_url = saved_request.get("github_url")
        commit_sha = saved_request.get("commit_sha")
        if not github_url:
            rows = conn.execute(
                "SELECT full_name FROM repositories WHERE id = %(repository_id)s",
                {"repository_id": job["repository_id"]},
            )
            full_name = rows[0].get("full_name") if rows else None
            if not full_name or "/" not in full_name:
                raise ValueError(
                    "Queued analysis has no persisted repository URL or canonical repository"
                )
            github_url = f"https://github.com/{full_name}"
        if not commit_sha:
            rows = conn.execute(
                "SELECT commit_sha FROM repository_snapshots WHERE snapshot_id = %(snapshot_id)s",
                {"snapshot_id": job["snapshot_id"]},
            )
            commit_sha = rows[0].get("commit_sha") if rows else None
        request = AnalysisRequest(
            analysis_id=UUID(analysis_id),
            repository_id=job["repository_id"],
            snapshot_id=job["snapshot_id"],
            commit_sha=commit_sha,
            github_url=github_url,
            source_files=saved_request.get("source_files", []),
        )
        input_req = await request.to_input_request()
        full_name = input_req.repository.full_name
        parts = full_name.split("/")
        if len(parts) != 2 or not all(parts):
            raise ValueError("Repository identity must contain owner/name")
        import hashlib

        github_id = int(hashlib.md5(repo_id.encode()).hexdigest()[:15], 16)
        conn.execute(
            """
            INSERT INTO repositories (
                id, github_id, full_name, owner, name, stars, forks, watchers,
                open_issues, archived, fork, agent_score, is_agent_related,
                created_at, updated_at
            ) VALUES (
                %(repo_id)s, %(github_id)s, %(full_name)s, %(owner)s, %(name)s,
                0, 0, 0, 0, false, false, 0, false, now(), now()
            ) ON CONFLICT DO NOTHING
            """,
            {
                "repo_id": repo_id,
                "github_id": github_id,
                "full_name": full_name,
                "owner": parts[0],
                "name": parts[1],
            },
        )
        conn.execute(
            """
            INSERT INTO repository_snapshots (snapshot_id, repository_id, commit_sha, captured_at)
            VALUES (%(snapshot_id)s, %(repo_id)s, %(commit_sha)s, now())
            ON CONFLICT (snapshot_id) DO NOTHING
            """,
            {"snapshot_id": str(job["snapshot_id"]), "repo_id": repo_id, "commit_sha": commit_sha},
        )

        from agenttrace.services.content_indices import PostgresContentIndexStore
        from agenttrace.services.embeddings import (
            PostgresChunkEmbeddingStore,
            build_openai_embedding_service,
        )

        content_index_store = PostgresContentIndexStore(conn)
        embedding_store = PostgresChunkEmbeddingStore(conn)
        embedding_service = build_openai_embedding_service(settings)

        graph = build_graph(
            content_index_store=content_index_store,
            embedding_service=embedding_service,
            embedding_store=embedding_store,
        )

        log.info("Worker executing analysis graph pipeline")
        result = await asyncio.to_thread(
            graph.invoke,
            {
                "run_id": run_id,
                "analysis_request": input_req.model_dump(mode="json"),
                "evidence_signals": [],
                "risk_signals": [],
                "quality_warnings": [],
                "quality_errors": [],
            },
        )

        payload = result.get("callback_payload")
        if not payload:
            raise RuntimeError("Pipeline finished but did not return callback_payload")

        if payload.get("analysis_result") is not None:
            payload["result_json"] = _compat_result_json(payload["analysis_result"], input_req)

        # Persist analysis results to DB
        from agenttrace.services.content_indices import PostgresAnalysisPersistenceStore

        persistence_store = PostgresAnalysisPersistenceStore(conn)

        analysis_data = {
            "analysis_id": analysis_id,
            "repository_id": str(job["repository_id"]),
            "snapshot_id": str(job["snapshot_id"]),
            "analysis_version": job["analysis_version"],
            "status": payload.get("status", "COMPLETED").lower(),
            "agent_type": {
                "MCP_SERVER": "MCP",
                "SKILL": "Skill",
                "EVAL_HARNESS": "Eval",
                "TOOL_USE": "ToolUse",
                "AGENT_FRAMEWORK": "Framework",
                "OTHER": "Other",
                "UNKNOWN": "Unknown",
            }.get(payload.get("result_json", {}).get("agent_type"), "Unknown"),
            "result_json": payload.get("result_json", {}),
            "model_name": settings.analysis_model,
            "prompt_version": "v2",
        }

        report_data = {
            "analysis_id": analysis_id,
            "lang": payload.get("analysis_report", {}).get("lang", "ko"),
            "title": payload.get("analysis_report", {}).get("title", "AgentTrace 기술 분석 보고서"),
            "body_markdown": payload.get("analysis_report", {}).get("body_markdown", ""),
        }

        persisted = persistence_store.persist_analysis(analysis=analysis_data, report=report_data)
        if not persisted["analysis"]:
            raise RuntimeError("Analysis persistence returned no canonical analysis ID")
        analysis_id = str(persisted["analysis"]["analysis_id"])
        payload["analysis_id"] = analysis_id
        response = await asyncio.to_thread(
            httpx.post, settings.agents_callback_url, json=payload, timeout=10.0
        )
        response.raise_for_status()

        duration_ms = int((time.perf_counter() - _t) * 1000)
        log.info("잡 처리 완료", status=payload.get("status", "COMPLETED"), duration_ms=duration_ms)

        return {
            "analysis_id": analysis_id,
            "status": payload.get("status", "COMPLETED"),
        }
    except Exception as exc:
        duration_ms = int((time.perf_counter() - _t) * 1000)
        log.error("잡 처리 실패", error=str(exc), duration_ms=duration_ms, exc_info=True)
        try:
            response = await asyncio.to_thread(
                httpx.post,
                settings.agents_callback_url,
                json=_failure_payload(request, exc),
                timeout=10.0,
            )
            response.raise_for_status()
        except Exception:
            log.warning("Failure callback delivery failed")
        raise
    finally:
        if local_repo_dir.exists():
            shutil.rmtree(local_repo_dir)


def worker_runner(job: dict[str, Any]) -> dict[str, Any]:
    return asyncio.run(run_analysis_pipeline(job))


def main() -> None:
    setup_logging()
    logger.info("Starting AgentTrace Durable Analysis Worker...")
    clear_ready()
    previous = signal.getsignal(signal.SIGTERM)

    def stop(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    try:
        settings = get_settings()
        init_database(settings.database_url)
        conn = PsycopgSqlConnection(settings.database_url)
        store = PostgresAnalysisJobStore(conn)
        worker = DurableAnalysisWorker(store, runner=worker_runner, on_poll=mark_ready)

        try:
            stale_jobs = store.fail_stale_running_jobs()
            if stale_jobs:
                logger.info("Stale running jobs cleaned up: %d jobs affected.", len(stale_jobs))
        except Exception:
            logger.warning("Stale job cleanup failed; readiness waits for a successful queue poll")

        logger.info("Worker daemon loop active. Awaiting jobs...")
        while True:
            try:
                result = worker.run_once()
                if result["status"] != "idle":
                    logger.info("Processed task status: %s", result["status"])
                    continue
            except Exception:
                clear_ready()
                logger.error("Worker queue polling failed", exc_info=True)
            time.sleep(5)
    finally:
        clear_ready()
        signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    main()
