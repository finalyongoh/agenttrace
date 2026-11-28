import runpy
import subprocess


def test_quality_check_propagates_failure_without_running_later_tools(monkeypatch):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 7)

    monkeypatch.setattr(subprocess, "run", run)
    main = runpy.run_path("scripts/quality.py")["main"]

    assert main(["check"]) == 7
    assert len(calls) == 1


def test_quality_check_runs_all_gates_and_locks_type_baseline(monkeypatch):
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    main = runpy.run_path("scripts/quality.py")["main"]

    assert main(["check"]) == 0
    assert [command[2] for command, _ in calls] == ["ruff", "ruff", "basedpyright", "pytest"]
    assert "--check" in calls[1][0]
    assert calls[2][1]["env"]["CI"] == "true"


def test_quality_fix_runs_only_explicit_source_fixes(monkeypatch):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    main = runpy.run_path("scripts/quality.py")["main"]

    assert main(["fix"]) == 0
    assert len(calls) == 2
    assert calls[0][2:5] == ["ruff", "check", "--fix"]
    assert calls[1][2:4] == ["ruff", "format"]
    assert "--check" not in calls[1]


def test_integration_command_uses_separate_suite_without_offline_socket_options(monkeypatch):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    main = runpy.run_path("scripts/quality.py")["main"]

    assert main(["integration"]) == 0
    assert calls[0][2:] == ["pytest", "-o", "addopts=", "integration_tests"]
