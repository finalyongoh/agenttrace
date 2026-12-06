# OpenDevin: 자연어 개발 과제를 액션과 관찰로 처리하는 알파 환경

OpenDevin은 사용자가 자연어로 개발 과제를 입력하면 에이전트가 작업공간의 파일을 다루고 명령 실행 결과를 살피며 반복적으로 작업하도록 설계된 오픈소스 소프트웨어 개발 환경이다. README는 자율 소프트웨어 엔지니어 Devin의 접근을 재현하고 발전시키는 것을 목표로 제시한다. 이 목표와 구현 범위는 구분해야 한다. 제공된 코드에서 확인되는 것은 과제 수신, 반복 상태 구성, 파일 읽기·쓰기, 명령 백엔드 위임 등이며, 프로젝트는 README 기준 알파 단계다.

아키텍처는 React 프런트엔드, FastAPI 서버, 세션별 에이전트 실행 계층으로 나뉜다. Uvicorn의 시작 대상인 `opendevin.server.listen:app`은 HTTP 파일 조회와 WebSocket 진입을 제공한다. `opendevin/server/agent/agent.py`의 `AgentUnit`은 선택한 에이전트와 LLM으로 컨트롤러를 구성하고, `opendevin/controller/agent_controller.py`의 `AgentController.start_loop`는 과제 문자열에서 `Plan`과 `State`를 만들어 반복을 관리한다.

이 프로젝트에서 읽어볼 만한 기술적 특징은 모델의 의사결정과 도구 실행을 분리한다는 점이다. `opendevin/agent.py`의 `Agent.step`은 `State`를 받아 `Action`을 반환하는 확장 계약이고, 실행 결과는 `Observation`으로 표현된다. 명령 실행은 `CommandManager` 뒤로 분리되며 Docker 계열과 로컬 백엔드를 선택할 수 있다. 모델 목록에는 LiteLLM이 쓰이고 기본 에이전트는 `MonologueAgent`다. 모델 호출의 재시도·오류 처리 전체가 확인된 것은 아니다.

추천 독자는 에이전트 프레임워크의 제어 루프를 공부하는 개발자, 세션과 이벤트 직렬화 경계를 설계하는 백엔드 개발자, 개발 에이전트를 비교 평가하려는 연구자다. 실행을 먼저 체험하려는 독자는 중요한 파일이 없는 전용 작업공간과 모델 사용량 한도를 준비하는 편이 좋다. README는 마운트된 파일이 수정·삭제될 수 있다고 경고한다. 브라우저 기능이나 평가 파이프라인이 필요하다면 README의 목표를 현재 동작의 증거로 삼지 말고 해당 구현을 별도로 확인해야 한다.

# 한 번의 코드 응답으로 끝나지 않는 개발 작업을 다루는 방법

개발 과제는 한 번의 코드 생성으로 끝나지 않는 경우가 많다. 기존 파일을 읽어 맥락을 파악하고, 변경을 적용하고, 명령 결과를 보고 다음 작업을 결정해야 한다. OpenDevin이 해결하려는 문제는 이 과정에서 사용자와 모델 사이에 흩어지는 파일·명령·실행 결과를 하나의 작업 흐름으로 연결하는 것이다. README의 자율 소프트웨어 엔지니어는 이러한 방향을 가리키며, 모든 복합 과제가 성공한다는 검증 결과를 의미하지 않는다.

`opendevin/server/agent/agent.py`의 `AgentUnit.start_task`는 클라이언트의 `args.task`를 `AgentController.start_loop`에 넘긴다. `opendevin/controller/agent_controller.py:112–123`의 루프는 과제 문자열로 `Plan`과 `State`를 새로 만들고, 완료 신호를 받거나 반복 한도에 도달할 때까지 `step`을 호출한다. 자연어 과제가 단발 모델 요청에 그치지 않고 반복 제어의 시작점이 되는 것이다. 다만 완료 조건의 구체적 판정은 제공된 `step` 후반부에서 확인되지 않았다.

