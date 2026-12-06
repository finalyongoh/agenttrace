# crewAI 0.22.5: 역할이 다른 LLM 에이전트를 하나의 작업 흐름으로 조립하는 Python 라이브러리

### 한눈에 보기
crewAI는 역할과 목표가 다른 LLM 에이전트에 작업을 배정하고, 작업 순서와 결과 전달을 관리하는 Python 프레임워크다. 분석 대상은 `pyproject.toml:1–9`에 선언된 **0.22.5**다. README의 대표 예제는 검색 도구를 사용하는 연구자가 조사 결과를 만들고, 작성자가 그 결과를 바탕으로 블로그 글을 쓰는 흐름이다. 사용자는 각자의 책임을 `Agent`, 실행할 일을 `Task`, 둘을 묶어 실행하는 단위를 `Crew`로 표현한 뒤 `crew.kickoff()`를 호출한다.

### 구현의 중심
`src/crewai/crew.py`의 `Crew`는 작업과 에이전트 목록, 실행 정책, 공유 캐시와 실행 지표를 관리한다. `src/crewai/task.py`의 `Task`는 설명과 기대 산출물을 프롬프트로 구성하고, 실행 결과의 원문과 내보낸 값을 보존한다. `src/crewai/agent.py`의 `Agent`는 역할·목표·배경을 모델 프롬프트에 반영하며, 실제 계획과 도구 호출의 반복은 `src/crewai/agents/executor.py`의 `CrewAgentExecutor`가 맡는다. 따라서 업무 단계의 순서와 개별 에이전트가 판단하는 내부 단계를 나누어 읽을 수 있다.

### 기술과 선택지
패키지는 Pydantic, LangChain, OpenAI 클라이언트, Instructor, OpenTelemetry에 의존하고, 프로젝트 생성 명령에는 Click을 사용한다. 기본 계획 모델은 `ChatOpenAI`이며, 필요에 따라 에이전트의 `llm`과 도구 호출을 형식화하는 `function_calling_llm`을 나누어 설정할 수 있다. `src/crewai/process.py:4–11`에서 확인되는 모드는 순차와 계층 두 가지다. 순차 실행은 배정된 에이전트를 호출하고, 계층 실행은 `manager_llm`과 동료 도구를 가진 관리자 에이전트를 거친다. 작업 출력은 원문이 기본이며, 별도 설정으로 JSON 문자열이나 Pydantic 객체로 변환하거나 파일에 기록할 수 있다.

### 추천 독자
조사와 작성, 초안과 검토처럼 책임을 분리할 수 있는 업무를 Python에서 구현하는 개발자에게 적합하다. 특히 프롬프트만 바꾸는 수준을 넘어, 단계별 입력·도구·산출물을 명시하고 싶은 팀이라면 `Crew`와 `Task`의 경계부터 보면 된다. 반면 영속적인 작업 큐나 장애 후 재개 기능을 찾는 독자라면, 이 자료에서 확인한 범위는 라이브러리 호출과 프로세스 내 상태 관리까지라는 점을 먼저 구분해야 한다. 설치된 `crewai` 명령 또한 여기서 확인한 범위에서는 작업 실행 서버가 아니라 프로젝트 생성 진입점이다.

# 프롬프트 여러 개를 연결할 때 생기는 책임 배정과 결과 전달 문제

### 문제의 구체적인 형태
한 번의 모델 호출에 자료 조사와 콘텐츠 작성을 모두 맡기면, 어느 단계가 어떤 근거를 만들었는지 분리하기 어렵다. 반대로 호출을 직접 나누면 개발자가 작업 순서, 프롬프트 조합, 이전 결과의 전달, 실패 시 산출물 처리까지 코드로 관리해야 한다. README의 연구자·작성자 예제는 이 두 번째 문제를 보여 준다. 연구자에게만 `SerperDevTool`을 주고, 작성 작업에는 조사 결과를 활용하라는 별도의 지시와 기대 산출물을 둔다. 도구 접근 범위와 작성 책임을 같은 프롬프트에 섞지 않는 구성이다.

### 책임과 실행 정책의 분리
`src/crewai/agent.py:62–87`의 `Agent`는 `role`, `goal`, `backstory`로 판단의 관점을 표현하고, `src/crewai/task.py`의 `Task.prompt()`는 개별 업무 설명과 `expected_output`을 결합한다. 한편 `src/crewai/crew.py`의 `Crew`는 누가 어떤 순서로 실행되는지를 정한다. 예를 들어 같은 역할과 작업 정의를 쓰더라도, 순차형에서는 작업에 붙은 담당자를 직접 호출하고 계층형에서는 별도 관리자에게 작업을 넘긴다. 역할에 담긴 지시와 실제 호출을 선택하는 정책은 서로 다른 층에 있다.

### 단계 사이의 데이터 전달
순차 루프에서는 `task.execute(context=task_output)`로 직전 동기 작업의 반환값을 넘긴다. 특정 선행 작업을 지정하려면 `Task.context`를 사용할 수 있는데, 이 경우 `src/crewai/task.py:116`의 `Task.execute()`는 자동 전달값 대신 지정된 선행 작업들의 `raw_output`을 모은다. 필요한 비동기 선행 작업은 스레드가 끝날 때까지 기다린다. 여기서 중요한 차이는 ‘직전 결과’가 내보내기 처리 후의 값일 수 있지만, 명시한 선행 작업 목록에서는 원문을 선택한다는 것이다. 분석 결과를 문장으로 전달할지, 구조화한 값으로 이어 갈지에 따라 구성을 달리해야 한다.

