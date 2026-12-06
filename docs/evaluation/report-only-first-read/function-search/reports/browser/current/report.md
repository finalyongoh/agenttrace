# Browser Use: 자연어 작업을 브라우저 액션에 연결하는 Python 프레임워크

## 프로젝트 한눈에 보기
**Browser Use**는 자연어 작업을 채팅 모델과 함께 받아 브라우저에서 수행하도록 구성하는 Python 에이전트 프레임워크다. README의 빠른 시작은 두 모델의 가격을 비교하는 작업 문자열과 `ChatOpenAI` 인스턴스를 `Agent`에 전달하고 `await agent.run()`을 호출한다. 분석 대상 `pyproject.toml`의 버전은 `0.5.11`, Python 요구 범위는 `>=3.11,<4.0`이다. 이 값은 제공된 매니페스트의 버전이지 현재 배포 채널의 최신 버전을 뜻하지 않는다.

### 핵심 기술
공개 사용 예시는 Python `asyncio`와 Playwright Chromium 설치를 기준으로 한다. 패키지에는 Playwright와 Patchright가 모두 선언되어 있지만, 제공된 코드만으로 모든 브라우저 경로가 어느 쪽을 쓰는지는 확정할 수 없다. `browser_use/llm/messages.py`는 텍스트·이미지 입력 및 함수 호출을 표현하고, MCP 연동은 SDK 세션과 JSON Schema, Pydantic 모델을 사용해 외부 도구의 입력을 에이전트 액션 인터페이스에 연결한다.

### 아키텍처 요약
`browser_use/agent/service.py:127`의 `Agent.__init__`가 작업, 모델, 컨트롤러 및 브라우저 관련 입력을 모으는 조립 지점이다. 컨트롤러 레지스트리의 도구 설명은 시스템 프롬프트 구성에 쓰이고, `MessageManager`에는 메시지 상태와 작업 파일 시스템이 전달된다. 별도로 `browser_use/mcp/server.py`는 브라우저 도구를 외부 클라이언트에 공개하고, `browser_use/mcp/client.py`는 반대로 외부 도구를 에이전트 컨트롤러에 가져온다. 두 MCP 역할은 같은 기능의 다른 이름이 아니라 호출 방향이 다른 통합이다.

### 추천 독자
자연어로 내부 웹 화면을 조회하거나 반복적인 양식 작업을 자동화하려는 Python 개발자, 브라우저 세션과 모델 어댑터를 분리해 검토하려는 플랫폼 엔지니어, 기존 도구를 MCP로 재사용하려는 통합 개발자에게 적합하다. 반면 화면 상태 수집의 정확도, 장기 실행 안정성, 실패 후 재개를 평가하려는 독자라면 README 데모보다 `Agent.run`, 세션 구현, 테스트 단언문을 먼저 확인해야 한다. 이번 분석에서 가장 구체적으로 추적할 수 있는 경로는 MCP 도구의 연결·검색·등록·종료이며, 일반 브라우저 작업의 전체 루프는 확인 범위 밖이다.

# 자연어 목표와 브라우저 조작 사이의 인터페이스를 표준화

## 자연어 목표를 실행 가능한 작업으로 표현
가격 비교나 웹 양식 입력은 사람이 보기에는 하나의 요청이지만, 브라우저에서는 페이지 이동, 정보 확인, 대상 요소 선택, 입력 등이 서로 다른 연산이다. Browser Use는 호출자가 이런 연산을 모두 개별 스크립트로 명시하는 대신 `task`와 `llm`을 중심으로 작업을 구성하도록 한다. `browser_use/agent/service.py:127–139`의 `Agent.__init__`가 이 경계를 드러낸다. 다만 이 인터페이스가 웹 페이지 변경에 대한 복원력이나 과업 완수율을 보장한다는 근거는 없다.

### 화면을 읽는 계약과 조작하는 계약을 구분
`browser_use/mcp/server.py:188–247`의 `BrowserUseServer._setup_handlers`는 URL 이동과 페이지 상태 조회, 요소 클릭 및 텍스트 입력을 서로 다른 도구로 노출한다. 클릭·입력이 받는 인덱스는 `browser_get_state`에서 얻는 값으로 문서화된다. 따라서 호출자는 먼저 상태를 읽고, 그 상태가 제공한 식별자를 후속 조작의 입력으로 사용할 수 있다. 제공 범위에서는 이 공개 계약은 확인되지만, 인덱스가 DOM 변화 후에도 유효한지 또는 호출 실패 시 상태를 갱신하는지는 확인되지 않는다.

