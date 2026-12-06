# 핵심 요약과 추천 독자

# 핵심 요약과 추천 독자

## 프로젝트 개요
'Browser-use'는 AI 에이전트가 웹 브라우저를 제어하여 자동화 작업을 수행할 수 있도록 지원하는 프로젝트입니다. 이 프로젝트는 웹 스크래핑, 양식 작성 및 기타 브라우저 상호작용을 통해 사용자가 다양한 온라인 작업을 원활하게 자동화할 수 있도록 돕습니다. 

## 대상 독자
이 프로젝트는 AI 개발자, 데이터 과학자, 웹 자동화에 관심이 있는 연구자 및 일반 사용자들을 대상으로 합니다. 특히, AI와 브라우저 자동화를 결합하여 효율성을 높이고자 하는 사용자에게 유용합니다.

## 핵심 기술
이 프로젝트는 Python 언어로 작성되었으며, Playwright와 같은 최신 웹 자동화 도구를 사용합니다. 또한, 다양한 언어 모델(LLM)과의 통합을 통해 AI 에이전트가 웹에서 수행할 수 있는 작업의 범위를 확장합니다.

## 아키텍처 개요
'Browser-use'의 아키텍처는 모듈화되어 있으며, 주요 구성 요소로는 에이전트(Agent), 컨트롤러(Controller), LLM 모듈이 있습니다. 각 모듈은 특정 책임을 가지고 있어 유지보수와 확장성이 용이합니다. 이 구조는 코드의 가독성을 높이고, 다양한 기능을 쉽게 추가할 수 있도록 설계되었습니다.

# 프로젝트가 해결하는 문제

# 프로젝트가 해결하는 문제

## 문제 정의
'Browser-use' 프로젝트는 AI 에이전트가 웹 브라우저를 통해 자동화 작업을 수행할 수 있도록 지원합니다. 이는 사용자가 반복적이고 시간이 많이 소요되는 온라인 작업을 자동화하여 효율성을 높일 수 있게 합니다. 예를 들어, 웹 스크래핑, 양식 작성, 데이터 수집 등의 작업을 AI가 대신 수행함으로써 사용자는 더 중요한 업무에 집중할 수 있습니다.

## 사용자 요구
많은 사용자들이 웹에서 정보를 수집하거나 데이터를 입력하는 작업을 수동으로 수행하고 있습니다. 이러한 작업은 시간이 많이 소요되고 오류가 발생할 가능성이 높습니다. 'Browser-use'는 이러한 문제를 해결하기 위해 설계되었습니다. 사용자는 AI 에이전트를 통해 이러한 작업을 자동화함으로써 시간과 노력을 절약할 수 있습니다.

## 기술적 접근
이 프로젝트는 Playwright와 같은 최신 웹 자동화 도구를 사용하여 웹 브라우저와의 상호작용을 간소화합니다. 또한, 다양한 언어 모델과의 통합을 통해 AI 에이전트가 더 스마트하게 작업을 수행할 수 있도록 합니다. 이를 통해 사용자는 복잡한 웹 작업을 쉽게 자동화할 수 있습니다.

## 결론
결국, 'Browser-use'는 사용자가 웹에서 수행하는 다양한 작업을 자동화하여 생산성을 높이고, 반복적인 작업에서 벗어나 더 창의적인 업무에 집중할 수 있도록 돕는 솔루션입니다.

# 핵심 기능과 대표 사용 사례

# 핵심 기능과 대표 사용 사례

## 핵심 기능
1. **웹 스크래핑**  
   - 사용자가 지정한 웹 페이지에서 데이터를 추출하여 저장합니다.  
   - 구현 파일: `examples/use-cases/shopping.py`  
   - 사용 예: 사용자가 특정 제품의 가격을 비교하기 위해 여러 웹사이트에서 정보를 수집할 수 있습니다.

