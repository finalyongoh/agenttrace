# crewAI 0.22.5: 역할과 작업을 분리하는 Python 오케스트레이션 프레임워크

## 프로젝트 한눈에 보기
`crewAI`는 역할·목표·배경이 다른 LLM 에이전트를 하나의 작업 흐름으로 구성하는 Python 라이브러리다. 분석 대상은 `pyproject.toml:1–9`에 명시된 `0.22.5`이며, 배포 패키지에 들어가는 소스는 `src/crewai`다. 핵심은 여러 모델을 호출하는 것 자체가 아니라, **누가 어떤 작업을 수행하고 그 결과가 다음 작업에 어떻게 전달되는지**를 `Agent`, `Task`, `Crew`라는 별도 객체로 표현하는 데 있다.

`src/crewai/crew.py`의 `Crew`는 에이전트와 태스크 목록을 보유하며 기본적으로 순차 실행한다. `src/crewai/process.py:4–11`에서 확인되는 활성 프로세스는 `sequential`과 `hierarchical`이다. 전자는 직전 동기 태스크의 결과를 다음 태스크에 넘기고, 후자는 `manager_llm`으로 생성한 관리자 에이전트에 구성원 위임 도구를 제공한다. 실행 순서를 정하는 책임과 모델이 프롬프트를 해석하는 책임이 코드에서 분리되어 있다.

기술적으로 `src/crewai/agent.py:235–291`은 LangChain의 `RunnableAgent`와 커스텀 `CrewAgentExecutor`를 조합한다. 기본 모델 연결은 `ChatOpenAI`이며, `src/crewai/task.py`는 응답의 JSON 또는 Pydantic 변환, 파일 저장, 완료 콜백을 맡는다. 선택 패키지 `crewai-tools`는 도구 어댑터를 통해 연결되고, OpenTelemetry는 라이브러리 사용 메타데이터와 선택적 상세 실행 기록을 별도 조건으로 처리한다.

**추천 독자**는 연구·작성·검토처럼 책임을 나눌 수 있는 워크플로를 만드는 Python 개발자, 모델과 도구의 결합 지점을 검토하는 팀, 태스크별 산출물을 후속 시스템에 연결하려는 엔지니어다. 첫 읽기는 `README.md`의 연구원→작성자 예제와 `Crew._run_sequential_process`를 나란히 보는 것이 좋다. 예제에서 두 번째 에이전트가 첫 번째 작업의 결과를 받는 이유를 객체 선언과 실제 호출 양쪽에서 확인할 수 있다. 반면 서버 배포나 분산 실행을 검토한다면, 이 버전에서 확인된 라이브러리 동작을 운영 인프라의 보장으로 해석하지 않아야 한다.

# 여러 LLM 호출 사이의 역할, 문맥, 산출물 계약을 한곳에서 관리

## 해결하려는 조정 문제
여러 단계의 LLM 애플리케이션에서는 각 단계의 역할을 정의하는 일 외에도 어느 도구를 노출할지, 앞 단계의 어떤 값을 넘길지, 결과가 기대 형식에 맞지 않을 때 무엇을 반환할지 결정해야 한다. crewAI는 이 결정을 한 프롬프트에 모두 담는 대신 `Agent`의 역할·목표·배경, `Task`의 설명·기대 출력, `Crew`의 작업 목록과 프로세스로 나눈다. 예를 들어 자료 수집 조건을 바꾸는 일과 글의 산출물 요구사항을 바꾸는 일을 서로 다른 설정 변경으로 표현할 수 있다.

**순서와 문맥의 결합을 명시한다.** `src/crewai/crew.py:223`의 `Crew._run_sequential_process`는 목록을 순회하며 `task.execute(context=task_output)`을 호출한다. 처음에는 빈 문자열을 건네고, 이후에는 동기 태스크의 반환값을 보존한다. 모든 중간 산출물을 자동으로 누적하는 구조는 아니다. 특정 선행 결과가 필요한 태스크라면 `src/crewai/task.py:116`의 `Task.execute`가 처리하는 명시적 `context` 목록을 사용할 수 있고, 이 경우 전달된 문맥 대신 그 목록에서 꺼낸 원문을 연결한다.