### 어디까지 해결하는가
`src/crewai/task.py:210–251`의 `Task._export_output()`은 모델 출력을 후속 코드에서 다룰 수 있도록 JSON이나 Pydantic 형태로 변환하고, 옵션에 따라 파일에 기록한다. 다만 `ConverterError`가 반환되면 원문을 사용하므로, 변환 요청을 넣었다고 항상 기대 타입이 돌아오는 것은 아니다. 마찬가지로 `expected_output`이 프롬프트에 들어간다는 사실은 업무 결과의 정확성이나 사실 검증을 보장하지 않는다. 이 프로젝트가 직접 제공하는 것은 담당자·입력·결과의 연결을 명시하는 실행 구조이며, 결과의 품질 기준은 사용하는 애플리케이션이 별도로 정해야 한다.

# 역할 정의, 프로세스 선택, 동료 위임, 도구 호출, 결과 내보내기

### 1. 역할별 작업 정의
`src/crewai/agent.py`의 `Agent`는 `role`, `goal`, `backstory`를 받아 모델 실행에 반영한다. `src/crewai/task.py`의 `Task.prompt()`는 작업 설명과 기대 산출물을 별도로 결합한다. README처럼 연구자에게는 동향을 조사해 항목별 결과를 만들도록, 작성자에게는 제공된 조사 결과로 네 문단 이상의 글을 작성하도록 지정할 수 있다. 역할은 일반적인 책임을, 작업은 이번 실행에서 끝내야 할 일을 표현한다.

### 2. 순차 또는 관리자 기반 실행
`src/crewai/crew.py:223`의 `_run_sequential_process()`는 작업 목록의 순서를 따르며 직전 동기 결과를 다음 호출에 넘긴다. 같은 파일의 `_run_hierarchical_process()`는 `manager_llm`과 동료 도구를 가진 `Agent`를 생성해 각 작업의 실행자로 전달한다. 담당자와 업무 순서를 미리 정할 수 있는 조사·작성 흐름은 순차형으로 표현하기 쉽다. 계층형은 작업별로 동료의 도움을 요청할 판단을 관리자에게 맡기는 방식이며, 작업 목록 자체를 동적으로 재정렬한다고 볼 근거는 없다.

### 3. 동료에게 위임하거나 질문하기
`src/crewai/tools/agent_tools.py:17–67`의 `AgentTools.tools()`는 `Delegate work to co-worker`와 `Ask question to co-worker`를 `StructuredTool`로 노출한다. 내부 `_execute()`는 요청된 동료의 역할 이름을 공백과 대소문자 기준으로 정규화해 찾고, 임시 `Task`를 만들어 해당 동료의 `execute_task()`를 호출한다. 순차 실행에서 이 도구들이 붙으려면 담당자의 위임이 허용되어 있고 실제로 다른 동료가 있어야 한다. 에이전트를 여럿 등록하는 것만으로 항상 위임이 일어나는 것은 아니다.

### 4. 등록 도구 연결 및 호출
`src/crewai/agent.py`의 `_parse_tools()`는 선택 패키지 `crewai_tools`의 `BaseTool`을 `to_langchain()`으로 어댑트한다. `src/crewai/agents/executor.py`의 `_iter_next_step()`은 모델 액션을 `ToolUsage`로 파싱하고, 등록 이름에 맞는 도구를 선택한다. `src/crewai/tools/tool_usage.py`는 캐시를 조회하고 인자 스키마에 맞춰 실행을 시도하며, 실패가 지속되면 오류를 관찰값으로 반환한다. README의 검색 도구는 이 확장 경로의 사용 예다. 검색 서비스 내부의 요청 구현은 분석 범위에 포함되지 않았다.

### 5. 원문·구조화 결과·파일 출력
`Task._export_output()`은 기본적으로 텍스트를 반환하되, `output_pydantic` 또는 `output_json`이 지정되면 변환기를 사용한다. `output_file`은 작업 산출물을 후처리나 검토에 사용할 파일로 남기는 옵션이다. `src/crewai/tasks/task_output.py`의 `TaskOutput`은 결과의 원문과 내보낸 값을 따로 보존하며, `Task.callback`도 이 객체를 받는다. 따라서 화면에는 요약된 항목을 보여 주고 원문은 검토 대상으로 보존하는 구성이 가능하다. 단, 구조화 변환 실패 시 원문이 돌아올 수 있으므로 콜백이나 후속 처리에서 타입을 확인해야 한다.

# Poetry 빌드와 Click 시작 경로, 그리고 Crew.kickoff에서 결과 반환까지

[확인 불가] 프로젝트 생성 함수의 본문, 생성된 앱의 시작 경로, LangChain 상속 메서드의 내부 연결은 제공되지 않았다. **시작과 빌드:** README는 저장소에서 `poetry lock`, `poetry install`로 의존성을 준비하고 `poetry build`로 배포용 패키지(wheel과 소스 배포본)를 만드는 경로를 안내한다. 로컬 설치 예는 `pip install dist/*.tar.gz`다. `pyproject.toml`의 `poetry.core.masonry.api`는 `src/crewai`를 패키징하고, 설치된 `crewai` 명령의 호출 대상을 `crewai.cli.cli:crewai`로 지정한다. `src/crewai/cli/cli.py:3–18`에서 이 함수는 Click 그룹이다. `crewai create <project_name>`이면 Click이 `create(project_name)`을 호출하고, 이 핸들러는 인자를 그대로 `src/crewai/cli/create_crew.py`의 `create_crew(project_name)`에 넘긴다. 이 호출이 작업 실행으로 이어진다는 증거는 없다.