2. **양식 자동 작성**  
   - 웹 양식에 자동으로 데이터를 입력하고 제출합니다.  
   - 구현 파일: `browser_use/agent/service.py`의 `Agent` 클래스  
   - 사용 예: 사용자가 온라인 쇼핑몰에서 결제 정보를 자동으로 입력할 수 있습니다.

3. **MCP 통합**  
   - Model Context Protocol(MCP)을 통해 외부 서버와 연결하여 추가 기능을 활용합니다.  
   - 구현 파일: `browser_use/mcp/client.py`의 `MCPClient` 클래스  
   - 사용 예: 사용자가 Claude Desktop과 같은 외부 도구와 통합하여 작업을 수행할 수 있습니다.

4. **상태 관리**  
   - 에이전트의 상태 정보를 유지하여 작업 진행 상황을 관리합니다.  
   - 구현 파일: `browser_use/agent/views.py`의 `AgentState` 클래스  
   - 사용 예: 사용자가 이전 작업의 결과를 기반으로 다음 작업을 수행할 수 있습니다.

5. **다양한 LLM 지원**  
   - 여러 언어 모델을 지원하여 사용자가 원하는 모델을 선택할 수 있습니다.  
   - 구현 파일: `browser_use/llm/openai/chat.py`의 `ChatOpenAI` 클래스  
   - 사용 예: 사용자가 OpenAI의 GPT 모델을 사용하여 작업을 수행할 수 있습니다.

6. **CLI 및 UI 테스트**  
   - 명령줄 인터페이스(CLI)와 웹 UI를 통해 사용자가 쉽게 테스트할 수 있습니다.  
   - 구현 파일: `browser_use/cli.py`  
   - 사용 예: 사용자가 CLI를 통해 직접 명령을 입력하여 에이전트를 테스트할 수 있습니다.

# 전체 동작 방식

# 전체 동작 방식

## 실행 흐름
'Browser-use'의 실행 흐름은 다음과 같은 단계로 구성됩니다:

1. **에이전트 인스턴스화**  
   - 사용자는 `Agent` 클래스를 인스턴스화하여 에이전트를 생성합니다.  
   - 예시 코드:  
     ```python  
     agent = Agent(task="Compare the price of gpt-4o and DeepSeek-V3", llm=ChatOpenAI(model="o4-mini", temperature=1.0))  
     ```

2. **작업 실행**  
   - `run` 메서드를 호출하여 에이전트를 실행합니다.  
   - 구현 파일: `browser_use/agent/service.py`의 `run` 메서드  
   - 이 메서드는 최대 단계 수를 인자로 받아 작업을 실행합니다.  
   - 예시 코드:  
     ```python  
     await agent.run()  
     ```

3. **단계별 실행**  
   - `run` 메서드 내에서 `step` 메서드가 반복적으로 호출되어 각 작업 단계를 실행합니다.  
   - 구현 파일: `browser_use/agent/service.py`의 `step` 메서드  
   - 각 단계에서는 다음과 같은 작업이 수행됩니다:
     - **컨텍스트 준비**: `_prepare_context` 메서드를 호출하여 브라우저 상태를 준비합니다.
     - **모델 출력 가져오기**: `_get_next_action` 메서드를 호출하여 LLM의 출력을 가져옵니다.
     - **작업 실행**: `_execute_actions` 메서드를 호출하여 모델 출력에 따라 작업을 실행합니다.

4. **결과 처리**  
   - 각 단계가 완료되면 결과를 처리하고 상태를 업데이트합니다.  
   - 구현 파일: `browser_use/agent/service.py`의 `_post_process` 메서드  
   - 이 메서드는 다운로드 추적 및 결과 로깅을 처리합니다.

## 시작 과정
- 사용자는 `pip install browser-use` 명령어로 패키지를 설치합니다.
- 이후, Playwright를 설치하여 브라우저를 준비합니다:
  ```bash
  playwright install chromium --with-deps --no-shell
  ```
- 마지막으로, 에이전트를 실행하기 위해 `asyncio.run(main())`을 호출하여 비동기적으로 작업을 수행합니다.