**담당자 고정과 관리자 조정을 구분한다.** `src/crewai/process.py:4–11`의 두 활성 값 중 순차 방식은 선언한 작업 목록을 그대로 실행하기 적합하다. 계층형은 `Crew._run_hierarchical_process`에서 `manager_llm`을 사용하는 관리자를 만들고 구성원 전체를 위임 도구의 대상으로 제공한다. 소스가 보여주는 것은 관리자에게 작업과 도구를 넘기는 구조이지, 관리자의 판단이 항상 옳거나 결과가 별도의 기준에 따라 검증된다는 보장은 아니다.

**자연어 응답과 후속 처리의 경계를 둔다.** `src/crewai/task.py:96–112`의 `Task.check_output`은 JSON과 Pydantic 출력을 동시에 지정하지 못하게 한다. `_export_output`은 지정한 한 형식으로의 변환을 시도하고, `ConverterError`가 반환되면 원문을 사용한다. 따라서 이 프레임워크가 해결하는 것은 산출물 변환 경로를 일관되게 구성하는 문제다. 후속 애플리케이션이 형식 보장을 필요로 한다면 문자열 대체 결과를 별도로 검사해야 한다.

# 역할 정의, 문맥 전달, 동료 위임, 구조화 출력, 결과 보존

## 역할별 프롬프트와 도구 구성
**1. 역할 기반 실행:** `src/crewai/agent.py:235–291`의 `Agent.create_agent_executor`는 역할·목표·배경을 채운 프롬프트에 태스크 입력과 도구 정보를 결합한다. 같은 모델을 사용하더라도 연구원과 작성자가 서로 다른 지시와 도구를 받도록 구성할 수 있다. README 예제의 `SerperDevTool`은 연구원에게 제공되며, `Agent._parse_tools`는 선택 패키지의 `BaseTool`을 `to_langchain()`으로 변환해 실행기에 연결한다.

**2. 순차 문맥 전달:** `src/crewai/crew.py:223`에서 `Crew._run_sequential_process`는 직전 동기 작업의 반환값을 `task.execute(context=task_output)`으로 전달한다. README의 연구 보고서→블로그 초안 흐름이 대표 사례다. `src/crewai/task.py:116`의 `Task.execute`는 명시적 선행 태스크 목록이 있으면 해당 목록의 `raw_output`을 합친다. 비동기 선행 태스크가 그 목록에 있으면 먼저 `thread.join()`한다.

**3. 동료 질의와 위임:** `src/crewai/tools/agent_tools.py:17–66`의 `AgentTools.tools`는 `Delegate work to co-worker`와 `Ask question to co-worker`를 `StructuredTool`로 등록한다. `_execute`는 공백과 대소문자를 정규화한 역할 이름으로 동료를 찾아 새 `Task`를 만든 뒤 해당 동료의 `execute_task`를 호출한다. 일치하는 동료가 없으면 현지화된 오류 문구를 반환한다. 계층형 프로세스에서는 관리자가 이 도구를 전체 구성원에 대해 받는다.

**4. 구조화 결과 변환:** `src/crewai/task.py:208–248`의 `Task._export_output`은 `output_pydantic` 또는 `output_json`을 골라 `src/crewai/utilities/converter.py`의 `Converter`에 원문을 전달한다. 후속 코드가 정해진 필드를 읽는 보고서 분류 같은 작업에 유용하지만, 변환 실패가 원문 반환으로 이어질 수 있으므로 형식 검사는 별도로 필요하다.

**5. 결과 보존과 완료 후 처리:** `Task._save_file`은 `output_file`이 설정된 경우 결과를 로컬 파일에 쓴다. `Task._execute`는 `src/crewai/tasks/task_output.py:6–23`의 `TaskOutput`에 원문과 변환 결과를 별도로 저장한 뒤 `self.callback(self.output)`을 호출한다. 글 초안을 파일로 남기는 경우에는 파일 저장을, 후속 검토 단계에서 원문과 변환값을 비교하는 경우에는 완료 콜백을 사용할 수 있다. 이미 존재하는 파일은 덮어쓰므로 실행별 경로를 분리하는 편이 안전하다.

# 패키지 시작점에서 태스크 실행, 변환, Crew 반환까지

[확인 불가] 스캐폴드의 실제 생성 결과와 생성 프로젝트의 시작 코드, `CrewAgentExecutor.invoke` 이후의 내부 반복은 제공 자료에서 확인되지 않았다. 아래 흐름은 그 경계까지 실제 호출을 따라간 것이다.

