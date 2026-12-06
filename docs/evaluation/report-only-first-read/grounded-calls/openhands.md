# OpenDevin 프로젝트 개요

OpenDevin은 복잡한 엔지니어링 작업을 수행할 수 있는 자율 AI 소프트웨어 엔지니어인 Devin을 복제하고 향상시키기 위한 오픈 소스 프로젝트입니다. 이 프로젝트는 사용자가 소프트웨어 개발 작업에서 AI와 협력할 수 있도록 다양한 도구와 기술을 활용하는 데 중점을 두고 있습니다. 주요 기술로는 FastAPI, Docker, React, 그리고 litellm 라이브러리가 포함되어 있습니다. OpenDevin의 아키텍처는 모듈화되어 있으며, 각 구성 요소는 서로 독립적으로 작동하면서도 효율적으로 상호작용합니다. 이 프로젝트는 소프트웨어 엔지니어링에 관심이 있는 개발자, 연구자 및 AI 애호가를 대상으로 하며, 커뮤니티의 협력을 통해 Devin의 기능을 확장하고 혁신하는 것을 목표로 하고 있습니다.

# OpenDevin의 문제 해결 목표

OpenDevin은 자율 AI 소프트웨어 엔지니어인 Devin의 기능을 복제하고 향상시키는 것을 목표로 합니다. 이 프로젝트는 코드 LLM이 실제 시나리오에서 직면하는 여러 가지 문제를 해결하고자 합니다. 특히, 소프트웨어 개발 과정에서의 협업을 통해 사용자가 AI와 함께 작업할 수 있는 환경을 조성하는 데 중점을 두고 있습니다. 

Devin은 복잡한 엔지니어링 작업을 수행할 수 있는 능력을 가지고 있지만, 이를 실제로 구현하기 위해서는 다양한 도구와 기술이 필요합니다. OpenDevin은 이러한 도구들을 통합하여 사용자가 AI와 상호작용할 수 있는 플랫폼을 제공합니다. 

또한, OpenDevin은 커뮤니티의 피드백을 통해 지속적으로 개선되고 있으며, 이는 코드 LLM의 한계를 극복하고 더 나은 소프트웨어 개발 도구를 제공하는 데 기여합니다. 이 프로젝트는 소프트웨어 엔지니어링의 복잡성을 줄이고, 개발자들이 더 효율적으로 작업할 수 있도록 돕는 것을 목표로 하고 있습니다.

# OpenDevin의 주요 기능

OpenDevin은 다음과 같은 핵심 기능을 제공합니다:

1. **웹소켓 기반의 실시간 통신**: `opendevin/server/listen.py`의 `/ws` 엔드포인트를 통해 클라이언트와 서버 간의 실시간 통신을 지원합니다. 이를 통해 사용자는 AI와 즉각적으로 상호작용할 수 있습니다.

2. **세션 관리**: `get_messages` 함수는 특정 세션 ID에 대한 메시지를 검색하여 사용자와 AI 간의 대화를 관리합니다. 이 기능은 `message_stack`을 활용하여 저장된 메시지를 가져옵니다.

3. **JWT 인증**: `get_token` 함수는 웹소켓 연결을 시작할 때 필요한 JWT 토큰을 생성하여 인증을 처리합니다. 이는 보안성을 높이는 데 기여합니다.

4. **프론트엔드와의 통합**: React를 사용하여 구축된 프론트엔드는 사용자 인터페이스를 제공하며, 사용자가 AI 에이전트와 상호작용할 수 있는 채팅 인터페이스를 포함합니다. 이 부분은 `frontend/src/App.tsx`에서 구현되어 있습니다.

5. **상태 관리**: Redux를 사용하여 채팅 메시지의 상태를 관리하며, 실시간 업데이트와 상호작용을 가능하게 합니다. 이 기능은 `frontend/src/state/chatSlice.ts`에서 구현되어 있습니다.

6. **Docker를 통한 배포**: OpenDevin은 Docker를 사용하여 일관된 배포 환경을 제공합니다. `container/Dockerfile`에서 프론트엔드와 백엔드 구성 요소의 빌드 프로세스를 정의하고 있습니다.

# OpenDevin의 실행 흐름

OpenDevin의 실행 흐름은 다음과 같습니다:

1. **서버 시작**: `Makefile`의 `run` 명령어를 통해 백엔드 서버가 시작됩니다. 이 과정에서 `uvicorn`을 사용하여 FastAPI 애플리케이션이 실행됩니다. 