### 프로젝트별 확장을 기본 인터페이스와 분리
`Agent.__init__`는 호출자가 제공한 `Controller`를 사용하거나 기본 컨트롤러를 만든다. 선택적 `output_model_schema`를 통해 구조화 출력 액션을 설정할 수 있어, 자연어 작업 결과를 후속 애플리케이션에 전달할 때 사용할 형식을 별도로 정의할 수 있다. 이 설정 지점이 있다는 사실과, 모든 실행 경로에서 결과가 언제 검증되고 어떤 형태로 반환되는지는 구분해야 한다. 후자는 `Agent.run`과 완료 액션 구현을 확인해야 한다.

### 기존 도구를 연결하되 브라우저 구현과 결합하지 않기
`browser_use/mcp/client.py:210–244`의 `MCPClient.register_to_controller`는 외부 서버가 제공한 도구를 컨트롤러 액션으로 가져오는 인터페이스다. 반대로 외부 MCP 클라이언트가 브라우저를 쓰려면 Browser Use의 서버 인터페이스를 이용한다. 직접 호출하는 애플리케이션, 기존 MCP 서버의 기능을 가져오는 에이전트, 브라우저 기능만 필요한 외부 호스트가 각각 다른 통합 경로를 선택할 수 있다는 것이 이 설계의 실질적 이점이다. README에 제시된 여러 업무 데모는 적용 예시이며 운영 환경의 권한 정책이나 실행 품질을 입증하는 결과는 아니다.

# 에이전트 구성부터 MCP 확장까지 확인된 다섯 가지 기능

## 1. 자연어 브라우저 작업과 구조화 출력 설정
`browser_use/agent/service.py:127–139, 222–232`의 `Agent.__init__`는 `task`, `llm`을 받아 저장하고 사용자 지정 컨트롤러가 없으면 기본 객체를 선택한다. 별도로 전달한 `output_model_schema`는 컨트롤러의 구조화 출력 액션 설정에 쓰인다. README의 가격 비교가 자연어 입력의 대표 사례다. 비교 결과를 후속 처리에 넘기는 프로젝트라면 반환 형식을 정하는 이 지점이 중요하지만, 실행 결과의 접근 방법은 별도 확인이 필요하다.

### 2. MCP에서 직접 브라우저 조작
`browser_use/mcp/server.py:188–247`의 `_setup_handlers`는 `browser_navigate`에 URL을 받는 스키마를 선언하고, 페이지 상태 조회와 인덱스 기반 클릭·텍스트 입력을 도구 목록에 넣는다. 외부 MCP 호스트가 페이지를 연 뒤 `browser_get_state`를 통해 얻은 인덱스를 조작에 전달하는 형태다. README는 웹 정보 수집과 양식 입력을 적용 사례로 소개하며, 제공 코드로 확인한 범위는 도구 계약까지다.

### 3. 외부 MCP 도구 가져오기
`browser_use/mcp/client.py:210–304`의 `register_to_controller`와 `_register_tool_as_action`은 검색된 도구를 필터링하고, 필요한 경우 이름에 접두사를 붙이며, 등록한 액션 이름을 같은 클라이언트에서 추적한다. 입력 스키마에 필드가 있으면 필수 여부·기본값·설명을 Pydantic 모델에 반영한다. 로컬 문서 조회처럼 브라우저 밖에서 처리하는 기능을 에이전트에 연결하는 데 쓸 수 있다.

### 4. 모델 입력과 응답의 공통 표현
`browser_use/llm/messages.py:103–196`의 `UserMessage`는 문자열 또는 텍스트·이미지 파트 목록을, `AssistantMessage`는 `ToolCall` 목록을 표현한다. `browser_use/llm/views.py:5–42`의 `ChatInvokeCompletion`은 문자열 또는 Pydantic 출력과 선택적인 사고 텍스트·사용량을 수용한다. 이 모델들은 공급자별 응답을 다루는 공통 경계를 제공하지만, 모든 공급자가 모든 필드를 채운다는 뜻은 아니다.

### 5. 실행 중 작업 파일 관리
`browser_use/filesystem/file_system.py:12–175`의 `FileSystem`은 전용 작업 하위 디렉터리를 준비하고 기본 설정에서는 `todo.md`를 생성한다. `BaseFile.write`와 `append`는 메모리 내용을 업데이트한 뒤 디스크에 동기화한다. 수집 결과를 파일로 남기는 업무와 관련된 기능이지만, 기존 `browseruse_agent_data`를 초기화 과정에서 재생성하므로 장기 보존 경로와 실행별 작업 경로를 구분해야 한다.

# Docker 시작 선언과 외부 MCP 도구 등록의 호출 흐름

[확인 불가] 일반 브라우저 작업의 `Agent.run` 본문, `cli.main`의 실제 모드 분기, MCP 액션 래퍼의 최종 결과·오류 반환은 확인되지 않았다. 아래는 배포 선언과 소스에서 직접 추적할 수 있는 대표 연산을 구분한 것이다.

