"""Recover the area model's input locally and compare it to its recorded request digest.

Run one case/arm per process because the historical harness installs process-local hooks.
No tokens, report outputs or runtime logs are written to the public results directory.
"""

import argparse
import hashlib
import json
import os
import shutil
import socket
import tempfile
from pathlib import Path
from unittest.mock import patch

import generate
from common import WORK, BudgetTransport, checksum, read, write


class Captured(BaseException):
    pass


def replay(case, arm, output):
    archive = WORK / f"{case}-{arm}"
    run = read(archive / "run.json")
    report = (archive / "report.md").read_text()
    assert checksum(report) == run["report_hash"] == read(archive / "reader.json")["report_hash"]
    (expected,) = (
        evt["hash"]
        for evt in read(archive / "calls.json")
        if evt["schema"] == "AreaExplorationResult"
    )
    windows = (archive / "windows.txt").read_text()
    capture = {}

    def follow(model, state, selected, base):
        capture["selected"] = dict(selected)
        return windows

    def intercept(self, request):
        body = json.loads(request.content)
        assert body["response_format"]["json_schema"]["name"] == "AreaExplorationResult"
        capture["digest"] = hashlib.sha256(request.content).hexdigest()
        capture["messages"] = body["messages"]
        raise Captured()

    def offline(*args, **kwargs):
        raise AssertionError("Network disabled during offline replay")

    with tempfile.TemporaryDirectory() as tmp:
        isolated = Path(tmp)
        shutil.copyfile(WORK / "snapshots.json", isolated / "snapshots.json")
        with (
            patch.object(generate, "WORK", isolated),
            patch.object(generate.explorer, "_follow_flow_locations", follow),
            patch.object(BudgetTransport, "handle_request", intercept),
            patch.object(socket.socket, "connect", offline),
            patch.dict(os.environ, {"AGENTTRACE_OPENAI_API_KEY": "offline"}),
        ):
            try:
                generate.main(case, arm)
            except Captured:
                pass
    capture["expected"] = expected
    capture["match"] = capture["digest"] == expected
    output.mkdir(exist_ok=True, parents=True)
    write(output / f"{case}-{arm}.json", capture)
    print(case, arm, "request digest matches:", capture["match"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    parser.add_argument("arm", choices=["file", "current"])
    parser.add_argument("--output", type=Path, default=Path("tmp/report-stage-audit"))
    args = parser.parse_args()
    replay(args.case, args.arm, args.output)
