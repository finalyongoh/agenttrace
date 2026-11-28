"""Worker readiness marker and silent, read-only health probe."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import psycopg

from agenttrace.config import get_settings


def _ready_file() -> Path:
    return Path(os.environ.get("AGENTTRACE_WORKER_READY_FILE", "tmp/worker.ready"))


def mark_ready() -> None:
    """Atomically publish this worker's PID after a successful queue poll."""
    marker = _ready_file()
    marker.parent.mkdir(parents=True, exist_ok=True)
    temporary = tempfile.NamedTemporaryFile(
        mode="w", encoding="ascii", dir=marker.parent, prefix=f".{marker.name}.", delete=False
    )
    temporary_path = Path(temporary.name)
    try:
        with temporary:
            temporary.write(f"{os.getpid()}\n")
        os.replace(temporary_path, marker)
    finally:
        temporary_path.unlink(missing_ok=True)


def clear_ready() -> None:
    """Remove readiness after a poll failure or worker shutdown."""
    _ready_file().unlink(missing_ok=True)


def is_ready() -> bool:
    """Require a live marked process and a healthy database, without a busy-worker TTL."""
    try:
        with _ready_file().open(encoding="ascii") as marker:
            contents = marker.read(32).strip()
            if marker.read(1):
                return False
        if not contents.isdigit() or len(contents) > 20:
            return False
        pid = int(contents)
        if pid <= 0:
            return False
        os.kill(pid, 0)
        with psycopg.connect(
            get_settings().database_url,
            connect_timeout=3,
            options="-c default_transaction_read_only=on",
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                return cursor.fetchone() == (1,)
    except Exception:
        # Database exceptions may contain a DSN or password; the health command is silent.
        return False


def main() -> int:
    return 0 if is_ready() else 1


if __name__ == "__main__":
    raise SystemExit(main())
