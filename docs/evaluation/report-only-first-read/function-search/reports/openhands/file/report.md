# 브라우저에서 개발 작업을 요청하고 결과를 살펴보는 OpenDevin

## 프로젝트 한눈에 보기
OpenDevin은 브라우저에서 소프트웨어 개발 작업을 요청하고 에이전트의 작업 과정과 결과를 확인하도록 만든 오픈소스 애플리케이션이다. README는 Devin과 같은 자율 소프트웨어 엔지니어를 공개 커뮤니티에서 재현하고 발전시키는 것을 목표로 제시한다. 다만 이 목표를 현재 기능의 완성도로 읽어서는 안 된다. README는 분석 대상 버전을 알파로 소개하며, 제공된 코드로는 브라우저와 서버가 만나는 지점을 확인했지만 실제 개발 과제의 완수는 검증하지 않았다.

**추천 독자**는 브라우저 기반 코딩 도우미를 설계하는 풀스택 개발자, 에이전트의 판단과 실행 결과를 다른 메시지로 표현하려는 프레임워크 개발자, 모델과 과제의 평가 조건을 분리해 살펴보려는 연구자다. 특히 채팅 화면뿐 아니라 파일 트리와 작업 결과까지 함께 제공하려는 제품 팀에게 유용하다. 반대로 특정 언어의 개발 과제 해결률이나 무인 운영 안정성을 알아보려는 독자에게는 이 자료만으로 판단할 근거가 부족하다.

**기술 구성**은 React·TypeScript 프런트엔드와 FastAPI 백엔드를 중심으로 읽으면 된다. Uvicorn은 `opendevin.server.listen:app`을 기동하고, LiteLLM은 `opendevin/server/listen.py:45–58`의 모델 카탈로그에 쓰인다. README와 `Makefile`은 Docker 샌드박스 및 이미지 준비를 설명하며, `container/Dockerfile`은 Node에서 만든 정적 프런트엔드와 Python 서버를 하나의 앱 이미지에 담는다. README 기본 에이전트는 `MonologueAgent`다.

**아키텍처의 핵심**은 작업 이벤트와 파일 조회를 분리한 데 있다. `opendevin/server/listen.py:32–42`의 `/ws`는 세션 등록과 에이전트 디스패치를 각 관리자에 맡긴다. 반면 `frontend/src/services/fileService.ts:6–16`은 HTTP로 워크스페이스 트리와 선택 파일 텍스트를 읽는다. `frontend/src/types/Message.tsx:1–27`은 액션의 이름·인자와 관측의 내용·추가 데이터를 구분한다. 따라서 처음 코드를 읽을 때는 모델 내부보다 이 두 통신 경로와 메시지 계약을 먼저 보는 편이 전체 구조를 이해하기 쉽다.

# 코드 제안과 실제 작업 결과 사이의 간극 줄이기

## 개발 요청을 작업 단위로 다루기
README가 제기하는 문제는 LLM이 코드를 생성하는 것과 실제 워크스페이스에서 개발 과제를 수행하는 것이 다르다는 점이다. 사용자는 답변 텍스트뿐 아니라 어떤 파일을 읽거나 변경했는지, 명령을 실행했을 때 어떤 결과가 나왔는지도 확인해야 한다. OpenDevin은 이런 상호작용을 한 애플리케이션에서 다루는 것을 목표로 한다. 예를 들어 작은 예제 프로젝트의 변경을 요청하는 경우, 사용자가 요청·결과 메시지를 보고 파일 트리에서 변경된 파일 내용도 따로 확인할 수 있는 구성을 지향한다.

이 문제는 `opendevin/schema/action.py:4–50`의 `ActionType`에 드러난다. 이 열거형은 클라이언트 전용 초기화 `initialize`와 새 작업 요청 `start`를 파일 읽기 `read`, 쓰기 `write`, 명령 실행 `run`, 작업 완료 이벤트와 구분한다. `opendevin/schema/observation.py:4–31`의 `ObservationType`은 파일 내용, 명령 출력, 검색 결과, 오류를 관측으로 표현한다. 즉 작업 요청, 수행할 동작, 동작의 결과를 같은 종류의 채팅 텍스트로만 취급하지 않는다. 열거형 자체가 각 동작을 실행한다는 뜻은 아니다.