## 빌드와 프로세스 시작
`Dockerfile.fast:2–31`은 `${REGISTRY}/base-python-deps:${BASE_TAG}`를 기반으로 소스를 `/app`에 복사하고 `uv sync --all-extras --locked --no-dev --compile-bytecode`를 실행한다. 결과물은 배포용 wheel을 따로 만드는 작업이 아니라, 잠금 기준으로 패키지·의존성과 CLI 진입점이 설치된 컨테이너 이미지다. `/data` 볼륨을 선언하고 `browseruse` 사용자로 `browser-use`를 시작한다. `pyproject.toml:93–99`의 스크립트가 `browser_use.cli:main`에 연결하며, `browser_use/cli.py:11–29`에서는 모듈 로딩 중 `load_dotenv()`를 부른다. CLI 의존성 import가 실패하면 안내 후 상태 코드 1로 종료하므로 `main`에 도달하지 않는다.

### 1. 호출자에서 연결까지
`tests/ci/test_mcp_client.py:392–402`는 `await mcp_client.connect()` 뒤에 `await mcp_client.register_to_controller(controller, tool_filter=['count_to_n', 'echo_message'], prefix='mcp_')`를 호출한다. 이 경우 연결이 유지되면 등록 함수가 다시 연결하지 않는다. 반대로 `browser_use/mcp/client.py:210`의 `register_to_controller`에서 같은 객체의 `_connected`가 거짓이면 `await self.connect()`로 `client.py:80`에 들어간다. 거기서 `StdioServerParameters(command=self.command, args=self.args, env=self.env)`를 만들고 `asyncio.create_task(self._run_stdio_client(server_params))`로 같은 클라이언트의 백그라운드 루틴에 전달한다.

### 2. 세션 초기화와 도구 등록
`browser_use/mcp/client.py:129`의 `_run_stdio_client`는 `stdio_client(server_params)`에서 얻은 두 스트림을 `ClientSession(read_stream, write_stream)`에 전달한다. 세션 객체에서 `await session.initialize()` 후 `await session.list_tools()`를 호출하고, `self._tools = {tool.name: tool for tool in tools_response.tools}`와 `self._connected = True`로 상태를 갱신한다. `connect`가 0.1초 간격으로 최대 100회 기다려도 연결되지 않으면 `RuntimeError`를 내며, 연결 시도에 진입한 경로에서는 `finally`가 연결 텔레메트리 호출을 수행한다. 등록 함수는 `registry = controller.registry`를 얻고, 필터에서 제외되거나 이미 기록된 액션은 건너뛴다. 나머지는 `self._register_tool_as_action(registry, action_name, tool)`로 전달한 뒤 이름을 기록한다.

### 3. 호출과 종료 시 상태 변화
매개변수 모델이 있는 래퍼는 미연결 상태에서 실패 `ActionResult`를 반환한다. 연결 상태에서는 `tool_params = params.model_dump(exclude_none=True)`를 거쳐 `await self.session.call_tool(tool.name, tool_params)`를 호출한다. 이때 레지스트리의 접두사 붙은 이름이 아니라 원래 `tool.name`을 원격 세션에 보낸다. 이어지는 결과 변환은 소스가 잘렸다. 별도 종료 경로인 `client.py:161–208`의 `disconnect`는 미연결이면 반환하고, 연결 상태에서는 `_connected`를 끈 뒤 `self._disconnect_event.set()`으로 세션 루틴의 `await self._disconnect_event.wait()`를 해제한다. `await asyncio.wait_for(self._stdio_task, timeout=2.0)`가 시간 초과되면 태스크를 취소하며, 세션 루틴의 `finally`는 `_connected=False`, `session=None`으로 정리한다.

### 소스에서 따라갈 위치