### 1. 빌드와 시작점
README의 소스 설치 절차는 `poetry lock`, `poetry install`, `poetry build`, `pip install dist/*.tar.gz`다. `pyproject.toml`은 `poetry.core.masonry.api` 백엔드와 `src/crewai` 패키지를 선언한다. `poetry build`가 만드는 Python 배포 산출물은 wheel과 소스 배포본이며, README의 마지막 명령은 소스 배포본을 설치한다. 설치 후 `crewai create PROJECT_NAME`은 `src/crewai/cli/cli.py:crewai`의 Click 그룹을 시작한다. Click이 이름을 `create(project_name)`에 넘기면 이 함수가 `create_crew(project_name)`으로 `src/crewai/cli/create_crew.py`의 생성 함수를 호출한다. 이는 작업 실행 명령과 다르다. README 예제의 실행 주체는 `Crew(...)`를 초기화한 뒤 `result = crew.kickoff()`를 호출하는 사용자 Python 프로그램이다. `Crew.set_private_attrs`는 캐시·로거·RPM 제어기·텔레메트리를 초기화한다.

### 2. 실행 준비와 프로세스 분기
`src/crewai/crew.py:186`의 `Crew.kickoff`는 `self._telemetry.crew_execution_span(self)`를 호출한 뒤 `self._interpolate_inputs(inputs)`로 같은 입력 매핑을 태스크와 에이전트에 전달한다. 각 에이전트의 현지화 설정을 지정하고, 개별 `function_calling_llm` 또는 `step_callback`이 없으면 Crew 값을 대입하고 실행기를 다시 만든다. 이후 `self._run_sequential_process()` 또는 `self._run_hierarchical_process()`를 호출하며, 어느 쪽도 아니면 `NotImplementedError`를 발생시킨다. 순차 방식은 빈 `task_output`에서 시작한다. 위임이 허용되고 다른 구성원이 있으면 해당 동료의 도구를 추가하고, `output = task.execute(context=task_output)`을 호출한 뒤 동기 태스크일 때만 `task_output = output`으로 갱신한다. 계층형은 `llm=self.manager_llm`인 관리자를 만들고 `task.execute(agent=manager, context=task_output, tools=manager.tools)`의 반환값을 바로 `task_output`에 대입한다.

### 3. 태스크에서 모델 실행기까지
`src/crewai/task.py:116`에서 `Task.execute`는 `agent = agent or self.agent`로 실행 주체를 선택하고, 둘 다 없으면 예외를 낸다. `self.context`가 있으면 비동기 선행 태스크에 `task.thread.join()`을 호출하고 저장된 `task.output.raw_output`을 줄바꿈으로 연결해 기존 문맥을 대체한다. 동기 분기는 `self._execute(task=self, agent=agent, context=context, tools=tools)`를 호출한다. 비동기 분기는 `threading.Thread(target=self._execute, args=(agent, self, context, tools))`를 시작하며 즉시 결과값을 돌려주지 않는다. `_execute`는 선택된 `agent`를 수신자로 하여 `agent.execute_task(task=task, context=context, tools=tools)`를 호출한다. `src/crewai/agent.py:170–213`의 이 메서드는 `task.prompt()`를 호출하고 문맥이 있으면 현지화 템플릿에 합친다. 그런 다음 `create_agent_executor`로 실행기를 만들고 `self.agent_executor.invoke`에 프롬프트와 도구 이름·설명을 전달해 `output`을 꺼낸다. 에이전트 자체에 `max_rpm`이 설정된 경우 정상 반환 경로에서 `RPMController.stop_rpm_counter`가 타이머를 취소한다.

### 4. 결과 변환과 종료
`Task._execute`의 `self._export_output(result)`는 구조화 옵션이 있으면 `Converter.to_pydantic()` 또는 `Converter.to_json()`을 호출한다. 변환 모델 선택에 쓰이는 수신자는 앞서 받은 실행 인자 `agent`가 아니라 `Task`의 `self.agent`다. `ConverterError`이면 원문으로 대체하고 파일 설정이 있으면 `_save_file`을 호출한다. 이후 `self.output = TaskOutput(description=self.description, exported_output=exported_output, raw_output=result)`을 저장하고, 콜백이 있으면 `self.callback(self.output)`을 호출한 뒤 내보낸 값을 반환한다. `src/crewai/crew.py:223` 이후의 소스 창에서 두 프로세스는 `self._finish_execution(task_output)`으로 Crew의 RPM 타이머를 조건부 정리하고 `end_crew`를 호출한 다음 `self._format_output(task_output)`을 호출한다. `full_output`이면 `final_output`과 `tasks_outputs`를 담은 딕셔너리, 아니면 최종값을 반환한다. 계층형은 관리자 토큰 요약도 `kickoff`에 돌려주며, `kickoff`는 구성원 요약과 합산해 `usage_metrics`를 설정한 뒤 프로세스 결과를 반환한다.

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
    CLI["CLI entry point"] --> Project["Create project"]
    Project -.-> Startup["Generated startup code not verified"]
    Kickoff["Crew.kickoff"] --> Next{"More tasks?"}
    Next -->|Yes| Agent["Run the assigned agent for the next task"]
    Agent --> Output["Task converts agent output"]
    Output --> Callback["Task invokes callback if configured"]
    Callback --> Next
    Next -->|No| Result["Return crew result"]
    Agent -.-> Loop["Agent executor loop not verified"]
