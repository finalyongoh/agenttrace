"""Explicit opt-in database tests. Never use a database supplied by the environment."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from testcontainers.community.postgres import PostgresContainer

from agenttrace import config as app_config
from agenttrace.services.database import PsycopgSqlConnection, init_database
from integration_tests.legacy_schema import initialize_legacy_test_schema

_PATCH = pytest.StashKey[pytest.MonkeyPatch]()


def pytest_configure(config: pytest.Config) -> None:
    patch = pytest.MonkeyPatch()
    config.stash[_PATCH] = patch
    for name in tuple(os.environ):
        if name.startswith(("AGENTTRACE_", "OPENAI_", "LANGSMITH_", "LANGCHAIN_")) or name in {
            "DATABASE_URL",
            "GITHUB_TOKEN",
            "AGENTS_CALLBACK_URL",
        }:
            patch.delenv(name, raising=False)
    patch.setenv("LANGSMITH_TRACING", "false")
    patch.setattr(app_config, "_load_dotenv", lambda path: {})
    app_config.get_settings.cache_clear()


def pytest_unconfigure(config: pytest.Config) -> None:
    patch = config.stash.get(_PATCH, None)
    if patch is not None:
        patch.undo()
    app_config.get_settings.cache_clear()


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    # The URL always originates from this ephemeral container, never get_settings().
    with PostgresContainer(
        "pgvector/pgvector:0.8.1-pg16",
        username="integration",
        password="integration",
        dbname="integration",
        driver=None,
    ) as postgres:
        url = postgres.get_connection_url()
        initialize_legacy_test_schema(url)
        init_database(url)
        yield url


@pytest.fixture
def database(postgres_url: str) -> PsycopgSqlConnection:
    connection = PsycopgSqlConnection(postgres_url)
    connection.execute("TRUNCATE repositories, analysis_jobs CASCADE")
    return connection