작업 결과를 검토하는 별도의 문제는 워크스페이스 조회용 HTTP 경로가 해결한다. `frontend/src/services/fileService.ts`의 `getWorkspace()`는 `/api/refresh-files`에서 트리를 읽고, `selectFile(file)`은 `/api/select-file`에서 파일 텍스트를 읽는다. `opendevin/server/listen.py`의 `refresh_files()`가 트리를 직렬화하고 `select_file(file)`이 내용을 반환한다. 이 경로에서는 에이전트에게 파일을 다시 설명하라고 요청하지 않고도 서버가 현재 읽을 수 있는 파일 텍스트를 확인할 수 있다.

구현의 확인 범위와 연구 목표는 분리해야 한다. README의 테스트 수행 능력 향상, 안정적인 실행 프레임워크, 평가 파이프라인은 개발 목표다. 코드에서 확인된 것은 이벤트 계약, 파일 조회 API, 그리고 `/ws`에서 수신 루프에 디스패치 콜백을 넘기는 연결부다. 복합적인 과제를 스스로 계획하고 완수하는지, 작업 종료 이벤트가 결과의 정확성까지 보장하는지는 이번 분석에서 검증한 문제가 아니다.

# 검증 가능한 다섯 가지 기능과 작업 처리의 확인 범위

[확인 불가] `start` 이벤트 이후 실제 편집과 명령 실행을 거쳐 과제가 완료되는 과정은 확인하지 못했다. 다음 다섯 항목은 API 또는 이벤트 계약에서 확인되는 기능이며, 구현을 확인한 범위와 아직 확인하지 못한 동작을 구분했다.

1. **작업 이벤트 세션 연결.** `opendevin/server/listen.py:32–42`의 `websocket_endpoint()`는 토큰에서 SID를 얻고 빈 값이면 등록하지 않는다. 유효한 값이면 소켓과 에이전트를 등록한 뒤 수신 루프에 디스패치 콜백을 전달한다. `opendevin/schema/action.py`의 `ActionType.START`는 브라우저에서 새 개발 요청을 보내는 사례에 해당하지만, 그 이벤트의 실행 결과는 확인하지 않았다.
2. **워크스페이스 탐색.** `frontend/src/services/fileService.ts:12–16`의 `getWorkspace()`는 `/api/refresh-files`를 조회한다. `opendevin/server/listen.py`의 `refresh_files()`는 `opendevin/files.py:25–41`의 `get_folder_structure()`로 디렉터리를 순회하고 트리를 사전으로 변환한다. 작업 전후 파일 구성을 살펴볼 때 쓸 수 있으며, 자식이 없는 하위 디렉터리는 응답 트리에 나타나지 않는다.

3. **선택한 파일 텍스트 검토.** 같은 서비스의 `selectFile(file)`은 파일 이름을 쿼리 인자로 전달하고 JSON의 `code`를 반환한다. 서버 `select_file(file)`은 `WORKSPACE_BASE`를 기준으로 경로를 구성하고 텍스트를 읽는다. 예제 과제에서 생성된 파일을 검토하는 데 해당하며, 이 HTTP 조회는 에이전트의 `ActionType.READ`와 별개의 경로다.
4. **모델과 에이전트 선택지 조회.** `opendevin/server/listen.py:45–58`의 `get_litellm_models()`는 LiteLLM의 모델 목록과 비용 테이블 키에서 중복을 제거한다. `get_litellm_agents()`는 `Agent.list_agents()`를 반환한다. 선택지의 출처는 확인되지만 목록에 있는 모델이 현재 자격 증명으로 호출 가능한지까지 검사하는 API는 아니다.

5. **세션 메시지 조회와 정리.** `opendevin/server/listen.py:76–109`의 `get_messages()`, `get_message_total()`, `del_messages()`는 토큰에서 얻은 SID로 `message_stack`에 연산을 위임한다. 앞선 작업의 대화 목록을 다시 표시하거나 지우는 사례에 연결된다. `frontend/src/state/chatSlice.ts`의 `appendAssistantMessage`는 수신 메시지를 기록하고 타이핑 여부에 따라 표시 대기열에 넣을지를 결정한다. 서버 기록을 어디에 보존하는지는 확인되지 않았다.

