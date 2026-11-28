# Developer Guide (Environment, Running, & Testing)

이 문서는 AgentTrace의 개발 환경 구성, 실행 방법 및 테스트 작성을 돕는 안내서입니다.

---

## 1. 패키지 및 종속성 관리 (uv)

본 프로젝트는 패키지 관리에 `uv`를 독점적으로 사용합니다. `pip install`을 직접적으로 실행하지 마십시오.

* **파이썬 버전**: `3.12.11` (`.python-version`, Docker 공통)
* **uv 버전**: `0.13.9`
* **락 파일**: `uv.lock` (버전 관리 대상)

### 가상환경 설정 및 초기화
```bash
# 최초 환경 설정 및 lock 파일 업데이트 후 동기화
uv sync --locked --extra dev
```

### 종속성 패키지 관리
```bash
# 런타임 종속성 패키지 추가
uv add <package_name>

# 개발용(dev) 종속성 패키지 추가
uv add --optional dev <package_name>

# 종속성 패키지 제거
uv remove <package_name>
```

### 가상환경 경로
* 모든 실행 환경은 프로젝트 루트의 `.venv/` 내에 설정됩니다.

### 공통 품질 검사와 자동 실행

```bash
uv sync --locked --extra dev
uv run --locked python scripts/quality.py hooks  # 최초 한 번 Git hook 설치
uv run --locked python scripts/quality.py fix    # 포맷·import 정리
uv run --locked python scripts/quality.py check  # lint → 포맷 검사 → 타입 검사 → 전체 테스트
```

에이전트와 CI도 같은 `check` 명령을 사용합니다. 실패한 단계가 있으면 즉시
중단하고 그 종료 코드를 반환합니다. `lint`, `format-check`, `typecheck`, `test`를
인자로 넘겨 개별 검사도 실행할 수 있습니다. 일반 검사는 파일을 수정하지 않습니다.

규칙은 `pyproject.toml`, 검사 도구 버전은 `uv.lock`에서 공유합니다. VS Code에서는
Python 확장과 Ruff를 설치하고 `.venv`를 인터프리터로 선택한 뒤 프로젝트 환경의
Ruff를 사용합니다. 저장 시 `editor.formatOnSave`와
`source.organizeImports.ruff: explicit`을 사용하면 같은 규칙이 적용됩니다.

타입 검사는 source, tests, scripts와 integration tests를 모두 검사합니다.
기존 311건의 진단은 해결되었으며 새 baseline이나 ignore로 오류를 숨기지 않습니다.
CI와 공통 검사 명령은 같은 standard type-checking 규칙을 사용합니다.

테스트는 실행 중인 DB나 API 키 없이 동작합니다. `pytest-socket`으로 외부 네트워크를
차단하고, PostgreSQL 연결은 테스트에서 명시적으로 대체해야 합니다. 실제 `.env`는
읽지 않으며, dotenv 설정 테스트만 `allow_test_dotenv` fixture로 임시 파일을 읽습니다.
참조 문서는 `finalyongoh/docs`를 `docs/reference`에 checkout하고
`.reference-docs-revision`의 commit으로 고정합니다. `git pull`로 기준을 이동하지 않습니다.
`git -C docs/reference checkout --detach "$(cat .reference-docs-revision)"` 후 현재 디렉터리
구조 그대로 참조합니다.

---

## 2. 환경 설정 (Environment Variables)

프로젝트 루트에 `.env` 파일을 생성하여 필요한 값을 입력하십시오. (기본 설정은 `.env.example`을 복사하여 시작합니다)

```bash
cp .env.example .env
```

### 주요 환경변수 정의

| 환경변수명 | 설명 | 기본값 |
|---|---|---|
| `GITHUB_TOKEN` | GitHub API 토큰 (소스 수집용) | - |
| `OPENAI_API_KEY` | OpenAI API 키 | - |
| `OPENAI_API_BASE` | API 엔드포인트 커스텀 주소 | OpenAI 공식 주소 |
| `AGENTTRACE_ANALYSIS_MODEL` | 분석 수행용 LLM 모델 | `gpt-4o-mini` |
| `AGENTTRACE_SUMMARY_MODEL` | 요약 수행용 LLM 모델 | `gpt-4o-mini` |
| `DATABASE_URL` | PostgreSQL 연결 문자열 (로컬 개발 kit가 생성) | `.env`에 명시 |
| `AGENTS_CALLBACK_URL` | Spring callback URL | `http://localhost:8080/api/v1/internal/analysis/callback` |
| `LANGSMITH_TRACING` | LangSmith 트레이싱 활성화 여부 | `false` (명시적으로 활성화) |
| `LANGSMITH_API_KEY` | LangSmith API 키 | - |

---

## 3. 프로젝트 기동 및 실행 (Running the Project)

### API 서버 구동
```bash
# 방법 1: 엔트리포인트 사용 (권장)
rtk .venv/bin/agenttrace-api

# 방법 2: uvicorn 직접 실행
.venv/bin/python -m uvicorn agenttrace.app.main:app --app-dir src --host 127.0.0.1 --port 8000
```
* 기본 주소: `http://127.0.0.1:8000`

