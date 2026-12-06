# Dify: 앱 설정부터 워크플로 디버깅까지 연결하는 LLM 개발 플랫폼

Dify는 모델, 프롬프트, 지식 검색, 외부 도구를 조합해 LLM 애플리케이션을 만드는 오픈소스 플랫폼이다. `README.md`는 시각적 워크플로, Prompt IDE, 검색 증강 생성(RAG), 에이전트, 운영 관측, 앱 API를 제품 기능으로 소개한다. 코드에서 확인한 구체적인 출발점은 `web/app/components/app/configuration/index.tsx`의 `Configuration`이다. 이 컴포넌트는 현재 앱을 식별하고 `appDetail.model_config`를 읽으며, 프롬프트 변수·모델·데이터셋·에이전트 설정을 편집 상태에 담는다.

웹 편집기는 TypeScript 타입으로 작업을 표현한다. `web/app/components/workflow/types.ts`는 React Flow의 노드·엣지에 Dify의 메타데이터를 결합하고, `BlockEnum`으로 `llm`, `knowledge-retrieval`, `if-else`, `http-request`, `tool`, `iteration` 등을 구분한다. 편집 상태는 `web/app/components/workflow/store.ts:215`의 `useStore`에서 React 컨텍스트에 연결된 Zustand 스토어를 통해 구독한다. 웹과 Python API는 루트 `Makefile`에서 별도 Docker 이미지로 빌드된다.

백엔드의 대표 사례는 초안 노드 단독 실행이다. `api/services/workflow_service.py:178`의 `run_draft_workflow_node`는 앱의 초안을 조회해 `WorkflowEngineManager`에 넘긴다. `api/core/workflow/workflow_engine_manager.py:334`의 `single_step_run_workflow_node`는 그래프에서 노드 ID를 찾아 클래스와 실행 컨텍스트를 구성한 다음 `node_instance.run`을 호출한다. 이 사례는 편집기의 블록 정의와 서버의 실행 책임을 구분해서 읽을 수 있게 해 준다. 다만 브라우저 요청에서 콘솔 라우트까지의 연결은 별도 확인이 필요하다.

추천 독자는 업무용 챗봇이나 문서 질의 앱을 평가하는 제품·개발팀, 시각적 그래프 편집기와 실행 계층을 설계하는 엔지니어, 자체 호스팅을 검토하는 운영 담당자다. 제품 평가자는 README의 기능 소개와 실제 운영 요구를 비교하고, 구현을 읽는 독자는 HTTP 노드에서 시작해 단독 실행 훅과 서버 서비스까지 따라가는 편이 효율적이다. 운영 담당자는 Compose 빠른 시작과 이미지 빌드를 구분해 검토해야 한다. 이 보고서에서 코드로 확인한 단독 실행 경로가 RAG 전체나 에이전트 실행 루프까지 검증했다는 뜻은 아니다.

# 흩어진 LLM 앱 설정을 모으고 다단계 작업을 그래프로 표현한다

LLM 앱을 만들 때는 모델 선택과 프롬프트 작성 외에도 입력 변수, 검색 대상, 도구 연결, 응답 이후의 동작을 함께 관리해야 한다. Dify가 제안하는 해법은 이런 요소를 앱 단위 설정과 그래프 단위 편집으로 나누는 것이다. `web/app/components/app/configuration/index.tsx:65–84`의 `Configuration`은 앱 상세 상태를 읽는 진입점이며, 같은 파일의 153–191행은 프롬프트 템플릿과 변수, 데이터셋, `agentConfig`를 같은 편집 화면의 상태로 다루는 근거를 제공한다.

단일 프롬프트로 표현하기 어려운 작업은 그래프로 모델링한다. `web/app/components/workflow/types.ts:12–28`에서 `IfElse`, `QuestionClassifier`, `KnowledgeRetrieval`, `Code`, `HttpRequest`, `Tool`, `Iteration`이 독립적인 블록으로 선언된다. 예를 들어 내부 질문을 분류한 다음 관련 문서를 검색해 답변을 작성하는 업무는 분류·검색·생성을 구분해 설계할 수 있다. 이 예는 블록의 역할을 설명하기 위한 조합이며, 특정 그래프의 연결 제약이나 문서 수집부터 검색까지의 실행이 이번 자료에서 검증된 것은 아니다.

구성 요소가 늘어날수록 최종 응답만 보고 오류 지점을 찾기 어렵다. `web/app/components/workflow/nodes/http/use-config.ts:107–130`은 URL, 헤더, 쿼리, 본문에서 필요한 실행 입력을 수집하고 공용 단독 실행 훅을 사용한다. 서버의 `api/services/workflow_service.py:178`에서는 현재 앱의 초안을 기준으로 노드를 실행한다. 따라서 적어도 코드상으로는 전체 그래프를 매번 실행하지 않고 특정 노드의 입력과 실행 결과를 점검할 수 있는 개발 경로가 마련되어 있다.

