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
참조 문서는 개발 kit가 sibling `docs` 저장소에서 `docs/reference`의 별도 detached worktree로
준비하고 `.reference-docs-revision`의 commit으로 고정합니다. sibling checkout의 HEAD나
로컬 변경은 유지합니다. 기존 symlink를 통해 checkout하거나 `git pull`로 기준을 이동하지
않습니다. 참조 경로 준비 절차는 backend 개발 kit 가이드를 따릅니다.

---

## 2. 환경 설정 (Environment Variables)

이 문서의 명령은 `agenttrace/`에서 실행합니다. `agenthub-backend`, `agenthub-frontend`,
`agenttrace`, `docs`를 같은 부모 디렉터리의 sibling checkout으로 배치합니다.

```bash
python3 ../agenthub-backend/dev/manage.py install
```

개발 kit가 없는 환경 파일을 생성하고 기존 파일은 보존합니다. `agenttrace/.env`에는
공유 로컬 DB URL과 callback URL이 설정되며 API 키는 비어 있습니다. 필요한 provider 키를
생성된 비공개 파일에 추가하십시오. `.env.example`은 변수 설명용이며 기존 파일을
덮어쓰는 데 사용하지 않습니다. 전체 설치 조건은
[backend 개발 kit](../../agenthub-backend/dev/README.md)를 따릅니다.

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

### Native 개발 스택

```bash
python3 ../agenthub-backend/dev/manage.py start
python3 ../agenthub-backend/dev/manage.py status
python3 ../agenthub-backend/dev/manage.py logs api
python3 ../agenthub-backend/dev/manage.py logs worker
python3 ../agenthub-backend/dev/manage.py restart
python3 ../agenthub-backend/dev/manage.py stop
```

PostgreSQL/Redis는 Docker에서 실행하고 backend/frontend/API/worker는 native로 실행합니다.
kit가 backend health와 Flyway migration을 확인한 뒤 Python schema 검증, API, worker 순서로
시작합니다. worker는 초기화와 첫 queue poll 이후 readiness 검사를 통과해야 합니다.
API는 `http://localhost:8000`, backend는 `http://localhost:8080`, frontend는
`http://localhost:5173`이며 앱은 loopback에서 수신합니다.

터미널에서 개별 앱을 실행할 때도 같은 비공개 환경을 사용하는 kit 명령을 사용합니다.
DB와 build를 준비하고 backend health를 확인한 뒤 각 터미널에서 필요한 서비스를 시작합니다.

```bash
python3 ../agenthub-backend/dev/manage.py db start
python3 ../agenthub-backend/dev/manage.py build
python3 ../agenthub-backend/dev/manage.py run backend
# 다른 터미널; backend가 준비된 뒤 실행
python3 ../agenthub-backend/dev/manage.py run api
python3 ../agenthub-backend/dev/manage.py run worker
```

foreground 프로세스는 해당 터미널에서 종료합니다. managed 실행과 같은 포트를 동시에
점유하지 않도록 하며, 전환은 아래 debug handoff를 사용합니다.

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

## 6. IDE debugging and container deployment

VS Code에서는 kit가 생성한 부모 `agenthub.code-workspace`를 엽니다.
`python3 ../agenthub-backend/dev/manage.py debug`가 managed API와 worker를 중지한 후
API **8000** 포트를 IDE에 넘깁니다. API와 worker launch 설정은 `agenttrace/.venv`와
비공개 `agenttrace/.env`를 사용합니다. IDE 세션을 종료한 뒤 kit의 `restart`로 돌아갑니다.
backend를 IntelliJ로 넘기려면 `debug --backend`를 사용합니다.

모든 서비스를 컨테이너로 실행하는 구성은
[backend production Compose](../../agenthub-backend/deploy/docker-compose.prod.yml)입니다.
PostgreSQL/Redis/backend/frontend/API/worker가 함께 실행되며 backend migration과 health
이후 Python 서비스가 시작됩니다. callback은 `http://agenthub-backend:8080`의 내부 endpoint를
사용하므로 host loopback callback 설정을 컨테이너에 가져오지 않습니다.

서버 env 파일은 `agenthub-backend/deploy/.env.example`을 기준으로 서버에서 준비하고
checkout/release 밖에 비공개로 보관합니다. Compose에는 이 파일을 `--env-file`로 전달합니다.
AgentTrace 개발용 `.env`는 이 운영 구성의 env 파일이 아닙니다. Docker runtime은
Python 3.12.11/uv 0.13.9와 lockfile을 사용하며 시작 시 패키지를 갱신하지 않습니다.

sibling checkout에서 Compose 설정을 확인할 때는 다음과 같이 부모 디렉터리를
project directory로 명시합니다. 이 명령은 설정만 검증합니다.

```bash
# agenttrace/에서 sibling checkout의 공통 부모 AgentHub/로 이동
cd ..
docker compose --project-name agenthub --project-directory "$PWD" \
  --env-file /absolute/private/path/agenthub.env \
  -f agenthub-backend/deploy/docker-compose.prod.yml config --quiet
```

자동 배포는 sibling checkout을 release 디렉터리에 놓고 Compose 파일을 release 루트로
복사합니다. 실제 배포 활성화와 reverse proxy/network 준비는
[backend 배포 가이드](../../agenthub-backend/deploy/README.md)를 따릅니다.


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
`agenttrace/`에서는 `python3 ../agenthub-backend/dev/manage.py migrate --adopt-existing`를
사용합니다. DB를 초기화하거나 자동으로 기존 이력을 덮어쓰지 않습니다.
