# Dify: 앱 설정과 시각적 워크플로를 결합한 LLM 애플리케이션 플랫폼

## Dify의 역할
Dify는 프롬프트와 모델을 조정하는 LLM 앱 설정 화면과, 여러 처리 단계를 노드로 구성하는 시각적 워크플로 편집기를 제공하는 오픈소스 플랫폼이다. README는 검색 증강 생성(RAG), 에이전트, 모델 관리, 운영 관측, 외부 애플리케이션 연동 API를 한 제품에서 제공한다고 설명한다. 소스에서는 이 중 앱 설정과 편집기 계약, HTTP 노드의 단독 실행 요청 경로가 구체적으로 확인된다. 이 보고서는 제품이 소개하는 전체 범위와 실제로 추적한 코드 범위를 구분한다.

### 누가 읽으면 좋은가
모델이나 프롬프트를 바꾸면서 사내 문서 질의응답을 검토하는 제품 개발자, 모델 호출과 외부 서비스 연동을 하나의 업무 흐름으로 설계하는 엔지니어, 시각적 편집기의 상태 관리와 시험 실행 구조를 참고하려는 프런트엔드 개발자에게 적합하다. 자체 호스팅을 검토하는 운영 담당자는 `Makefile`, `api/Dockerfile`, README의 Compose 절차를 우선 보면 된다. 반대로 서버 실행 엔진의 구현이나 에이전트 반복 정책을 검증하려면 이 보고서에 포함된 코드 창만으로는 부족하다.

### 핵심 기술과 구조
`web/app/components/app/configuration/index.tsx:144–185`의 `Configuration`은 모델 공급자, 프롬프트 변수, 에이전트 및 검색 옵션을 편집 상태로 관리한다. `web/app/components/workflow/types.ts:12–78`에서는 TypeScript로 정의한 Dify 노드·엣지 데이터를 React Flow 타입에 결합하고, `web/app/components/workflow/store.ts:215–221`에서는 React 컨텍스트에서 가져온 스토어를 Zustand 셀렉터에 연결한다. HTTP 노드의 `useConfig`는 설정 편집과 공용 단독 실행 훅을 조합해, 노드별 기능과 반복 사용되는 실행 인터페이스를 분리한다.

### 도입 판단의 출발점
배포 산출물은 웹과 API 이미지로 나뉜다. `Makefile`은 두 이미지를 별도 컨텍스트에서 빌드하며, `api/Dockerfile`은 Python 3.10 기반의 자체 호스팅 실행 환경을 정의한다. 모델 응답 쪽에서는 ZhipuAI SDK의 Pydantic 타입이 도구 호출과 토큰 사용량을 표현한다. 따라서 초기 검토에서는 편집 화면의 편의성, 노드별 입력·결과 확인, 자체 호스팅 가능성을 각각 평가할 수 있다. 실제 서비스 도입을 결정할 때는 여기에 서버 실행 정책, 저장 방식, 배포 설정과 라이선스 검토를 별도로 더해야 한다.

# 프롬프트 실험과 다단계 업무 흐름을 같은 제품에서 구성

## 단일 모델 호출로 끝나지 않는 앱 구성
LLM 앱을 만들 때 모델 선택만으로는 동작을 정의하기 어렵다. 같은 모델이라도 프롬프트에 어떤 업무 변수를 넣고, 참고 문서를 얼마나 가져오며, 어느 단계에서 외부 서비스가 필요한지에 따라 결과가 달라진다. Dify는 이런 결정을 앱 설정과 워크플로라는 두 편집 단위로 다룬다. README가 말하는 프로토타입에서 운영으로의 전환은 이런 설정과 실행 단계를 한 제품에서 다룬다는 목표로 읽을 수 있으며, 배포 안정성이나 운영 성능을 실측했다는 뜻은 아니다.

### 앱 수준: 모델·프롬프트·검색 설정
`web/app/components/app/configuration/index.tsx:144–185`의 `Configuration`은 모델 공급자와 ID, 프롬프트 템플릿과 변수, 에이전트 설정, 데이터셋 검색 옵션을 편집 상태로 다룬다. 확인된 검색 초기 상태는 단일 경로, `top_k=2`, 점수 임계값 `0.7`이며 임계값 적용은 기본적으로 꺼져 있다. 즉 숫자가 입력되어 있다는 사실과 그 값으로 검색 결과를 거른다는 사실은 다르다. 이 구분은 화면 초기 상태를 재현하거나 검색 결과 차이의 원인을 조사할 때 중요하다.