배포와 서비스 통합 역시 README가 다루는 문제다. 문서는 같은 플랫폼에서 프로토타입을 만들고 앱 API로 기존 업무 로직과 연동하며, Cloud 또는 자체 호스팅을 선택하는 방식을 제시한다. 확인된 저장소 근거는 `Makefile`의 웹·API 분리 빌드와 `api/Dockerfile`의 자체 호스팅 운영 이미지 설정이다. 이 근거는 배포 역할 분리를 보여 주지만, 앱 API의 인증 계약이나 운영 관측 기능의 보존 정책까지 설명하지는 않는다. 도입 판단에서는 화면에서 설정할 수 있는 항목과 서비스가 운영 중 실제로 보장하는 동작을 분리해 확인해야 한다.

# 앱 설정, 시각적 그래프, HTTP 연동, 단독 실행, 모델 기능 선언

[확인 불가] 아래 다섯 기능의 설정·자료형과 일부 실행 경로는 확인되지만, 실제 RAG 처리나 공급자별 도구 실행 전체는 확인되지 않았다.

1. **앱별 프롬프트·모델 편집.** `web/app/components/app/configuration/index.tsx:153–191`의 `Configuration`은 `prompt_template`, `prompt_variables`, 데이터셋, `DEFAULT_AGENT_SETTING`을 편집 상태에 둔다. 기존 앱 설정은 `appDetail.model_config`를 통해 읽는다. 질의에 필요한 템플릿 변수와 검색 대상 후보를 앱 단위로 정리하는 경우에 이 화면이 출발점이 된다. 2. **시각적 워크플로 구성.** `web/app/components/workflow/types.ts:12–83`의 `BlockEnum`, `Node`, `Edge`, `WorkflowDataUpdator`는 블록 종류와 연결, 편집기 뷰포트를 표현한다. 질문 분류, 지식 검색, LLM 응답을 별도 단계로 설계하는 데 해당 계약을 활용할 수 있다.

3. **HTTP 요청 설정.** `web/app/components/workflow/nodes/http/types.ts:3–62`는 메서드와 JSON·폼 등의 본문 형식, 인증 구성 및 연결·읽기·쓰기 타임아웃을 정의한다. `web/app/components/workflow/nodes/http/use-config.ts:59–101`의 `useConfig`는 헤더와 쿼리를 별도 `useKeyValueList`로 관리하고 `setBody`, `setAuthorization`, `setTimeout`으로 값을 반영한다. 사내 서비스와 연동하는 요청 구성을 편집할 수 있지만, 서버가 이 설정을 실제 네트워크 요청으로 변환하는 방식은 확인하지 않았다.

4. **초안 노드 단독 실행.** HTTP 설정 훅은 `useOneStepRun<HttpNodeType>({ id, data: inputs, defaultRunInputData: {} })`를 사용한다. 공용 훅은 비반복 분기에서 입력을 `singleNodeRun`으로 보내며, 서버에서 별도로 확인된 `run_draft_workflow_node`는 저장된 초안을 엔진에 전달한다. 전체 그래프를 재실행하기 전 특정 노드의 입력을 점검하는 용도에 적합하다. 브라우저 호출과 서버 핸들러 사이의 라우트는 미확인이다.

5. **모델 기능과 공급자 설정의 구분.** `web/app/components/header/account-setting/model-provider-page/declarations.ts:46–51, 140–173`의 `ModelFeatureEnum`은 단일·복수 도구 호출 등을 구별하고, `ModelProvider`는 공급자와 모델의 자격 증명 스키마를 분리한다. ZhipuAI의 `chat_completion.py:8–41`에 있는 `CompletionMessage`는 응답의 도구 호출 목록을 선택적으로 받는다. 모델을 선택할 때 기능 차이를 표현하는 근거는 있지만, 그 선언만으로 호출 실행이나 자격 증명 보관 방식까지 보장되지는 않는다.

# 이미지 시작 경로와 HTTP 노드 단독 실행의 호출 순서