또 다른 문제는 사용자가 보는 작업공간과 에이전트가 조작하는 작업공간 사이의 경계다. `frontend/src/services/fileService.ts`의 `getWorkspace`와 `selectFile`은 HTTP로 트리와 파일 내용을 조회한다. 에이전트 측에는 별도로 `opendevin/action/fileop.py`의 `FileReadAction.run`, `FileWriteAction.run`이 있어 파일 작업 결과를 관찰 객체로 반환한다. 브라우저에서 파일을 여는 요청과 에이전트가 다음 판단에 활용할 파일 작업은 같은 경로가 아니다.

실행 결과 역시 단순 텍스트가 아니라 후속 처리를 위한 정보로 다뤄진다. `opendevin/schema/action.py`는 명령 실행 `RUN`과 백그라운드 명령 종료 `KILL`을 구분한다. `opendevin/controller/command_manager.py`는 즉시 실행의 종료 코드·출력과 백그라운드 실행의 명령 ID를 `CmdOutputObservation`으로 표현한다. 이 설계는 예컨대 검증 명령의 결과를 다음 판단에 연결할 기반을 제공한다. 다만 테스트 성공률, 복잡한 과제의 완수 범위, 웹 브라우저 자동화의 실제 실행은 현재 근거로 판단할 수 없다.

# 과제 시작부터 파일 조작과 명령 결과 수집까지의 다섯 기능

1. **자연어 개발 과제 실행:** `opendevin/server/agent/agent.py:137–156`의 `AgentUnit.start_task`가 `args.task`를 추출해 컨트롤러 루프에 전달한다. `opendevin/controller/agent_controller.py:112–123`은 `Plan(task)`과 `State(plan)`을 만든 뒤 반복을 제어한다. 작은 코드 수정처럼 목표를 한 문장으로 정의하는 작업의 진입점이며, 과제 누락이나 컨트롤러 부재는 오류로 처리한다.

2. **웹에서 작업공간 탐색:** `frontend/src/services/fileService.ts:6–16`의 `getWorkspace()`는 `/api/refresh-files`를, `selectFile(file)`은 `/api/select-file`을 호출한다. `opendevin/server/listen.py:118–129`의 `refresh_files`는 `WORKSPACE_BASE` 기준 트리를 직렬화하고, `select_file`은 파일의 읽기 결과를 `code`로 반환한다. 사용자는 이 경로로 작업 대상의 구조와 내용을 확인할 수 있다.

3. **에이전트의 구조화된 파일 읽기·쓰기:** `opendevin/action/fileop.py:10–43`의 `resolve_path`는 `/workspace/` 접두어가 있으면 제거하고 `WORKSPACE_BASE`와 결합한다. `FileReadAction.run`과 `FileWriteAction.run`은 해당 경로를 UTF-8로 직접 열고 각각 결과를 관찰 객체로 나타낸다. 웹 파일 탐색과 달리 이 기능은 에이전트 액션이며 `CommandManager`를 거치지 않는다.

4. **즉시·백그라운드 명령 관리:** `opendevin/controller/command_manager.py`의 `run_command`는 `background` 값에 따라 `shell.execute` 또는 `shell.execute_in_background`를 사용하는 경로를 선택한다. 즉시 실행은 출력과 종료 코드를 반환하고, 백그라운드 실행은 명령 ID를 제공한다. `kill_command`는 백그라운드 종료를 위임하며 `get_background_obs`는 비어 있지 않은 로그만 돌려준다. 시간이 걸리는 개발 검증 명령의 출력을 별도로 관찰할 수 있는 구조다.

5. **모델과 에이전트 선택:** `opendevin/server/listen.py`의 `get_litellm_models`는 LiteLLM 모델 목록과 비용 표의 키를 합쳐 중복을 제거하고, `get_litellm_agents`는 `Agent.list_agents()`를 반환한다. `AgentUnit.create_controller`는 요청 또는 기본 설정에서 모델과 에이전트를 선택하고 서버 측 자격 증명으로 LLM을 구성한다. 동일한 과제 입력 경로에서 구현체를 비교할 수 있지만, 목록에 등장하는 모델이 모두 동일한 품질이나 호환성을 가진다는 뜻은 아니다.