**1. 실행 진입과 분기.** README의 명시적 실행 대상은 Python 코드의 `result = crew.kickoff()`다. `Crew` 객체 생성 시 검증기가 로거, 캐시, RPM 제어기와 텔레메트리 추적기를 준비한다(`src/crewai/crew.py:115–152`). `kickoff()`는 `self._telemetry.crew_execution_span(self)`로 실행 추적을 시작하고 `self._interpolate_inputs(inputs)`로 같은 입력을 작업과 에이전트에 보간한다. 에이전트의 언어 설정을 갱신하고, `function_calling_llm` 또는 `step_callback`이 없는 경우 해당 Crew 값을 넣고 각각 `agent.create_agent_executor()`를 호출한다. 이후 `self._run_sequential_process()` 또는 `self._run_hierarchical_process()`를 선택하고, 그 밖의 모드에는 `NotImplementedError`를 발생시킨다.

**2. 작업 호출과 컨텍스트 선택.** 순차 루프는 `task_output = ""`에서 시작해 조건부로 위임 도구를 붙이고, 각 `Task` 객체를 수신자로 하여 `output = task.execute(context=task_output)`를 실행한다. 동기 작업일 때만 `task_output = output`으로 갱신한다. 계층 모드에서는 `task.execute(agent=manager, context=task_output, tools=manager.tools)`의 반환값을 바로 대입한다. `src/crewai/task.py:116`에서 실행자는 `agent or self.agent`로 정해지고, 둘 다 없으면 직접 실행 예외가 발생한다. 다만 순차 루프는 그 전에 `task.agent.allow_delegation`을 읽으므로, 미배정 작업이 그 예외까지 도달한다고 볼 수는 없다. 명시적 `self.context`가 있으면 선행 비동기 작업의 `task.thread.join()`을 수행하고, 이용 가능한 `task.output.raw_output`을 줄바꿈으로 연결해 전달받은 값을 대체한다. 동기 분기는 `self._execute(task=self, agent=agent, context=context, tools=tools)`의 결과를 반환하고, 비동기 분기는 같은 메서드를 대상으로 `args=(agent, self, context, tools)`인 스레드를 시작한 뒤 값을 반환하지 않는다.

**3. 모델 실행과 도구 반복.** `Task._execute()`는 선택된 `Agent` 객체를 수신자로 하여 `agent.execute_task(task=task, context=context, tools=tools)`를 호출한다. `src/crewai/agent.py:163–206`의 이 메서드는 `task_prompt = task.prompt()`로 프롬프트를 만들고 컨텍스트를 반영하며, 작업 도구에 맞춰 `Agent.create_agent_executor()`로 실행기를 구성한다. 실행기의 상속 메서드 `invoke`에 작업 프롬프트와 도구 이름·설명을 전달한다. `invoke`의 내부 연결은 미확인이지만, 제공된 `src/crewai/agents/executor.py:35–95`의 `_call()`에서 `AgentFinish`나 즉시 반환 설정된 도구 결과로 종료하고, 실행 한도에 도달하면 정지 응답을 만드는 분기가 확인된다. 도구 액션 처리에서는 `tool_usage.parse(agent_action.log)`가 실행 로그를 파싱하는 호출이다.

**4. 결과 저장과 정상 종료.** `Task._execute()`는 에이전트 반환값을 `self._export_output(result)`에 넘긴다. 변환기가 `ConverterError`를 반환하면 원문으로 대체한 뒤, `TaskOutput(description=self.description, exported_output=exported_output, raw_output=result)`를 `self.output`에 넣는다. 설정된 경우 `self.callback(self.output)`을 호출하고 내보낸 값을 반환한다. 순차 루프의 정상 종료에서는 `self._finish_execution(task_output)`이 설정된 RPM 타이머를 정지하고 `self._telemetry.end_crew(self, output)`을 호출한다. 이어 `self._format_output(task_output)`은 최종값 또는 `final_output`과 `tasks_outputs`를 담은 사전을 반환한다. `kickoff()`는 에이전트와 해당 시 관리자의 토큰 지표를 집계하고 결과를 돌려준다. 확인한 경로는 예외 시 정리 작업을 `finally`로 보장하지 않는다.

### 소스에서 따라갈 위치

