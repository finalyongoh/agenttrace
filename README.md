# AgentTrace

AgentHub의 저장소 분석 API와 durable worker입니다. LangGraph가 입력 수집, repository map,
영역별 근거 탐색, 보고서 생성, 품질 검사와 저장을 연결합니다. 오프라인 테스트는 실제
DB, API 키 또는 LLM 호출 없이 실행됩니다.

## 검색과 보고서 품질 평가

파일·함수 검색의 구현, 원본 Aider와의 동일 조건 비교, 실제 보고서에서 근거가 빠진 위치를 공개용 결과로 정리했습니다. [실험 결과와 오프라인 검산](docs/evaluation/README.md)

## 저장소 배치

다음 저장소를 같은 부모 디렉터리에 배치합니다.

```text
AgentHub/
  agenthub-backend/
  agenthub-frontend/
  agenttrace/
  docs/
```

아래 명령은 별도 표시가 없으면 `agenttrace/`에서 실행합니다. 환경 관리의 기준은
[backend 개발 kit](../agenthub-backend/dev/README.md)이며, Python은 `3.12.11`, uv는
`0.13.9`와 커밋된 `uv.lock`을 사용합니다.

## 로컬 개발

```bash
python3 ../agenthub-backend/dev/manage.py install
python3 ../agenthub-backend/dev/manage.py start
python3 ../agenthub-backend/dev/manage.py status
python3 ../agenthub-backend/dev/manage.py logs worker
python3 ../agenthub-backend/dev/manage.py stop
```

kit가 PostgreSQL/Redis를 Docker에서, backend/frontend/API/worker를 native 프로세스로
관리합니다. 애플리케이션 포트는 loopback에 바인딩합니다. backend가 Flyway migration을
적용한 뒤 API와 worker가 시작되며, Python은 공유 schema를 읽기 전용으로 검증합니다.
API 문서는 `http://localhost:8000/docs`, health는 `http://localhost:8000/health`입니다.

`install`은 없는 환경 파일을 생성하고 기존 파일을 보존합니다. 생성된 `agenttrace/.env`에는
동일한 로컬 DB 자격증명과 callback 설정이 들어갑니다. provider 키는 비어 있고 tracing과
선택적 외부 연동은 꺼져 있습니다. 필요한 키만 이 비공개 파일에 추가하며, `.env.example`로
기존 `.env`를 덮어쓰지 않습니다.

VS Code에서는 생성된 부모 `agenthub.code-workspace`를 열고
`python3 ../agenthub-backend/dev/manage.py debug` 후 API와 worker를 디버그합니다.
API는 managed 프로세스를 중지한 뒤 같은 **8000** 포트를 사용합니다.
foreground 실행은 kit의 `run api`, `run worker`를 사용합니다.

## 컨테이너 운영

모든 서비스를 컨테이너로 실행하는 지원 구성은
[backend production Compose](../agenthub-backend/deploy/docker-compose.prod.yml)입니다.
DB, Redis, backend, frontend, AgentTrace API와 worker를 같은 구성에서 관리하고,
callback은 컨테이너 DNS `agenthub-backend:8080`을 사용합니다.

설정과 활성화 절차는 [배포 가이드](../agenthub-backend/deploy/README.md)를 따릅니다.
서버의 비공개 env 파일은 `agenthub-backend/deploy/.env.example`을 기준으로 준비하고,
checkout과 release 밖에 보관합니다. 로컬 개발용 `agenttrace/.env`와 별개입니다.
배포는 명시적으로 활성화한 경우에만 수행됩니다.

직접 Compose를 다룰 때는 부모 디렉터리를 project directory로 지정해야 sibling build
context가 해석됩니다. 다음은 준비된 서버 설정으로 상태를 조회하는 예시입니다.

```bash
# agenttrace/에서 sibling checkout의 공통 부모 AgentHub/로 이동
cd ..
# env 파일은 서버의 실제 비공개 절대 경로로 지정
docker compose --project-name agenthub --project-directory "$PWD" \
  --env-file /absolute/private/path/agenthub.env \
  -f agenthub-backend/deploy/docker-compose.prod.yml ps
```

자동 배포는 동일한 sibling 구조를 release 디렉터리에 구성하고 Compose 파일을 release
루트에 복사하며, 별도의 서버 env 파일을 명시적으로 전달합니다.

## 품질 검사

```bash
rtk uv sync --locked --extra dev --extra integration
rtk uv run --locked python scripts/quality.py check
rtk uv run --locked python scripts/quality.py integration
```

기본 검사는 네트워크와 PostgreSQL 연결을 차단합니다. 명시적인 integration 검사는
Testcontainers의 임시 PostgreSQL/pgvector만 사용합니다. 자세한 실행·디버그·migration
안내는 [개발 가이드](docs/development.md), 로그 조회는 [로깅 가이드](docs/logging.md)를 참조합니다.