2. **웹소켓 연결**: 클라이언트가 `/ws` 엔드포인트에 연결하면 `websocket_endpoint` 함수가 호출됩니다. 이 함수는 웹소켓 연결을 수락하고, 세션 ID를 가져와 세션을 관리합니다. 

   ```python
   async def websocket_endpoint(websocket: WebSocket):
       await websocket.accept()
       sid = get_sid_from_token(websocket.query_params.get('token') or '')
       session_manager.add_session(sid, websocket)
   ```

3. **메시지 처리**: 사용자가 메시지를 보내면 `get_messages` 함수가 호출되어 해당 세션의 메시지를 검색합니다. 이 함수는 `message_stack`을 통해 메시지를 가져옵니다.

   ```python
   async def get_messages(credentials: HTTPAuthorizationCredentials = Depends(security_scheme)):
       sid = get_sid_from_token(credentials.credentials)
       data = message_stack.get_messages(sid)
   ```

4. **토큰 생성**: 웹소켓 연결 시 `get_token` 함수가 호출되어 JWT 토큰을 생성합니다. 이 토큰은 클라이언트와 서버 간의 인증을 처리하는 데 사용됩니다.

   ```python
   async def get_token(credentials: HTTPAuthorizationCredentials = Depends(security_scheme)):
       sid = get_sid_from_token(credentials.credentials) or str(uuid.uuid4())
       token = sign_token({'sid': sid})
   ```

5. **프론트엔드와의 상호작용**: React 기반의 프론트엔드는 사용자가 입력한 메시지를 서버로 전송하고, 서버로부터 받은 응답을 화면에 표시합니다. 이 과정은 `frontend/src/App.tsx`에서 관리됩니다.

### 소스에서 따라갈 위치

**`websocket_endpoint` 정의 부근의 호출** (`opendevin/server/listen.py:34`)
- `opendevin/server/listen.py:35` · `await websocket.accept()`
- `opendevin/server/listen.py:36` · `sid = get_sid_from_token(websocket.query_params.get('token') or '')`
- `opendevin/server/listen.py:39` · `session_manager.add_session(sid, websocket)`
- `opendevin/server/listen.py:42` · `agent_manager.register_agent(sid)`
- `opendevin/server/listen.py:43` · `await session_manager.loop_recv(sid, agent_manager.dispatch)`
- `opendevin/server/listen.py:46` · `@app.get('/api/litellm-models')`
**`get_messages` 정의 부근의 호출** (`opendevin/server/listen.py:78`)
- `opendevin/server/listen.py:79` · `credentials: HTTPAuthorizationCredentials = Depends(security_scheme),`
- `opendevin/server/listen.py:82` · `sid = get_sid_from_token(credentials.credentials)`
- `opendevin/server/listen.py:84` · `data = message_stack.get_messages(sid)`
- `opendevin/server/listen.py:86` · `return JSONResponse(`
- `opendevin/server/listen.py:92` · `@app.get('/api/messages/total')`
**`get_token` 정의 부근의 호출** (`opendevin/server/listen.py:63`)
- `opendevin/server/listen.py:64` · `credentials: HTTPAuthorizationCredentials = Depends(security_scheme),`
- `opendevin/server/listen.py:69` · `sid = get_sid_from_token(credentials.credentials) or str(uuid.uuid4())`
- `opendevin/server/listen.py:70` · `token = sign_token({'sid': sid})`
- `opendevin/server/listen.py:71` · `return JSONResponse(`
- `opendevin/server/listen.py:77` · `@app.get('/api/messages')`
**실행 설정이 가리키는 모듈**
- `Makefile:111` start-backend · `@poetry run uvicorn opendevin.server.listen:app --port $(BACKEND_PORT)` → `opendevin/server/listen.py`
- `Makefile:127` run · `@poetry run uvicorn opendevin.server.listen:app --port $(BACKEND_PORT) &` → `opendevin/server/listen.py`

```mermaid
flowchart TD
    A["FastAPI Server"] --> B["WebSocket Endpoint '/ws'"]
    B --> C["Client Connections"]
    B --> D["Manage Agent Sessions"]
    C --> E["Send Requests"]
    C --> F["Receive Responses"]
    D --> G["Session Management"]
    D --> H["Agent Interaction"]
```

# OpenDevin의 아키텍처

OpenDevin의 아키텍처는 모듈화되어 있으며, 주요 구성 요소는 다음과 같습니다:

1. **FastAPI 서버**: OpenDevin의 백엔드는 FastAPI를 사용하여 구축되어 있으며, 웹소켓 연결 및 API 요청을 처리합니다. 이 서버는 클라이언트와의 통신을 관리합니다. 관련 코드는 `opendevin/server/listen.py`에 위치합니다.