# 시작 명령에서 WebSocket 세션과 컨트롤러 반복까지

[확인 불가] WebSocket 관리자 내부 전달, `step` 후반부, 최종 송신은 제공된 창으로 연결할 수 없다. **기동은 별도 경로다.** `Makefile`의 `make build`는 도구 검사 → 샌드박스 이미지 가져오기 → `poetry install --without evaluation` → 프런트엔드 `npm install`과 `npm run make-i18n` → pre-commit 훅 설치 순이다. 로컬 타깃은 의존성과 개발 환경을 준비하며 `npm run build`를 호출하지 않는다. 반면 `docker build -t opendevin-app -f container/Dockerfile .`은 Node 단계에서 `npm run make-i18n && npm run build`를 수행하고 `frontend/dist`를 Python 런타임에 담은 앱 이미지를 만든다.

**프로세스 초기화:** `make run`은 Windows에서 코드 1로 중단한다. 그 외에는 `poetry run uvicorn opendevin.server.listen:app --port 3000`을 백그라운드로 띄우고 `nc -z localhost 3000`이 성공할 때까지 명시적 시간 제한 없이 대기한 뒤 `frontend`에서 `npm run start -- --port 3001`을 실행한다. `frontend/package.json`의 `scripts.start` 본문은 미확인이다. 컨테이너 Uvicorn은 `0.0.0.0:3000`에 바인딩한다. 대상 모듈 `opendevin/server/listen.py`는 `agenthub`를 등록 목적으로 가져오고 `app = FastAPI()`와 CORS를 구성하며 `./frontend/dist`를 정적 마운트한다.

**연결 등록:** `opendevin/server/listen.py:34`의 `websocket_endpoint`는 `await websocket.accept()` 후 `get_sid_from_token(websocket.query_params.get('token') or '')`으로 `opendevin/server/auth/auth.py`에 토큰 문자열을 전달한다. 반환 SID가 `''`이면 등록하지 않고 반환한다. 유효하면 `session_manager.add_session(sid, websocket)` → `agent_manager.register_agent(sid)` → `await session_manager.loop_recv(sid, agent_manager.dispatch)` 순이다. 마지막 호출의 수신자는 세션 관리자이며, 넘기는 콜백은 에이전트 관리자의 메서드다. 그 콜백이 `AgentUnit.dispatch`를 호출하는 본문은 보이지 않는다.

**초기화 및 과제:** `opendevin/server/agent/agent.py`의 `AgentUnit.dispatch`는 `None`을 오류로 처리하고 INIT과 START를 구분한다. INIT은 기존 컨트롤러가 있으면 재생성을 건너뛴다. 새 구성에서는 `create_controller`가 `opendevin/llm/llm.py`의 `LLM`을 만들고 `opendevin/agent.py`의 `Agent.get_cls`로 선택한 구현체를 컨트롤러에 전달한다. 구성 실패는 오류로 응답한다. START의 `start_task`는 `start_event['args']['task']`를 읽어 `self.controller.start_loop(task)`를 비동기 작업으로 만들어 기다린다. `task` 키가 없거나 컨트롤러가 없으면 시작하지 않는다.

**반복과 이벤트:** `opendevin/controller/agent_controller.py:112–138`에서 `plan = Plan(task)`, `self.state = State(plan)` 뒤 `finished = await self.step(i)`를 반복한다. 참이면 중단하고, 예외는 기록 후 다시 던져 `start_task`가 클라이언트 오류로 보고한다. `step`은 문자 한도를 초과하면 예외를 내고, 아니면 `self.command_manager.get_background_obs()`로 `command_manager.py`의 로그를 받아 `self.add_history(NullAction(), obs)`와 콜백 호출을 수행한다. 등록된 `AgentUnit.on_agent_event`는 Null 이벤트를 제외하고 `event.to_dict()`를 `asyncio.create_task(self.send(event_dict), name='send event in callback')`으로 예약한다. `send`는 `await session_manager.send(self.sid, data)`에 SID와 사전을 넘긴다. 콜백 실행 본문, 에이전트 호출·액션 실행·종료 정리, 소켓 최종 송신은 미확인이다.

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
    M["Makefile"] --> F["npm Frontend"]
    M --> B["FastAPI Backend on Uvicorn"]
    F --> W["Authenticated WebSocket"]
    B --> W
    W --> S["Session and Agent Manager"]
    S -. "Event routing not verified" .-> T["Task Start Event"]
    T --> C["Controller Iteration Loop"]
    C --> P["Controller Step"]
    P -. "Later behavior not verified" .-> A["Action Execution and Cleanup"]