# 빌드·기동부터 HTTP 응답과 WebSocket 수신 경계까지

[확인 불가] `frontend/package.json`의 `start` 본문, 파일 선택 UI의 실제 호출문, WebSocket 디스패치 이후의 호출 그래프는 제공되지 않았다. 아래 순서는 루트 `Makefile`과 `opendevin/server/listen.py`의 실제 소스 창에서 확인한 구간이다.

1. **로컬 준비.** `make build`는 `check-dependencies`로 Python 3·npm·Docker·Poetry를 확인한 뒤 `docker pull ghcr.io/opendevin/sandbox`, `poetry install --without evaluation`, 프런트엔드의 `npm install` 및 `npm run make-i18n`, pre-commit 설치를 잇는다. 이 타깃의 결과는 설치된 의존성, 샌드박스 이미지와 번역 산출물 등이며, 본문에는 `npm run build`가 없다. 별도로 `docker build -t opendevin-app -f container/Dockerfile .`은 Node 빌더에서 `npm run make-i18n && npm run build`를 수행해 `frontend/dist`를 포함한 앱 이미지를 만든다.

2. **프로세스 기동.** `make run`은 `Windows_NT`에서 종료 코드 1로 끝난다. 그 외에는 `logs`를 만들고 `poetry run uvicorn opendevin.server.listen:app --port $(BACKEND_PORT)`를 백그라운드로 실행한다. `listen.py:13–28`이 로드되면 등록을 위해 `agenthub`를 가져오고 `FastAPI()`와 CORS 미들웨어를 구성한다. `nc -z localhost $(BACKEND_PORT)`로 기본 포트 3000이 열릴 때까지 기다린 뒤 `frontend`에서 `npm run start -- --port $(FRONTEND_PORT)`를 실행한다. 기본 프런트엔드 포트는 3001이다. 앱 이미지의 기동 대상도 같은 ASGI 앱이며 `0.0.0.0:3000`에 바인딩한다. 앱은 `./frontend/dist`를 마운트하고 `/`를 `/index.html`로 리디렉션한다.

3. **파일 조회 왕복.** `frontend/src/services/fileService.ts:6–10`의 진입 함수 `selectFile(file)`은 `fetch(`/api/select-file?file=${file}`)`를 호출한다. HTTP 쿼리의 `file`이 `opendevin/server/listen.py`의 `select_file(file: str)`에 들어가면 서버는 `open(Path(Path(str(config.get('WORKSPACE_BASE'))), file), 'r')`로 같은 값을 경로 구성에 사용한다. `selected_file.read()`로 내용을 읽고 `with`를 빠져나오면서 핸들을 닫은 뒤 `{'code': content}`를 반환한다. 클라이언트는 `await res.json()` 후 `data.code as string`을 반환한다. 이 두 함수 본문에는 각각 파일 읽기 실패와 비정상 HTTP 응답을 별도로 처리하는 분기가 없다.

4. **WebSocket 연결과 전달.** `/ws`의 `websocket_endpoint(websocket)`은 `await websocket.accept()` 후 `get_sid_from_token(websocket.query_params.get('token') or '')`를 호출한다. `opendevin/server/auth/auth.py:9–28`에서 HS256 디코딩 실패 등은 빈 SID가 되고, 엔드포인트는 `sid == ''`면 즉시 반환한다. 그 외에는 `session_manager.add_session(sid, websocket)` → `agent_manager.register_agent(sid)` → `await session_manager.loop_recv(sid, agent_manager.dispatch)` 순이다. 수신 루프의 수신자는 `session_manager`이고, `agent_manager.dispatch`는 그 자리에서 직접 실행하는 것이 아니라 콜백 값으로 전달한다. 이후 입력 형식과 연결 해제 처리는 관리자 본문을 확인해야 한다.

### 소스에서 따라갈 위치

