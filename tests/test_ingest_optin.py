from __future__ import annotations

import asyncio
from uuid import uuid4

from agenttrace.api.analysis import AnalysisRequest
from agenttrace.config import get_settings


def test_disabled_external_ingest_keeps_supplied_local_inputs_without_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("external collector called while disabled")

    monkeypatch.setattr("agenttrace.api.analysis.fetch_repo_digest", forbidden)
    request = AnalysisRequest(
        analysis_id=uuid4(),
        github_url="https://github.com/acme/private-input",
        commit_sha="submitted-sha",
        source_files=[{"path": "README.md", "content": "Local only"}],
    )
    result = asyncio.run(request.to_input_request())
    assert result.repository.full_name == "acme/private-input"
    assert result.snapshot is not None and result.snapshot.commit_sha == "submitted-sha"
    assert result.source_files[0].content == "Local only"
    assert result.readme_text == "Local only"
    assert result.file_tree == ["README.md"]
    assert not result.external_ingest.enabled


def test_disabled_external_ingest_allows_metadata_only_limited_analysis(monkeypatch):
    monkeypatch.setattr(
        "agenttrace.api.analysis.fetch_repo_digest",
        lambda *args: (_ for _ in ()).throw(AssertionError("unexpected network")),
    )
    result = asyncio.run(
        AnalysisRequest(
            analysis_id=uuid4(), github_url="https://github.com/acme/metadata"
        ).to_input_request()
    )
    assert result.repository.full_name == "acme/metadata"
    assert result.source_files == [] and result.readme_text is None


def test_enabled_external_ingest_can_fetch_missing_inputs(monkeypatch):
    monkeypatch.setenv("AGENTTRACE_EXTERNAL_INGEST_ENABLED", "true")
    get_settings.cache_clear()
    collected = []

    def collect(full_name):
        collected.append(full_name)
        return {
            "repository": {"full_name": full_name},
            "readme": "Collected",
            "file_tree": ["README.md"],
        }

    monkeypatch.setattr("agenttrace.api.analysis.fetch_repo_digest", collect)
    result = asyncio.run(
        AnalysisRequest(
            analysis_id=uuid4(), github_url="https://github.com/acme/public"
        ).to_input_request()
    )
    assert collected == ["acme/public"]
    assert result.readme_text == "Collected" and result.external_ingest.enabled