```

# 웹 전송, 에이전트 선택, 도구 실행의 책임 분리

**웹과 세션:** `opendevin/server/listen.py`는 HTTP API와 `/ws` 진입점을 한 FastAPI 앱에 둔다. 파일 조회와 모델 목록 등은 HTTP에서 처리하고, WebSocket은 토큰에서 얻은 SID와 연결 객체를 세션 관리자에 전달한다. 에이전트 관리자의 `dispatch`는 수신 루프에 콜백으로 전달된다. 이 경계에서는 연결을 다루는 메서드와 에이전트 실행을 담당하는 객체를 구분할 수 있지만, 관리자 내부의 메시지 검증이나 생명주기까지 확인된 것은 아니다.

**에이전트 구성과 제어:** 서버 모듈이 `agenthub`를 가져와 구현체를 등록하고, `opendevin/server/agent/agent.py`의 `AgentUnit.create_controller`는 `Agent.get_cls`로 등록된 구현을 선택한다. 모델 설정으로 만든 LLM과 선택된 에이전트가 컨트롤러 구성에 쓰인다. `opendevin/controller/agent_controller.py`는 과제별 상태와 반복 한도를 담당한다. 에이전트 구현체의 판단 계약과 과제 반복·이력 관리의 책임이 같은 클래스에 놓이지 않는 구조다.

**도구와 실행 백엔드:** `opendevin/controller/command_manager.py:13–29`의 초기화는 `SANDBOX_TYPE`에 따라 `DockerExecBox`, `LocalBox`, `DockerSSHBox`를 `self.shell`에 할당한다. 알 수 없는 값은 `ValueError`로 거부한다. 명령 도구는 이 백엔드에 실행을 맡기지만, `opendevin/action/fileop.py`의 파일 액션은 작업공간 경로를 계산한 뒤 파일을 직접 연다. 도구 계층 전체가 하나의 샌드박스 호출을 거친다고 이해하면 이 차이를 놓치게 된다.

**전송 계약과 화면 상태:** `AgentUnit.on_agent_event`가 Null 이벤트를 제외하고 직렬화한 사전을 보내면 프런트엔드 쪽 데이터 형식은 `frontend/src/types/Message.tsx`에 정의된다. `ActionMessage`는 `action`과 `args`, `ObservationMessage`는 `observation`, `content`, `extras`를 구분한다. `frontend/src/state/chatSlice.ts`는 채팅 메시지와 어시스턴트 타이핑 큐를 별도로 관리한다. 이 화면 상태는 컨트롤러의 `State`나 서버의 SID별 메시지 스택과 같은 저장소가 아니므로, 화면에 보이는 이력과 에이전트에 제공되는 실행 맥락을 동일시해서는 안 된다.

```mermaid
flowchart LR
    UI["Web UI"] <-->|HTTP and WebSocket| API["FastAPI"]
    API <-->|Session events| UNIT["AgentUnit"]
    UNIT -->|Creates one per session| CTRL["Agent Controller"]
    CTRL -->|Emits| ACT["Action"]
    ACT -->|Dispatched by| CMD["CommandManager"]
    CMD -->|Delegates execution| BACK["Command Execution Backend"]
    BACK -->|Returns results| CMD
    CMD -->|Produces| OBS["Observation"]
    OBS -->|Feeds control loop| CTRL
    ACT -->|Forwarded to UI| UNIT
    OBS -->|Forwarded to UI| UNIT