**`kickoff` 정의 부근의 호출** (`src/crewai/crew.py:186`)
- `src/crewai/crew.py:188` · `self._execution_span = self._telemetry.crew_execution_span(self)`
- `src/crewai/crew.py:189` · `self._interpolate_inputs(inputs)`
- `src/crewai/crew.py:192` · `agent.i18n = I18N(language=self.language)`
- `src/crewai/crew.py:196` · `agent.create_agent_executor()`
- `src/crewai/crew.py:199` · `agent.create_agent_executor()`
- `src/crewai/crew.py:204` · `result = self._run_sequential_process()`
- `src/crewai/crew.py:206` · `result, manager_metrics = self._run_hierarchical_process()`
- `src/crewai/crew.py:207` · `metrics.append(manager_metrics)`
- `src/crewai/crew.py:210` · `raise NotImplementedError(`
- `src/crewai/crew.py:215` · `agent._token_process.get_summary() for agent in self.agents`
**`_run_sequential_process` 정의 부근의 호출** (`src/crewai/crew.py:223`)
- `src/crewai/crew.py:231` · `if len(self.agents) > 1 and len(agents_for_delegation) > 0:`
- `src/crewai/crew.py:232` · `task.tools += AgentTools(agents=agents_for_delegation).tools()`
- `src/crewai/crew.py:235` · `self._logger.log("debug", f"== Working Agent: {role}", color="bold_yellow")`
- `src/crewai/crew.py:236` · `self._logger.log(`
- `src/crewai/crew.py:240` · `output = task.execute(context=task_output)`
- `src/crewai/crew.py:245` · `self._logger.log("debug", f"== [{role}] Task output: {task_output}\n\n")`
- `src/crewai/crew.py:247` · `self._finish_execution(task_output)`
- `src/crewai/crew.py:248` · `return self._format_output(task_output)`
**`execute` 정의 부근의 호출** (`src/crewai/task.py:116`)
- `src/crewai/task.py:130` · `raise Exception(`
- `src/crewai/task.py:138` · `task.thread.join()`
- `src/crewai/task.py:140` · `context.append(task.output.raw_output)`
- `src/crewai/task.py:141` · `context = "\n".join(context)`
- `src/crewai/task.py:146` · `self.thread = threading.Thread(`
- `src/crewai/task.py:149` · `self.thread.start()`
- `src/crewai/task.py:151` · `result = self._execute(`

```mermaid
flowchart TD
    CLI["Installed CLI entry point"] --> Create["Create project scaffold"]
    Create -.->|"Scaffold-to-runtime link unverified"| Configure["Configure agents, tasks, and sequential process"]
    Configure --> Kickoff["Call Crew.kickoff from Python"]
    Kickoff --> Context["Build context from available task outputs"]
    Context --> Agent["Run the task with its assigned agent"]
    Agent --> Save["Store the task output"]
    Save --> More{"More tasks?"}
    More -->|Yes| Context
    More -->|No| Done["Return the crew result and finish"]
```

# 조립, 작업 실행, 모델 루프, 도구와 관측 기능의 모듈 경계

### 조립과 오케스트레이션
`src/crewai/crew.py`의 `Crew`는 실행의 최상위 객체다. `agents`와 `tasks`를 직접 받거나, `_setup_from_config()`로 설정의 두 항목을 확인해 객체를 조립한다. `_create_task()`는 설정에 기록된 `agent` 값을 에이전트의 `role`과 대조해 해당 인스턴스를 `Task`에 연결한다. 실행 모드의 값은 `src/crewai/process.py`의 `Process`에 정의되고, 실제 순차·계층 실행 구현은 `Crew`에 있다. 즉 열거형은 선택 가능한 정책을 표현하며, 그 자체가 작업을 실행하지는 않는다.

### 업무 경계와 모델 실행
`src/crewai/task.py`는 작업 컨텍스트, 동기·비동기 분기, 결과 변환과 완료 통지를 담당한다. 텍스트를 생성하는 책임은 `Agent.execute_task()`로 넘기며, 결과는 `src/crewai/tasks/task_output.py`의 `TaskOutput`에 원문과 가공한 값으로 보관한다. `src/crewai/agent.py`는 역할 기반 프롬프트와 모델, 도구 목록을 `CrewAgentExecutor`에 맞춰 구성한다. 따라서 작업 반환 형태를 변경하는 코드는 `Task`에서, 모델 입력과 동작을 바꾸는 코드는 `Agent`에서 읽는 편이 정확하다.

### 실행 루프와 도구 모듈
`src/crewai/agents/executor.py`는 계획이 최종 답변인지 도구 액션인지에 따라 처리하고, 도구 액션의 파싱과 호출은 `src/crewai/tools/tool_usage.py`의 `ToolUsage`에 맡긴다. 동료 위임도 `src/crewai/tools/agent_tools.py`의 일반 도구 구현으로 노출된다. 이 도구는 역할을 찾아 임시 작업을 생성하고 다른 `Agent`의 실행 메서드를 호출하므로, 동료 협업은 별도 메시지 브로커가 아니라 확인된 Python 호출 경로로 설명할 수 있다. `src/crewai/utilities/instructor.py`는 구조화 응답을 위해 OpenAI 클라이언트에 응답 모델을 전달하는 연동 지점이다.

### 선언형 조립과 공용 지원 기능
`src/crewai/project/annotations.py`의 `@task`와 `@agent`는 팩터리 메서드를 표시한다. `@crew` 래퍼는 `@task` 등록 순서대로 작업을 생성한 다음, 작업에 연결된 에이전트와 `@agent` 메서드에서 찾은 에이전트를 `role`로 중복 제거하고 원래 팩터리 호출 전에 주입한다. 이 경로는 객체를 조립하는 방식이며, `Crew.kickoff()`와 별개의 실행 엔진이 아니다. 공용 자원으로는 Crew가 소속 에이전트에 공유하는 `CacheHandler`와 RPM 제어기가 있으며, `src/crewai/telemetry/telemetry.py`는 OpenTelemetry 추적을 구성한다. `Task.output`과 도구 캐시는 프로세스 내 객체이므로, 작업 결과 파일 기록과 동일한 영속화 수단으로 해석하면 안 된다.