**`register_to_controller` 정의 부근의 호출** (`browser_use/mcp/client.py:210`)
- `browser_use/mcp/client.py:224` · `await self.connect()`
- `browser_use/mcp/client.py:228` · `for tool_name, tool in self._tools.items():`
- `browser_use/mcp/client.py:241` · `self._register_tool_as_action(registry, action_name, tool)`
- `browser_use/mcp/client.py:242` · `self._registered_actions.add(action_name)`
- `browser_use/mcp/client.py:244` · `logger.info(f"✅ Registered {len(self._registered_actions)} MCP tools from '{self.server_name}' as browser-use actions")`
**`connect` 정의 부근의 호출** (`browser_use/mcp/client.py:80`)
- `browser_use/mcp/client.py:83` · `logger.debug(f'Already connected to {self.server_name}')`
- `browser_use/mcp/client.py:86` · `start_time = time.time()`
- `browser_use/mcp/client.py:90` · `logger.info(f"🔌 Connecting to MCP server '{self.server_name}': {self.command} {' '.join(self.args)}")`
- `browser_use/mcp/client.py:93` · `server_params = StdioServerParameters(command=self.command, args=self.args, env=self.env)`
- `browser_use/mcp/client.py:96` · `self._stdio_task = asyncio.create_task(self._run_stdio_client(server_params))`
- `browser_use/mcp/client.py:102` · `await asyncio.sleep(0.1)`
- `browser_use/mcp/client.py:107` · `raise RuntimeError(error_msg)`
- `browser_use/mcp/client.py:109` · `logger.info(f"📦 Discovered {len(self._tools)} tools from '{self.server_name}': {list(self._tools.keys())}")`
- `browser_use/mcp/client.py:112` · `error_msg = str(e)`
- `browser_use/mcp/client.py:116` · `duration = time.time() - start_time`
**`_run_stdio_client` 정의 부근의 호출** (`browser_use/mcp/client.py:129`)
- `browser_use/mcp/client.py:132` · `async with stdio_client(server_params) as (read_stream, write_stream):`
- `browser_use/mcp/client.py:137` · `async with ClientSession(read_stream, write_stream) as session:`
- `browser_use/mcp/client.py:141` · `await session.initialize()`
- `browser_use/mcp/client.py:144` · `tools_response = await session.list_tools()`
- `browser_use/mcp/client.py:151` · `await self._disconnect_event.wait()`
- `browser_use/mcp/client.py:154` · `logger.error(f'MCP server connection error: {e}')`
**실행 설정이 가리키는 모듈**
- `pyproject.toml:95`  · `browseruse = "browser_use.cli:main"` → `browser_use/cli.py`
- `pyproject.toml:96`  · `browser-use = "browser_use.cli:main"` → `browser_use/cli.py`

```mermaid
flowchart TD
    A["Install packages in Docker image"] --> B["Declare CLI entry point"]
    B -.-> C["CLI runtime branches not verified"]
    D["Initialize controller and MCP clients"] --> E["Connect to external MCP servers"]
    E --> F["Discover remote tools"]
    F --> G["Register tools as controller actions"]
    G --> H["Run agent with MCP-enabled controller"]
    H --> I["Handle shutdown and cleanup"]
    H -.-> J["Remote action invocation not verified"]
    H -.-> K["Agent.run internals for browser tasks not verified"]
```

# Agent 조립 계층, 모델·브라우저 경계, MCP 어댑터

[확인 불가] 브라우저 세션의 실제 생성·시작·소유권 처리와 DOM 상태 생성의 내부 호출은 제공 범위에서 확인되지 않았다. 따라서 아래 구조는 컴포넌트의 초기화와 관찰된 인터페이스에 한정한다.

## Agent와 컨트롤러
`browser_use/agent/service.py`의 `Agent.__init__`가 작업, 채팅 모델, 컨트롤러와 브라우저 객체를 모은다. `controller.registry.get_prompt_description()`으로 얻은 설명을 `SystemPrompt` 구성에 사용하고, 생성된 메시지와 `state.message_manager_state`, 파일 시스템을 `MessageManager`에 넘긴다. 레지스트리는 도구를 보관하는 인터페이스일 뿐 아니라 모델에 어떤 액션을 설명할지를 결정하는 입력이다. 다만 실행 중 페이지별로 필터링된 액션이 어떻게 프롬프트에 반영되는지는 확인하지 않았다.

### LLM과 브라우저 경계
`browser_use/llm/`은 채팅 모델과 공급자 어댑터, 메시지, 호출 결과와 오류 타입의 경계다. 에이전트는 `BaseChatModel`을 요구하고, 별도 페이지 추출 모델이 없으면 주 모델을 사용한다. 브라우저 입력 쪽에서는 `browser`가 `BrowserSession`이면 세션 입력으로 정규화하며, `page`가 있으면 `page.context`를 사용한다. 이는 기존 브라우저 객체를 주입하는 입구가 있다는 뜻이지, 에이전트가 그 객체를 언제 닫거나 공유하는지까지 보여 주지는 않는다.

### 양방향 MCP 어댑터
`browser_use/mcp/server.py:168–185`의 `BrowserUseServer`는 SDK의 `Server('browser-use')`, 로드한 설정과 Agent·BrowserSession·Controller·LLM·FileSystem 참조를 따로 관리하고 핸들러를 등록한다. 반대 방향의 `browser_use/mcp/client.py`는 stdio로 외부 서버에 접속해 찾은 도구를 호출자가 넘긴 컨트롤러에 등록한다. 따라서 하나의 컨트롤러를 에이전트와 MCP 클라이언트 코드가 공유할 수 있지만, 사용자 지정 컨트롤러가 서버 모드에서도 자동으로 공유된다고 볼 근거는 없다.

### 실행 진입점과 저장 계층
`browser_use/cli.py`는 패키지의 콘솔 진입점, 설정 매핑, 명령 이력을 담당한다. `browser_use/config.py`는 환경 변수와 브라우저 프로필·LLM·에이전트 구성 모델을 정의하고, `browser_use/filesystem/file_system.py`는 작업 파일의 별도 수명주기를 다룬다. 에이전트 상태, 작업 파일, CLI의 `command_history.json`은 서로 다른 책임의 데이터로 다뤄야 한다. 이들을 모두 저장했다고 해서 브라우저 상태나 실행 진행 지점까지 복구된다고 단정할 수 없다.