```

# 오케스트레이션, 작업 계약, 모델 실행, 확장 계층의 책임 분리

## 오케스트레이션과 구성
`src/crewai/crew.py`의 `Crew`가 프로세스 선택과 공유 자원 구성을 담당하고, `src/crewai/process.py`의 `Process`가 실행 방식의 허용 값을 정의한다. `Crew._setup_from_config`는 설정에서 에이전트를 먼저 만들고 `_create_task`에서 태스크 설정의 `agent` 역할 이름을 생성된 객체에 연결한다. 따라서 설정으로 조립하더라도 실행 시에는 객체 목록을 직접 전달했을 때와 같은 `Agent`와 `Task`의 관계를 사용한다. `Crew.check_config`는 구성 유무를 검증하고 공유 캐시를 구성원에게 연결한다.

**작업 계약 계층**인 `src/crewai/task.py`는 담당자, 도구, 입력 문맥을 확정한 뒤 LLM 실행을 `Agent.execute_task`에 위임한다. 실행이 끝나면 다시 `Task`가 제어권을 받아 `src/crewai/utilities/converter.py`의 `Converter`로 변환하고, `src/crewai/tasks/task_output.py`의 `TaskOutput`을 만들어 원문과 내보낸 값을 분리한다. 파일 기록과 콜백도 이 계층에 있다. 덕분에 모델 실행을 조립하는 코드와 작업 결과를 외부에 넘기는 코드를 서로 다른 진입점에서 수정하거나 검토할 수 있다.

**모델과 도구 계층**은 `src/crewai/agent.py`에서 만난다. `Agent.create_agent_executor`는 프롬프트, LLM, `CrewAgentParser`를 연결한 `RunnableAgent`를 `CrewAgentExecutor`로 감싼다. `Agent._parse_tools`가 외부 도구를 실행기 형식으로 맞추고, `src/crewai/tools/agent_tools.py`는 동료 호출 또한 같은 도구 형식으로 노출한다. `src/crewai/agents/cache/cache_handler.py`의 `CacheHandler`는 도구명과 입력을 키로 결과를 보유하는 인메모리 구성요소이며, `src/crewai/telemetry/telemetry.py`는 이와 별도로 생성 및 실행 관측을 맡는다.

**조립 편의 계층**인 `src/crewai/project/annotations.py:1–46`의 `@agent`, `@task`, `@crew`는 런타임의 별도 프로세스가 아니다. `@crew` 래퍼가 `@task` 등록 순서대로 태스크를 만들고, 태스크에 붙은 에이전트와 별도 `@agent` 팩터리의 에이전트를 역할별로 중복 제거해 `self.tasks`와 `self.agents`에 넣는다. `src/crewai/cli/cli.py`의 Click 진입점은 이 런타임과 구분되는 프로젝트 스캐폴드 진입점이다. 설치된 CLI가 있다는 사실만으로 Crew가 상주 서버나 독립 워커로 동작한다고 해석할 수는 없다.

```mermaid
flowchart TD
    D["Project Decorators"] -->|assemble| C["Crew"]
    D -->|define| T["Task"]
    D -->|define| A["Agent"]
    C -->|selects| P["Process: Sequential or Hierarchical"]
    C -->|configures| R["Shared Resources"]
    P -->|coordinates| T
    T -->|passes input context to| A
    A -->|configures| E["LangChain Executor"]
    E -->|uses| L["Language Model"]
    E -->|calls| U["Agent Tools"]
    A -->|returns execution result to| T
    T -->|processes| O["Task Output"]