```

# 등록 기반 에이전트 교체와 액션·관찰 피드백

[확인 불가] 실제 프롬프트 조립, 모델 호출, 응답 파싱의 전체 경로는 제공된 소스에서 확인되지 않는다. 구조적으로는 `opendevin/agent.py:39–44`의 `Agent.step(state) -> Action`이 구현별 판단을 교체하는 계약이다. 해당 기본 메서드 본문은 `pass`이며, 서버는 `Agent.get_cls`로 등록 이름에 대응하는 구현을 찾는다. 이는 등록 기반 선택과 의존성 주입으로 해석할 수 있지만, 플러그인 자동 탐색이나 동적 재로딩까지 의미하지 않는다.

`opendevin/server/agent/agent.py`의 `AgentUnit.create_controller`는 요청의 빈 문자열 인자를 제거한 뒤 `AGENT`와 `LLM_MODEL`을 요청 또는 설정 기본값에서 선택한다. 반면 `LLM_API_KEY`와 `LLM_BASE_URL`은 서버 설정에서 읽어 LLM 생성자에 전달한다. 선택 가능한 동작 정책과 서버가 소유하는 자격 증명이 서로 다른 입력 경로에 있다는 점이 중요하다. LiteLLM으로 모델 목록을 제공하는 코드는 확인되지만 `opendevin/llm/llm.py`의 호출 옵션과 재시도 정책은 별도 검토 대상이다.

기본 구현인 `agenthub/monologue_agent/agent.py:194–205`의 `step`은 `self._initialize(state.plan.main_goal)`을 호출하고 `state.updated_info`에서 이전 액션·관찰 쌍을 순회하기 시작한다. `agenthub/planner_agent/agent.py:26–37`의 docstring은 종료 상태에서 `AgentFinishAction`, 다른 상태에서 계획 프롬프트를 사용한다고 설명한다. `agenthub/codeact_agent/codeact_agent.py:85–95`의 docstring은 명령을 요청해서 `CmdRunAction` 또는 잘못된 출력에 대한 `AgentEchoAction`을 반환한다고 설명한다. 후자의 두 설명은 실행 분기나 파서 검증을 대신하지 않는다.

피드백 패턴은 컨트롤러 상태와 구조화된 도구 결과에서 드러난다. 컨트롤러는 백그라운드 관찰을 이력과 콜백에 전달하고, `update_state_after_step`은 `updated_info`를 비우는 역할을 한다. 별도로 `opendevin/action/agent.py:21–25`의 회상 액션은 `controller.agent.search_memory(self.query)` 결과를 `AgentRecallObservation`으로 감싼다. 이 호출은 기억 조회의 확장점을 보여 주지만, 어떤 데이터를 저장하는지, 재시작 후 복원되는지, 기본 에이전트가 매 단계마다 이를 사용하는지는 입증하지 않는다.

# 실행 경로를 파악하는 데 우선 읽을 여섯 파일

1. **`Makefile`** — 저장소 루트의 개발 시작점이다. 20–35행의 `build`는 준비 작업 순서를, 105행 이후는 Uvicorn 및 npm 시작 방법을 보여 준다. `setup-config-prompts`는 모델과 자격 증명을 임시 TOML에 기록한다. 로컬 빌드라는 이름만 보고 정적 프런트엔드도 생성된다고 가정하지 말고 실제 npm 타깃을 확인해야 한다.

2. **`container/Dockerfile`** — 1–34행의 다단계 구성은 Node 21.7.2 프런트엔드 빌드와 Python 3.12 런타임을 구분한다. 앞 단계에서 생성한 `dist`를 런타임의 `frontend/dist`로 옮긴다. `WORKSPACE_BASE=/opt/workspace_base`와 포트 3000 바인딩을 `listen.py`의 정적 마운트 및 README의 호스트 마운트 예시와 같이 읽으면 배포 경계를 이해할 수 있다.

3. **`opendevin/server/listen.py`** — 13–26행은 `agenthub` 등록과 FastAPI·CORS 설정, 32–42행은 WebSocket 등록과 관리자 연결을 보여 준다. 118–129행의 파일 API와 132–137행의 정적 서빙까지 한 모듈에 있다. 본문을 읽을 때 HTTP 요청과 WebSocket 이벤트가 서로 다른 처리 경로라는 점을 구분해야 한다.

4. **`opendevin/server/agent/agent.py`** — `AgentUnit.dispatch`가 INIT·START·CHAT을 구분하고, `create_controller`가 실행 객체를 구성한다. 137–156행의 `start_task`는 사용자 과제를 루프로 전달하며, 158–171행의 `on_agent_event`는 Null 이벤트를 제외한 데이터를 직렬화해 송신 예약한다. 클라이언트 입력과 내부 상태 사이 변환을 확인할 첫 파일이다.

5. **`opendevin/controller/agent_controller.py`** — 112–123행의 `start_loop`에서 과제 상태가 초기화되고 반복·완료·예외가 관리된다. 127–138행의 `step` 시작부에서 문자 수 한도와 백그라운드 관찰 처리를 확인할 수 있다. 이후 액션 실행과 정리 순서는 제공된 창 밖이므로 전체 파일을 이어서 읽어야 한다.

6. **`opendevin/controller/command_manager.py`** — 13–29행의 백엔드 선택과 31–52행의 즉시·백그라운드 실행 분기가 핵심이다. 즉시 실행 결과를 `CmdOutputObservation`으로 변환하는 코드와 `get_background_obs`의 로그 수집 계약을 같이 보면 도구를 교체할 때 유지해야 할 경계를 파악할 수 있다.

# Docker 실행과 로컬 개발 실행을 구분하는 설정 절차

**Docker 경로:** README는 호스트에 Docker를 준비하고, 저장소 루트에서 `container/Dockerfile`로 앱 이미지를 빌드하도록 안내한다. `WORKSPACE_DIR`는 절대 경로여야 한다. 아래는 README 예시에서 경로를 인용 처리한 것으로, 키는 자리표시자다. 실제 실행 절차는 제공된 문서에 근거하며 이 분석에서 실행하지 않았다.

```bash
export LLM_API_KEY='<provider-api-key>'
export WORKSPACE_DIR="$(pwd)/workspace"
docker build -t opendevin-app -f container/Dockerfile .
docker run -e LLM_API_KEY -e WORKSPACE_MOUNT_PATH="$WORKSPACE_DIR" \
  -v "$WORKSPACE_DIR:/opt/workspace_base" \
  -v /var/run/docker.sock:/var/run/docker.sock -p 3000:3000 opendevin-app