[확인 불가] 실제 서버 프로세스 명령과 프런트엔드 요청의 라우트 연결은 제공 범위에 없다. **시작:** `Makefile`의 `make build-api`와 `make build-web`은 기본값으로 각각 `docker build -t langgenius/dify-api:latest ./api`, `docker build -t langgenius/dify-web:latest ./web`을 실행해 두 이미지를 만든다. `api/Dockerfile`의 `packages`는 Python 3.10 기반에서 의존성을 `/pkg`에 설치하고 `production`은 이를 `/usr/local`로 복사한다. 컨테이너 시작 대상은 `ENTRYPOINT ["/bin/bash", "/entrypoint.sh"]`이며, 스크립트 원본은 `api/docker/entrypoint.sh`다. `FLASK_APP=app.py`는 확인되지만 스크립트의 초기화 분기·마이그레이션·서버 실행 명령은 보이지 않는다. README의 `/install`은 Compose 기동 후 수행하는 브라우저 초기화다.

**1. 편집기 → 실행 요청.** `web/app/components/workflow/nodes/http/use-config.ts:107–130`의 `useConfig`는 `useOneStepRun<HttpNodeType>({ id, data: inputs, defaultRunInputData: {} })`로 현재 노드 ID와 설정을 넘긴다. `getInputVars`에는 `inputs.url`, `inputs.headers`, `inputs.params`, `inputs.body.data`가 들어간다. 수신 훅인 `web/app/components/workflow/nodes/_base/hooks/use-one-step-run.ts:88–98`은 `data.type === BlockEnum.Iteration`을 계산한다. 188–199행의 `handleRun(submitData)`는 `_singleRunningStatus: NodeRunningStatus.Running`을 기록하고, `!isIteration`이면 `res = await singleNodeRun(appId!, id, { inputs: submitData }) as any`를 실행한다. 반복 분기의 요청, 응답 변환, 중지 및 실패 후 상태 복구는 미확인이다.

**2. 콘솔 핸들러 → 서비스 → 엔진.** `api/controllers/console/app/workflow.py:268`에는 `workflow_node_execution = workflow_service.run_draft_workflow_node(`가 보이지만 라우트, 핸들러 이름, 호출 인자 표현식은 잘려 있다. 따라서 `singleNodeRun`이 이 핸들러에 도달한다고 단정할 수 없다. `api/services/workflow_service.py:178`의 수신 메서드는 `app_model`, `node_id`, `user_inputs`, `account`를 받고 `self.get_draft_workflow(app_model=app_model)`을 호출한다. 초안이 없으면 `ValueError('Workflow not initialized')`를 던진다. 있으면 `WorkflowEngineManager()`로 만든 `workflow_engine_manager`에 `single_step_run_workflow_node(workflow=draft_workflow, node_id=node_id, user_inputs=user_inputs, user_id=account.id)`를 호출한다. 이 직접 호출은 추가 소스 창에서 확인된다.

**3. 엔진 → 노드 → 서비스.** `api/core/workflow/workflow_engine_manager.py:334`의 메서드는 `workflow.graph_dict`와 `graph.get('nodes')`를 읽어 ID로 설정을 찾고, 그래프·노드 목록·해당 ID가 없으면 각각 `ValueError`를 던진다. `NodeType.value_of(...)`와 `node_classes.get(node_type)`으로 클래스를 찾아 `UserFrom.ACCOUNT`, `InvokeFrom.DEBUGGER`, 호출 깊이 0으로 인스턴스를 생성한다. 빈 `VariablePool`을 만든 뒤 `node_cls.extract_variable_selector_to_variable_mapping(node_config)`를 호출하고, `NotImplementedError`면 빈 매핑을 사용한다. `self._mapping_user_inputs_to_variable_pool(...)`로 입력을 주입한 뒤 `node_instance.run(variable_pool=variable_pool)`을 호출한다. 출력은 `self.handle_special_values(node_run_result.outputs)`로 후처리하고, 이 실행 구간의 예외는 `WorkflowNodeRunFailedError`로 감싼다. 정상 반환은 `(node_instance, node_run_result)`다.

**4. 실행 기록 분기.** 서비스가 `WorkflowNodeRunFailedError`를 잡으면 실패 상태와 오류·경과 시간·계정 등을 넣은 `WorkflowNodeExecution`을 생성해 `db.session.add(workflow_node_execution)`와 `db.session.commit()`을 호출한 뒤 반환한다. 결과 상태가 `SUCCEEDED`이면 입력·중간 데이터·출력·메타데이터를 조건부로 JSON 직렬화해 실행 레코드를 구성한다. 그 외 결과 상태에서는 상태값과 오류를 기록하는 분기가 보인다. 소스가 마지막 분기 중간에서 잘려 있어 이 두 결과 분기의 최종 커밋과 반환은 확인되지 않는다.

### 소스에서 따라갈 위치