```

# 역할 프롬프트, 도구 실행 기록, 파서, 모델 기반 출력 변환

[확인 불가] `src/crewai/agents/parser.py`와 `src/crewai/agents/executor.py`의 내부 분기는 제공 자료에서 확인되지 않았다. 따라서 액션과 최종 응답의 상세 판정 규칙, 도구 오류 재시도, 최대 반복 도달 시 반환 형태는 체인 구성만으로 확정할 수 없다.

### 역할 프롬프트와 실행 체인
`src/crewai/agent.py:235–291`의 `Agent.create_agent_executor`는 작업 입력, 도구명·설명, 중간 실행 기록을 프롬프트 입력으로 묶는다. `agent_scratchpad`는 `self.format_log_to_str(x["intermediate_steps"])`로 만들어지므로 실행 중간 기록이 다음 모델 입력에 들어갈 수 있다. 체인은 역할·목표·배경을 채운 프롬프트, `observation` 정지 문자열을 바인딩한 LLM, `CrewAgentParser` 순서로 연결된다. 실행기 생성 시 파싱 오류 처리와 최대 반복 횟수를 넘긴다는 점은 확인되지만, 그 옵션이 각 실패에서 어떤 결과를 내는지는 별도 검증 사항이다.

**모델 주입과 출력 어댑터**도 분리되어 있다. `Agent.llm`은 기본 `ChatOpenAI`를 만들며 `OPENAI_MODEL_NAME`이 없으면 `gpt-4`를 사용한다. `set_agent_executor`는 모델에 `model_name`이 있을 때 `TokenCalcHandler`를 모델 콜백에 설정한다. `src/crewai/task.py:208–248`의 `_export_output`은 변환용으로 `self.agent.function_calling_llm or self.agent.llm`을 선택한다. `src/crewai/utilities/converter.py:17–79`의 `Converter`에는 Instructor 경로와 LLM·Pydantic 파서 체인 경로가 작성되어 있고, 변환 예외 시 기본 세 번까지 시도하도록 되어 있다. 각 모델에서 그 분기가 실제 어떻게 동작하는지는 실행으로 검증하지 않았다.

**협업과 상태의 패턴**은 모델 호출과 구분해 볼 필요가 있다. 순차·계층형 선택은 Crew의 프로세스 분기이고, 동료 위임은 `AgentTools`가 같은 도구 인터페이스로 노출하는 호출이다. `memory=True`일 때 `Agent.create_agent_executor`가 `ConversationSummaryMemory`를 만들고 `chat_history`를 프롬프트에 연결하는 것은 확인된다. 그러나 `Agent.execute_task`가 실행기를 다시 구성하므로 이 코드만으로 태스크 간 메모리 보존을 보장할 수 없다. 앞선 결과가 반드시 필요하다면 요약 메모리보다 순차 문맥 전달이나 명시적 태스크 문맥을 계약으로 삼는 편이 명확하다.

# 동작을 재구성하는 데 필요한 여섯 파일

## 진입점과 작업 계약
**1. `src/crewai/crew.py`** — `Crew.set_private_attrs`가 공유 자원을 초기화하고, `Crew._setup_from_config`가 설정을 객체로 조립한다. `:186`부터는 `kickoff`의 입력 보간과 프로세스 선택, `:223`부터는 순차 및 계층형 루프와 종료 로직을 따라갈 수 있다. 호출자에게 최종값만 갈지 `tasks_outputs`까지 포함될지는 `_format_output`에서 결정되므로, 반환 형식에 의존하는 통합이라면 이 함수까지 읽어야 한다.

**2. `src/crewai/task.py`** — `:96–112`의 검증기는 도구 상속과 구조화 옵션의 상호 배제를 다룬다. `:116`의 `Task.execute`는 담당자와 문맥을 선택하고 스레드 분기를 처리한다. `_execute`는 모델 호출 뒤 원문과 변환값을 저장하고 콜백을 실행하며, `:208–248`의 `_export_output`은 변환 모델 선택과 변환 실패 시 원문 대체를 담당한다. 호출 시 넘긴 `agent`와 변환에 쓰는 `self.agent`가 다를 수 있다는 점도 이 파일에서 확인된다.

**3. `src/crewai/agent.py`** — `:170–213`은 태스크 프롬프트에 문맥을 추가하고 실행기에 전달하는 호출 경계를 보여준다. `:235–291`의 `create_agent_executor`는 스크래치패드, 모델, 파서, 선택적 메모리를 결합한다. `:324–340`의 `_parse_tools`는 CrewAI 도구와 기존 LangChain 형식 도구가 어디서 합류하는지 보여준다. **4. `src/crewai/tools/agent_tools.py`** — `:17–66`의 도구 등록과 `_execute`는 역할 이름이 실제 동료의 새 태스크 호출로 이어지는 경로를 설명한다. 위임 문제를 진단할 때는 프롬프트 문구뿐 아니라 역할 이름 정규화와 대상 목록을 함께 확인해야 한다.

**5. `pyproject.toml`** — `:1–9`는 배포 버전과 소스 경로, `:16–32`는 Python 제약과 의존성 및 `tools` extra, `[tool.poetry.scripts]`는 Click 진입점, `[build-system]`은 빌드 백엔드를 정의한다. **6. `README.md`** — `Getting Started`는 도구 설치와 연구원→작성자 예제를, `Contribution`은 Poetry 설치·테스트·패키징 명령을, `Telemetry`는 기본 사용 메타데이터와 `share_crew` 옵션의 문서 계약을 제공한다. README의 정책 설명을 실제 전송 조건으로 해석할 때는 텔레메트리 구현과 대조해야 한다.

# pip 설치, 모델 설정, Python 실행과 Poetry 개발 절차

## 패키지와 도구 설치
`pyproject.toml:16–32`의 분석 대상 Python 제약은 `>=3.10,<=3.13`이다. README는 기본 라이브러리에 `pip install crewai`, `SerperDevTool`을 사용하는 예제에는 `pip install 'crewai[tools]'`를 안내한다. 이 두 명령은 버전을 고정하지 않는다. `0.22.5`의 소스를 재현하려면 해당 소스 체크아웃에서 빌드한 산출물을 설치하고, 의존성 해석 결과도 함께 기록하는 것이 좋다.

```bash
pip install crewai
# README의 검색 도구 예제를 사용할 경우
pip install 'crewai[tools]'
```

**모델과 자격 증명:** 기본 OpenAI 연결에는 `OPENAI_API_KEY`를 설정한다. Serper 검색 도구를 인스턴스화하는 예제는 `SERPER_API_KEY`도 필요하다. 모델명을 바꾸려면 `OPENAI_MODEL_NAME`을 지정하거나 `Agent`에 `llm` 객체를 전달한다. README는 Ollama 연결 예로 `OPENAI_API_BASE=http://localhost:11434/v1`, `OPENAI_MODEL_NAME=openhermes`와 호환 연결용 예시 키를 보여준다. 이는 문서의 예시 구성이므로 로컬 모델과 엔드포인트가 실제로 준비되어 있는지 확인해야 하며, 실제 서비스 키는 예제 파일에 직접 기록하지 않는 편이 좋다.