### 분석 CLI (단독 실행)
```bash
rtk .venv/bin/python -m agenttrace.agents.analysis.cli data/sample_repo.json --out out/analysis.json
```

### 요약 CLI 실행
```bash
rtk .venv/bin/agenttrace-summary
```

### Worker 데몬 구동
```bash
rtk .venv/bin/agenttrace-worker
```

### LangGraph Dev Server (LangGraph Studio 연동용)
```bash
# langgraph CLI가 전역 또는 가상환경에 설치된 후 실행
langgraph dev
```
* 그래프 진입점: `src/agenttrace/agents/analysis/graph.py:graph`

---

## 4. 테스트 가이드 (Testing Guide)

테스트는 모의 데이터(`tests/fixtures/`)를 활용하여 실제 외부 DB 및 LLM 호출 없이 mock 기반으로 신속하게 동작합니다.

### 테스트 실행 명령어
```bash
# 전체 테스트 실행 (최종 완료 검증 기준)
rtk .venv/bin/pytest

# 빠른 실패 및 요약 모드로 실행 (개발 루프 중 권장)
rtk .venv/bin/pytest -x -q

# 특정 도메인 노드 테스트만 집중 실행
rtk .venv/bin/pytest tests/test_analysis_v2_nodes.py -x -q   # 분석 파이프라인 노드
rtk .venv/bin/pytest tests/test_api_analysis.py -x -q        # API 레이어
rtk .venv/bin/pytest tests/test_summary_service.py -x -q     # summary 서비스

# 테스트 커버리지 확인 (pytest-cov 필요)
rtk .venv/bin/pytest --cov=src/agenttrace --cov-report=term-missing
```


## 5. Isolated PostgreSQL integration tests

```bash
rtk uv sync --locked --extra dev --extra integration
rtk uv run --locked python scripts/quality.py integration
```

Docker가 필요하며 `pgvector/pgvector:0.8.1-pg16`을 Testcontainers 4.15.0으로 실행합니다.
외부에서 전달한 `DATABASE_URL`과 `.env`를 읽지 않습니다. 매 실행의 임시 DB에서만
테스트 전용 legacy 초기화 코드를 사용해 job claim, content index/chunk/vector, analysis/report 저장을 검증합니다.
LLM이나 Spring API는 호출하지 않습니다. 기본 `pytest`의 socket/DB 차단은 그대로 유지됩니다.
직접 호출은 `rtk uv run --locked pytest -o addopts= integration_tests`입니다.

## 6. Local Docker and debugging

기본 개발은 root development kit의 DB/Redis와 native API/worker를 사용합니다.
VS Code의 `AgentTrace API (integrated port 8000)`을 시작하기 전에 managed API를 중지해
같은 포트를 사용하도록 합니다. `.vscode/launch.json`에 worker 디버그도 제공됩니다.
`.env.example`에는 키가 없으며 LangSmith tracing은 꺼져 있습니다. 실제 키는 `.env`에만 둡니다.

선택적으로 API와 worker를 Docker에서 실행하려면 root kit의 `agenthub-local` 네트워크와
DB를 먼저 시작하고 `AGENTTRACE_DOCKER_DATABASE_URL`에 `agenthub-postgres:5432`로
접속하는 URL을 설정한 후 `rtk proxy docker compose up --build`를 실행합니다.
이 값은 native 환경의 `DATABASE_URL` (`localhost`)과 구분합니다. Spring callback은
`host.docker.internal:8080`이며 Linux용 host-gateway가 Compose에 설정되어 있습니다.
Docker runtime은 Python 3.12.11/uv 0.13.9와 lockfile을 사용하며 시작 시 패키지를 갱신하지 않습니다.


## 7. Shared schema ownership

공유 DB의 schema 변경은 backend Flyway migration이 소유합니다. Python API, worker,
분석 pipeline의 `init_database`는 catalog를 읽어 필요한 extension/column/type/unique key만
검증하며 DDL을 실행하지 않습니다. 비어 있거나 구버전인 DB는 시작 시 오류가 발생하므로
먼저 backend Flyway migration을 실행해야 합니다. 기존 DB를 자동 baseline하거나
`ddl-auto=update`로 변경하지 않습니다. Legacy DDL은 `integration_tests/legacy_schema.py`의
임시 Testcontainers DB에서만 사용됩니다.


새 DB migration은 backend에서 `./gradlew bootRun`을 실행하면 Flyway가 자동 적용합니다.
기존 DB는 검증된 schema에 한해 backend `./gradlew schemaAdopt`로 이력을 채택한 뒤
`bootRun`으로 시작합니다. 채택 명령은 `SCHEMA_ADOPT_JDBC_URL`,
`SCHEMA_ADOPT_USERNAME`, `SCHEMA_ADOPT_PASSWORD`를 환경변수로 받습니다.
root 개발 kit에서는 `python3 agenthub-backend/dev/manage.py migrate --adopt-existing`를
사용합니다. DB를 초기화하거나 자동으로 기존 이력을 덮어쓰지 않습니다.