**`websocket_endpoint` 정의 부근의 호출** (`opendevin/server/listen.py:34`)
- `opendevin/server/listen.py:35` · `await websocket.accept()`
- `opendevin/server/listen.py:36` · `sid = get_sid_from_token(websocket.query_params.get('token') or '')`
- `opendevin/server/listen.py:39` · `session_manager.add_session(sid, websocket)`
- `opendevin/server/listen.py:42` · `agent_manager.register_agent(sid)`
- `opendevin/server/listen.py:43` · `await session_manager.loop_recv(sid, agent_manager.dispatch)`
- `opendevin/server/listen.py:46` · `@app.get('/api/litellm-models')`
**실행 설정이 가리키는 모듈**
- `Makefile:111` start-backend · `@poetry run uvicorn opendevin.server.listen:app --port $(BACKEND_PORT)` → `opendevin/server/listen.py`
- `Makefile:127` run · `@poetry run uvicorn opendevin.server.listen:app --port $(BACKEND_PORT) &` → `opendevin/server/listen.py`

```mermaid
flowchart TD
    A[Makefile] --> B[Start FastAPI backend]
    B --> C[Wait for backend port to open]
    C --> D[Start frontend]
    D --> E[Send HTTP file request]
    E --> F[Backend reads requested file]
    F --> G[Return HTTP response to frontend]
    D --> H[Connect via WebSocket]
    H --> I[WebSocket receive loop]
    J[Agent events] --> I
```

# 브라우저, API 진입점, 세션 관리자와 배포 이미지의 역할

## 확인된 모듈 경계
**브라우저 계층**에서 `frontend/src/services/fileService.ts:6–16`은 파일 조회 HTTP 요청을 담당한다. `frontend/src/types/Message.tsx`의 `ActionMessage`는 `action`, `args`, `message`를, `ObservationMessage`는 `observation`, `content`, `extras` 및 선택적 `screenshot`을 표현한다. `frontend/src/state/chatSlice.ts`는 타이핑 상태와 메시지 표시 대기열을 관리한다. 이 Redux 상태는 화면 표시를 위한 것으로, 서버의 세션 기록이나 에이전트의 추론 메모리와 동일하지 않다.

**서버 진입점**인 `opendevin/server/listen.py`는 조회 API, `/ws`, 정적 파일 제공을 하나의 FastAPI 앱에 모은다. 파일 트리는 `opendevin/files.py`의 `get_folder_structure()`에, 설정 응답은 `opendevin/config.py`의 `get_fe_config()`에 위임한다. `opendevin/server/auth/auth.py`는 HS256 JWT의 서명과 SID 추출을 맡는다. `/api/auth`의 `get_token()`은 자격 증명에서 SID를 얻으면 재사용하고, 그렇지 않으면 UUID를 만든 다음 `sign_token({'sid': sid})`으로 응답용 토큰을 만든다.

**세션·에이전트 연결부**에서는 `session_manager`가 소켓 등록과 수신 루프를, `agent_manager`가 SID에 대한 에이전트 등록과 디스패치를 맡는 인터페이스가 확인된다. `message_stack`은 SID 기준 목록·개수·삭제 연산의 수신자다. 백엔드 `opendevin/schema/action.py`와 `opendevin/schema/observation.py`는 명령과 결과의 어휘를 나누지만, 이 선언만으로 실제 WebSocket 페이로드의 전체 검증 규칙까지 알 수는 없다.

**배포 계층**에서 `container/Dockerfile:1–33`은 Node 빌더에서 만든 산출물을 Python 런타임 이미지의 `./frontend/dist`로 복사한다. `listen.py`가 해당 디렉터리를 루트에 마운트하므로 배포 이미지에서는 API와 정적 UI를 한 프로세스 진입점에서 제공한다. 개발 모드에서는 `Makefile`이 기본 3000번 백엔드와 3001번 프런트엔드를 분리한다. 앱 이미지는 웹 서비스 배포물이고, `Makefile`의 `pull-docker-image`가 내려받는 `ghcr.io/opendevin/sandbox`는 설정에서 참조하는 별개의 이미지다.