**워크플로 실행:** Python 코드에서 `Agent`와 `Task`를 만든 후 `Crew(agents=[researcher, writer], tasks=[task1, task2])`를 초기화하고 `crew.kickoff()`를 호출한다. `Process.sequential`이 기본값이다. `Process.hierarchical`을 초기 구성에 지정할 때는 `src/crewai/crew.py`의 검증에 맞춰 `manager_llm`을 제공한다. 설치된 `crewai create PROJECT_NAME`은 `src/crewai/cli/cli.py`의 프로젝트 생성 명령이며, 예제 Crew를 시작하는 명령은 아니다. 생성 프로젝트 자체의 시작 명령은 확인되지 않았다.

### 소스 개발과 패키징
README의 `Contribution` 절차는 아래와 같다. 마지막 줄은 `poetry build`가 생성한 소스 배포본을 설치한다. `.github/workflows/mkdocs.yml`에서 확인된 `mkdocs gh-deploy --force`는 문서 게시용이며, 애플리케이션 서버의 실행 또는 배포 절차가 아니다.

```bash
poetry lock
poetry install
poetry shell
pre-commit install
poetry run pytest
poetry run pyright
poetry build
pip install dist/*.tar.gz
```

# 작은 순차 워크플로를 먼저 통합하고 출력과 도구 경계를 검증