```mermaid
flowchart LR
  Task["User Task"] --> Agent["Agent: Assembly Point"]
  Agent --> Controller["Controller: Action and Tool Registry"]
  Agent --> Messages["Message Manager"]
  Agent --> LLM["Language Model"]
  Agent --> Browser["Browser Object"]
  Browser -.-> Session["Browser Session: Creation and Ownership Unverified"]
  External["External MCP Servers"] --> Client["MCP Client"]
  Client -->|Registers tools| Controller
  MCP["Browser Use MCP Server"] --> Handlers["SDK Handlers"]
  MCP --> Services["Service References"]
```

# 의존성 주입, 도구 스키마 어댑터, 비동기 세션 수명주기

[확인 불가] 실제 스텝에서 모델을 어떻게 호출하는지, 모델 응답을 어떤 순서로 검증하고 재시도하는지, 별도의 계획 알고리즘이 실행되는지는 확인되지 않았다. 아래 패턴은 초기화 소스와 확인 가능한 MCP 연결·등록 구간에서 도출한 것이다.

## 의존성 주입과 공통 모델 계약
`browser_use/agent/service.py:127–139, 188–210`의 `Agent.__init__`는 `BaseChatModel`을 검증하고 호출자가 선택한 컨트롤러·브라우저 객체를 받을 수 있다. 페이지 추출 모델을 따로 주지 않으면 주 모델을 재사용한다. `deepseek`, `grok` 문자열을 모델 이름에서 발견하면 비전 설정을 끄며, 이는 초기화 시점의 이름 기반 호환성 처리다. `browser_use/llm/exceptions.py:5–25`는 공급자 오류와 요청 제한 오류의 기본 코드를 각각 502, 429로 정의하지만 타입 계층만으로 백오프를 추론할 수 없다.

### 스키마에서 액션으로 변환하는 어댑터
`browser_use/mcp/client.py:246–304`의 `_register_tool_as_action`은 `tool.inputSchema`의 `properties`와 `required`를 읽고 `_json_schema_to_python_type`으로 필드 타입 변환을 요청한다. 필수 필드에는 `...`을, 선택 필드에는 명시된 기본값 또는 `None`을 사용하며 설명을 `Field`로 전달한다. 필드가 있을 때 만든 모델은 `extra='forbid'`를 적용하고, 필드가 없으면 `param_model=None`으로 분기한다. 도구 이름이 `browser_`로 시작하거나 `page`를 포함하면 새 탭 페이지를 제외할 필터도 준비한다.

### 비동기 세션 범위와 상태 분리
MCP 클라이언트는 stdio 연결과 `ClientSession`을 컨텍스트로 열고 백그라운드 태스크에서 종료 이벤트를 기다린다. `browser_use/mcp/client.py:129–159`의 `finally`가 연결 상태와 세션 참조를 정리하므로, 원격 세션의 수명을 개별 등록 호출과 구분한다. 에이전트도 `browser_use/agent/service.py:270–285`에서 주입된 상태를 채택할 수 있지만 `AgentHistoryList(history=[], usage=None)`는 새로 만든다. 기존 상태를 받는 것과 과거 실행 이력을 그대로 이어 붙이는 것은 다른 동작이다.

### 확인된 패턴과 로드맵의 구분
구형 planner와 `enable_memory`·`memory_config`는 경고와 함께 무시되거나 비활성화된다. README의 장기 메모리 개선, 사이트별 계획 컨텍스트, 워크플로 재실행은 로드맵 항목이다. 따라서 현재 아키텍처를 설명할 때는 레지스트리에 근거한 도구 노출, 멀티모달 메시지 표현, 어댑터 기반 모델·도구 연동을 중심으로 봐야 한다. 전용 planner나 장기 메모리가 이미 일반 실행 경로에 존재한다는 결론은 근거와 맞지 않는다.

# 실행 계약을 이해하기 위한 핵심 파일 여섯 개

## 1. `README.md` — 공개 사용 계약
설치 요구 사항, 가격 비교 작업을 실행하는 Python 스크립트, 대화형 CLI 설치, Claude Desktop 대상 MCP 서버 설정, 외부 MCP 도구 등록 예시를 제공한다. 사용자 관점에서 어떤 인터페이스가 있는지 찾는 첫 문서다. 데모의 업무 설명이나 로드맵은 실제 코드 및 테스트 근거와 구분해서 읽어야 한다.