```mermaid
flowchart LR
  UI["Frontend"] -->|HTTP queries| API["FastAPI entry point"]
  UI <-->|WebSocket events| API
  API -->|Connection lifecycle| CONN["Connection manager"]
  API -->|Agent dispatch| DISP["Agent manager"]
  DISP --> AGENT["Software engineering agent"]
  UI --> TYPES["Frontend event types"]
  TYPES --> ACT["Actions"]
  TYPES --> OBS["Observations"]
  API -->|Serves in the deployment image| STATIC["Built frontend assets"]
```

# 레지스트리, 액션·관측 계약, 콜백 위임

[확인 불가] `MonologueAgent`의 프롬프트 구성, LLM 호출과 재시도, 응답을 액션으로 바꾸는 코드는 제공되지 않았다. 이름이나 이벤트 어휘만으로 특정 추론 기법, 계획 알고리즘, 장기 메모리, 멀티에이전트 협업이 구현됐다고 분류할 수 없다. 확인된 설계는 주로 에이전트 선택과 실행 경계의 인터페이스에 있다.

**등록과 열거.** `opendevin/server/listen.py:13–28`은 에이전트 등록을 위해 `agenthub`를 가져온다고 명시한다. `get_litellm_agents()`는 `Agent.list_agents()`를 반환하고 `get_litellm_models()`는 `list(set(litellm.model_list + list(litellm.model_cost.keys())))`를 반환한다. 두 카탈로그가 별도 API라는 사실은 에이전트 구현과 모델 선택지를 구별한다는 근거다. 등록 메서드의 시그니처와 이름 충돌 처리, 실제 모델 호출의 호환성은 이 목록 API로 확인할 수 없다.

**액션·관측 분리와 콜백 위임.** `opendevin/schema/action.py`의 `THINK`, `RECALL`, `FINISH`는 의사결정 결과로 표현할 수 있는 이벤트 이름이고, `opendevin/schema/observation.py`는 파일 내용이나 명령 출력 등을 결과 유형으로 분리한다. 이는 실행 요청과 결과를 구분해 전달하는 계약의 근거이며, 반복 추론 루프를 직접 확인한 것은 아니다. `listen.py:34–42`에서 `session_manager.loop_recv(sid, agent_manager.dispatch)`에 콜백을 전달하는 구조도 전송 수신과 이벤트 처리를 분리한 지점이다.

**기본 정책은 선언과 집행을 구분해야 한다.** `opendevin/config.py:11–36`의 `DEFAULT_CONFIG`는 `MonologueAgent`, `gpt-3.5-turbo-1106`, `MAX_ITERATIONS=100`, `MAX_CHARS=5_000_000`, `LLM_NUM_RETRIES=1`을 선언한다. 반복 한도가 어디서 증가하는지, 문자 한도가 어떤 입력에 적용되는지, 재시도 설정이 어떤 예외에 작동하는지는 확인하지 못했다. 이 정책을 평가하려면 `agenthub/monologue_agent/agent.py`와 `opendevin/llm/llm.py`를 대조하고 실제 값을 소비하는 호출부를 찾아야 한다.

# 저장소를 처음 읽을 때 우선 볼 여섯 파일

## 핵심 경로 여섯 곳
1. **`README.md`** — 프로젝트 목표, 알파 상태, Docker 실행 예시, 모델 공급자별 환경변수, 마운트된 작업 파일 변경 경고를 담는다. 무엇이 현재의 코드 근거이고 무엇이 향후 마일스톤인지 구별하는 기준이다. `Development.md`, `docs/documentation/Agents.md`, `docs/documentation/LOCAL_LLM_GUIDE.md`는 README가 가리키는 다음 문서이며, 이 보고서가 해당 문서 본문까지 검증한 것은 아니다.

2. **`opendevin/server/listen.py`** — 13–28행에서 앱과 미들웨어를 구성하고, 32–42행의 `websocket_endpoint()`에서 토큰·SID·두 관리자를 연결한다. 모델·에이전트 카탈로그, 메시지 API, `refresh_files()`와 `select_file()`도 이 파일에 있다. 가장 먼저 보면 HTTP 조회와 작업 이벤트 처리의 진입점을 동시에 파악할 수 있다.
3. **`frontend/src/services/fileService.ts`** — 6–16행의 `selectFile(file)`과 `getWorkspace()`가 브라우저 호출과 백엔드 라우트를 연결한다. 하나는 JSON의 `code` 문자열을, 다른 하나는 `WorkspaceFile` 타입의 트리를 반환한다. 실제 컴포넌트가 어떤 파일 값을 넘기는지 확인하기 전에 서비스가 기대하는 입력과 반환 형식을 파악하는 데 유용하다.

