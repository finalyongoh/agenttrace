"""Reach the production planner boundary offline and record whether it can request a tool."""

import json
import os
import socket
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from common import HERE, MODEL, WORK, read, write
from generate import snapshot
from langchain_openai import ChatOpenAI

from agenttrace.agents.analysis.flow_context import follow_flow_locations
from agenttrace.agents.analysis.graph import build_graph
from agenttrace.agents.analysis.nodes import area_explorer as explorer
from agenttrace.agents.analysis.schemas.result import AreaExplorationResult


class ReachedSynthesis(BaseException):
    pass


def main():
    result = {}

    def network_disabled(*args, **kwargs):
        raise AssertionError("offline audit tried to connect")

    for key, public in read(WORK / "snapshots.json").items():
        tree, src, readme = snapshot(key, public["sha"])
        run_id = str(uuid.uuid4())
        record = {"lookup_turns": 0}
        model = ChatOpenAI(
            api_key="offline", model=MODEL, use_responses_api=False, tiktoken_model_name="gpt-4o"
        )

        class Planner:
            profile = model.profile
            get_num_tokens = model.get_num_tokens

            def bind_tools(self, tools):
                record["available"] = [t.name for t in tools]
                return self

            def invoke(self, messages):
                record["lookup_turns"] += 1
                return SimpleNamespace(tool_calls=[])

        def observe(real, state, selected, base_prompt):
            record["initial_files"] = len(selected)
            record["base_tokens"] = model.get_num_tokens(base_prompt)
            profile = model.profile or {}
            window = profile.get("max_input_tokens") or 32768
            output = profile.get("max_output_tokens") or 4096
            record["usable_input"] = window - min(output, window // 2) - 1024
            record["remaining_before_navigation"] = record["usable_input"] - model.get_num_tokens(
                base_prompt
                + json.dumps(AreaExplorationResult.model_json_schema())
                + "\nAdditional source windows:\n"
            )
            follow_flow_locations(Planner(), state, selected, base_prompt)
            raise ReachedSynthesis

        with (
            patch.object(socket.socket, "connect", network_disabled),
            patch.object(explorer, "build_openai_analysis_model", return_value=model),
            patch.object(explorer, "_follow_flow_locations", side_effect=observe),
            patch.dict(os.environ, {"AGENTTRACE_OPENAI_API_KEY": "offline"}),
        ):
            try:
                build_graph().invoke(
                    dict(
                        run_id=run_id,
                        analysis_request=dict(
                            analysis_id=run_id,
                            repository=dict(
                                full_name=public["repo"],
                                github_url="https://github.com/" + public["repo"],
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
            except ReachedSynthesis:
                result[key] = record
        assert key in result
    write(HERE / "eligibility.json", result)
    print(result)


if __name__ == "__main__":
    main()