### 단계 수준: 처리 책임을 그래프로 표현
`web/app/components/workflow/types.ts:12–78`의 `BlockEnum`은 시작·종료·응답과 별도로 `LLM`, `KnowledgeRetrieval`, `IfElse`, `HttpRequest`, `Tool`, `Iteration` 등을 정의한다. 예를 들어 사내 문서 안내 앱에서는 질문을 분류하고, 관련 문서를 검색하고, 답변을 생성하는 일을 각기 다른 노드 책임으로 모델링할 수 있다. 이는 타입으로 뒷받침되는 설계 사례이지, 해당 예제의 실행 결과나 모든 노드 조합의 유효성을 확인한 것은 아니다. 연결 가능 여부는 노드별 계약에서도 별도로 확인해야 한다.

### 편집과 시행착오의 범위를 줄이는 방법
HTTP 노드의 `useConfig`와 공용 `useOneStepRun`은 전체 워크플로를 매번 실행하지 않고도 노드 설정을 검증하고 개별 입력으로 시험할 수 있는 편집기 경로를 제공한다. 이에 따라 설정 오류, 시험 입력 오류, 외부 서비스 결과를 조사할 때 확인 범위를 노드 단위로 좁힐 수 있다. 다만 단독 실행은 전체 그래프의 분기, 이전 노드에서 전달되는 값, 서버 저장 및 운영 중 오류 복구를 함께 검증하는 절차가 아니다. 플랫폼을 평가할 때 단독 실행의 편의성과 전체 실행의 신뢰성을 별도 기준으로 삼는 편이 정확하다.

# 그래프 편집부터 HTTP 단독 실행까지, 코드로 확인한 다섯 기능

[확인 불가] 다음 다섯 기능의 화면·타입·호출부는 확인했으나, 백엔드 실행 결과와 운영 성능까지 검증하지는 않았다.

### 1. 시각적 워크플로 구성
`web/app/components/workflow/types.ts:12–78`의 `BlockEnum`, `Node`, `Edge`, `WorkflowDataUpdator`가 구성 블록과 그래프 갱신 단위를 정의한다. Dify 데이터가 React Flow 타입에 결합되며, 노드·엣지·뷰포트를 한 단위로 갱신할 수 있다. 문서 검색과 답변 생성 사이에 조건 분기를 두는 시나리오를 편집 모델로 표현하는 데 해당한다.

### 2. 모델과 프롬프트 편집
`web/app/components/app/configuration/index.tsx:144–185`의 `Configuration`은 공급자와 모델 ID, 템플릿과 프롬프트 변수를 `ModelConfig`의 초기 상태로 구성한다. 업무 입력을 프롬프트 변수로 분리하거나 모델을 바꿔 답변을 비교하는 것이 대표적인 사용 사례다. README는 Prompt IDE의 모델 성능 비교도 소개하지만, 비교 기능의 계산 방식은 확인되지 않았다.

### 3. 지식 검색 구성
같은 `Configuration`에서 데이터셋 검색 초기 옵션을 편집 상태로 관리하고, `workflow/types.ts`에는 `KnowledgeRetrieval` 블록이 있다. 사내 자료를 근거로 답변하는 앱에서 검색 단계를 구분하고 반환 후보 수와 임계값 적용 여부를 검토하는 데 해당한다. PDF와 PPT의 텍스트 추출은 README 기능 설명이며, 실제 추출기와 검색 점수 계산 코드는 제공 범위에 없다.

### 4. HTTP 연동과 노드 시험 실행
`web/app/components/workflow/nodes/http/types.ts:3–62`의 `HttpNodeType`은 URL, 메서드, 인증, 본문, 타임아웃 등을 구분한다. 같은 디렉터리의 `use-config.ts:101–174`에서 `useConfig`는 URL·헤더·쿼리·본문에서 시험 입력에 쓸 변수를 찾고 `useOneStepRun`에 현재 설정을 넘긴다. 업무 시스템 조회 단계를 붙일 때 전체 흐름에 포함하기 전에 최소 입력으로 해당 노드 설정을 시험하는 용도다.