### 2. `pyproject.toml` — 패키징과 진입점
`[project]`가 Python 요구 범위와 의존성을 명세하고, `[project.optional-dependencies].cli`가 Rich·Click·Textual을 추가한다. 93–99행 부근의 스크립트 선언은 `browseruse`와 `browser-use`를 `browser_use.cli:main`으로 연결한다. `[tool.hatch.build]`는 Python 소스뿐 아니라 시스템 프롬프트 Markdown과 DOM JavaScript도 패키징 대상으로 포함하고, `[tool.pytest.ini_options]`는 테스트 탐색 및 실행 규칙을 설정한다.

### 3–4. `browser_use/agent/service.py`와 `browser_use/cli.py`
`browser_use/agent/service.py:127–139`는 `Agent.__init__`의 공개 입력, 222–232행 부근은 컨트롤러 선택, 270–285행은 상태와 새 이력 초기화를 보는 지점이다. `browser_use/cli.py:11–29`는 dotenv 로딩과 필수 CLI import, 87–122행은 `get_default_config`의 구성 매핑, 196–211행은 `get_llm`의 확인 가능한 GPT 분기를 보여 준다. 라이브러리 조립과 터미널 진입점을 분리해서 읽으면 설정과 실행의 경계를 추적하기 쉽다.

### 5. `browser_use/mcp/client.py` — 외부 도구 어댑터
80행의 `connect`, 129행의 `_run_stdio_client`, 161행 부근의 `disconnect`를 함께 보면 연결 시도, 도구 발견, 백그라운드 세션 정리를 추적할 수 있다. 210행의 `register_to_controller`와 246행 이후의 `_register_tool_as_action`은 필터·접두사·중복 방지와 입력 모델 생성을 연결한다. 원격 도구 호출 표현식은 보이지만 래퍼의 결과 변환 후반은 제공 범위가 끝난다.

### 6. `browser_use/mcp/server.py` — 외부에 제공하는 브라우저 계약
43–128행 부근의 `_configure_mcp_server_logging`은 stdio의 JSON-RPC를 로그와 섞지 않도록 stderr를 사용한다. 168–185행 부근의 `BrowserUseServer.__init__`는 SDK 서버와 설정, 서비스 참조를 준비하고, 188–247행의 `_setup_handlers`는 도구 스키마를 선언한다. 외부 도구를 가져오는 클라이언트 파일과 달리 이 파일은 브라우저 기능을 다른 MCP 호스트에 공개하는 방향을 보여 준다.

# Python 라이브러리, 대화형 CLI, MCP 및 Docker 설치 경로

## 1. 라이브러리와 브라우저 설치
`pyproject.toml`의 요구 범위는 Python `>=3.11,<4.0`이다. README 기준으로 Python 환경에서 아래 명령을 순서대로 실행한다. 패키지 설치와 브라우저 설치는 별개의 단계다. `--with-deps`가 포함된 명령이므로 시스템 의존성을 설치할 수 있는 환경인지 확인하고, 운영 서비스에는 변경이 잦은 `main` 대신 릴리스를 선택한다.

```bash
pip install browser-use
playwright install chromium --with-deps --no-shell
```

### 2. 모델과 실행 코드 준비
프로젝트의 `.env`에 사용할 공급자의 자격 증명만 설정한다. README에는 `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_KEY`, `GOOGLE_API_KEY`, `DEEPSEEK_API_KEY`, `GROK_API_KEY`, `NOVITA_API_KEY`가 나열된다. README의 OpenAI 경로는 `load_dotenv()` 후 `Agent(task=..., llm=ChatOpenAI(model='o4-mini', temperature=1.0))`을 구성하고 코루틴에서 `await agent.run()`을 호출한 뒤 `asyncio.run(main())`으로 실행한다. `browser_use/config.py:164–240`은 대소문자를 구분하는 `.env` 설정과 `BROWSER_USE_HEADLESS`, `BROWSER_USE_ALLOWED_DOMAINS`, `BROWSER_USE_LLM_MODEL`을 선언한다. 환경 변수와 JSON 설정 간 전체 우선순위는 확인하지 않았다.

### 3. CLI와 MCP 서버
대화형 CLI는 `pip install "browser-use[cli]"`로 extra를 설치한 뒤 `browser-use`를 실행한다. `browseruse`도 같은 콘솔 진입점이다. Claude Desktop에서는 README대로 `mcpServers.browser-use`에 `command: "uvx"`, `args: ["browser-use[cli]", "--mcp"]`를 지정하고 `env`에 사용할 자격 증명을 둔다. 이 경로는 호스트가 `uvx`를 찾을 수 있어야 한다. 외부 MCP 서버를 가져오는 경우 README의 `npx -y`는 Browser Use 자체의 설치 명령이 아니라 외부 서버의 프로세스 실행 예시다.