```

README의 접속 주소는 `http://localhost:3000`이다. 위 명령은 작업공간을 컨테이너에 연결하고 호스트 Docker 소켓도 전달한다. 소켓 마운트에는 강한 호스트 권한이 따를 수 있으므로 신뢰하는 환경에서만 사용하고, 작업공간에는 비밀이나 원본 대신 변경을 허용한 복사본을 두는 편이 좋다. 호스트별 샌드박스 기동 권한과 마운트 작동은 별도로 확인해야 한다.

**로컬 개발 경로:** `Makefile`은 Python 3, npm, Docker, Poetry를 검사하며 프런트엔드 설치에는 Node, 통합 시작의 포트 검사에는 `nc`가 쓰인다. `make build`는 `docker pull ghcr.io/opendevin/sandbox`, `poetry install --without evaluation`, 프런트엔드 `npm install`과 `npm run make-i18n` 등을 수행한다. 이후 `make setup-config`와 `make run`이 제공된다. 통합 실행은 백엔드 3000과 프런트엔드 3001을 사용하며 Windows에서는 `make start-backend`와 `make start-frontend`를 따로 실행하도록 안내한다.

**설정 확인:** `opendevin/config.py`는 `.env`를 로드한 뒤 알려진 키에 환경 변수 → `config.toml` → 기본값 순서를 적용한다. 모델에 따라 `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_EMBEDDING_MODEL`, `LLM_DEPLOYMENT_NAME`, `LLM_API_VERSION`을 검토한다. `make setup-config`가 기록하는 `WORKSPACE_DIR`와 서버의 `WORKSPACE_BASE`는 이름이 다르므로 로컬에서는 `WORKSPACE_BASE`의 실제 값을 확인해야 한다. CLI `--directory` 덮어쓰기 경로는 존재하지만 이를 Uvicorn 옵션으로 바로 넘길 수 있다고 가정하지 말아야 한다. 기동 후에는 웹에서 예상 작업공간을 확인하고 작은 개발 과제로 점검하는 것이 적절하다.