### 5. 에이전트 앱 설정과 도구 호출 기능 표현
`Configuration`은 `mode === 'agent-chat'`을 별도로 구분하며, 모델 공급자 화면의 `declarations.ts:45–50`에 있는 `ModelFeatureEnum`은 단일·다중 도구 호출, 에이전트 사고, 비전을 구분한다. 도구를 사용하는 앱에서 후보 모델의 기능을 비교하는 기준을 제공하지만, 이 선언만으로 도구가 실제로 호출되거나 여러 호출이 병렬 실행된다고 판단할 수는 없다.

# 컨테이너 시작 경계와 HTTP 노드 단독 실행의 호출 순서

[확인 불가] 컨테이너 진입 이후 실제 서버 프로세스를 시작하는 명령, 단독 실행 요청의 서버 핸들러 및 응답 소비 후반부는 제공 범위 밖이다. 아래는 빌드와 화면 실행을 분리한 추적이다.

### 시작: 빌드, 프로세스 진입점, 초기화
`Makefile:1–33`의 `make build-all`은 `build-web`과 `build-api`를 의존 대상으로 지정한다. 실제 기본 명령은 각각 `docker build -t langgenius/dify-web:latest ./web`와 `docker build -t langgenius/dify-api:latest ./api`이며, 컨테이너를 시작하는 대신 두 이미지를 만든다. `api/Dockerfile`의 `packages` 단계는 의존성을 `/pkg`에 설치하고 `production` 단계는 이를 `/usr/local`로, API 소스를 `/app/api/`로 복사한다. `api/docker/entrypoint.sh`를 `/entrypoint.sh`로 복사해 실행 권한을 부여하며, 이미지 시작 시 Bash가 이 스크립트를 실행한다. `FLASK_APP=app.py`는 설정값이지 실행 명령이 아니다. 웹 빌드 정의는 `web/Dockerfile`이지만 프로세스 시작 명령은 미확인이다. 별도 설치 경로에서는 README의 `docker compose up -d` 이후 사용자가 `http://localhost/install`에서 초기화를 시작한다.

### 1. HTTP 노드 설정에서 공용 훅으로 전달
`web/app/components/workflow/nodes/http/use-config.ts:101–174`의 `useConfig`는 `useOneStepRun<HttpNodeType>({ id, data: inputs, defaultRunInputData: {} })`를 호출한다. 수신자는 `web/app/components/workflow/nodes/_base/hooks/use-one-step-run.ts`의 공용 훅이다. `id`는 대상 노드, `inputs`는 편집 중인 현재 설정, `{}`는 별도의 초기 실행 입력이다. 비어 있는 실행 입력을 넘긴다고 HTTP 노드 설정까지 비어 있다는 뜻은 아니다.

### 2. 패널을 열 때 노드 유형별로 검증
`use-one-step-run.ts:31–164`는 `const { checkValid: checkHttpValid } = HTTPDefault`로 검증 함수를 가져오고, 유형별 매핑을 통해 `web/app/components/workflow/nodes/http/default.ts`의 `HTTPDefault.checkValid`에 연결한다. 공용 훅의 effect가 단독 실행 패널을 열 때 현재 설정을 검증하도록 연결하며, 실패 시 `_isSingleRun`을 `false`로 돌리고 오류 토스트를 표시한다. 검증 함수 본문과 정확한 전체 인자 목록은 확인되지 않았다.

### 3. 상태 갱신 후 일반 실행과 반복 실행으로 분기
`use-one-step-run.ts:189–210`의 `handleRun`은 `handleNodeDataUpdate({ id, data: { ...data, _singleRunningStatus: NodeRunningStatus.Running } })`로 기존 데이터를 보존하면서 실행 상태를 바꾼다. HTTP 노드는 `!isIteration` 분기로 들어가 `res = await singleNodeRun(appId!, id, { inputs: submitData }) as any`를 실행한다. 수신자는 `web/service/workflow.ts`의 함수이며, 앱 ID와 노드 ID 및 제출 입력을 넘긴다. 반복 노드에서는 `setIterationRunResult([])`로 추적 상태를 비운 후 `web/service/workflow.ts`의 `getIterationSingleNodeRunUrl(isChatMode, appId!, id)` 반환값을 `web/service/base.ts`의 `ssePost`에 넘겨 입력을 전송한다. 이 분기는 HTTP 노드 경로가 아니며, 양쪽의 최종 상태 전이·예외 처리·정리는 확인되지 않았다.

