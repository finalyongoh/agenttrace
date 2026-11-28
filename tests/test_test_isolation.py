from __future__ import annotations

import os
import socket
import subprocess
import sys

import psycopg
import pytest
from pytest_socket import SocketBlockedError

from agenttrace.config import get_settings


def test_local_dotenv_cannot_supply_live_credentials(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(
        "AGENTTRACE_OPENAI_API_KEY=sentinel-not-a-real-key\n"
        "DATABASE_URL=postgresql://development.invalid/live\n"
    )
    monkeypatch.chdir(tmp_path)

    settings = get_settings()
    has_api_key = bool(settings.openai_api_key)

    assert not has_api_key
    assert "development.invalid" not in settings.database_url


def test_unit_tests_block_network_sockets():
    with pytest.warns(UserWarning, match="A test tried to use socket.socket"):
        with pytest.raises(SocketBlockedError):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM):
                pass


def test_unit_tests_block_postgres_connections():
    with pytest.raises(pytest.fail.Exception, match="PostgreSQL connections are disabled"):
        psycopg.connect("postgresql://unit_test@127.0.0.1:1/unit_test", connect_timeout=1)


def test_parent_langchain_aliases_cannot_enable_tracing_or_supply_cached_credentials():
    script = """
from types import SimpleNamespace
import runpy
import pytest
from langsmith import utils

utils.get_env_var.cache_clear()
assert utils.tracing_is_enabled()
assert utils.get_env_var("API_KEY") == "unit-test-alias-sentinel"
hooks = runpy.run_path("tests/conftest.py")
config = SimpleNamespace(stash=pytest.Stash())
hooks["pytest_configure"](config)
try:
    tracing_enabled = bool(utils.tracing_is_enabled())
    has_api_key = bool(utils.get_env_var("API_KEY"))
    assert not tracing_enabled
    assert not has_api_key
finally:
    hooks["pytest_unconfigure"](config)
"""
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("LANGCHAIN_", "LANGSMITH_"))
    }
    env.update(
        LANGCHAIN_TRACING_V2="true",
        LANGCHAIN_API_KEY="unit-test-alias-sentinel",
    )

    result = subprocess.run(
        [sys.executable, "-c", script], env=env, capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout + result.stderr