### 소스에서 따라갈 위치

**`run` 정의 부근의 호출** (`browser_use/agent/service.py:1182`)
- `browser_use/agent/service.py:1190` · `loop = asyncio.get_event_loop()`
**`step` 정의 부근의 호출** (`browser_use/agent/service.py:681`)
- `browser_use/agent/service.py:684` · `self.step_start_time = time.time()`
- `browser_use/agent/service.py:690` · `browser_state_summary = await self._prepare_context(step_info)`
- `browser_use/agent/service.py:693` · `await self._get_next_action(browser_state_summary)`
- `browser_use/agent/service.py:694` · `await self._execute_actions()`
- `browser_use/agent/service.py:697` · `await self._post_process()`
- `browser_use/agent/service.py:701` · `await self._handle_step_error(e)`
- `browser_use/agent/service.py:704` · `await self._finalize(browser_state_summary)`
**`_prepare_context` 정의 부근의 호출** (`browser_use/agent/service.py:706`)
- `browser_use/agent/service.py:712` · `self.logger.debug(f'🌐 Step {self.state.n_steps}: Getting browser state...')`
- `browser_use/agent/service.py:713` · `browser_state_summary = await self.browser_session.get_browser_state_with_recovery(`
- `browser_use/agent/service.py:716` · `current_page = await self.browser_session.get_current_page()`
- `browser_use/agent/service.py:719` · `await self._check_and_update_downloads(f'Step {self.state.n_steps}: after getting browser state')`
- `browser_use/agent/service.py:721` · `self._log_step_context(current_page, browser_state_summary)`
- `browser_use/agent/service.py:722` · `await self._raise_if_stopped_or_paused()`
- `browser_use/agent/service.py:725` · `self.logger.debug(f'📝 Step {self.state.n_steps}: Updating action models...')`
- `browser_use/agent/service.py:726` · `await self._update_action_models_for_page(current_page)`
- `browser_use/agent/service.py:729` · `page_filtered_actions = self.controller.registry.get_prompt_description(current_page)`
- `browser_use/agent/service.py:732` · `self.logger.debug(f'💬 Step {self.state.n_steps}: Creating state messages for context...')`
**실행 설정이 가리키는 모듈**
- `pyproject.toml:95`  · `browseruse = "browser_use.cli:main"` → `browser_use/cli.py`
- `pyproject.toml:96`  · `browser-use = "browser_use.cli:main"` → `browser_use/cli.py`

```mermaid
flowchart TD
    A["Instantiate Agent"] --> B["Set Task"]
    B --> C["Initialize LLM"]
    C --> D["Run Agent"]
    D --> E["Execute Task"]
    E --> F["Connect to MCP Servers"]
    F --> G["Register Tools"]
    G --> H["Complete Task"]
    H --> I["Cleanup"]
```

# 아키텍처와 주요 컴포넌트

# 아키텍처와 주요 컴포넌트

## 아키텍처 개요
'Browser-use'의 아키텍처는 모듈화되어 있으며, 각 모듈은 특정 책임을 가지고 있습니다. 주요 구성 요소는 다음과 같습니다:

1. **Agent**  
   - `Agent` 클래스는 브라우저 세션을 관리하고 작업을 실행하는 역할을 합니다.  
   - 구현 파일: `browser_use/agent/service.py`  
   - 이 클래스는 사용자가 정의한 작업을 수행하기 위해 LLM과 상호작용합니다.

2. **Controller**  
   - `Controller` 클래스는 작업 등록 및 실행을 관리합니다.  
   - 구현 파일: `browser_use/controller/service.py`  
   - 이 클래스는 에이전트의 핵심 로직과 분리되어 있어, 작업 관리의 책임을 명확히 합니다.

3. **LLM 모듈**  
   - 다양한 언어 모델과의 상호작용을 위한 모듈입니다.  
   - 구현 파일: `browser_use/llm/__init__.py`  
   - 이 모듈은 사용자가 선택한 모델에 따라 작업을 수행할 수 있도록 지원합니다.