**`run_draft_workflow_node` 정의 부근의 호출** (`api/services/workflow_service.py:178`)
- `api/services/workflow_service.py:186` · `draft_workflow = self.get_draft_workflow(app_model=app_model)`
- `api/services/workflow_service.py:188` · `raise ValueError('Workflow not initialized')`
- `api/services/workflow_service.py:191` · `workflow_engine_manager = WorkflowEngineManager()`
- `api/services/workflow_service.py:192` · `start_at = time.perf_counter()`
- `api/services/workflow_service.py:195` · `node_instance, node_run_result = workflow_engine_manager.single_step_run_workflow_node(`
- `api/services/workflow_service.py:202` · `workflow_node_execution = WorkflowNodeExecution(`
- `api/services/workflow_service.py:213` · `elapsed_time=time.perf_counter() - start_at,`
- `api/services/workflow_service.py:216` · `created_at=datetime.now(timezone.utc).replace(tzinfo=None),`
- `api/services/workflow_service.py:217` · `finished_at=datetime.now(timezone.utc).replace(tzinfo=None)`
- `api/services/workflow_service.py:219` · `db.session.add(workflow_node_execution)`
**`single_step_run_workflow_node` 정의 부근의 호출** (`api/core/workflow/workflow_engine_manager.py:334`)
- `api/core/workflow/workflow_engine_manager.py:349` · `raise ValueError('workflow graph not found')`
- `api/core/workflow/workflow_engine_manager.py:351` · `nodes = graph.get('nodes')`
- `api/core/workflow/workflow_engine_manager.py:353` · `raise ValueError('nodes not found in workflow graph')`
- `api/core/workflow/workflow_engine_manager.py:358` · `if node.get('id') == node_id:`
- `api/core/workflow/workflow_engine_manager.py:363` · `raise ValueError('node id not found in workflow graph')`
- `api/core/workflow/workflow_engine_manager.py:366` · `node_type = NodeType.value_of(node_config.get('data', {}).get('type'))`
- `api/core/workflow/workflow_engine_manager.py:367` · `node_cls = node_classes.get(node_type)`
- `api/core/workflow/workflow_engine_manager.py:370` · `node_instance = node_cls(`
- `api/core/workflow/workflow_engine_manager.py:383` · `variable_pool = VariablePool(`
- `api/core/workflow/workflow_engine_manager.py:390` · `variable_mapping = node_cls.extract_variable_selector_to_variable_mapping(node_config)`

```mermaid
flowchart LR
    A["Run HTTP node individually"] --> B["HTTP node settings hook"]
    B --> C["Shared execution hook"]
    C --> D["Mark node as running"]
    D --> E["Pass inputs to client service"]
    E -.->|"Route not verified"| F["Console controller"]
    F --> G["Draft execution service"]
    G -.->|"Call not verified"| H["Workflow engine"]
```

# 웹 편집기, 콘솔 어댑터, 초안 서비스, 노드 실행기의 책임 분리

**배포 단위.** 루트 `Makefile:2–16, 29–33`은 `./web`과 `./api`를 독립적인 빌드 컨텍스트로 지정하고 `build-all`이 각각의 대상을 묶도록 한다. 이 경계는 편집기를 담는 웹 이미지와 실행 로직을 담는 API 이미지를 구별하는 근거다. `api/Dockerfile`은 운영 이미지에 Python 패키지와 API 소스를 복사하고 Bash 엔트리포인트를 지정한다. Compose 안에서 두 이미지가 어떤 의존 서비스와 연결되는지는 별도의 매니페스트 확인이 필요하다.

**웹 편집 계층.** `web/app/components/app/configuration/index.tsx`는 앱 상세 및 모델 구성을 다루는 반면, `web/app/components/workflow/types.ts`는 React Flow의 `Node`와 `Edge`에 Dify의 노드·엣지 속성을 결합한다. `WorkflowDataUpdator`는 노드·엣지·뷰포트를 한 구조로 묶고, `CommonNodeType`은 `_isSingleRun`과 `_singleRunningStatus` 같은 메타데이터를 포함한다. `web/app/components/workflow/store.ts:215–225`의 `useStore`는 `WorkflowContext`에서 스토어를 가져와 `useZustandStore(store, selector)`로 필요한 상태를 구독한다.

**노드별 편집과 공용 동작.** `web/app/components/workflow/nodes/http/types.ts`는 HTTP 요청에 특화된 입력 계약을 두고, `nodes/http/use-config.ts`는 해당 값을 편집하는 동작을 제공한다. 단독 실행 표시와 요청은 `web/app/components/workflow/nodes/_base/hooks/use-one-step-run.ts`에 맡긴다. 이 구분 덕분에 HTTP에만 필요한 헤더·본문 설정과, 여러 노드에 적용할 수 있는 실행 중 표시를 같은 컴포넌트에 구현할 필요가 없다. 다만 공용 훅에 별도 반복 분기가 있어 모든 노드가 동일한 요청 방식을 사용한다고 볼 수 없다.