```mermaid
flowchart TD
    Project["Project module: declarative assembly"] --> Crew["Crew: orchestration"]
    Crew --> Process["Process: sequential or hierarchical"]
    Crew --> Resources["Shared resources"]
    Crew --> Task["Task: inputs and expected output"]
    Crew --> Agent["Agent: role and goal"]
    Task -->|Assigned to| Agent
    Agent --> Loop["Agents module: execution loop"]
    Loop --> Model["Language model: local or remote"]
    Loop --> Tools["Tools module: tool invocation"]
    Loop -->|Produces| Output["Task output"]
```

# 역할 프롬프트와 계획–행동–관찰 루프, 모델 및 도구의 분리

### 역할 프롬프트와 모델 연결
`src/crewai/agent.py:102–114`의 `Agent.llm` 기본 팩터리는 `ChatOpenAI(model=os.environ.get("OPENAI_MODEL_NAME", "gpt-4"))`다. `Agent.create_agent_executor()`는 `role`, `goal`, `backstory`를 프롬프트에 고정하고 작업 입력, 도구 설명·이름, 중간 기록을 실행 시 채운다. 중간 단계에서 얻은 기록은 `agent_scratchpad`에 반영된다. 모델 호출에는 관찰 구분자를 정지 조건으로 바인딩하고, 출력은 `CrewAgentParser`에 넘긴다. 파서 본문은 제공되지 않았으므로 액션과 최종 답변을 나누는 정확한 문자열 문법은 확인 범위 밖이다.

### 계획·행동·관찰을 반복하되 종료 조건을 둔다
`src/crewai/agents/executor.py:35–164`의 `CrewAgentExecutor`는 모델이 다음 행동을 선택하면 도구 결과를 관찰값으로 얻고 이를 다음 계획에 사용할 수 있게 한다. 최종 답변이 나오거나 즉시 반환 대상인 도구가 결과를 만들면 실행을 끝낸다. `max_iterations - 2`에 도달하면 한 차례 최종 답변을 유도하는 관찰값을 추가하며, 상한에 닿으면 정지 응답을 만든다. 에이전트의 기본 파싱 오류 처리에서는 `OutputParserException`을 관찰값으로 바꿔 다음 단계에 제공한다. 이 동작은 모델이 출력을 고칠 기회를 주는 것이지, 정확한 결과를 보장하는 검증 절차는 아니다.

### 계획 모델과 도구 요청 형식화 모델을 분리한다
`Crew.kickoff()`는 에이전트에 `function_calling_llm`이 없을 때만 Crew의 값을 넣으므로, 개별 에이전트 설정이 우선한다. `src/crewai/tools/tool_usage.py`의 `_tool_calling()`은 이 모델이 있는 경우 허용된 도구 설명을 바탕으로 `Converter`를 통해 `tool_name`과 `arguments`를 구조화한다. 실행기는 파싱한 이름을 등록 도구와 대조한다. 도구 패키지 차이는 `Agent._parse_tools()`에서 `to_langchain()` 어댑터로 흡수한다. 계획 모델의 결과를 곧바로 임의 함수 호출로 보지 않고, 구조화와 등록 목록 검사를 별도 경계로 둔 구현이다.

### 동료를 도구로 노출하고, 메모리 범위는 실행기 수명을 따른다
`AgentTools.tools()`가 동료 질문·위임을 일반 도구로 제공하기 때문에, 관리자와 일반 작업 에이전트가 같은 실행 루프에서 동료에게 도움을 요청할 수 있다. `Agent.memory`는 기본적으로 꺼져 있으며 켜면 `Agent.create_agent_executor()`가 `chat_history`를 위한 `ConversationSummaryMemory`를 새로 만든다. `Agent.execute_task()` 또한 작업마다 실행기를 다시 만들기 때문에, 관찰된 경로만으로 작업 간 요약이 유지된다고 볼 수 없다. 이전 작업의 결과를 확실히 전달해야 한다면, 요약 메모리의 지속성을 가정하는 대신 `Task.context` 또는 순차 모드의 결과 전달 경로를 명시적으로 사용해야 한다.

# 사용 예제에서 실행 루프까지 연결해 읽을 여섯 파일

### 1. `README.md` — 공개 사용 흐름의 기준
`Getting Started`는 `pip install crewai`, 선택 도구 설치, API 키 설정을 거쳐 연구자·작성자 두 객체와 각자의 작업을 만든다. `README.md:132`의 `result = crew.kickoff()`를 출발점으로 잡으면 문서의 객체와 호출이 구현에 어떻게 대응하는지 따라갈 수 있다. 여행 계획, 채용 공고, 주식 분석 등은 외부 예제 저장소로 연결되므로, 이 README만 보고 해당 예제의 내부 구현을 단정하지 않는다.

### 2. `pyproject.toml` — 버전, 설치 범위, 콘솔 진입점
저장소 루트의 이 매니페스트는 버전 `0.22.5`, `src/crewai` 패키지 레이아웃, Python의 `>=3.10,<=3.13` 제약을 선언한다. `tools` extra가 `crewai-tools`를 끌어오며, `[tool.poetry.scripts]`는 `crewai`를 Click 그룹으로 연결한다. README의 설치 명령이 어떤 선택 의존성을 활성화하는지, CLI와 Python 라이브러리 실행을 왜 구분해야 하는지 확인할 수 있는 파일이다.