### 4. Fast Docker 이미지
저장소 루트에서 Dockerfile을 명시하는 명령 예시는 `docker build -f Dockerfile.fast -t browser-use-fast .`이며, 빌드 후 기본 진입점을 실행하는 예시는 `docker run --rm -it --env-file .env browser-use-fast`이다. `Dockerfile.fast`는 `${REGISTRY}/base-python-deps:${BASE_TAG}`에 접근할 수 있어야 하고, 이미지 안에서 `uv sync --all-extras --locked --no-dev --compile-bytecode`를 실행한다. `/data`가 볼륨으로 선언되고 `browseruse` 사용자로 시작한다. 이 명령은 제공된 선언에 맞춘 예시이며 빌드·런 실행 성공이나 일반 `Dockerfile`의 최종 시작 단계는 검증하지 않았다.

# 작은 읽기 작업에서 시작해 컨트롤러와 MCP 확장을 단계적으로 추가

[확인 불가] 주입된 브라우저 세션의 소유권 처리, 외부 MCP 오류의 최종 변환, 구조화 출력의 실행 후 접근 방식은 확인되지 않았다. 아래 적용 순서는 확인된 확장 지점을 바탕으로 한 권장안이며, 그대로 운영 동작을 보장하는 절차는 아니다.

## 1. 입력과 출력 계약부터 고정
먼저 직접 관리하는 테스트 페이지에서 제목이나 표의 일부를 읽는 작은 작업을 선택한다. `browser_use/agent/service.py:127–139`의 `Agent(task=..., llm=...)`를 애플리케이션 어댑터 안에 두면 애플리케이션의 업무 요청 타입과 자연어 지시를 분리할 수 있다. 후속 시스템이 결과를 소비한다면 `output_model_schema`를 전달해 필요한 필드만 정하고, 실제 반환값·검증 오류를 통합 테스트에서 확인한다. 사람이 읽기 좋은 설명과 기계 소비용 데이터를 같은 문자열 처리에 의존하지 않는 것이 목적이다.

### 2. 필요한 외부 도구만 등록
`browser_use/mcp/client.py:210–244`가 받는 `tool_filter`와 `prefix`를 사용해 테스트 또는 읽기 전용 서버에서 예상한 도구만 노출한다. 필터가 빈 목록이면 `if tool_filter`가 거짓이므로 전체 제외가 아니라 필터링하지 않는 경로를 탄다는 점에 유의한다. `tests/ci/test_mcp_client.py:392–402`의 `count_to_n`, `echo_message`와 `mcp_` 접두사 사용은 이 경계를 검증하기 위한 참고 사례다. 레지스트리 설명이 에이전트 초기화에 쓰이므로 컨트롤러를 먼저 구성한 뒤 주입하는 순서가 README 예제와 일치한다.

### 3. 수명주기와 권한은 호출 애플리케이션에서 관리
README 예제처럼 서버 연결과 도구 등록을 거쳐 준비한 `controller`를 `Agent`에 전달한다. 실제 서비스 코드에서는 실행 예외가 나더라도 `finally`에서 연결 종료를 시도하고 그 결과를 기록하는 편이 좋다. `disconnect`가 세션 종료를 위한 경로라는 점은 확인됐지만, 등록된 액션이 컨트롤러에서도 삭제되는지는 확인되지 않았다. 재사용을 전제로 하기보다는 먼저 실행별 컨트롤러와 전용 작업 디렉터리로 격리하고 필요한 범위만 공유한다.

### 4. 검증 가능한 기준을 먼저 정한다
프로모션 콘텐츠나 접근 화면이 달라져도 읽어야 하는 값이 무엇인지, 어느 경우에 작업을 중단할지, 외부 상태를 바꾸기 전 누구의 승인을 받을지를 별도 기준으로 둔다. 회귀 검증 형식은 README가 안내하는 `tests/agent_tasks/README.md`와 `tests/agent_tasks/`의 YAML 경로부터 살펴볼 수 있다. 여기에 MCP 연결 손실, 예상 밖의 스키마 입력, 작업 파일 초기화와 같은 실패 사례를 더하면 자연어 데모만으로는 드러나지 않는 운영 경계를 점검할 수 있다.

# 소스 단면에서 확인된 동작과 운영 환경에서 검증할 동작의 구분

## 실행 검증의 범위
이 보고서는 README, 검증된 영역 결과, 제공된 소스 구간을 합성한 정적 분석이다. 패키지·컨테이너를 설치하거나 예제·테스트를 실행하지 않았다. `tests/ci/test_mcp_client.py:392–402, 421–432`에서 필터·접두사를 주는 코드 및 연결을 끊는 코드가 확인되지만 최종 단언문과 실측 결과는 확인되지 않았다. 테스트 함수 이름만으로 실제 보장 범위를 판단해서는 안 된다.