**서버 위임과 모델 경계.** `api/controllers/console/app/workflow.py:268`은 `workflow_service`에 위임하고, `api/services/workflow_service.py:178`은 초안 조회와 실행 기록 조립을 담당한다. 추가 소스에서 서비스가 `api/core/workflow/workflow_engine_manager.py:334`의 메서드를 직접 호출하는 것이 확인된다. 엔진은 초안 그래프에서 노드 유형을 해석하고 `node_classes`의 구현을 선택해 공통 `run` 호출로 넘긴다. `api/core/model_runtime/model_providers/zhipuai/`에는 공급자 응답 타입이 별도로 존재하지만, 이를 이 단독 실행 경로에서 어떻게 사용하는지나 콘솔 라우트가 전체 엔진에 연결되는 방식까지 확인된 것은 아니다.

```mermaid
flowchart LR
    Web["Web Image"] --> Editor["Workflow Editor"]
    Editor --> Graph["Workflow Graph"]
    Graph --- Types["React Flow Types"]
    Graph --- Meta["Editor Metadata"]
    Editor -->|"Console API requests"| Controller
    API["API Image"] --> Controller["Console Controller"]
    Controller -->|"Delegates draft retrieval"| Draft["Workflow Draft Service"]
    Controller -->|"Delegates node execution"| Run["Node Execution Service"]
```

# 에이전트 모드, 모델 기능 선언, 도구 호출 응답을 분리한 설계

[확인 불가] `README.md`는 Function Calling과 ReAct 기반 에이전트를 소개하지만, 제공 코드에는 전략을 선택하는 런너나 도구 결과를 모델에 다시 전달하는 루프가 없다. 따라서 두 전략의 적용 조건, 도구 선택 방식, 반복 종료 기준 또는 복수 도구 호출이 병렬로 실행되는지는 확인할 수 없다. 아래에서 설명하는 내용은 앱 모드와 모델 기능 선언, 공급자 응답 구조에 한정된다.

**앱 수준의 모드 판별.** `web/app/components/app/configuration/index.tsx:153–191`의 `Configuration`은 편집 초기 상태에 `agentConfig: DEFAULT_AGENT_SETTING`을 포함하고 `const isAgent = mode === 'agent-chat'`으로 모드를 구분한다. 확인된 초기 모델은 `openai`의 `gpt-3.5-turbo`이지만, 이는 해당 코드의 편집 초기값이지 모든 배포의 사용 모델이나 현재 추천 모델을 의미하지 않는다. 앱 모드와 모델 설정을 별도로 표현한다는 점은 확인되며, 그 조합에서 실제로 어떤 에이전트 전략이 선택되는지는 미확인이다.

**기능 선언과 자격 증명 계약의 분리.** `web/app/components/header/account-setting/model-provider-page/declarations.ts:46–51`의 `ModelFeatureEnum`은 `tool-call`, `multi-tool-call`, `agent-thought`, `vision`을 구별한다. 같은 파일의 `ModelProvider`는 `provider_credential_schema`와 `model_credential_schema`를 나눈다. 즉 모델이 제공한다고 표현하는 기능의 종류와 연결에 필요한 입력 계약은 다른 구조에 속한다. 선언 자체가 런타임 유효성 검증을 수행하거나, 도구 호출 권한을 집행하거나, 자격 증명의 보관 방식을 결정한다고 볼 수는 없다.

**공급자 응답의 타입화.** `api/core/model_runtime/model_providers/zhipuai/zhipuai_sdk/types/chat/chat_completion.py:8–41`에서 `CompletionMessageToolCall`은 호출 ID, 유형 및 `Function`을 담고 `Function`은 이름과 문자열 인자를 가진다. `CompletionMessage`의 `tool_calls`는 선택적이며, `CompletionUsage`는 프롬프트·완성·전체 토큰 수를 구분한다. 이 Pydantic 모델은 공급자 응답을 구조화하지만 함수 인자 구문 분석, 도구 이름 조회, 결과 재주입까지 구현하지는 않는다. 에이전트 확장을 검토할 때는 이 응답 타입의 소비자를 찾아 실행기와 종료 조건을 별개로 추적해야 한다.

# 제품 안내에서 초안 노드 실행까지 이어지는 여섯 파일

1. **`README.md`** — 제품 기능과 사용 경로를 확인할 첫 문서다. Workflow, RAG, Agent, LLMOps, 앱 API가 어떤 역할로 소개되는지 읽은 뒤 `Quick start`에서 하드웨어 최소 요구와 `docker compose up -d`, `/install`을 확인할 수 있다. 기능 소개를 내부 구현 보증으로 읽지 말고, 배포 검토에서는 환경 변수 문서와 라이선스 링크도 함께 확인하는 것이 좋다.