4. **파일 시스템 관리**  
   - `FileSystem` 클래스는 파일 및 디렉토리 관리를 위한 메서드를 제공합니다.  
   - 구현 파일: `browser_use/filesystem/file_system.py`  
   - 이 클래스는 에이전트가 작업 중 필요한 데이터를 읽고 쓸 수 있도록 합니다.

5. **상태 관리**  
   - `AgentState` 클래스는 에이전트의 상태 정보를 유지합니다.  
   - 구현 파일: `browser_use/agent/views.py`  
   - 이 클래스는 작업 진행 상황, 마지막 결과 및 오류 정보를 포함합니다.

## 모듈 간 상호작용
각 모듈은 서로 상호작용하여 전체 시스템의 기능을 수행합니다. 예를 들어, `Agent` 클래스는 `Controller`를 통해 작업을 등록하고, LLM 모듈을 통해 모델 출력을 가져옵니다. 이러한 구조는 코드의 유지보수성과 확장성을 높이며, 새로운 기능을 추가하는 데 용이합니다.

```mermaid
flowchart TD
    A["Agent"] -->|"Uses"| B["Controller"]
    B -->|"Manages"| C["MCP Client"]
    B -->|"Integrates"| D["LLM Module"]
    C -->|"Connects to"| E["External MCP Servers"]
    D -->|"Provides"| F["AI Models"]
    E -->|"Extends"| A
    F -->|"Enhances"| A
```

# 사용된 Agent 기술과 설계 패턴

# 사용된 Agent 기술과 설계 패턴

## 기술 스택
'Browser-use' 프로젝트는 다음과 같은 기술 스택을 사용합니다:

1. **Python**  
   - 이 프로젝트는 Python 3.11 이상에서 실행됩니다.  
   - Python의 비동기 프로그래밍 기능을 활용하여 효율적인 작업 처리를 지원합니다.

2. **Playwright**  
   - 웹 브라우저 자동화를 위한 도구로, 다양한 브라우저에서의 테스트 및 자동화를 지원합니다.  
   - 이 도구는 웹 페이지와의 상호작용을 간소화하여 에이전트가 작업을 수행할 수 있도록 합니다.

3. **LLM 통합**  
   - OpenAI, Anthropic 등 다양한 언어 모델과의 통합을 통해 AI 에이전트가 더 스마트하게 작업을 수행할 수 있도록 합니다.  
   - `ChatOpenAI` 클래스는 OpenAI API와의 상호작용을 위한 래퍼 역할을 합니다.

## 설계 패턴
이 프로젝트는 다음과 같은 설계 패턴을 사용합니다:

1. **모듈화**  
   - 각 기능이 별도의 모듈로 분리되어 있어 유지보수와 확장이 용이합니다.  
   - 예를 들어, `browser_use/llm` 모듈은 언어 모델과의 상호작용을 담당합니다.

2. **비동기 프로그래밍**  
   - 비동기 함수와 이벤트 루프를 사용하여 작업을 효율적으로 처리합니다.  
   - `asyncio` 라이브러리를 활용하여 비동기 작업을 관리합니다.

3. **상태 관리**  
   - 에이전트의 상태를 관리하기 위해 `AgentState` 클래스를 사용합니다.  
   - 이 클래스는 작업 진행 상황과 오류 정보를 포함하여 에이전트의 상태를 추적합니다.

## 결론
이러한 기술과 설계 패턴을 통해 'Browser-use'는 웹 브라우저 자동화를 위한 강력하고 유연한 솔루션을 제공합니다. 사용자는 AI 에이전트를 통해 반복적인 작업을 자동화하고, 더 중요한 업무에 집중할 수 있습니다.

# 중요한 코드와 문서

# 중요한 코드와 문서

