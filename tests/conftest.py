from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Protocol, cast

import psycopg
import pytest
from langsmith.utils import get_env_var

from agenttrace import config as app_config
from agenttrace.config import get_settings

_RUNTIME_PATCH = pytest.StashKey[pytest.MonkeyPatch]()
_LOAD_DOTENV = app_config._load_dotenv


class _ClearableCache(Protocol):
    def cache_clear(self) -> None: ...


def clear_langsmith_environment_cache() -> None:
    cast(_ClearableCache, get_env_var).cache_clear()


def pytest_configure(config: pytest.Config) -> None:
    patch = pytest.MonkeyPatch()
    config.stash[_RUNTIME_PATCH] = patch
    for name in tuple(os.environ):
        if name.startswith(("AGENTTRACE_", "OPENAI_", "LANGSMITH_", "LANGCHAIN_")) or name in {
            "DATABASE_URL",
            "GITHUB_TOKEN",
            "AGENTS_CALLBACK_URL",
        }:
            patch.delenv(name, raising=False)
    patch.setenv("DATABASE_URL", "postgresql://unit_test@127.0.0.1:1/unit_test")
    patch.setenv("LANGSMITH_TRACING", "false")
    patch.setattr(app_config, "_load_dotenv", lambda path: {})
    clear_langsmith_environment_cache()
    get_settings.cache_clear()


def pytest_unconfigure(config: pytest.Config) -> None:
    patch = config.stash.get(_RUNTIME_PATCH, None)
    if patch is not None:
        patch.undo()
    clear_langsmith_environment_cache()
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def block_live_postgres(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail(
            "PostgreSQL connections are disabled in unit tests; use a SQL double.", pytrace=False
        )

    monkeypatch.setattr(psycopg, "connect", blocked)
    monkeypatch.setattr(psycopg.Connection, "connect", blocked)
    monkeypatch.setattr(psycopg.AsyncConnection, "connect", blocked)


@pytest.fixture
def allow_test_dotenv(monkeypatch, tmp_path):
    def load(path):
        return _LOAD_DOTENV(path) if path.resolve().is_relative_to(tmp_path) else {}

    monkeypatch.setattr(app_config, "_load_dotenv", load)


@pytest.fixture
def offline_github(monkeypatch):
    def unavailable(*args, **kwargs):
        raise RuntimeError("GitHub collection is unavailable in this unit-test scenario.")

    monkeypatch.setattr(
        "agenttrace.agents.analysis.github_provider.GitHubInputProvider.load_tree_metadata",
        unavailable,
    )


@pytest.fixture(autouse=True)
def clear_settings_cache(monkeypatch) -> Iterator[None]:
    for name in tuple(os.environ):
        if name.startswith(("AGENTTRACE_", "OPENAI_", "LANGSMITH_", "LANGCHAIN_")) or name in {
            "DATABASE_URL",
            "GITHUB_TOKEN",
            "AGENTS_CALLBACK_URL",
        }:
            monkeypatch.delenv(name, raising=False)
    for name in (
        "OPENAI_API_KEY",
        "AGENTTRACE_OPENAI_API_KEY",
        "GITHUB_TOKEN",
        "LANGSMITH_API_KEY",
    ):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unit_test@127.0.0.1:1/unit_test")
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    clear_langsmith_environment_cache()
    get_settings.cache_clear()
    yield
    clear_langsmith_environment_cache()
    get_settings.cache_clear()