2. **`web/app/components/workflow/types.ts`** — 12–28행의 `BlockEnum`으로 편집기가 사용하는 블록 식별자를 확인할 수 있다. 35–83행 부근에서는 React Flow 위에 연결 핸들·실행 표시 같은 Dify 메타데이터가 어떻게 붙는지, `WorkflowDataUpdator`가 어떤 그래프 요소를 함께 다루는지 읽는다. 대화 `Memory` 타입과 `NodeDefault<T>` 계약도 이 파일에 속하지만, 타입 선언만으로 기록 저장이나 서버 등록을 입증하지는 않는다.

3. **`web/app/components/workflow/nodes/http/use-config.ts`** — 59–101행은 헤더와 쿼리를 `useKeyValueList`에 연결하고 본문·인증·타임아웃을 갱신하는 부분이다. 107–130행에서는 `useConfig`가 현재 노드 입력을 `useOneStepRun`에 넘기고 요청 필드에서 실행 변수를 도출한다. 노드 특화 설정이 공용 실행으로 넘어가는 경계를 보기 좋다. 4. **`web/app/components/workflow/nodes/_base/hooks/use-one-step-run.ts`** — 88–98행에서 반복 유형을 판별하고, 167–184행에서 `_isSingleRun` 표시를 전환한다. 188–199행의 `handleRun`에는 실행 상태 갱신과 `singleNodeRun`으로 전달하는 페이로드가 명시된다.

5. **`api/services/workflow_service.py`** — 178행의 `run_draft_workflow_node`가 초안을 확인하고 계정 ID와 사용자 입력을 엔진에 넘긴다. 추가 창에서는 `WorkflowNodeRunFailedError`를 실패 레코드로 만들어 커밋하는 경로와 성공 결과 직렬화가 보인다. 6. **`api/core/workflow/workflow_engine_manager.py`** — 334행의 `single_step_run_workflow_node`는 그래프 검사, 유형별 클래스 조회, `VariablePool` 매핑, 노드 실행 및 출력 후처리를 담는다. 이 두 파일을 함께 읽으면 초안과 계정은 누가 준비하고, 실제 노드 선택과 실행은 누가 담당하는지 구별할 수 있다.

# Compose 빠른 시작과 소스 기반 이미지 빌드를 구분한다

[확인 불가] Compose 서비스 전체 구성, 스크립트의 마이그레이션 순서, 로컬 소스 개발의 패키지 매니저 명령은 제공되지 않았다. README 기준 자체 호스팅 최소 요구는 CPU 2코어, RAM 4GB이며, Docker와 Docker Compose를 먼저 설치한다. 저장소 루트에서 다음 명령을 실행하고 브라우저에서 `http://localhost/install`을 열어 초기화를 진행한다. 이 주소는 사용자 초기화 화면이며 API 이미지의 포트와는 구별해야 한다.

```bash
cd docker
docker compose up -d
```

구성을 바꾸려면 README가 가리키는 `docker/docker-compose.yaml`의 주석 및 연결된 환경 변수 문서를 확인하고 값을 수정한 다음 Compose를 다시 적용한다. README의 재적용 예시는 `docker-compose up -d`이고 빠른 시작의 표기는 `docker compose up -d`이므로 설치된 Compose 실행 형식에 맞춰 사용한다. 설치 후에는 모델 공급자 설정과 앱 편집 화면에서 사용할 모델을 준비한다. 공급자와 모델 양식의 구분은 `web/app/components/header/account-setting/model-provider-page/declarations.ts`에서 확인되지만, 특정 공급자의 필수 입력값은 해당 공급자 문서를 확인해야 한다.

소스 기반 Docker 이미지를 만들 때는 루트에서 `make build-all`을 실행하거나 `make build-web`, `make build-api`를 개별 실행한다. 기본 결과물은 각각 `langgenius/dify-web:latest`, `langgenius/dify-api:latest`다. `make push-all`은 웹·API 이미지의 푸시 대상을 실행하므로 로컬 기동에 필요한 단계가 아니다. 개발용 `npm install` 또는 `npx` 명령은 자료에서 확인되지 않았으므로 임의로 제시하지 않는다. README가 연결하는 로컬 소스 설치 안내에서 대상 버전에 맞는 절차를 확인하는 편이 정확하다.

