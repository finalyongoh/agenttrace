from __future__ import annotations

import socket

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