## 업무 단계부터 모델링
처음 통합할 때는 README 예제와 같이 두 단계로 시작하는 것이 좋다. 예를 들어 내부 문서 요약을 검토 초안으로 바꾸는 업무라면, 첫 `Task`의 `expected_output`에 수집·정리할 항목을, 두 번째 작업에는 초안의 구성과 검토 기준을 명시한다. `src/crewai/crew.py:223`의 순차 프로세스는 직전 **동기 반환값**을 다음 문맥에 전달하므로, 작업 순서와 중간 산출물을 관찰하기 쉽다. 여러 선행 태스크의 원문이 필요하다면 `src/crewai/task.py:116`에서 해석하는 명시적 `context` 목록을 사용하고, 그것이 순차 문맥을 대체한다는 점을 설계에 반영한다.

**도구는 필요한 작업에만 연결한다.** 기존 코드가 LangChain 호환 도구를 사용한다면 `Agent._parse_tools`가 해당 객체를 그대로 유지하는 경로를 사용할 수 있다. `crewai_tools.BaseTool`이면 `to_langchain()`을 거친다. 태스크의 도구 목록이 비어 있으면 `Task.check_tools`가 에이전트 도구를 상속하므로, 빈 목록을 도구 차단으로 간주해서는 안 된다. 외부 호출을 다루는 통합이라면 도구가 받는 입력, 접근 가능한 데이터, 반환 크기를 애플리케이션 경계에서 제한하고, 동료 위임이 꼭 필요한 역할만 `allow_delegation`을 켜는 것이 좋다.

**결과 처리는 라이브러리 밖의 계약으로 감싼다.** `Task.callback`은 `TaskOutput` 저장 이후 호출되므로 원문과 변환값을 비교해 승인 대상을 기록하는 지점으로 활용할 수 있다. `Task._export_output`이 변환 실패 시 원문을 반환할 수 있으므로, 콜백이나 호출부에서 기대 형식인지 검사한 후 후속 처리를 진행한다. 로컬 파일이 필요하면 `output_file`을 사용하되 덮어쓰기를 감안해 실행별 경로를 지정한다. 장기 보존이 필요하다면 `CacheHandler`를 저장소로 재사용하지 말고 애플리케이션이 소유하는 저장 경계를 둔다.

**조립 방식을 규모에 맞게 선택한다.** 초기에는 객체 목록을 직접 전달하는 편이 호출 관계를 읽기 쉽다. 설정에서 조립할 경우 `Crew._setup_from_config`가 `agents`와 `tasks`를 모두 요구하고 역할명으로 연결한다. `src/crewai/project/annotations.py`의 `@crew`를 쓰면 팩터리로 구성을 묶을 수 있지만, 태스크는 등록 순서로 조립되고 에이전트는 역할명으로 중복 제거된다. 역할명이 곧 연결과 중복 판정에 쓰이므로 이름이 겹치는 구성을 피하고, 순서와 실제 에이전트 목록을 구성 테스트에 포함하는 것이 좋다.

# 이 버전에서 단정할 수 없는 실행 보장과 운영상 위험

[확인 불가] 이 보고서는 `0.22.5`의 제공 소스 창, 확인된 조사 결과, README에 기반한 정적 분석이다. `tests/crew_test.py`의 단언과 테스트 실행 결과, `src/crewai/agents/executor.py`의 내부 반복, 도구 인수 파싱·재시도·캐시 연계, 생성 프로젝트의 실행 계약은 검증하지 않았다. `tests/cassettes/test_cache_hitting_between_agents.yaml`이 목록에 있다는 사실만으로 현재 버전의 캐시 테스트가 통과하거나 네트워크 호출을 항상 재현할 수 있다고 볼 수 없다.

**반환 타입과 실패 처리:** `Crew.kickoff`의 반환 주석이 `str`이더라도 `_format_output`은 `full_output`에서 딕셔너리를 반환한다. `Task._export_output`도 구조화 변환 실패 시 원문 문자열로 대체한다. 더구나 계층형에서 `Task.execute`는 인자로 받은 관리자를 실행 주체로 쓸 수 있지만, `_export_output`은 `self.agent`로 변환 모델을 선택한다. 담당자가 없거나 관리자와 담당자가 다른 태스크에 구조화 출력을 설정할 때는 이 차이를 테스트해야 한다. 순차 루프는 `task.agent.allow_delegation`을 먼저 읽으므로, 담당자가 없다면 `Task.execute`의 명시적 예외에 도달하기 전에 실패할 수 있다.