## 주요 파일
1. **`browser_use/agent/service.py`**  
   - 이 파일은 에이전트의 핵심 로직을 포함하고 있으며, 작업 실행을 위한 `Agent` 클래스를 정의합니다.  
   - 주요 메서드: `run`, `step`, `_prepare_context`, `_get_next_action`, `_execute_actions` 등.

2. **`browser_use/controller/service.py`**  
   - `Controller` 클래스를 정의하여 작업 등록 및 실행을 관리합니다.  
   - 이 파일은 에이전트의 핵심 로직과 분리되어 있어, 작업 관리의 책임을 명확히 합니다.

3. **`browser_use/llm/openai/chat.py`**  
   - OpenAI API와의 상호작용을 위한 `ChatOpenAI` 클래스를 포함합니다.  
   - 이 클래스는 모델 호출 및 응답 처리를 위한 메서드를 제공합니다.

4. **`browser_use/filesystem/file_system.py`**  
   - 파일 및 디렉토리 관리를 위한 `FileSystem` 클래스를 정의합니다.  
   - 이 클래스는 에이전트가 작업 중 필요한 데이터를 읽고 쓸 수 있도록 합니다.

5. **`README.md`**  
   - 프로젝트에 대한 전반적인 설명과 사용 방법을 제공합니다.  
   - 사용자는 이 문서를 통해 프로젝트의 기능과 설치 방법을 이해할 수 있습니다.