4. **`opendevin/config.py`** — 9–65행 범위에서 `.env` 로드, 기본 설정, 환경변수와 TOML 우선순위를 읽을 수 있다. `parse_arguments()`의 `--directory`는 워크스페이스를 절대경로로 반영한다. 89–95행의 `get_fe_config()`는 설정 복사본에서 `LLM_API_KEY`를 제거하므로 서버 설정과 프런트엔드에 반환하는 설정의 경계를 보여준다.

5. **`Makefile`** — `build`, `start-backend`, `start-frontend`, `run`, `setup-config`를 비교하면 설치와 실행을 구별할 수 있다. `run`은 백엔드 포트를 기다리고, 개별 프런트엔드 타깃은 `BACKEND_HOST`를 전달한다. 설정 프롬프트의 `WORKSPACE_DIR`과 백엔드의 `WORKSPACE_BASE`가 다르다는 점도 이 파일에서 확인된다.
6. **`container/Dockerfile`** — 1–33행의 멀티스테이지 정의는 Node 빌드, 정적 산출물 복사, Python·Poetry 설치와 Uvicorn 기동을 하나로 잇는다. 로컬 `make build`와 달리 실제 프런트엔드 번들을 만드는 명령이 들어 있으므로 배포 이미지에 무엇이 포함되는지 판단할 때 기준이 된다.

# README의 Docker 경로와 Makefile의 개발 경로

## Docker로 실행
저장소 루트에서 다음은 README의 실행 절차다. Docker를 사용할 수 있어야 하며, 워크스페이스는 절대경로로 지정한다. 원본 작업 디렉터리 대신 별도의 복사본을 쓰고, Docker 소켓을 앱 컨테이너에 넘기는 구성은 신뢰할 수 있는 개발 환경에서만 사용한다.

```bash
export LLM_API_KEY='실제_공급자_키'
export WORKSPACE_DIR="$(pwd)/workspace"
docker build -t opendevin-app -f container/Dockerfile .
docker run -e LLM_API_KEY -e WORKSPACE_MOUNT_PATH="$WORKSPACE_DIR" \
  -v "$WORKSPACE_DIR:/opt/workspace_base" \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -p 3000:3000 opendevin-app
```
빌드 정의는 Node 21.7.2와 Python 3.12를 사용한다. 런타임 `WORKSPACE_BASE`는 `/opt/workspace_base`이며, 문서상 접속 주소는 `http://localhost:3000`이다. UI를 연 뒤 작업 요청과 워크스페이스 파일 조회를 사용할 수 있도록 구성돼 있지만, 위 명령을 실제로 실행하거나 과제를 완료해 보지는 않았다.

## 개발 환경에서 실행
`Makefile`은 Python 3, npm, Docker, Poetry를 검사한다. `make build`는 샌드박스 이미지를 내려받고 `poetry install --without evaluation`, `node ./scripts/detect-node-version.js`, `npm install`, `npm run make-i18n` 및 pre-commit 설치를 수행한다. 이어 `make run`을 실행하거나 두 터미널에서 `make start-backend`와 `make start-frontend`를 실행한다. 통합 타깃은 `nc`로 백엔드 포트를 확인하며 Windows에서는 종료 코드 1로 중단한다. 개별 타깃의 기본 포트는 백엔드 3000, 프런트엔드 3001이다.