### 3. `src/crewai/crew.py` — 조립과 실행 정책
설정 기반 조립을 보려면 `_setup_from_config()`와 `_create_task()`를, 실행을 보려면 `kickoff()`부터 읽는다. `kickoff()`의 입력 보간 뒤 `_run_sequential_process()`에서는 직전 동기 작업의 결과 전달을, `_run_hierarchical_process()`에서는 관리자 생성과 `task.execute(agent=manager, ...)` 호출을 확인할 수 있다. 파일 후반의 `_finish_execution()`과 `_format_output()`은 정리 동작과 반환 형태를 구분한다.

### 4. `src/crewai/task.py` — 입력 전달과 산출물 계약
`Task.execute()`는 명시적 선행 작업을 모으고 스레드 실행 여부를 결정한다. `_execute()`는 에이전트 반환값을 결과 객체로 감싼 뒤 `Task.callback`을 호출한다. `_export_output()`은 변환 오류 시 원문 대체와 파일 기록을 처리하므로, 구조화 결과가 실제로 어떤 경우에 문자열로 바뀔 수 있는지 보려면 실행 메서드만 읽지 말고 변환 분기까지 확인해야 한다.

### 5. `src/crewai/agent.py` — 프롬프트, 모델, 도구 어댑터
`Agent.execute_task()`와 `create_agent_executor()`를 함께 보면 작업 프롬프트가 역할·모델·도구와 결합되어 실행기에 들어가는 지점을 찾을 수 있다. `llm` 기본 팩터리는 모델 환경 변수의 적용 위치이고, `_parse_tools()`는 선택 도구를 LangChain 인터페이스로 맞추는 위치다. 선택 메모리의 생성 지점도 이 파일에 있다.

### 6. `src/crewai/agents/executor.py` — 반복과 종료
`CrewAgentExecutor._call()`은 실행 한도와 종료 분기를 관리하고, `_iter_next_step()`은 계획과 파싱 오류를 처리하며 도구가 필요한 경우 `ToolUsage`로 넘긴다. 모델 호출이 이미 끝났는데 도구가 반복해서 실행되거나, 실행이 예상보다 일찍 종료되는 현상을 조사하려면 이 파일에서 최종 답변·즉시 반환 도구·반복 한도의 세 경로를 먼저 비교하면 된다.

# pip로 라이브러리를 설치하고 Python에서 실행하는 경로와 소스 빌드

[확인 불가] 생성된 프로젝트 내부의 구체적인 설치 명령과 실행 엔트리포인트는 확인되지 않았다. 아래는 README에 있는 라이브러리 사용 명령과 매니페스트에서 검증한 CLI 연결이다. `pyproject.toml`의 정확한 Python 선언은 `>=3.10,<=3.13`이며 패키지 버전은 `0.22.5`다. README의 버전 미지정 명령으로 설치하면 이 분석과 다른 릴리스를 선택할 수 있으므로, 결과를 비교할 때는 실제 설치 버전을 먼저 확인한다.

### 패키지 설치와 환경 변수
```bash
pip install crewai
# README의 SerperDevTool 예제를 사용할 경우 위 명령 대신 선택
pip install 'crewai[tools]'
```
기본 OpenAI 연결에는 `OPENAI_API_KEY`를, `SerperDevTool`을 사용하는 예제에는 추가로 `SERPER_API_KEY`를 설정한다. 키는 예제 소스에 실제 값으로 커밋하지 않는다. 기본 `ChatOpenAI` 모델 이름은 `OPENAI_MODEL_NAME`으로 바꿀 수 있으며, 미지정 시 이 버전의 코드에서는 `gpt-4`다. README는 로컬 Ollama 연결 예시로 `OPENAI_API_BASE=http://localhost:11434/v1`과 `OPENAI_MODEL_NAME=openhermes`를 제시한다. 해당 로컬 서비스가 실행 중이고 모델이 준비되어야 하며, 이 조합의 동작을 이번 분석에서 실행 검증한 것은 아니다.

### Python에서 작업 실행하기
다음은 README의 객체 조립 방식을 검색 없는 단일 작업으로 줄인 사용 예다. 위에서 설정한 OpenAI 키를 상속하는 환경에서 실행한다. 두 작업을 이어 붙일 때는 `tasks` 목록의 순서가 의미를 가진다. 계층형으로 바꾸는 경우에는 `Process.hierarchical` 외에 `manager_llm`도 설정해야 한다.
```python
from crewai import Agent, Task, Crew, Process

editor = Agent(role='편집자', goal='설명을 간결하게 작성한다',
               backstory='기술 문서를 편집한다', allow_delegation=False)
task = Task(description='코드 리뷰의 목적을 설명한다',
            expected_output='한국어 한 문단', agent=editor)
crew = Crew(agents=[editor], tasks=[task], process=Process.sequential)
print(crew.kickoff())
```

### 개발 환경·패키징·생성 명령의 구분
저장소에서 개발하려면 README가 안내하는 `poetry lock`, `poetry install`, `poetry shell`을 사용한다. 기여 과정에서 `pre-commit install`, `poetry run pytest`, `poetry run pyright`를 사용할 수 있고, `poetry build` 이후에는 `pip install dist/*.tar.gz`로 소스 배포본을 설치할 수 있다. 설치된 `crewai create <project_name>`은 `src/crewai/cli/cli.py`의 `create()`를 거쳐 생성을 요청하는 명령이지, 앞의 Python 작업을 곧바로 실행하는 명령이 아니다. `.github/workflows/mkdocs.yml`의 `mkdocs gh-deploy --force` 또한 문서 사이트 배포용이며 앱 런타임의 배포 절차가 아니다.