## 문서화
- 프로젝트의 문서는 [Documentation](https://docs.browser-use.com) 링크를 통해 제공됩니다.  
- 사용자는 이 문서를 통해 설치, 실행 및 사용 방법에 대한 자세한 정보를 얻을 수 있습니다.

# 설치·실행·사용 방법

# 설치·실행·사용 방법

## 설치 방법
1. **Python 설치**  
   - Python 3.11 이상이 설치되어 있어야 합니다.  
   - Python 설치 후, pip를 사용하여 `browser-use` 패키지를 설치합니다:
     ```bash
     pip install browser-use
     ```

2. **Playwright 설치**  
   - Playwright를 설치하여 브라우저를 준비합니다:
     ```bash
     playwright install chromium --with-deps --no-shell
     ```

3. **환경 변수 설정**  
   - API 키와 기타 설정을 `.env` 파일에 추가합니다:
     ```bash
     OPENAI_API_KEY=
     ANTHROPIC_API_KEY=
     AZURE_OPENAI_ENDPOINT=
     AZURE_OPENAI_KEY=
     GOOGLE_API_KEY=
     DEEPSEEK_API_KEY=
     GROK_API_KEY=
     NOVITA_API_KEY=
     ```

## 실행 방법
1. **에이전트 실행**  
   - 아래와 같은 코드를 사용하여 에이전트를 실행합니다:
     ```python
     import asyncio
     from dotenv import load_dotenv
     load_dotenv()
     from browser_use import Agent
     from browser_use.llm import ChatOpenAI

     async def main():
         agent = Agent(
             task="Compare the price of gpt-4o and DeepSeek-V3",
             llm=ChatOpenAI(model="o4-mini", temperature=1.0),
         )
         await agent.run()

     asyncio.run(main())
     ```

## 사용 방법
- 사용자는 다양한 작업을 정의하여 에이전트를 통해 자동화할 수 있습니다.  
- 예를 들어, 웹 스크래핑, 양식 작성, 데이터 수집 등의 작업을 수행할 수 있습니다.  
- 자세한 사용 예시는 [examples](examples) 디렉토리에서 확인할 수 있습니다.

# 다른 프로젝트에 적용하는 방법

# 다른 프로젝트에 적용하는 방법

## 통합 방법
'Browser-use' 프로젝트는 다양한 다른 프로젝트와 통합하여 사용할 수 있습니다. 다음은 통합 방법에 대한 몇 가지 제안입니다:

1. **MCP 서버와의 통합**  
   - Model Context Protocol(MCP)을 지원하여 외부 MCP 서버와 연결할 수 있습니다.  
   - 예를 들어, Claude Desktop과 같은 외부 도구와 통합하여 작업을 수행할 수 있습니다.  
   - 구현 예시:  
     ```json  
     {
       "mcpServers": {
         "browser-use": {
           "command": "uvx",
           "args": ["browser-use[cli]", "--mcp"],
           "env": {
             "OPENAI_API_KEY": "sk-..."
           }
         }
       }
     }
     ```

2. **CLI 도구로 사용**  
   - `browser-use` CLI 도구를 사용하여 명령줄에서 직접 작업을 수행할 수 있습니다.  
   - 설치 방법:  
     ```bash
     pip install "browser-use[cli]"
     browser-use
     ```

3. **기타 프로젝트와의 연계**  
   - 다른 Python 프로젝트에서 `browser-use`를 라이브러리로 사용하여 웹 자동화 기능을 추가할 수 있습니다.  
   - 예를 들어, 데이터 수집 프로젝트에서 `browser-use`를 사용하여 웹에서 데이터를 자동으로 수집할 수 있습니다.

## 커스터마이징
- 사용자는 필요에 따라 `Agent` 클래스를 상속하여 자신만의 에이전트를 구현할 수 있습니다.  
- 이를 통해 특정 작업에 최적화된 에이전트를 만들 수 있습니다.

# 주의사항과 분석 한계

# 주의사항과 분석 한계

## 주의사항
1. **환경 설정**  
   - 이 프로젝트는 Python 3.11 이상에서만 작동합니다.  
   - Playwright와 같은 외부 라이브러리의 설치가 필요하며, 이 과정에서 발생할 수 있는 오류에 주의해야 합니다.

2. **API 키 관리**  
   - 사용자는 `.env` 파일에 API 키를 안전하게 저장해야 하며, 이 파일은 버전 관리 시스템에 포함되지 않도록 주의해야 합니다.

3. **작업의 복잡성**  
   - 자동화할 작업의 복잡성에 따라 에이전트의 성능이 달라질 수 있습니다.  
   - 복잡한 웹 페이지나 동적 콘텐츠가 포함된 페이지에서는 예상치 못한 오류가 발생할 수 있습니다.

## 분석 한계
1. **테스트 범위**  
   - 현재 제공되는 테스트는 기본적인 기능에 대한 검증에 중점을 두고 있으며, 모든 사용 사례를 포괄하지 않습니다.  
   - 사용자는 자신의 특정 요구 사항에 맞는 추가 테스트를 작성해야 할 수 있습니다.

2. **문서화 부족**  
   - 일부 기능에 대한 문서화가 부족할 수 있으며, 사용자가 이해하는 데 어려움을 겪을 수 있습니다.  
   - 사용자 커뮤니티의 기여를 통해 문서화를 개선할 필요가 있습니다.

# 다음 탐색 가이드

# 다음 탐색 가이드

## 추가 자료
1. **공식 문서**  
   - [Documentation](https://docs.browser-use.com)에서 설치 및 사용 방법에 대한 자세한 정보를 확인할 수 있습니다.
   - API 문서와 예제 코드도 포함되어 있어, 사용자가 쉽게 이해하고 활용할 수 있도록 돕습니다.

2. **예제 코드**  
   - `examples` 디렉토리에서 다양한 사용 사례를 확인할 수 있습니다.  
   - 사용자는 이 예제를 기반으로 자신의 프로젝트에 맞게 코드를 수정할 수 있습니다.

3. **커뮤니티 참여**  
   - [Discord](https://link.browser-use.com/discord)에서 다른 사용자들과 소통하고, 질문이나 피드백을 공유할 수 있습니다.
   - 커뮤니티의 도움을 통해 문제를 해결하고, 새로운 아이디어를 얻을 수 있습니다.

## 기여 방법
- 프로젝트에 기여하고 싶다면, GitHub에서 이슈를 열거나 풀 리퀘스트를 제출할 수 있습니다.  
- 문서화 개선, 버그 수정, 새로운 기능 추가 등 다양한 방법으로 기여할 수 있습니다.
