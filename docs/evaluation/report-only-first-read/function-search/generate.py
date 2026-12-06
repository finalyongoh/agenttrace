"""Run the production graph on a pinned snapshot; supply no reader questions."""

import os
import subprocess
import sys
import uuid
from pathlib import Path

os.environ.update(
    LANGCHAIN_TRACING_V2="false",
    LANGSMITH_TRACING="false",
    AGENTTRACE_EXTERNAL_INGEST_ENABLED="false",
    AGENTTRACE_OPENAI_API_BASE="https://api.openai.com/v1",
)
import httpx
from common import (
    HERE,
    MODEL,
    SNAPSHOTS,
    WORK,
    BudgetTransport,
    artifact_lock,
    checksum,
    read,
    write,
)
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

from agenttrace.agents.analysis import flow_context
from agenttrace.agents.analysis.github_provider import (
    MAX_FILE_SIZE,
    _is_critical_config,
    _is_source_file,
)
from agenttrace.agents.analysis.graph import build_graph
from agenttrace.agents.analysis.nodes import (
    area_explorer as explorer,
)
from agenttrace.agents.analysis.nodes import (
    finalize_analysis as finalize,
)
from agenttrace.config import get_settings


def snapshot(key, sha):
    root = SNAPSHOTS / key
    git = ["git", "-C", str(root)]
    assert subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() == sha
    assert not subprocess.check_output([*git, "status", "--porcelain", "-uno"])
    tree, sources = [], []
    for entry in subprocess.check_output([*git, "ls-tree", "-rlz", "HEAD"]).split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, _, _, size = meta.split()
        if mode not in (b"100644", b"100755"):
            continue
        path = name.decode()
        tree.append(path)
        if (
            int(size) > MAX_FILE_SIZE
            or Path(path).name.startswith(".env")
            or not (_is_source_file(path, int(size)) or _is_critical_config(path))
        ):
            continue
        try:
            body = (root / path).read_text()
        except UnicodeError:
            continue
        sources.append(dict(path=path, content=body))
    return tree, sources, (root / "README.md").read_text()


def main(key, arm):
    assert arm in ("file", "current")
    public = read(WORK / "snapshots.json")[key]
    tree, src, readme = snapshot(key, public["sha"])
    dest = WORK / (key + "-" + arm)
    dest.mkdir(exist_ok=True)
    assert not (dest / "run.json").exists()
    offline = read(HERE.parents[1] / "repoqa" / "function-functionlock.json")
    assert offline["passed"] and offline["n"] == 48
    transport = BudgetTransport(key + "/" + arm)
    network = httpx.Client(transport=transport, timeout=180)

    def model():
        return ChatOpenAI(
            model=MODEL,
            api_key=get_settings().openai_api_key,
            base_url="https://api.openai.com/v1",
            http_client=network,
            max_retries=0,
            timeout=180,
            reasoning_effort="low",
            temperature=None,
            max_completion_tokens=12000,
            use_responses_api=False,
            tiktoken_model_name="gpt-4o",
            service_tier="default",
            store=False,
        )

    explorer.build_openai_analysis_model = finalize.build_openai_finalize_model = model
    original_factory = flow_context.create_react_tools
    actions = []

    def factory(*args, **kwargs):
        tools = original_factory(*args, **kwargs)
        for item in tools:
            if item.name == "locate_files" and arm == "file":
                original = item.func

                @tool("locate_files", response_format="content_and_artifact")
                def locate_files(question: str, include_evidence: bool = False):
                    """Rank implementation files; include_evidence adds numbered source excerpts near query terms."""
                    return original(question=question, include_evidence=include_evidence)

                tools[-1] = locate_files
        for item in tools:
            invoke = item.invoke

            def observe(input, *a, _invoke=invoke, _name=item.name, **kw):
                result = _invoke(input, *a, **kw)
                actions.append(
                    dict(
                        tool=_name,
                        args=input.get("args", input),
                        size=len(str(getattr(result, "content", result))),
                    )
                )
                return result

            object.__setattr__(item, "invoke", observe)
        return tools

    flow_context.create_react_tools = explorer.create_react_tools = factory
    if arm == "file":
        flow_context._LOOKUP_TASK = flow_context._LOOKUP_TASK.replace(
            ", using scope=function for a specific callable", ""
        )
    original_follow = explorer._follow_flow_locations

    def follow(*args):
        planner, *other = args
        result = original_follow(planner.model_copy(update={"use_responses_api": True}), *other)
        (dest / "windows.txt").write_text(result)
        return result

    explorer._follow_flow_locations = follow

    def disallow_fallback(*args, **kwargs):
        raise RuntimeError("model fallback encountered")

    explorer._build_mock_result = finalize._build_mock_report_sections = disallow_fallback
    run_id = str(uuid.uuid4())
    try:
        res = build_graph().invoke(
            dict(
                run_id=run_id,
                analysis_request=dict(
                    analysis_id=run_id,
                    repository=dict(
                        full_name=public["repo"], github_url="https://github.com/" + public["repo"]
                    ),
                    snapshot=dict(commit_sha=public["sha"]),
                    file_tree=tree,
                    source_files=src,
                    readme_text=readme,
                ),
                evidence_signals=[],
                risk_signals=[],
                quality_errors=[],
                quality_warnings=[],
            )
        )
    finally:
        write(dest / "calls.json", transport.events)
        write(dest / "actions.json", actions)
        network.close()
    payload = res.get("callback_payload") or {}
    text = (payload.get("analysis_report") or {}).get("body_markdown", "")
    sections = res.get("final_result", {}).get("report_sections", [])
    assert text and payload["status"] == "COMPLETED" and len(sections) == 11
    assert len({a["area_id"] for a in res["area_findings"]}) == 8
    (dest / "report.md").write_text(text)
    write(
        dest / "run.json",
        dict(
            repo=public["repo"],
            sha=public["sha"],
            report_hash=checksum(text),
            area_findings=res["area_findings"],
            sections=len(sections),
            quality=res["quality_gate_result"],
            files=len(src),
            warnings=res.get("quality_warnings"),
            source_hash=checksum(
                "".join(row["path"] + "\0" + checksum(row["content"]) for row in src)
            ),
        ),
    )


if __name__ == "__main__":
    key, arm = sys.argv[1:]
    with artifact_lock(key, arm, "run.json") as missing:
        if missing:
            main(key, arm)