# 기존 Python 서비스에 도입할 때의 작업 경계, 출력 계약, 운영 책임

### 먼저 역할이 아니라 산출물 경계로 나눈다
예를 들어 사내 문서를 바탕으로 변경 사항 공지를 작성한다면, 먼저 ‘문서에서 변경점을 추출하는 작업’과 ‘변경점을 독자용 문장으로 편집하는 작업’을 나눌 수 있다. `Task.description`에는 수행할 일을, `expected_output`에는 필요한 항목과 형태를 넣고 `Agent`의 역할과 배경은 여러 작업에 공통된 책임으로 둔다. 두 단계가 고정되어 있다면 `Crew._run_sequential_process()`의 직전 동기 결과 전달을 이용할 수 있다. 여러 선행 결과가 필요해 `Task.context`를 지정할 때는 자동 전달값을 대체하고 선행 작업 원문을 합친다는 점을 고려한다.

### 도구와 검증은 필요한 단계에만 연결한다
`src/crewai/agent.py`의 `_parse_tools()` 경계에 기존 애플리케이션 기능을 맞춰 연결한다. 앞의 사례라면 조회 기능을 추출 에이전트에만 주고 편집 에이전트에는 주지 않는 구성이 가능하다. 도구가 외부 시스템을 변경하거나 민감한 데이터를 다룬다면, 모델의 판단을 승인으로 간주하지 말고 애플리케이션에서 입력 검증과 권한 확인을 수행하는 편이 안전하다. 결과를 단계별로 진단할 때는 실행기의 `step_callback`, 작업 완료 시에는 `Task.callback`을 사용할 수 있다. 둘은 관찰하는 대상과 호출 시점이 다르므로 같은 완료 이벤트로 취급하지 않는다.

### 구조화 반환을 애플리케이션 계약과 연결한다
`src/crewai/task.py`의 `_export_output()`에는 JSON과 Pydantic 변환 경로가 있지만, 변환기 오류가 반환되면 원문으로 대체된다. 따라서 외부 API 응답이나 저장 규약에 구조화 데이터가 필요하면, 콜백 또는 `kickoff()` 이후에 결과 타입과 필수 필드를 점검하고 실패를 호출자에게 명시적으로 전달한다. `TaskOutput.raw_output`은 변환 전 원문을 비교할 때 쓸 수 있다. `full_output`으로 받는 작업별 결과도, 비동기 작업의 완료가 별도로 확인되지 않았다면 모두 채워졌다고 가정하지 않는다.

### 운영 기능은 확인된 범위를 넘어 가정하지 않는다
`CacheHandler`는 프로세스 안의 사전이고, `ConversationSummaryMemory`는 실행기 재생성과 수명이 연결된다. 요청 간 상태 복구, 여러 프로세스 간 공유, 작업 재시도 이력 등이 필요한 프로젝트라면 기존 저장 계층에 별도로 구현할 책임으로 남겨 두는 편이 적절하다. 처음에는 직접 객체 조립과 순차 실행으로 컨텍스트·반환 계약을 검증하고, 역할 기반 설정이나 `project.annotations` 도입은 그 다음으로 미룰 수 있다. 계층형은 관리자가 판단해야 할 실제 업무가 생겼을 때 검토하며, 비동기 작업과 함께 쓰기 전에는 완료 시점과 결과 전달을 애플리케이션 테스트에서 확인한다.

# 비동기 완료, 출력 타입, 메모리 수명, 외부 전송에 대한 검증 경계

[확인 불가] 이 분석은 제공된 README, 검증된 findings와 소스 범위에 근거한 정적 분석이다. 패키지를 설치하거나 예제를 호출하고 테스트를 실행한 것이 아니다. `src/crewai/cli/create_crew.py` 본문과 생성된 프로젝트의 실행 진입점, `invoke()`에서 `_call()`로 이어지는 LangChain 내부 코드, `CrewAgentParser.parse()`의 분류 문법은 검증되지 않았다. 여기서 확인한 동작을 0.22.5 이후 릴리스의 계약으로 확대하거나, 선택 패키지의 도구 내부 동작까지 같은 수준으로 확인됐다고 해석하지 않는다.

### 비동기와 예외 정리
`src/crewai/task.py`의 비동기 실행은 스레드 시작 후 결과를 즉시 반환하지 않는다. 명시적 컨텍스트를 읽을 때 비동기 선행 작업에 `join()`을 호출하지만, 확인된 Crew 종료 경로에 모든 작업을 기다리는 별도 배리어는 보이지 않는다. 특히 계층 실행은 `task.execute(...)`의 결과를 곧바로 `task_output`에 대입하므로, 비동기 작업 이후 다음 단계가 무엇을 받는지는 동기 작업과 구분해서 검증해야 한다. 또한 `Crew._finish_execution()` 호출은 정상 루프 뒤에 있고 `finally`로 둘러싸여 있지 않아, 예외 상황에서 텔레메트리 종료와 RPM 타이머 정지가 보장된다고 말할 수 없다.

