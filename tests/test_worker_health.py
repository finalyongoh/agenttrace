from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest

from agenttrace.config import Settings


def test_mark_ready_atomically_replaces_pid_file(tmp_path, monkeypatch):
    from agenttrace.app import worker_health

    marker = tmp_path / "worker.ready"
    marker.write_text("old-marker")
    monkeypatch.setenv("AGENTTRACE_WORKER_READY_FILE", str(marker))
    replace = os.replace
    replacements = []

    def observe_replace(source, destination):
        assert marker.read_text() == "old-marker"
        assert Path(source).parent == marker.parent
        assert Path(source).read_text() == f"{os.getpid()}\n"
        replacements.append(destination)
        replace(source, destination)

    monkeypatch.setattr(worker_health.os, "replace", observe_replace)
    worker_health.mark_ready()
    assert marker.read_text() == f"{os.getpid()}\n"
    assert replacements == [marker]
    assert list(tmp_path.iterdir()) == [marker]


def test_clear_ready_is_idempotent(tmp_path, monkeypatch):
    from agenttrace.app import worker_health

    marker = tmp_path / "worker.ready"
    monkeypatch.setenv("AGENTTRACE_WORKER_READY_FILE", str(marker))
    worker_health.mark_ready()
    worker_health.clear_ready()
    worker_health.clear_ready()
    assert not marker.exists()


@pytest.mark.parametrize("contents", ["", "0", "-1", "not-a-pid", "12\n34", "9" * 100])
def test_malformed_marker_is_not_ready_without_connecting_to_database(
    tmp_path, monkeypatch, contents
):
    from agenttrace.app import worker_health

    marker = tmp_path / "worker.ready"
    marker.write_text(contents)
    monkeypatch.setenv("AGENTTRACE_WORKER_READY_FILE", str(marker))
    assert worker_health.main() == 1


def test_missing_marker_is_not_ready_without_connecting_to_database(tmp_path, monkeypatch):
    from agenttrace.app import worker_health

    monkeypatch.setenv("AGENTTRACE_WORKER_READY_FILE", str(tmp_path / "missing"))
    assert worker_health.main() == 1


def test_stale_pid_is_not_ready_without_connecting_to_database(tmp_path, monkeypatch):
    from agenttrace.app import worker_health

    marker = tmp_path / "worker.ready"
    marker.write_text("12345\n")
    monkeypatch.setenv("AGENTTRACE_WORKER_READY_FILE", str(marker))

    def process_gone(pid, signal):
        assert (pid, signal) == (12345, 0)
        raise ProcessLookupError

    monkeypatch.setattr(worker_health.os, "kill", process_gone)
    assert worker_health.main() == 1


def test_live_pid_checks_database_read_only_without_expiring_busy_worker(tmp_path, monkeypatch):
    from agenttrace.app import worker_health

    marker = tmp_path / "worker.ready"
    monkeypatch.setenv("AGENTTRACE_WORKER_READY_FILE", str(marker))
    worker_health.mark_ready()
    os.utime(marker, (1, 1))
    calls = []

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, query):
            assert query == "SELECT 1"

        def fetchone(self):
            return (1,)

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def cursor(self):
            return Cursor()

    def connect(url, **kwargs):
        calls.append((url, kwargs))
        return Connection()

    monkeypatch.setattr(worker_health.psycopg, "connect", connect)
    assert worker_health.main() == 0
    assert len(calls) == 1
    assert calls[0][1]["options"] == "-c default_transaction_read_only=on"
    assert calls[0][1]["connect_timeout"] == 3


def test_database_failure_is_not_ready_and_does_not_expose_credentials(
    tmp_path, monkeypatch, capsys
):
    from agenttrace.app import worker_health

    monkeypatch.setenv("AGENTTRACE_WORKER_READY_FILE", str(tmp_path / "worker.ready"))
    worker_health.mark_ready()
    database_url = "postgresql://unit:private-unit-password@localhost/test"
    monkeypatch.setattr(worker_health, "get_settings", lambda: Settings(database_url=database_url))

    def fail_connection(*args, **kwargs):
        raise psycopg.OperationalError(database_url)

    monkeypatch.setattr(worker_health.psycopg, "connect", fail_connection)
    assert worker_health.main() == 1
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


def test_failed_atomic_replace_preserves_old_marker_and_removes_temporary_file(
    tmp_path, monkeypatch
):
    from agenttrace.app import worker_health

    marker = tmp_path / "worker.ready"
    marker.write_text("old-marker")
    monkeypatch.setenv("AGENTTRACE_WORKER_READY_FILE", str(marker))

    def fail_replace(*args):
        raise OSError("replace failed")

    monkeypatch.setattr(worker_health.os, "replace", fail_replace)
    with pytest.raises(OSError, match="replace failed"):
        worker_health.mark_ready()
    assert marker.read_text() == "old-marker"
    assert list(tmp_path.iterdir()) == [marker]


def test_default_marker_path_is_created_in_worker_working_directory(tmp_path, monkeypatch):
    from agenttrace.app import worker_health

    monkeypatch.delenv("AGENTTRACE_WORKER_READY_FILE", raising=False)
    monkeypatch.chdir(tmp_path)
    worker_health.mark_ready()
    assert (tmp_path / "tmp" / "worker.ready").read_text() == f"{os.getpid()}\n"
    worker_health.clear_ready()


def test_health_module_exits_one_silently_until_worker_is_marked_ready(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "agenttrace.app.worker_health"],
        env={"AGENTTRACE_WORKER_READY_FILE": str(tmp_path / "missing")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert result.stdout == result.stderr == ""