# 에이전트 계약과 도구 어댑터를 분리해 이식하기

[확인 불가] 외부 프로젝트용 SDK, 설치 가능한 플러그인 배포 방식, 안정적인 공개 확장 API는 제공된 자료에서 확인되지 않는다. 아래는 저장소 내부 경계를 다른 코드베이스에 적용하는 설계 제안이다. 가장 작은 출발점은 `opendevin/agent.py`의 `Agent.step(state) -> Action`이다. 과제와 이전 관찰을 상태로 넘기고 다음 행동을 구조화된 값으로 받도록 해, 판단 정책과 실행기의 변경이 서로 영향을 덜 주게 한다.

새 정책을 추가하려면 `AgentUnit.create_controller`가 `Agent.get_cls`로 구현을 선택하는 경계를 참고할 수 있다. 예컨대 사내 문서 변경을 제안하는 에이전트라면 읽기와 변경 제안만 표현하는 액션부터 정의하고, 실제 쓰기는 별도 승인 경로에 둔다. 프롬프트와 파서를 검증하려면 `MonologueAgent.step`의 상태 입력을 비교하되, PlannerAgent와 CodeActAgent의 docstring을 그대로 구현 명세로 삼지 말고 실제 반환 분기와 등록 방식을 먼저 확인해야 한다.

도구 어댑터는 `opendevin/controller/command_manager.py`를 참고할 수 있다. 같은 실행 인터페이스를 재현한다면 `execute`의 종료 코드·출력, `execute_in_background`의 작업 ID, `kill_background`, `background_commands` 조회의 계약을 함께 정의한다. 명령 결과를 공통 관찰 형식으로 바꾸면 상위 루프와 UI는 백엔드 세부사항에 덜 의존한다. 반대로 `opendevin/action/fileop.py`의 파일 작업은 직접 호출이므로, 이식 시 명령 백엔드만 제한하고 파일 접근도 자동으로 제한됐다고 판단해서는 안 된다.

전송 계약은 `frontend/src/types/Message.tsx`와 `AgentUnit.on_agent_event`를 짝으로 읽어 설계할 수 있다. 먼저 액션과 관찰의 필드, Null 이벤트 처리, 세션별 라우팅을 명세하고 외부 연결 없이 테스트한다. `tests/test_action_serialization.py`와 `tests/test_observation_serialization.py`는 저장소에서 참고할 위치지만 실제 검증 조건은 미확인이다. 새 프로젝트에서는 경로 제한, 상태 초기화, 예외 전달, 연결 종료와 작업 정리도 각각 검증해야 하며, 이 항목들이 원본에 모두 보장된다고 가정하지 않는 편이 좋다.

# 알파 소프트웨어의 운영 위험과 정적 분석의 경계

[확인 불가] 빌드, 서버 접속, 모델 요청, 테스트는 실제로 실행하지 않았다. README는 알파 단계와 빠른 변경 속도를 명시하므로 이 보고서의 경로와 명령은 제공된 스냅샷에만 해당한다. `pyproject.toml`의 pytest 선언이나 `evaluation/regression/run_tests.py`의 존재는 통과 결과가 아니다. Playwright 의존성과 `opendevin/schema/action.py`의 `BROWSE` 선언도 브라우저 액션이 런타임에 정상 작동함을 보여 주지 않는다.

**작업공간 보호:** README는 Docker 샌드박스를 사용해도 연결된 파일이 수정·삭제될 수 있다고 경고한다. `opendevin/action/fileop.py`의 파일 액션은 `CommandManager`를 거치지 않으며, `LocalBox` 선택지도 있다. 제공된 `resolve_path`와 `select_file` 코드 창에서는 경로를 결합한 뒤 최종 경로가 작업공간에 포함되는지 검사하는 부분이 보이지 않는다. 상위 검증이나 배포 통제가 있는지는 별도 확인이 필요하며, 이 발췌만으로 격리 보장을 주장할 수 없다.

