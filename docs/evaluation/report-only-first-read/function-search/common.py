"""Inputs and budget boundary for the paired report study (run at AgentTrace root)."""

import fcntl
import hashlib
import json
import sqlite3
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
WORK = Path("tmp/report-function-study")
SNAPSHOTS = Path("tmp/report-only-dec04")
MODEL = "gpt-6.2-sol"
sys.path.insert(0, str(HERE.parents[1] / "issue-localization"))

TOPICS = [
    "이 프로젝트가 해결하는 사용자 과제 하나와 그것을 구현하는 동작은?",
    "진입 후 다음 단계로 넘어가는 실제 호출 또는 제어 이전 하나는?",
    "모듈 두 개가 어떤 역할을 나누고 어떻게 연결되는가?",
    "에이전트가 행동을 결정하거나 모델을 호출하는 구체적인 방법 하나는?",
    "외부 도구 또는 서비스 하나를 어떤 코드로 연동하는가?",
    "실행 상태나 데이터를 어디에 어떤 방식으로 보관하거나 갱신하는가?",
    "사용자가 적용할 설정·실행·배포 방법 하나와 실제 효과는?",
    "예제·테스트·확장 지점 하나를 사용해 무엇을 시도하거나 검증할 수 있는가?",
]


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def checksum(text):
    return hashlib.sha256(text.encode()).hexdigest()


def ledger():
    return sqlite3.connect("tmp/retrieval-dec05/budget.sqlite", isolation_level=None, timeout=45)


@contextmanager
def artifact_lock(key, arm, artifact):
    folder = WORK / f"{key}-{arm}"
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / (artifact + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield not (folder / artifact).is_file()


class BudgetTransport(httpx.HTTPTransport):
    def __init__(self, experiment):
        super().__init__(retries=0)
        self.exp = "repoqa/report/" + experiment
        self.events = []
        self.stop = False

    def handle_request(self, request):
        from study_budget import booked_total

        if self.stop:
            raise RuntimeError("study transport stopped after a failed request")
        assert request.url.host == "api.openai.com" and request.url.path in {
            "/v1/chat/completions",
            "/v1/responses",
        }
        body = json.loads(request.content)
        assert (
            body["model"] == MODEL
            and not body.get("stream")
            and body.get("service_tier", "default") == "default"
        )
        responses = request.url.path == "/v1/responses"
        messages = body["input"] if responses else body["messages"]
        cap = (
            body.get("max_output_tokens") or body.get("max_completion_tokens") or body["max_tokens"]
        )
        assert 0 < cap <= 16384
        # UTF-8 bytes bound ordinary tokens; reserve extra chat framing and schema overhead.
        reserve = ((len(request.content) + 256 * len(messages) + 4096) * 2.5 + cap * 10) / 1e6
        ident = uuid.uuid4().hex
        deadline = time.monotonic() + 200
        while True:
            with ledger() as db:
                db.execute("begin immediate")
                if booked_total(db) + reserve <= 20:
                    db.execute(
                        "insert into calls values(?,?,?,?,?)",
                        (ident, self.exp, reserve, "inflight", ""),
                    )
                    db.commit()
                    break
                db.rollback()
            if time.monotonic() >= deadline:
                raise RuntimeError("study budget exhausted")
            time.sleep(5)
        try:
            response = super().handle_request(request)
            raw = response.read()
        except Exception as exc:
            self.events.append(dict(transport_error=type(exc).__name__))
            self.stop = True
            raise
        if response.is_error:
            self.stop = True
            error = json.loads(raw).get("error", {})
            diagnostics = dict(
                http_status=response.status_code,
                code=error.get("code"),
                parameter=error.get("param"),
            )
            if response.status_code == 400 and error.get("param") in {
                "reasoning_effort",
                "temperature",
                "response_format",
                "tools",
                "max_completion_tokens",
            }:
                diagnostics["detail"] = str(error.get("message", ""))[:500]
                diagnostics["effort"] = body.get("reasoning_effort")
            self.events.append(diagnostics)
            if response.status_code in {400, 401, 403, 404, 422, 429} and "usage" not in json.loads(
                raw
            ):
                with ledger() as db:
                    db.execute(
                        "update calls set amount=0,state='rejected',receipt=? where id=?",
                        (json.dumps(diagnostics), ident),
                    )
            raise RuntimeError(f"provider rejected the request: {diagnostics}")
        data = json.loads(raw)
        assert data["model"].startswith(MODEL)
        u = data["usage"]
        n, out = (
            (u["input_tokens"], u["output_tokens"])
            if responses
            else (u["prompt_tokens"], u["completion_tokens"])
        )
        cached = (u.get("input_tokens_details") or u.get("prompt_tokens_details") or {}).get(
            "cached_tokens", 0
        ) or 0
        upper = (n * 2.5 + out * 10) / 1e6
        assert upper <= reserve and 0 <= cached <= n
        receipt = dict(
            model=MODEL,
            input=n,
            cached=cached,
            output=out,
            finish=data["status"] if responses else data["choices"][0]["finish_reason"],
            prompt_hash=hashlib.sha256(request.content).hexdigest(),
            estimate_usd=((n - cached) * 2 + cached * 0.10 + out * 10) / 1e6,
        )
        with ledger() as db:
            db.execute(
                "update calls set amount=?,state='complete',receipt=? where id=?",
                (upper, json.dumps(receipt), ident),
            )
        if responses:
            calls = [c for c in data["output"] if c["type"] == "function_call"]
            schema = body.get("text", {}).get("format", {}).get("name")
        else:
            calls = [c["function"] for c in data["choices"][0]["message"].get("tool_calls", [])]
            schema = (body.get("response_format") or {}).get("json_schema", {}).get("name")
        self.events.append(
            dict(
                schema=schema,
                finish=receipt["finish"],
                hash=receipt["prompt_hash"],
                tools=[dict(name=c["name"], arguments=c["arguments"]) for c in calls],
            )
        )
        return response