```mermaid
flowchart LR
    A["Configure HTTP workflow node"] --> B["Trigger standalone node run"]
    B --> C["Invoke frontend execution hook"]
    C --> D["Call frontend execution service"]
    D -.-> E["Server-side execution: not traced"]
    F["Runtime startup scripts: out of scope"]
```

# 그래프 계약, 편집 상태, 노드 훅 및 서비스 호출의 경계

[확인 불가] 프런트엔드 모듈 간 관계는 확인했으나, API 핸들러에서 서버 실행 엔진과 저장 계층으로 이어지는 의존 관계는 확인하지 못했다.

### 앱 설정과 그래프 계약
`web/app/components/app/configuration/index.tsx`의 `Configuration`은 앱 수준의 모델·프롬프트·에이전트·검색 설정을 다룬다. 반면 `web/app/components/workflow/types.ts:12–78`은 `BlockEnum`으로 노드 범주를 정의하고, React Flow의 `Node`와 `Edge`에 Dify의 편집 데이터를 결합한다. `WorkflowDataUpdator`는 노드·엣지·뷰포트를 하나의 갱신 단위로 묶는다. 두 모듈은 앱 전체의 구성과 그래프 내부 블록의 구성을 각각 보여 주지만, 이 증거만으로 두 화면이 동일한 런타임 객체를 공유한다고 볼 수는 없다.

### 상태 접근과 노드 어댑터
`web/app/components/workflow/store.ts:215–221`의 `useStore<T>`는 `useContext(WorkflowContext)`로 스토어를 꺼내 `useZustandStore(store, selector)`로 위임한다. 컨텍스트가 없으면 `Missing WorkflowContext.Provider in the tree` 예외를 던진다. HTTP 노드의 `useConfig`는 이 훅으로 노드 유형별 기본 설정을 읽고, `useNodeCrud<HttpNodeType>(id, payload)`로 편집 입력과 갱신 함수를 얻는다. `useVarList`로 변수 목록 조작을 조합하며, 기본 설정이 준비되면 기존 입력이 우선하도록 병합한다. 노드 전용 훅이 공용 상태에 접근하되 HTTP 고유 편집 책임을 갖는 구조다.

### 실행과 외부 서비스 경계
`web/app/components/workflow/nodes/_base/hooks/use-one-step-run.ts`는 노드 유형별 검증, 시험 입력·결과 상태, 서비스 호출 분기를 담당한다. `useConfig`는 노드 ID와 설정을 넘기고 실행·중지 핸들러와 상태를 화면에 돌려줄 수 있도록 이 훅의 반환값을 사용한다. `web/service/workflow.ts`와 `web/service/base.ts`는 확인된 호출 경계이며, 실제 서버 라우팅이나 외부 HTTP 요청의 인증 적용까지 이 프런트엔드 코드가 담당한다는 증거는 없다.

### 상태 보존과 배포 경계
`web/app/components/app-sidebar/index.tsx`의 `AppDetailNav`은 브라우저에 사이드바 상태를 기록하고, `web/app/components/browser-initor.tsx`는 저장소 접근 예외가 발생할 때 객체 기반 `StorageMock`을 사용한다. 편집기 시험 결과를 보관하는 React 상태, 사용자 표시 설정을 보관하는 브라우저 저장소, 서버의 영속 데이터는 각각 별도로 봐야 한다. `Makefile`의 웹·API 이미지 분리 역시 빌드 경계를 보여 주는 것이며, 서버의 저장소 구성이나 배포 시 서비스 간 토폴로지까지 확정하지는 않는다.

```mermaid
flowchart TD
    Editor["Workflow Editor"] --> Graph["React Flow Graph Types"]
    Editor --> Context["Context-Based State Access"]
    Editor --> HTTP["HTTP Node"]
    HTTP --> Config["HTTP Node Configuration Hook"]
    Config --> Edit["Shared Editing Hook"]
    Config --> Run["Shared Execution Hook"]
```

# 에이전트 모드와 도구 호출 계약은 확인되지만 반복 실행기는 미확인

[확인 불가] README는 LLM Function Calling과 ReAct를 지원 전략으로 소개한다. 다만 실제 전략 선택, 모델 재호출, 도구 결과 주입 및 반복 종료 조건은 제공된 구현 창에 없다. 따라서 제품 문서의 지원 범위와 코드로 확인한 데이터 계약을 분리해 설명한다.