**비용과 데이터:** README는 반복적인 LLM 프롬프트로 비용이 발생할 수 있다고 안내한다. `opendevin/logger.py:78–132`의 `LlmFileHandler`는 프롬프트·응답을 파일에 쓰도록 구성되므로 운영 시 보존 위치, 권한, 민감정보 포함 가능성을 점검해야 한다. 실제 모델 호출에서 언제 로깅되는지는 미확인이다. `get_fe_config`가 `LLM_API_KEY`를 제외한다는 사실 역시 모델 입력, 로그, 메시지 이력에 비밀이 들어가지 않는다는 보장은 아니다.

**생명주기와 오류:** `opendevin/server/listen.py`에는 동일 SID 재접속 시 같은 에이전트에 연결하는 관리가 필요하다는 TODO가 있다. `SessionManager.loop_recv`, `AgentManager.dispatch`, `AgentController.step`의 후반 본문 없이는 입력 검증, 연결 해제 시 취소·정리, 완료 신호 산출을 단정할 수 없다. SID별 메시지 API의 존재도 재시작 뒤 복구를 보장하지 않는다. 별도로 `make run`의 `nc` 대기에는 타임아웃이 보이지 않고, 작업공간 설정 키 불일치 가능성도 있으므로 기동 결과와 실제 기준 경로를 모두 확인해야 한다.

# 수신·실행·저장 경계의 남은 질문을 확인하는 순서

[확인 불가] 다음 항목은 추가 조사 계획이며, 아직 확인하지 못한 동작을 결론으로 제시하지 않는다. **첫째, WebSocket 수신 경로를 잇는다.** `opendevin/server/session/manager.py`의 `loop_recv`가 어떤 형식의 메시지를 파싱하고, `opendevin/server/agent/manager.py`의 `dispatch`에 어떤 SID·이벤트 인자를 넘기는지 추적한다. 이어 `AgentUnit.dispatch`까지 실제 호출식을 대조하고 잘못된 입력과 연결 종료 때 어떤 처리가 수행되는지 확인한다.

**둘째, 루프의 후반부를 확인한다.** `opendevin/controller/agent_controller.py` 139행 이후에서 `Agent.step` 호출에 전달되는 `State`, 반환된 액션의 실행 위치, `Observation`의 이력 반영 및 완료 반환값을 차례로 기록한다. `_run_callbacks` 본문과 `opendevin/server/session/manager.py`의 `send`를 함께 읽으면 `on_agent_event`가 예약한 데이터가 소켓에 도달하는 조건과 송신 실패 처리도 확인할 수 있다.

**셋째, 모델·저장 정책을 구분한다.** `opendevin/llm/llm.py`에서는 LiteLLM 호출, 재시도, 오류 변환, 로그 호출 여부를 확인한다. `opendevin/server/session/msg_stack.py`에서는 SID별 메시지의 저장 매체와 삭제·복구 조건을, `agenthub/monologue_agent/utils/memory.py`에서는 `search_memory`가 조회하는 데이터와 수명을 살핀다. 이 두 경로는 `frontend/src/utils/storage.tsx`의 `ALL_SETTINGS` 캐시와 분리해 분석해야 한다.

**넷째, 검증 가능한 실행 기준을 만든다.** `frontend/package.json`의 `scripts.start`를 확인해 로컬 개발 서버의 실제 기동 방식과 정적 `dist` 사용 조건을 구분한다. `evaluation/regression/run_tests.py`는 인자 파서 이후의 케이스 준비와 판정 방식을 먼저 읽고, `tests/test_action_serialization.py`와 `tests/test_observation_serialization.py`를 열어 어떤 필드를 검증하는지 확인한다. 이후 전용 작업공간에서 시작·파일 조회·작은 과제를 순서대로 점검하고, 성공 여부뿐 아니라 사용한 설정과 변경 파일을 기록하면 정적 근거와 실행 관찰을 구분할 수 있다.