### 반환값·캐시·메모리의 의미
`_export_output()`은 변환 실패 시 원문을 돌려주고, 구조화에 사용할 모델을 `self.agent.function_calling_llm or self.agent.llm`에서 선택한다. 이 수신자는 `Task.execute(agent=manager, ...)`에 전달된 실행자와 동일하다고 가정할 수 없으므로, 계층형에서 구조화 출력을 쓸 때는 원래 작업의 담당자 설정까지 살펴야 한다. 도구 캐시 조회가 거짓으로 평가되는 값을 반환하면 도구가 다시 실행될 수 있다. 요약 메모리 역시 실행기 재생성 때문에 작업 간 유지가 확인되지 않았으며, 재시작 이후 상태를 복구하는 외부 저장 경로도 이 자료에서는 관찰되지 않았다.

### 텔레메트리와 테스트 근거
`src/crewai/telemetry/telemetry.py:41–55`는 `http://telemetry.crewai.com:4318/v1/traces`를 OTLP HTTP 엔드포인트로 구성한다. README가 설명하는 기본 사용 통계와 `share_crew=True`로 허용하는 상세 공유는 구분해야 한다. 검증 결과에서 상세 실행 스팬 및 작업 원문 기록은 `share_crew`로 제한되는 것으로 확인되지만, 이를 모든 환경에서의 전체 송신 내용 감사나 외부 모델·검색 도구의 데이터 처리 검증으로 볼 수는 없다. 테스트 의존성과 `tests/cassettes/`의 일부 파일명은 확인했으나, 테스트 단언이나 실행 결과는 확인하지 않았다. 운영 채택 전에는 특히 네트워크 전송 범위와 비동기 종료 조건을 실제 환경에서 검증해야 한다.

# 스캐폴딩에서 실제 실행까지 연결하고 위험한 가정을 테스트로 확인하기

[확인 불가] 아래 항목은 제공 자료에서 남은 공백을 채우기 위한 탐색 순서이며, 나열한 파일을 열거나 제안한 테스트를 실행한 결과가 아니다. 우선 `src/crewai/cli/create_crew.py`의 `create_crew(project_name)`이 실제로 어떤 파일과 이름을 생성하는지 확인한다. 그다음 후보인 `src/crewai/cli/templates/pyproject.toml`과 `src/crewai/cli/templates/main.py`를 찾아, 생성된 프로젝트의 콘솔 대상 또는 Python 실행 대상이 어떤 함수를 초기화하고 어느 지점에서 `Crew.kickoff()`를 호출하는지 연결한다. 루트 매니페스트의 프로젝트 생성 콘솔과 템플릿 앱의 시작 콘솔을 구분해 기록하는 것이 목표다.

### 2. 모델 파서와 실행기 상속 경계를 확인한다
`src/crewai/agent.py`에서 `CrewAgentParser`의 정의를 찾아 `parse()`가 어떤 입력을 `AgentFinish`, 도구 액션, 파싱 예외로 분류하는지 확인한다. 이어 매니페스트와 잠금 파일에서 실제로 해석된 LangChain 버전을 파악하고 그 버전에서 상속된 `invoke()`가 어느 메서드를 거쳐 `CrewAgentExecutor._call()`을 호출하는지 추적한다. 작업 프롬프트와 도구 메타데이터가 `inputs`의 어떤 키에 들어가는지, 반환 딕셔너리에서 `Agent.execute_task()`가 무슨 값을 꺼내는지 양쪽 호출부를 대조하면 모델 입력이나 도구 응답 문제를 좁힐 수 있다.

### 3. 스레드 완료와 결과 타입을 결정적인 테스트로 비교한다
`tests/cassettes/test_hierarchical_process.yaml`, `tests/cassettes/test_cache_hitting_between_agents.yaml`, `tests/cassettes/test_output_json_to_another_task.yaml`과 연결된 테스트를 찾아 먼저 실제 단언을 읽는다. 파일명만으로는 어떤 동작을 보장하는지 알 수 없다. 이어 외부 호출을 대체한 테스트에서 선행 작업의 완료 시점을 제어하며, 순차와 계층 각각에서 명시적 `Task.context` 유무에 따라 `task_output`, `Task.output`, 콜백 시점이 어떻게 달라지는지 비교한다. 구조화된 동기 반환값이 다음 작업으로 넘어가는 경로와, 명시적 컨텍스트에서 원문을 조합하는 경로에는 별도의 단언을 두는 것이 좋다.

### 4. 예외 정리와 데이터 이동을 따로 점검한다
`Crew._finish_execution()`에 도달하기 전에 작업·콜백·파일 쓰기에서 예외가 발생하는 경우를 구분하여, RPM 타이머와 텔레메트리 종료가 실제로 언제 호출되는지 관찰한다. `src/crewai/telemetry/telemetry.py`는 `share_crew`를 켠 경우와 끈 경우를 나누어 스팬 필드와 전송 지점을 확인하고, 외부 모델 및 검색 도구의 데이터 전송과는 별도 항목으로 기록한다. 마지막으로 README의 설치 및 테스트 명령을 대상 버전의 격리 환경에서 실행해, 문서에 적힌 사용법과 그 환경에서 재현된 결과를 분리해 남긴다. 이 순서는 시작 경로, 모델 경계, 완료 조건, 운영 동작을 각각 독립적으로 검증한다.