### 앱 모드와 기본 설정 분리
`web/app/components/app/configuration/index.tsx`의 `Configuration`은 `mode === 'agent-chat'`으로 에이전트 앱을 구분하고, 초기 모델 설정에 OpenAI `gpt-3.5-turbo`와 `DEFAULT_AGENT_SETTING`을 둔다. 이 코드가 보여 주는 것은 편집기가 일반 앱과 에이전트 앱의 설정을 구분한다는 점이다. 초기 모델 ID를 현재 배포의 권장 모델이나 실제 실행에서 항상 사용되는 모델로 해석할 수 없으며, 기본 에이전트 설정이 어떤 전략으로 해석되는지도 서버를 확인해야 한다.

### 모델 기능 선언과 응답 스키마 분리
`web/app/components/header/account-setting/model-provider-page/declarations.ts:45–50`의 `ModelFeatureEnum`은 `tool-call`, `multi-tool-call`, 에이전트 사고, 비전을 별개로 나타낸다. `api/core/model_runtime/model_providers/zhipuai/zhipuai_sdk/types/chat/chat_completion.py:8–41`에 있는 Pydantic 타입은 `CompletionChoice`의 종료 사유와 메시지, 메시지의 선택적 `tool_calls`, `Function`의 이름과 문자열 인자를 표현한다. `CompletionUsage`는 프롬프트·완성·전체 토큰을 서로 다른 필드로 보존한다. 기능을 선언하는 UI 타입과 공급자 응답을 구조화하는 타입은 책임이 다르며, 두 타입 사이의 실제 변환은 확인 대상이다.

### 편집기에서 검증된 설계 패턴
노드 유형을 키로 검증 함수를 선택하는 `checkValidFns`는 유형별 전략을 매핑하고 공용 훅에서 호출하는 방식이다. 변수 할당자와 집계자는 같은 검증 함수를 사용한다. `useConfig`에서 편집·변수 목록·단독 실행 훅을 조합하는 방식도 재사용 패턴이지만, 이는 워크플로 편집기의 구조이지 에이전트 추론이나 도구 실행기의 증거가 아니다. 마찬가지로 `workflow/types.ts:152–170`의 `Memory`가 역할 접두어와 윈도 크기를 표현한다고 해서 서버가 그 크기로 대화 기록을 자른다고 결론 내릴 수 없다. 검증을 이어가려면 `api/core/agent`와 `api/core/model_manager.py`에서 실행 분기와 모델 호출의 연결점을 찾아야 한다.

# 설정·그래프·단독 실행·배포를 확인할 여섯 파일

## 우선 읽을 파일
아래 여섯 파일은 저장소 루트 기준 경로다. 제품에서 제공한다고 소개하는 기능, 화면에서 실제 유지하는 설정, 공용 실행 훅에서 관찰되는 서비스 호출, 컨테이너가 시작하는 대상을 각각 분리해 읽으면 문서와 구현의 증거가 뒤섞이지 않는다.

### 1–2. `README.md`와 `web/app/components/app/configuration/index.tsx`
`README.md`는 Workflow, RAG, Agent, LLMOps 및 API 제공 범위를 소개하고 클라우드와 자체 호스팅 경로를 안내한다. 특히 Quick start는 최소 자원, Compose 기동 명령과 `/install` 초기화 주소를 제시한다. `index.tsx:144–185`의 `Configuration`은 반대로 화면 동작의 근거다. `ModelConfig` 초기화와 프롬프트·검색 상태를 보면 README의 개념이 어떤 입력으로 나타나는지 확인할 수 있다. 검색 임계값 숫자와 활성화 여부가 서로 다른 설정이라는 점도 여기서 확인한다.

### 3. `web/app/components/workflow/types.ts`
12–78행의 `BlockEnum`, `Node`, `Edge`, `WorkflowDataUpdator`는 편집기가 다루는 블록 종류와 그래프 업데이트 형태를 설명한다. 별도의 `Memory` 타입은 질의 템플릿, 역할 접두어, 윈도 설정을 표현한다. 확장 관점에서는 `NodeDefault`의 기본값·연결 후보·검증 함수 계약이 중요하다. 타입의 존재는 새 노드가 실제 서버에서 실행된다는 증거가 아니므로, 실제 등록부와 실행기까지 확인해야 한다.