`api/Dockerfile:18–28`의 운영 이미지 기본값은 `FLASK_APP=app.py`, `EDITION=SELF_HOSTED`, `DEPLOY_ENV=PRODUCTION`이다. `CONSOLE_API_URL`과 `SERVICE_API_URL`은 `http://127.0.0.1:5001`, `CONSOLE_WEB_URL`과 `APP_WEB_URL`은 `http://127.0.0.1:3000`으로 지정된다. `EXPOSE 5001`은 호스트 포트 게시를 보장하지 않으며 이 URL들도 실제 Compose 배포의 외부 접속 주소로 단정할 수 없다. 접속 경로나 기동 오류를 점검할 때는 Compose에서 적용하는 환경 값과 `api/docker/entrypoint.sh`를 우선 확인한다.

# 노드 계약과 단독 실행을 먼저 설계하고 서비스 통합은 별도로 평가한다

[확인 불가] 새 노드의 서버 등록 절차와 외부 앱 API의 요청 계약은 제공 자료에 없다. 따라서 아래는 검증된 내부 구조에서 추출한 설계 제안이지, 특정 파일을 복사하면 플러그인이 동작한다는 안내가 아니다. 기존 업무 앱에서 Dify를 서비스로 쓰려면 README에 명시된 앱 API 방식부터 평가하되, 사용하는 앱 유형의 인증, 호출 형식, 오류 응답과 운영 제약을 별도 문서에서 확인한다.

**편집 계약을 정의한다.** `web/app/components/workflow/types.ts`의 `NodeDefault<T>`는 블록 기본값, 채팅 모드에 따른 인접 노드 허용 목록, `{ isValid, errorMessage? }`를 반환하는 검증 형태를 제공한다. 다른 프로젝트에서도 노드의 직렬화 가능한 설정과 화면 전용 상태를 검토 항목으로 구분하고, 연결 가능성과 설정 유효성을 명시적 계약으로 만드는 방식을 참고할 수 있다. `web/app/components/workflow/nodes/_base/hooks/use-var-list.ts:10–33`처럼 변수 편집을 공용 훅으로 분리하면, 입력 목록을 교체하거나 빈 선택자를 가진 항목을 추가하는 동작을 노드별로 다시 작성할 필요가 줄어든다.

**디버깅 실행을 독립 기능으로 둔다.** HTTP 노드의 `useConfig`는 설정 데이터와 ID를 `useOneStepRun`에 넘기고, 공용 훅은 `_isSingleRun` 및 실행 상태를 갱신한다. 서버 엔진은 `VariablePool`에 입력을 매핑한 뒤 `node_instance.run`으로 넘기므로, 다른 프로젝트에서도 화면 입력을 실제 실행 컨텍스트로 변환하는 책임을 한곳에 두는 방식을 참고할 수 있다. 실패를 HTTP 상태, 노드 결과, 저장된 실행 레코드 중 어디에서 표현할지는 별도로 정해야 한다. Dify의 콘솔 응답 매핑은 이번 자료에 없다.

**구현 전에 검증 범위를 정한다.** 외부 서비스 노드라면 설정 검증, 정상 응답, 타임아웃, 실행기 오류, 실패 기록, 중지 후 화면 복구를 구분해 테스트하는 것이 좋다. 자료에 확인된 `WorkflowNodeRunFailedError`의 실패 커밋은 서버 측 사례이지 클라이언트 복구까지 증명하지 않는다. 공급자 연동에서는 ZhipuAI 응답 모델처럼 호출 ID·함수명·문자열 인자·사용량을 타입으로 표현하되, 인자 검증과 실행 권한은 타입 변환과 별도로 설계한다. 코드 자체를 재사용한다면 README가 안내하는 `LICENSE`의 추가 제한도 먼저 검토한다.

# 설정 선언, 실행 확인, 영속화 확인을 같은 수준으로 보지 않는다

[확인 불가] 이번 분석은 README, 발췌 코드, 추가로 제공된 정의 창을 바탕으로 한 정적 분석이다. 전체 저장소나 실제 배포 환경을 실행한 결과가 아니며, 테스트와 CI 구현도 열람하지 않았다. README의 공급자 수, 내장 도구 수, Cloud 플랜 설명은 문서상의 안내로 읽어야 한다. `api/Dockerfile`의 환경 설정만으로 Compose 서비스 토폴로지, 데이터베이스 초기화 성공, 운영 준비 상태를 보장할 수 없다.

**실행 연결의 증거 수준이 다르다.** `web/app/components/workflow/nodes/_base/hooks/use-one-step-run.ts:199`에서 `singleNodeRun`을 호출하고 `api/controllers/console/app/workflow.py:268`에서 서비스에 위임하는 것은 각각 확인된다. 하지만 HTTP 메서드·경로 및 핸들러 등록이 보이지 않아 두 지점을 동일 요청으로 연결할 수 없다. 반대로 서비스에서 엔진으로의 연결은 추가 소스에 실제 수신 객체와 인자가 있으므로 확인됐다. HTTP 노드의 인증·타임아웃 설정도 서버 요청 시 같은 방식으로 적용된다고 추론할 수는 없다.