**동기화와 상태:** 순차 루프는 비동기 태스크 반환값으로 이전 문맥을 덮지 않지만, 계층형 루프는 `Task.execute` 반환을 그대로 대입한다. 명시적 `Task.context`에서 선행 비동기 태스크를 `join()`하는 것은 확인됐지만, Crew 종료 코드에서 모든 비동기 태스크를 일괄 대기하는 로직은 확인되지 않았다. `CacheHandler`는 프로세스 안의 딕셔너리이며, `ConversationSummaryMemory`는 실행기 생성 시 만들어진다. 따라서 재시작 후 상태 복구나 태스크 간 장기 기억을 가정하지 말아야 한다.

**데이터 전송:** `src/crewai/telemetry/telemetry.py:41–55`는 `http://telemetry.crewai.com:4318/v1/traces`에 OTLP 배치 전송을 구성한다. `:64–126`의 생성 기록은 준비 상태일 때 역할과 도구명 등의 메타데이터를 다루며, `:169–245`의 상세 실행 기록은 `share_crew`가 참일 때 목표·배경·태스크 설명·원문 결과를 포함한다. `share_crew`를 설정하지 않는 것과 모든 외부 관측 전송을 막는 것은 같은 조건이 아니다. 외부 모델이나 검색 도구의 서비스 호출도 텔레메트리와 별개이므로, 기밀 데이터를 처리하는 환경에서는 각 네트워크 경로와 실제 송신 정책을 따로 검증해야 한다.

# 실행기 내부, 반환 계약, 스캐폴드와 관측을 순서대로 검증

[확인 불가] 다음 항목은 아직 확인하지 않은 실행 계약을 검증하기 위한 읽기와 테스트 계획이다. 현재 확인된 호출 경계와 앞으로 확인할 동작을 구분해 진행해야 한다.

**1. 모델 실행 루프부터 추적한다.** `src/crewai/agent.py:170–213`에서 `self.agent_executor.invoke`에 전달하는 프롬프트와 도구 정보를 기준으로 `src/crewai/agents/executor.py`를 읽는다. 이어 `src/crewai/agents/parser.py`에서 모델 출력이 도구 액션 또는 최종 응답으로 해석되는 지점을 찾는다. 정상 도구 응답, 파서 오류, 최대 반복 도달을 각각 구분하고, 실행기에서 호출한 다음 메서드와 실제 반환 키를 기록하면 프롬프트 옵션과 실행 정책을 혼동하지 않을 수 있다.

**2. 태스크 경계 조건을 독립적으로 검증한다.** `src/crewai/crew.py:223`의 두 실행 루프와 `src/crewai/task.py:116`의 스레드 분기를 나란히 놓고, 동기 결과 전달, 명시적 문맥에 의한 대체, 비동기 선행 태스크의 `join()`을 별도 사례로 검증한다. `full_output`을 켜고 끈 경우, `ConverterError`가 발생한 경우, 담당 에이전트 없이 관리자만 지정된 구조화 태스크의 경우를 추가해 반환 타입과 예외 위치를 확인한다. `tests/crew_test.py`와 캐시 카세트를 읽을 때는 사례 이름이 아니라 실제 단언과 기록 내용으로 검증 범위를 판단한다.

**3. 설치 직후 사용자가 만나는 시작 경로를 재현한다.** `pyproject.toml`의 스크립트 선언과 `src/crewai/cli/cli.py:create`에서 출발해 `src/crewai/cli/create_crew.py`와 `src/crewai/cli/templates/main.py`를 확인한다. `poetry build` 후 별도 환경에 설치하고 `crewai create PROJECT_NAME`을 실행해 생성 파일 목록, 실패 처리, 프로젝트가 선언하는 시작 목표를 대조한다. 문서 워크플로의 `mkdocs gh-deploy --force`는 이 검증과 별도로 취급한다.

**4. 운영 환경에 넣기 전 관측과 외부 호출을 분리 검증한다.** `src/crewai/telemetry/telemetry.py`의 `crew_creation`, `crew_execution_span`, `end_crew`를 `share_crew` 조건별로 비교하고, 실제 배치 전송과 초기화 실패 시의 동작을 민감 정보 없는 입력으로 확인한다. 그 다음 `ToolUsage` 쪽에서 `CacheHandler.add`와 `read`를 호출하는 위치를 찾아, 동일 도구와 입력이 같은 Crew의 두 에이전트 사이에서 재사용되는 조건을 검사한다. 이 과정을 거치면 데이터 전송 정책과 성능 가정을 각각 근거에 따라 결정할 수 있다.