**설정 적용 순서:** `opendevin/config.py`는 `.env`를 로드하고 알려진 키에서 환경변수, `config.toml`, 기본값 순으로 선택한다. `make setup-config`로 모델과 키 등을 입력할 수 있지만 프롬프트가 쓰는 `WORKSPACE_DIR`과 백엔드 조회 키 `WORKSPACE_BASE`는 다르다. 로컬 파일 조회 루트를 지정할 때는 실제로 읽는 `WORKSPACE_BASE`를 확인한다. 공급자에 따라 `LLM_MODEL`, `LLM_BASE_URL`, `LLM_EMBEDDING_MODEL`, `LLM_DEPLOYMENT_NAME`, `LLM_API_VERSION` 설정도 검토한다. 로컬 모델 관련 문서는 README의 `docs/documentation/LOCAL_LLM_GUIDE.md` 링크에서 시작한다.

# 읽기 전용 조회와 제한된 이벤트 계약부터 도입

[확인 불가] OpenDevin을 외부 애플리케이션에 라이브러리로 임베드하는 공식 절차와 에이전트 등록의 전체 계약은 확인하지 못했다. 아래는 저장소에서 실제로 확인한 분리 방식을 다른 내부 개발 도구에 적용하는 설계 제안이며, OpenDevin이 그대로 제공하는 통합 기능 목록은 아니다.

**1. 파일 검토 기능을 작업 실행과 분리한다.** `frontend/src/services/fileService.ts`의 `getWorkspace()`와 `selectFile(file)`은 에이전트 연결을 거치지 않는다. 이 구분을 참고해 다른 도구에서도 프로젝트 트리와 텍스트 미리보기를 별도 읽기 전용 API로 먼저 제공할 수 있다. `opendevin/files.py:25–41`의 빈 하위 디렉터리 생략은 제품 요구에 맞춰 결정할 사항이다. `listen.py`의 경로 결합 코드를 그대로 복제하기보다는 승인된 루트 안에 있는 파일만 읽도록 경로 검증과 요청 권한을 명시하는 편이 좋다.

**2. 액션과 결과를 별도 계약으로 유지한다.** `frontend/src/types/Message.tsx`와 `opendevin/schema/observation.py`를 참고하면 채팅에 보여줄 문장과 기계가 처리할 결과를 분리할 수 있다. 이벤트 소비자는 먼저 모의 응답과 승인된 예제 파일로 검증하고, 오류도 정상 결과와 구별해 테스트한다. `tests/test_action_serialization.py`와 `tests/test_observation_serialization.py`는 이 계약을 어디서 점검할지 찾는 출발점이지만 기존 테스트가 모든 사례를 검증한다는 뜻은 아니다.

**3. 전송, 모델 선택, 표시 상태를 따로 시험한다.** `listen.py`의 `session_manager.loop_recv(sid, agent_manager.dispatch)`는 전달 경계를, `Agent.list_agents()`와 `get_litellm_models()`는 별도 카탈로그 경계를 보여준다. 이를 참고해 다른 시스템에서도 우선 상태 표시와 모의 디스패치를 시험하고, 실제 쓰기 동작이 필요하다면 사용자 검토와 명시적 권한을 요구한다. 재연결 시 상태 복원, 모델별 설정 검증, 로그 보존 기간을 각각 결정해야 하며, 원본 저장소에 이러한 정책이 모두 구현됐다고 전제해서는 안 된다.

# 알파 운영 위험과 소스 검증이 닿지 않은 범위

[확인 불가] 저장소 실행, 이미지 빌드, 모델 호출, 테스트 및 평가 실행을 하지 않았다. 따라서 README의 알파 데모 설명과 소스에서 관찰한 분기가 실제 환경에서 항상 같은 결과를 낸다고 보장할 수 없다. 특히 `start` 이후 컨트롤러 호출, 작업 완료 기준, WebSocket 종료 시 자원 정리는 관리자 및 컨트롤러 본문 없이는 확정할 수 없다.

**작업 파일과 권한.** README는 샌드박스에 붙인 워크스페이스의 파일이 수정되거나 삭제될 수 있다고 경고한다. Docker 실행 예시는 앱 컨테이너에 호스트 Docker 소켓도 마운트한다. 샌드박스 이미지와 `ssh` 유형의 선언만으로 권한, 네트워크 격리, 수명주기가 안전하게 집행된다고 볼 수 없다. 별도의 작업 복사본을 사용하고 배포 전에 샌드박스 권한과 마운트 범위를 검토해야 한다. 파일 조회 핸들러의 본문에도 경로 범위 검사나 사용자별 접근 제한이 드러나지 않으므로 외부 공개 전에는 별도로 검토할 필요가 있다.