2. **에이전트 관리자**: `opendevin/server/agent/manager.py`에 정의된 `agent_manager`는 에이전트를 등록하고 관리하는 역할을 합니다. 이 모듈은 에이전트의 생명주기를 관리하며, 각 세션에 대한 에이전트를 등록합니다.

3. **세션 관리**: 세션 데이터와 메시지는 `opendevin/server/session/msg_stack.py`의 `message_stack`을 통해 관리됩니다. 이 모듈은 각 세션에 대한 메시지를 저장하고 검색하는 기능을 제공합니다.

4. **프론트엔드**: React를 사용하여 구축된 프론트엔드는 사용자 인터페이스를 제공하며, 사용자가 AI와 상호작용할 수 있는 채팅 인터페이스를 포함합니다. 이 부분은 `frontend/src/App.tsx`에서 구현되어 있습니다.

5. **LLM 통합**: OpenDevin은 litellm 라이브러리를 통해 LLM과 통합되어 있으며, 이는 모델 관리 및 상호작용 기능을 제공합니다. 관련 코드는 `opendevin/llm/llm.py`에 위치합니다.

6. **Docker**: OpenDevin은 Docker를 사용하여 일관된 배포 환경을 제공합니다. `container/Dockerfile`에서 프론트엔드와 백엔드 구성 요소의 빌드 프로세스를 정의하고 있습니다.

```mermaid
flowchart TD
    A["OpenDevin Architecture"] --> B["Agent Manager"]
    A --> C["Server Management"]
    A --> D["Session Handling"]
    B --> E["Register Agent Instances"]
    B --> F["Manage Agent Lifecycle"]
    C --> G["Start Server"]
    C --> H["Stop Server"]
    D --> I["Create Session"]
    D --> J["End Session"]
```

# OpenDevin의 에이전트 기술

OpenDevin은 다양한 에이전트 기술과 설계 패턴을 사용하여 기능을 구현하고 있습니다. 주요 기술은 다음과 같습니다:

1. **에이전트 클래스**: `agenthub` 모듈 내의 에이전트 클래스는 다양한 작업과 관찰을 정의합니다. 이 클래스들은 파일 읽기, 명령 실행 등의 기능을 수행할 수 있습니다. 관련 코드는 `agenthub/__init__.py`에 위치합니다.

2. **LLM 통합**: litellm 라이브러리를 통해 LLM과의 통합이 이루어집니다. 이 라이브러리는 모델 관리 및 상호작용 기능을 제공하며, 관련 코드는 `opendevin/llm/llm.py`에 위치합니다.

3. **상태 관리**: Redux를 사용하여 프론트엔드에서 상태를 관리합니다. 이는 실시간 업데이트와 상호작용을 가능하게 하며, 관련 코드는 `frontend/src/state/chatSlice.ts`에 위치합니다.

4. **모듈화된 아키텍처**: OpenDevin은 모듈화된 아키텍처를 채택하여 각 구성 요소가 독립적으로 작동하면서도 효율적으로 상호작용할 수 있도록 설계되었습니다. 이는 유지보수성과 확장성을 높이는 데 기여합니다.

# OpenDevin의 주요 코드 파일

OpenDevin 프로젝트에서 중요한 코드 파일은 다음과 같습니다:

1. **`opendevin/server/listen.py`**: 이 파일은 FastAPI 서버의 주요 엔드포인트를 정의하고 있으며, 웹소켓 연결 및 API 요청을 처리합니다. 주요 함수로는 `websocket_endpoint`, `get_messages`, `get_token` 등이 있습니다.

2. **`opendevin/server/agent/manager.py`**: 에이전트 관리 기능을 제공하는 파일로, 에이전트를 등록하고 관리하는 `AgentManager` 클래스가 포함되어 있습니다.

3. **`frontend/src/App.tsx`**: React 기반의 프론트엔드 애플리케이션의 주요 파일로, 사용자 인터페이스를 구성하고 AI와의 상호작용을 처리합니다.

4. **`opendevin/llm/llm.py`**: LLM과의 통합을 처리하는 파일로, litellm 라이브러리를 사용하여 모델 관리 및 상호작용 기능을 제공합니다.

5. **`frontend/src/state/chatSlice.ts`**: Redux를 사용하여 채팅 메시지의 상태를 관리하는 파일로, 실시간 업데이트와 상호작용을 가능하게 합니다.

6. **`container/Dockerfile`**: Docker를 사용하여 프론트엔드와 백엔드 구성 요소의 빌드 프로세스를 정의하는 파일입니다.

# OpenDevin 설치 및 실행 방법

OpenDevin을 설치하고 실행하는 방법은 다음과 같습니다:

1. **환경 준비**: OpenDevin을 실행하기 위해서는 Docker와 Node.js가 필요합니다. 먼저, Docker와 Node.js가 설치되어 있는지 확인합니다.