### 4–5. `web/app/components/workflow/nodes/http/use-config.ts`와 `web/app/components/workflow/nodes/_base/hooks/use-one-step-run.ts`
`use-config.ts:16–36`에서 `useConfig`는 `useNodeCrud`와 유형별 기본값을 조합하고, 101–174행에서는 변수 타입을 필터링하며 `useOneStepRun`에 현재 입력을 넘긴다. 공용 훅 파일의 31–164행은 검증 함수 매핑과 실패 시 패널 복구를, 189–210행은 `Running` 상태 기록과 일반 요청·반복 스트림의 분기를 보여 준다. 이 두 파일을 함께 읽어야 노드 전용 설정과 실제 서비스 호출 직전의 책임을 구분할 수 있다.

### 6. `api/Dockerfile`
2–27행은 Python 3.10 기반 패키지 단계, `requirements.txt` 설치, `production` 단계의 환경 기본값을 보여 준다. 38–47행 일대에서는 패키지와 소스를 복사하고 `docker/entrypoint.sh`를 `/entrypoint.sh`로 배치하는 내용을 확인할 수 있다. 이 파일은 빌드 구성과 컨테이너 시작 대상을 분석하는 근거다. 스크립트가 이어서 실행하는 프로세스나 초기 데이터 작업은 Dockerfile만 보고 확정할 수 없다.

# Compose 빠른 시작과 소스 이미지 빌드를 구분하는 방법

[확인 불가] README의 자체 호스팅 절차와 이미지 빌드 명령은 확인했지만, Compose 서비스별 필수 변수, 로컬 소스 개발용 패키지 설치 명령, 마이그레이션 명령은 제공 범위에서 확인되지 않았다. `npm install`이나 `npx`를 이 저장소의 검증된 개발 절차로 제시하지 않는다.

### 1. 자체 호스팅 전제 조건과 실행
README 기준 최소 요구 사항은 CPU 2코어, RAM 4GB이며 Docker와 Docker Compose가 설치되어 있어야 한다. 저장소 루트에 있는 상태에서 다음 명령을 실행한다. README가 연결하는 파일 경로는 `docker/docker-compose.yaml`이다.

```bash
cd docker
docker compose up -d
```

기동 후 브라우저에서 `http://localhost/install`에 접속해 초기화를 시작한다. 최초 계정 생성 항목이나 설치 완료 조건은 제공된 텍스트에서 확인되지 않는다. 로컬 설치 없이 제품을 확인하려면 README에 명시된 Dify Cloud도 선택지다.