### 상태와 저장을 동일시하지 말 것
`browser_use/agent/service.py:270–285`에서 상태를 주입해도 새 실행 이력 컨테이너가 생성된다. `browser_use/filesystem/file_system.py`의 `FileSystem.__init__`는 기존 `browseruse_agent_data` 하위 디렉터리를 지우고 다시 만들기 때문에 보존할 결과는 별도 위치로 내보내야 한다. `browser_use/cli.py`의 `command_history.json`은 명령 이력이며 최근 100개만 저장한다. 파일이 없거나 JSON이 손상되면 빈 목록으로 처리하는 동작도 에이전트 실행 복구와는 별개다.

### 설정, 연결 및 권한의 한계
`FlatEnvConfig`에 `BROWSER_USE_ALLOWED_DOMAINS`가 선언된 사실만으로 모든 브라우저·MCP 도구 경로에서 그 정책이 집행된다고 볼 수 없다. 실제 제한 지점은 서버 핸들러와 브라우저 세션 구현에서 확인해야 한다. 외부 MCP 서버는 프로세스 명령과 환경 변수를 전달받으므로 신뢰하는 서버만 사용하고, 작업에 필요하지 않은 자격 증명·파일 경로는 제공하지 않는 편이 안전하다. 코드에는 MCP 연결·종료 텔레메트리 호출이 보이지만 전송 여부나 런타임 설정은 이번 범위에서 확인하지 않았다.

### 실패 처리와 기능 보장을 섞지 말 것
`browser_use/mcp/client.py:80–208`에는 연결 폴링 제한과 종료 대기 제한이 있다. 이 수치는 `Agent.run` 전체나 개별 원격 도구 호출의 제한 시간이 아니다. 연결 타임아웃 직후의 태스크 회수, 재연결 가능 여부, 원격 호출 결과 변환은 별도로 검증해야 한다. 마찬가지로 `ModelRateLimitError`가 정의되어 있다는 사실은 재시도가 동작한다는 증거가 아니다. README에 적힌 장기 메모리 개선과 페이지가 바뀌어도 동작하는 워크플로 재실행은 개발 목표이지, 배포 시 보장되는 동작이 아니다.

# 미확인 호출 경로를 닫는 우선순위별 코드 읽기 계획

## 1. CLI부터 Agent 실행까지 연결
먼저 `browser_use/cli.py::main`에서 일반 CLI와 `--mcp`가 실제로 어디로 분기하는지 확인한다. `pyproject.toml:93–99`의 콘솔 스크립트와 `browser_use/cli.py:11–29`의 모듈 초기화는 이미 알려져 있으므로, 다음에는 파싱된 인수와 설정이 어떤 객체에 어떤 값으로 전달되는지를 기록한다. 이어서 `browser_use/agent/service.py::Agent.run`에서 스텝 진입, 종료 조건, 예외 처리, 세션 정리 경계를 추적한다.

### 2. 모델 응답이 액션이 되는 구간 확인
`Agent.run`에서 실제 스텝 메서드의 이름을 찾은 뒤 모델 호출의 수신자와 인수, 응답 모델, 파싱 실패 분기, 컨트롤러 호출을 순서대로 기록한다. `browser_use/llm/messages.py`의 `ToolCall`, `browser_use/llm/views.py`의 `ChatInvokeCompletion`, `browser_use/llm/exceptions.py`의 429·502 타입을 이 경로와 대조한다. 예외가 어디에서 잡히며 재시도한다면 횟수와 대기 시간이 어디서 정해지는지가 문서화 우선순위다.

### 3. 페이지 상태의 출처와 사용처 대조
`browser_use/browser/session.py`와 `browser_use/dom/service.py`를 읽어 세션과 DOM 서비스 사이에서 페이지 상태의 데이터 타입과 생성 책임을 찾는다. 생성한 상태가 에이전트 프롬프트와 `browser_use/mcp/server.py::_setup_handlers`에 연결된 호출 핸들러에서 같은 방식으로 소비되는지 비교한다. 특히 `browser_get_state`가 공개한 요소 인덱스가 페이지 전환 또는 화면 갱신 뒤 어떻게 처리되는지를 확인하면 도구 설명과 실제 조작의 경계를 파악할 수 있다.

### 4. MCP 래퍼의 후반부와 수명주기 검증
`browser_use/mcp/client.py::_register_tool_as_action`에서 `await self.session.call_tool(tool.name, tool_params)` 이후의 `_format_mcp_result` 및 `ActionResult` 생성·예외 분기를 확인한다. 인수가 없는 도구와 인수가 있는 도구의 등록 경로가 어떻게 다른지도 대조한다. 그다음 `tests/ci/test_mcp_client.py`의 접두사와 연결 종료 테스트에서 실제 단언문을 읽고, `examples/mcp/advanced_server.py`가 초기화와 종료 순서를 어떻게 구성하는지 검토한다. 테스트를 실행할 때는 `pyproject.toml`의 asyncio 자동 모드, 세션 범위 루프, 300초 제한을 함께 기록해 소스 확인과 실행 결과를 구분한다.