2. **Docker 이미지 빌드**: 다음 명령어를 사용하여 Docker 이미지를 빌드합니다.
   ```bash
   docker build -t opendevin-app -f container/Dockerfile .
   ```

3. **환경 변수 설정**: OpenAI API 키와 작업 디렉토리를 설정합니다. 다음 명령어를 사용하여 환경 변수를 설정합니다.
   ```bash
   export LLM_API_KEY="sk-..."
   export WORKSPACE_DIR=$(pwd)/workspace
   ```

4. **Docker 컨테이너 실행**: 다음 명령어를 사용하여 Docker 컨테이너를 실행합니다.
   ```bash
   docker run \
       -e LLM_API_KEY \
       -e WORKSPACE_MOUNT_PATH=$WORKSPACE_DIR \
       -v $WORKSPACE_DIR:/opt/workspace_base \
       -v /var/run/docker.sock:/var/run/docker.sock \
       -p 3000:3000 \
       opendevin-app
   ```

5. **애플리케이션 접근**: OpenDevin이 실행되면 `http://localhost:3000`에서 애플리케이션에 접근할 수 있습니다.

# OpenDevin의 다른 프로젝트 적용 방법

OpenDevin의 기술과 아키텍처는 다른 프로젝트에도 적용할 수 있습니다. 다음은 적용 방법에 대한 몇 가지 제안입니다:

1. **모듈화된 아키텍처 활용**: OpenDevin의 모듈화된 아키텍처를 다른 프로젝트에 적용하여 각 구성 요소를 독립적으로 개발하고 유지보수할 수 있습니다. 이를 통해 프로젝트의 확장성과 유연성을 높일 수 있습니다.

2. **FastAPI 사용**: FastAPI를 사용하여 RESTful API를 구축하고, 웹소켓을 통해 실시간 통신 기능을 추가할 수 있습니다. 이는 사용자와의 상호작용을 개선하는 데 기여합니다.

3. **Docker를 통한 배포**: Docker를 사용하여 일관된 배포 환경을 구축할 수 있습니다. 이를 통해 개발 환경과 운영 환경 간의 차이를 줄이고, 배포 프로세스를 간소화할 수 있습니다.

4. **LLM 통합**: litellm 라이브러리를 사용하여 LLM과의 통합을 구현할 수 있습니다. 이를 통해 AI 모델을 활용한 다양한 기능을 프로젝트에 추가할 수 있습니다.

# OpenDevin 사용 시 주의사항

OpenDevin을 사용할 때 주의해야 할 사항은 다음과 같습니다:

1. **알파 버전**: OpenDevin은 현재 알파 버전으로, 안정성이 떨어질 수 있습니다. 사용자는 이 점을 유의하고, 중요한 작업에 사용하기 전에 충분한 테스트를 수행해야 합니다.

2. **비용 문제**: OpenDevin은 설정된 LLM에 대해 여러 번의 요청을 보낼 수 있습니다. 사용자는 비용을 관리하기 위해 지출 한도를 설정하고 사용량을 모니터링해야 합니다.

3. **Docker 샌드박스**: OpenDevin은 Docker 샌드박스 내에서 `bash` 명령을 실행합니다. 이는 사용자의 머신에 영향을 미치지 않지만, 작업 디렉토리가 샌드박스에 연결되어 있어 파일이 수정되거나 삭제될 수 있습니다.

4. **제한된 기능**: 현재 기본 에이전트는 MonologueAgent로, 기능이 제한적입니다. 다른 에이전트 구현이 진행 중이므로, 사용자는 이 점을 고려해야 합니다.

# OpenDevin의 다음 탐색 가이드

OpenDevin 프로젝트의 다음 단계는 다음과 같습니다:

1. **기능 개선**: 현재 개발 중인 기능을 지속적으로 개선하고, 사용자 피드백을 반영하여 UI 및 UX를 향상시킬 계획입니다.

2. **에이전트 기능 확장**: 다양한 에이전트 구현을 추가하여 사용자가 선택할 수 있는 옵션을 늘리고, 각 에이전트의 성능을 평가할 예정입니다.

3. **연구 및 평가**: LLM의 성능을 평가하기 위한 최소한의 평가 파이프라인을 구축하고, 이를 통해 모델의 강점과 약점을 분석할 것입니다.

4. **커뮤니티 참여**: 오픈 소스 커뮤니티와의 협력을 통해 프로젝트를 발전시키고, 다양한 기여를 장려할 것입니다. 사용자는 Slack 및 Discord 커뮤니티에 참여하여 의견을 나누고, 프로젝트에 기여할 수 있습니다.