### 2. 설정값 확인과 변경
README는 Compose 파일의 주석과 [환경 변수 문서](https://docs.dify.ai/getting-started/install-self-hosted/environments)를 확인해 설정을 수정한 뒤 다시 기동하도록 안내한다. `api/Dockerfile`에서 확인된 이미지 기본값은 `FLASK_APP=app.py`, `EDITION=SELF_HOSTED`, `DEPLOY_ENV=PRODUCTION`이며, API 기본 포트는 5001, 웹 URL의 기본 포트는 3000이다. 이 값들은 이미지 설정이지 호스트에 반드시 공개되는 포트가 아니다. 실제 포트 매핑, 서비스 의존 관계와 볼륨은 Compose 파일에서 별도로 확인해야 한다.

### 3. 소스에서 이미지만 만들기
저장소 루트에서 `make build-web`, `make build-api`를 따로 실행하거나 `make build-all`로 둘을 빌드할 수 있다. 기본 결과는 `langgenius/dify-web:latest`와 `langgenius/dify-api:latest`다. `make push-all`은 두 이미지를 레지스트리에 올리는 별도 작업이므로 로컬 설치에는 필요하지 않다. 로컬에서 빌드한 이미지가 Compose에서 실제 선택되는지는 Compose의 이미지 참조와 태그를 먼저 대조해야 한다.

### 4. 기동 뒤 첫 확인
대시보드 초기화가 끝난 뒤에는 모델·프롬프트를 다루는 앱 설정과 워크플로 편집 경로를 구분해 확인한다. 외부 연동을 시험한다면 통제된 테스트 서비스와 비운영 데이터를 사용해 HTTP 노드 설정 및 단독 실행 결과를 먼저 확인하는 편이 좋다. 소스 기여가 목적이면 README가 연결하는 [로컬 소스 배포 안내](https://docs.dify.ai/getting-started/install-self-hosted/local-source-code)를 현재 체크아웃과 대조한다.

# 제품 API 연동과 편집기 설계 패턴 재사용을 분리

[확인 불가] README는 제품 기능에 대응하는 API를 제공한다고 설명하지만, 공개 엔드포인트의 주소·인증 헤더·요청 및 응답 예시는 제출된 증거에 없다. 아래 적용 방법은 연동과 설계 검토를 위한 제안이며, 이 저장소에서 검증된 외부 연동 절차를 재현하는 설명이 아니다.

### 제품을 서비스로 연동
기존 업무 애플리케이션이 이미 화면과 접근 제어를 갖췄다면, LLM 설정과 워크플로는 Dify에 두고 기존 시스템이 검증된 제품 API를 호출하는 방식부터 검토할 수 있다. 우선 작은 문서 검색 또는 질의응답 기능을 골라 입력, 정상 출력, 오류를 외부 애플리케이션의 계약으로 정의하는 편이 좋다. `web/service/workflow.ts`의 `singleNodeRun`은 편집기 호출부에서 확인한 함수일 뿐이므로, 이를 그대로 외부 통합에 사용할 공개 API라고 전제하지 않는다.

### 편집기 패턴을 독립 구현
자체 편집기를 만든다면 `web/app/components/workflow/types.ts`처럼 그래프 라이브러리의 타입과 도메인 데이터를 결합하되 노드 유형, 그래프 갱신, 노드별 기본값·검증을 별도 계약으로 둔다. `web/app/components/workflow/store.ts`의 `useStore`처럼 컨텍스트에서 상태를 가져오고 호출자가 필요한 부분만 선택하게 하면, 화면에서 전역 상태의 세부 구현을 직접 참조하는 일을 줄일 수 있다. Provider가 없을 때 명시적으로 실패하는 방식은 누락된 초기화 경계를 찾는 데 도움이 된다.

### 노드 단위 검증과 시험 실행을 분리
HTTP `useConfig`와 공용 `useOneStepRun`의 관계를 참고해, 노드 전용 훅은 필드 편집과 입력 변수 추출을 담당하고 공용 훅은 검증 상태와 시험 실행을 담당하도록 나눌 수 있다. 예를 들면 기본값이 기존 값을 덮어쓰지 않는지, 잘못된 설정에서 요청하지 않는지, 응답 오류 후 실행 상태가 복구되는지를 각각 검증 항목으로 둔다. 마지막 항목은 적용 대상에서 추가로 검증할 제안이며, Dify의 후속 처리에서 확인된 동작은 아니다.

### 보안과 라이선스 판단
자체 프로젝트에서는 공급자·모델 단위 자격 증명 입력 폼과 비밀값 저장·삭제 정책을 별도로 정의한다. `ModelProvider`의 폼 계약이 비밀값 관리를 보장하는 것은 아니다. 또한 README는 `LICENSE`의 Dify Open Source License가 Apache 2.0에 추가 제한을 둔다고 설명하므로, 설계 아이디어를 참고하는 경우와 소스 복제·수정·재배포를 하는 경우를 구분하고 후자는 실제 조항부터 검토해야 한다.

# 호출부·타입·문서가 각각 보장하지 않는 것

[확인 불가] 제공 범위는 README, 검증된 영역 요약, 일부 코드 창이다. 시스템 기동, 모델 호출, 실제 HTTP 전송, 자동화 테스트를 직접 수행하지 않았다. 따라서 보고서의 확인 상태는 근거 문서와 코드의 범위를 표시하며, 특정 배포 환경에서 모든 기능이 정상 작동한다는 인증이 아니다.

### 실행 경로와 운영 동작의 차이
`web/app/components/workflow/nodes/_base/hooks/use-one-step-run.ts:189–210`에서 `Running` 기록과 `singleNodeRun` 호출은 확인되지만, 이후 성공·실패 상태, 중지 처리, 자원 정리는 코드 창 밖이다. `web/service/workflow.ts`의 함수 정의 본문과 서버 핸들러도 제공되지 않았으므로 URL, 응답 형식, 재시도 동작을 단정할 수 없다. `HTTPDefault.checkValid`에 연결된다는 사실도 실제 검증 규칙이나 서버 측 요청 정책을 보장하지 않는다.

### UI 계약과 서버 정책의 차이
`HttpNodeType`이 인증과 타임아웃을 표현하고 `ModelProvider`가 자격 증명 폼 스키마를 가지더라도, 인증값이 서버에서 어떻게 적용·저장·마스킹되는지는 확인되지 않았다. 마찬가지로 `Memory` 타입은 역할 접두어와 윈도를 표현하지만 대화 기록의 절단, 보존 기간, 저장소에 대한 증거는 아니다. `AppDetailNav`의 `app-detail-collapse-or-expand` 저장과 `StorageMock`의 객체 기반 대체 동작은 브라우저 표시 상태에 관한 관찰이며 서버 영속화와 구별한다.

### 배포·테스트·제품 비교 해석
API Dockerfile의 진입점은 `/entrypoint.sh`지만 그 안에서 실제로 시작하는 프로세스와 초기화 명령은 미확인이다. README의 최소 자원은 설치 기준이지 부하별 용량 계획 수치가 아니며, 기능 비교 표나 클라우드 플랜 설명은 이 분석에서 독립 검증한 최신 비교 결과가 아니다. `.github/workflows/api-tests.yml`과 `api/tests/integration_tests/tools/test_all_provider.py`는 구조 목록에서만 확인했으므로 테스트 통과 여부나 공급자 커버리지를 주장할 수 없다. 운영 전에는 체크아웃 버전에 맞춰 이 항목들을 확인하고, 보안 이슈는 README가 안내하는 `security@dify.ai`로 비공개 제보하는 것이 적절하다.

# 호출 경계에서 시작해 서버 실행·저장·배포 근거 보강

## 권장 탐색 순서
미확인 사항을 좁히는 가장 효율적인 출발점은 이미 확인한 호출부와 빌드 명령이다. 아래 경로 중 후속 후보는 구현이 검증된 파일 목록이 아니라, 현재 분석의 공백을 메우기 위한 탐색 계획이다. 조사 결과는 경로뿐 아니라 호출식, 전달값, 분기 조건과 근거 행 번호를 함께 기록하는 것이 좋다.

### 1. 단독 실행의 왕복 경로 완성
먼저 `web/service/workflow.ts`의 `singleNodeRun` 정의에서 `appId`, `id`, `{ inputs: submitData }`가 요청 주소와 본문으로 변환되는 지점을 확인한다. 그다음 실제 주소에 대응하는 API 핸들러에서 실행 엔진까지 추적한다. 프런트엔드는 `use-one-step-run.ts` 211행 이후를 읽어 `res`를 소비하는 위치, 성공과 실패, 중지 및 상태 초기화를 각각 기록한다. 반복 노드의 `getIterationSingleNodeRunUrl`과 `ssePost`는 일반 노드와 별도의 흐름으로 비교한다.

### 2. 에이전트와 저장 모델 조사
`api/core/agent`와 `api/core/model_manager.py`는 전략 선택, 모델 요청, 도구 선택 및 반복 종료 지점을 확인할 후보 경로다. ZhipuAI 응답 타입의 `tool_calls`와 `finish_reason`이 실제 실행에서 어떤 함수에 의해 소비되는지부터 찾으면 선언과 동작을 구분할 수 있다. `api/models/workflow.py`와 `api/core/workflow/entities/variable_pool.py`는 저장 모델과 실행 중 변수의 생명주기를 확인할 후보로 삼되, 그래프 영속화·실행 변수·대화 메모리를 별개 항목으로 조사한다.

### 3. 시작 명령과 테스트 근거 확보
`docker/docker-compose.yaml`, `api/docker/entrypoint.sh`, `web/Dockerfile`을 대조해 서비스별 이미지, 실행 명령, 포트 공개, 환경 변수, 볼륨 및 초기화 순서를 정리한다. 이어서 `.github/workflows/api-tests.yml`에서 환경 준비와 테스트 명령을 찾고 `api/tests/integration_tests/tools/test_all_provider.py`에서 테스트 대상과 실제 단언을 확인한다. 편집기 단독 실행은 수동 점검 경로이며, 이 파일들의 자동화 커버리지를 대신할 수 없다.

### 완료 기준
각 후속 항목은 파일을 찾았다는 사실보다 코드에서 조건을 설명할 수 있는지로 판정한다. 단독 실행은 요청과 응답에 따른 상태 전이, 에이전트는 모델·도구 호출과 종료 조건, 배포는 컨테이너의 실제 시작 명령과 초기화 입력이 밝혀졌을 때 해당 공백을 닫는다. 문서 확인, 정적 분석, 통제된 환경에서의 실행 검증은 서로 다른 근거로 남겨야 이후 리비전과의 비교가 가능하다.