**상태 종류를 구별한다.** `web/app/components/workflow/store.ts`의 Zustand 상태는 편집 상태이며, `web/app/components/app-sidebar/index.tsx:28–45`의 `AppDetailNav`가 기록하는 `app-detail-collapse-or-expand`는 브라우저 표시 설정이다. `web/app/components/browser-initor.tsx:3–42`는 저장소 접근 예외 시 메모리 기반 `StorageMock`을 사용하므로 이를 브라우저 재시작 후에도 남는 저장으로 보아서는 안 된다. `web/app/components/workflow/types.ts`의 `Memory`는 역할 접두사, 기록 윈도우, 질의 템플릿을 표현하지만 실제 대화 기록 조회나 토큰 제한 적용을 구현하는 근거가 아니다.

**저장과 에이전트의 미확인 범위도 남는다.** `api/services/workflow_service.py:178` 이후의 예외 처리에서는 실행 레코드 추가·커밋·반환이 나타나지만, 정상 반환 뒤의 성공 및 비성공 결과 분기는 창 끝이 잘려 최종 저장을 판단할 수 없다. 초안 저장 테이블, 트랜잭션 경계, 보존 정책도 확인되지 않았다. 모델 기능 플래그와 ZhipuAI 응답 타입은 실행 전략, 도구 종료 조건, 기록 보관 정책의 대체 증거가 아니다. 운영 채택 전에는 이 항목들을 대상 릴리스의 코드와 재현 가능한 검증 결과로 확인해야 한다.

# 라우트·실행 기록·기동·에이전트 순서로 남은 연결을 확인한다

[확인 불가] 다음 항목은 아직 열람하지 않았거나 창이 잘린 부분을 검증하기 위한 탐색 순서다. **1. 브라우저 요청과 콘솔 라우트를 연결한다.** `web/service/workflow.ts`에서 `singleNodeRun` 정의를 찾아 HTTP 메서드, URL 템플릿, `appId`와 노드 ID의 위치, `{ inputs: submitData }`의 매핑을 기록한다. `api/controllers/console/app/workflow.py:268` 주변에서 클래스를 포함한 핸들러 이름, 실제 라우트 등록, 입력 파싱과 권한 검사, 서비스 호출 인자를 대조한다. 양쪽이 일치하는지 확인한 뒤에만 단일 호출 경로로 합친다.

**2. 결과와 예외의 수명을 끝까지 추적한다.** `web/app/components/workflow/nodes/_base/hooks/use-one-step-run.ts`의 200행 이후에서 비반복 응답을 `runResult`로 변환하는 지점, 반복 분기, `handleStop`, 오류 이후의 상태 갱신을 확인한다. 서버에서는 `api/services/workflow_service.py:178`의 메서드 끝을 열어 예외 래핑 분기 외에 정상 반환된 결과를 어디서 저장하고 반환하는지 찾는다. `WorkflowNodeExecution` 모델과 사용처를 따라가면 저장 테이블과 조회 계약을 확인할 수 있고, 브라우저 복구와 DB 트랜잭션을 서로 다른 항목으로 검증할 수 있다.

**3. 컨테이너 기동을 확인한다.** `api/docker/entrypoint.sh`에서 실제 서버 실행 명령과 초기화 분기를 찾고, `api/Dockerfile`의 `/entrypoint.sh`, `FLASK_APP=app.py`, `EXPOSE 5001`과 대조한다. 이어 `docker/docker-compose.yaml`에서 이미지 태그, 환경 변수 재정의, 의존 서비스, 포트 게시를 확인한다. `Makefile`의 `make build-all`은 이미지를 만드는 절차이고 README의 `docker compose up -d`와 `/install`은 배포 및 브라우저 초기화 절차이므로 별도 검증 항목으로 기록한다.

**4. 선언의 소비자와 테스트를 찾는다.** `DEFAULT_AGENT_SETTING`, `agent-chat`, `tool_calls`의 참조를 찾아 모델 기능 판별, Function Calling 또는 ReAct 선택, 도구 결과의 재입력과 반복 종료를 서로 구분한다. RAG는 `BlockEnum.KnowledgeRetrieval`의 서버 대응 구현과 검색 결과의 전달 지점을 찾은 뒤 문서 수집·인덱싱 경로를 따로 역추적한다. 마지막으로 `NodeDefault<T>`의 프런트엔드 등록과 엔진의 `node_classes` 구성을 비교하고, 성공·실패·중지·반복 실행을 다루는 테스트 및 CI가 실제로 있는지 확인한다. 단독 실행 UI를 사용한 수동 검증과 자동화 테스트의 결과는 분리해서 기록한다.