**비용과 데이터 보존.** README는 모델에 많은 요청을 보낼 수 있으므로 비용 상한과 사용량 모니터링을 권한다. `opendevin/logger.py:79–141`의 `LlmFileHandler`는 `logs/llm` 아래에 프롬프트와 응답용 핸들러를 두므로 로그 접근권한과 보존 정책을 확인할 필요가 있다. 반면 `message_stack`의 실제 저장 매체와 에이전트 장기 메모리는 확인되지 않았다. `get_fe_config()`가 키 하나를 제거한다는 사실도 전체 비밀 관리나 로그 비식별화를 보장하지 않는다.

**호환성과 오류 경계.** 모델 카탈로그에 이름이 있어도 공급자 자격 증명이나 과제 성능이 확인된 것은 아니다. `selectFile()`과 `select_file()`에는 각각 비정상 HTTP 응답과 파일 읽기 오류를 처리하는 별도 분기가 보이지 않는다. 또 `websocket_endpoint()`의 TODO는 같은 SID로 재접속할 때 기존 에이전트를 재사용하는 문제를 지적하지만 구현을 확인한 것은 아니다. `WORKSPACE_DIR`과 `WORKSPACE_BASE`의 설정 키 차이까지 고려해, 실행 문제가 발생하면 먼저 포트와 적용 설정, 파일 응답을 분리해 점검하는 편이 좋다.

# 미확인 호출 그래프, 설정 소비처, 테스트의 순서로 확인

[확인 불가] 아래 경로는 검증된 호출의 다음 연결점이거나 제공 자료가 후보로 가리키는 파일이다. 본문을 읽지 않은 경로의 클래스와 구현 동작은 확정하지 않는다. 후속 분석에서는 각 단계마다 실제 호출자, 수신 객체, 전달 인자와 결과를 기록하면 문서상의 의도와 코드의 동작을 구별하기 쉽다.

1. **기동과 UI 호출부부터 보완한다.** `frontend/package.json`에서 `start` 스크립트의 실제 명령과 `BACKEND_HOST`가 전달되는 경로를 확인한다. 이어 `frontend/src/components/Files.tsx`에서 파일 선택 이벤트가 `fileService.ts`의 `selectFile(file)`로 이어지는지, 경로 문자열의 출처와 오류 표시 방식은 무엇인지 추적한다. `Development.md`와 대조하면 로컬 기동 명령 및 선행 산출물도 구분할 수 있다.

2. **작업 이벤트의 실제 수신자를 찾는다.** `opendevin/server/session/manager.py`와 `opendevin/server/agent/manager.py`에서 `loop_recv`의 입력 형식, `dispatch`가 받는 인자, `start`의 처리 분기, 연결 종료 시 정리를 확인한다. 이어 `agenthub/monologue_agent/agent.py`, `opendevin/llm/llm.py`에서 프롬프트 생성과 결과 변환을, `opendevin/controller/command_manager.py`에서 샌드박스 설정의 소비 지점을 확인한다. 목표는 에이전트 능력을 추정하는 것이 아니라 등록부터 정리까지 증거로 연결하는 것이다.

3. **보존 범위와 검증 기준을 찾는다.** `opendevin/server/session/msg_stack.py`와 `agenthub/monologue_agent/utils/memory.py`에서 메시지 삭제, 프로세스 재시작, 재접속이 각각 어떤 데이터를 남기는지 살펴본다. `opendevin/agent.py`에서는 등록 계약을, `tests/test_action_serialization.py`와 `tests/test_observation_serialization.py`에서는 입력·출력 일치 조건을 확인한다. 이후 `evaluation/regression/run_tests.py`와 `evaluation/regression/cases/hello-world/test_hello_world.py`를 대조해 과제 준비, 채점, 성공 판정의 경계를 문서화한다. 경로나 의존성이 존재한다는 사실과 테스트가 실제로 통과했다는 결과는 끝까지 구분한다.
