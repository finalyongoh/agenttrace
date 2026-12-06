# Aider: 로컬 Git 작업 트리에서 사용하는 터미널 AI 페어 프로그래머

## 한눈에 보기
Aider는 터미널에서 대규모 언어 모델(LLM)과 대화하며 로컬 Git 저장소의 코드를 수정하는 Python 도구다. 새 프로젝트뿐 아니라 기존 저장소에서 기능 추가, 테스트 작성, 리팩터링, 문서 수정을 요청할 수 있다. README의 `aider <file1> <file2> ...` 사용 방식은 작업할 파일을 처음부터 지정할 수 있음을 보여 준다. `pyproject.toml` 6–39행의 배포명은 `aider-chat`이고, 설치 후 실행하는 명령은 `aider`다. 패키지 이름과 명령 이름이 다르다.

### 추천 독자
가장 적합한 독자는 터미널과 Git에 익숙하며, 모델이 제안한 변경을 실제 diff와 커밋 단위로 검토하고 싶은 개발자다. 여러 파일에 걸친 변경을 요청하면서도 편집할 파일과 참고 자료를 구분하려는 유지보수 담당자에게도 유용하다. 도구를 직접 확장하려는 독자라면 화면 인터페이스보다 `aider/coders/base_coder.py::Coder.create`와 `aider/commands.py::Commands`를 먼저 보는 편이 좋다. 전자는 편집 형식별 구현을 고르는 지점이고, 후자는 터미널 명령이 메서드로 연결되는 지점이다.

### 구조와 핵심 기술
콘솔 스크립트는 `aider/main.py::main`에 연결된다. 공통 `Coder`가 세션 상태와 편집 절차를 다루고, 등록된 서브클래스가 응답 형식별 동작을 제공한다. `aider/models.py::Model`은 모델 설정과 입력 예산을 관리하며, `aider/llm.py::LazyLiteLLM`은 LiteLLM을 필요할 때 불러온다. `aider/io.py`는 터미널 입출력과 자동완성을, `aider/repo.py::GitRepo`는 GitPython을 이용한 저장소 작업을 담당한다. 별도의 도움말 모듈은 LlamaIndex와 임베딩 모델로 문서를 검색한다.

### 도입 전에 볼 점
README는 GPT-4o와 Claude 3.5 Sonnet을 권장하지만, 이는 제공된 문서의 추천이지 현재 공급자 가용성이나 성능 순위를 검증한 결과는 아니다. 코드에서 확인되는 더 중요한 설계는 `aider/coders/base_prompts.py::CoderPrompts`가 편집 대상 파일의 현재 본문을 우선하고, 저장소 요약과 읽기 전용 자료는 참고로 취급하도록 지시한다는 점이다. 이 지시는 파일 쓰기 권한 검사를 대신하지 않는다. 초기 도입에서는 작은 변경을 맡겨 파일 수정과 커밋 결과를 각각 검토하는 것이 좋다.

# 채팅 답변을 실제 저장소 변경으로 옮기는 과정의 마찰을 줄인다

## 복사·붙여넣기에서 작업 트리 편집으로
일반적인 모델 채팅에서는 개발자가 관련 파일을 골라 복사하고, 모델이 반환한 수정안을 다시 편집기에 옮긴 뒤, 변경을 Git으로 관리해야 한다. Aider는 이 흐름을 로컬 저장소를 대상으로 하는 터미널 세션에 묶는다. README가 제시하는 사용 사례는 기능이나 테스트 추가, 오류 메시지를 바탕으로 한 수정, 코드 정리, 문서 갱신이다. 핵심은 답변의 형태로 예제 코드를 받는 데 그치지 않고, 사용자가 검토할 수 있는 작업 트리 변경을 만드는 것이다.

### 파일의 최신 버전과 편집 범위
사용자가 편집기에서 파일을 바꾸면 이전 대화에 담긴 코드와 현재 본문이 달라질 수 있다. `aider/coders/base_prompts.py` 20–45행의 `CoderPrompts`는 채팅에 추가된 파일의 현재 내용을 기준으로 삼고, 이전 메시지에는 낡은 버전이 들어 있을 수 있다고 모델에 알린다. 파일이 추가되지 않은 상태에서 저장소 맵만 보이는 경우에는 기존 코드를 곧바로 수정하려 하지 말고 필요한 파일을 사용자에게 요청하도록 지시한다. 이러한 문구는 모델이 잘못된 스냅샷을 기준으로 답하는 문제를 줄이기 위한 정책이며, 실행 시 강제되는 권한 경계와는 구별된다.

### 탐색 범위와 변경 범위는 다르다
규모가 큰 저장소에서는 넓은 탐색 맥락이 필요하지만, 그 맥락에 등장하는 파일을 모두 수정 대상으로 볼 필요는 없다. README의 저장소 맵과 `CoderPrompts`의 읽기 전용·편집 가능 자료 구분은 이 차이를 반영한다. 예를 들어 여러 모듈이 공유하는 함수의 동작을 고칠 때, 호출부를 참고해 영향을 파악하되 첫 변경은 구현 파일과 테스트로 제한할 수 있다. 제공된 자료는 이러한 컨텍스트의 역할을 확인하지만 맵의 구체적인 생성 알고리즘이나 채팅별 포함량까지 입증하지는 않는다.

### 변경을 검토 가능한 단위로 남기기
`aider/repo.py::GitRepo.commit`은 유효한 diff가 없으면 종료하고, 변경이 있으면 명시적 메시지 또는 `get_commit_message(diffs, context)`로 얻은 메시지를 사용한다. 사용자는 `aider/commands.py::Commands.cmd_commit`을 통해 대화 밖에서 만든 수정도 커밋할 수 있다. 따라서 모델의 수정안과 Git 기록을 한 작업 흐름에서 다룰 수 있지만, 커밋 성공은 수정안의 정확성을 뜻하지 않는다. 변경 범위, 테스트 결과, 메시지의 적절성은 별도로 확인해야 한다.

# 코드 편집부터 변경 기록과 문서 검색까지 다섯 가지 기능

[확인 불가] 다음 다섯 기능의 공개 동작과 주요 구현 경계는 확인되지만, 저장소 맵 생성기와 구체 편집기의 파일 쓰기 본문은 제공된 범위에 없다.

1. **파일 단위·다중 파일 편집.** README에 따라 `aider <file1> <file2> ...`로 작업 파일을 지정할 수 있다. `aider/coders/base_coder.py::Coder.apply_updates`는 `get_edits()` 결과를 `prepare_to_edit(edits)`에 넘긴 뒤 `apply_edits(edits)`를 호출한다. 구현 코드와 테스트를 함께 바꾸는 작업이 대표 사례다. 다만 관찰된 공통 메서드는 위임 경계를 보여 줄 뿐, 서브클래스가 실제 파일을 여는 방식까지 보여 주지는 않는다.

2. **저장소 맥락을 참고하면서 편집 파일은 구분.** README는 저장소 맵을 기능으로 설명한다. `aider/coders/base_prompts.py::CoderPrompts`는 직접 추가한 파일의 현재 본문을 우선하고 읽기 전용 파일과 요약을 변경하지 말라고 지시한다. 예를 들어 새 기능의 위치를 먼저 좁힌 뒤 선택한 구현·테스트 파일만 편집 대상으로 지정할 때 유용하다. 확인된 구현은 프롬프트 정책이지 맵 생성기나 쓰기 권한 검사는 아니다.

3. **Git 커밋과 메시지 생성.** `aider/repo.py::GitRepo.commit`은 diff를 확인하고, 메시지가 없으면 `get_commit_message`에 diff와 선택적 컨텍스트를 넘긴다. `aider/coders/base_coder.py::Coder.auto_commit`은 저장소와 자동 커밋 설정이 있고 dry run이 아닐 때 편집 파일 집합을 넘긴다. 대화 밖에서 수정한 변경은 `aider/commands.py::Commands.cmd_commit`의 `/commit` 경로로 기록할 수 있다.

4. **URL 콘텐츠를 대화 자료로 변환.** `aider/commands.py::Commands.cmd_web`은 URL이 비어 있으면 오류를 내고, 처음 사용할 때 Playwright 초기화를 시도한다. 가용 여부와 `verify_ssl`을 `Scraper`에 전달하고 URL과 스크래핑 결과를 합친 문자열을 반환한다. 공개 API 문서를 참고해 코드를 바꿀 때 쓸 수 있다. 가져온 내용은 외부 자료이므로 프로젝트의 요구사항이나 신뢰할 수 있는 지시와 동일하게 취급하지 않는 것이 좋다.

5. **도움말 문서의 의미 기반 검색.** `aider/help.py::Help`는 `BAAI/bge-small-en-v1.5` 임베딩과 LlamaIndex 검색기로 관련 문서를 최대 20개 찾아 `<doc>` 블록으로 구성한다. URL이 있는 결과에는 출처를 붙일 수 있다. `get_index()`는 버전별 로컬 캐시가 있으면 재사용하고, 없으면 패키지 마크다운으로 인덱스를 만든다. 도구 자체의 설정이나 사용법을 찾는 경로로, 사용자 저장소의 소스 맵과는 입력 데이터와 목적이 다르다.

# 콘솔 진입점, 편집 처리, 커밋 호출의 확인된 순서

[확인 불가] `main` 전체와 구체 편집기의 파일 쓰기 본문이 없어 시작부터 종료까지의 단일 호출 사슬은 확정할 수 없다. **설치와 시작:** README의 실제 설치 명령은 `python -m pip install aider-chat`이다. 설치 결과는 Python 패키지와 `aider` 콘솔 실행점이다. 소스 빌드에 쓰이는 `pyproject.toml` 64–69행은 `setuptools.build_meta`를 지정하고, `setuptools_scm`은 `aider/__version__.py`를 기록한다. 별도 릴리스 빌드 명령, 게시 산출물 이름, README 설치 시 다운로드와 소스 빌드 중 어느 쪽이 일어났는지는 확인되지 않았다. 설치 후 `aider`가 실행하는 대상은 `aider/main.py::main`이다.

**초기화 헬퍼:** `aider/main.py:27`의 `get_git_root()`는 `git.Repo(search_parent_directories=True)`를 호출해 상위 디렉터리까지 탐색하고, `repo.working_tree_dir` 또는 `None`을 반환한다. `setup_git(git_root, io)`는 루트가 있으면 `git.Repo(git_root)`를 열고, 루트가 없으면 홈 디렉터리 여부를 검사한 뒤 사용자 동의가 있을 때 `make_new_repo(git_root, io)`를 호출한다. 새 저장소는 `git.Repo.init(git_root)`로 초기화되고 `check_gitignore(git_root, io, False)`가 이어진다. 이 헬퍼들의 내부 순서는 확인됐으나 `main`에서 호출하는 위치는 미확인이다.

**응답에서 편집으로:** `aider/coders/base_coder.py:1177–1179`의 상위 메서드는 `edited = self.apply_updates()` 후 `self.update_cur_messages()`를 호출한다. 별도로 `aider/main.py:632–634`는 `coder.partial_response_content = content`로 값을 저장하고 `coder.apply_updates()`를 호출한 뒤 반환한다. 두 호출 모두 명시 인자 없이 같은 편집 진입점으로 들어가며, 후자의 응답 전달 수단은 `coder` 객체의 상태다. `Coder.apply_updates`는 같은 `self`에서 `self.get_edits()` → `self.prepare_to_edit(edits)` → `set(edit[0] for edit in edits)` → `self.apply_edits(edits)` 순서로 진행한다. 기본 구현은 빈 편집 또는 무동작이므로 실제 파싱과 쓰기는 선택된 구현을 확인해야 한다.

**편집 분기와 자동 커밋:** `apply_updates`는 `ValueError`에서 형식 오류 횟수를 늘리고 `reflected_message`를 설정한다. Git 오류는 보고하고 반환하며, 기타 예외는 traceback을 출력하고 `reflected_message`를 저장한다. 이때 반환하는 `edited`는 적용 호출 전에 계산되므로 실패 분기에서는 실제 쓰기 완료의 증거가 아니다. 정상 경로는 dry run 여부에 따라 출력 문구를 달리한다. 별도 메서드 `Coder.auto_commit`은 저장소·설정·dry run을 검사한 뒤 `self.repo.commit(fnames=edited, context=context, aider_edits=True)`를 호출한다. 다만 1177행 호출부에서 이 메서드로 이어지는 순서는 제공된 코드로 확정할 수 없다.

**수동 커밋:** `aider/commands.py::Commands.run` → `Commands.do_run` → `Commands.cmd_commit` 순으로 `/commit`과 선택적 메시지가 전달된다. `cmd_commit`은 `self.coder.repo`가 없거나 깨끗하면 `GitRepo.commit`을 호출하지 않는다. `aider/repo.py::GitRepo.commit`은 변경과 diff를 확인하고 메시지가 없을 때 자신의 `self.get_commit_message(diffs, context)`를 호출한다. 같은 파일의 `get_commit_message`는 시스템 메시지와 diff 기반 사용자 메시지를 만들어 입력 한도를 넘는 모델을 건너뛴다. `aider/sendchat.py::simple_send_with_retries`는 모델 이름과 메시지로 `send_completion(**kwargs)`을 호출하며 `functions=None`, `stream=False`를 넘겨 첫 선택지의 본문을 읽는다. 생성 응답이 없으면 대체 메시지를 사용한다. 커밋 성공 시 짧은 해시와 메시지를 반환하며, Git 커밋 실패는 보고하고 `finally`에서 변경한 작성자·커미터 환경 변수를 복원한다.

### 소스에서 따라갈 위치

**`get_git_root` 정의 부근의 호출** (`aider/main.py:27`)
- `aider/main.py:30` · `repo = git.Repo(search_parent_directories=True)`
**`apply_updates` 정의 부근의 호출** (`aider/coders/base_coder.py:1778`)
- `aider/coders/base_coder.py:1779` · `edited = set()`
- `aider/coders/base_coder.py:1781` · `edits = self.get_edits()`
- `aider/coders/base_coder.py:1782` · `edits = self.prepare_to_edit(edits)`
- `aider/coders/base_coder.py:1783` · `edited = set(edit[0] for edit in edits)`
- `aider/coders/base_coder.py:1784` · `self.apply_edits(edits)`
- `aider/coders/base_coder.py:1790` · `self.io.tool_error("The LLM did not conform to the edit format.")`
- `aider/coders/base_coder.py:1791` · `self.io.tool_error(urls.edit_errors)`
- `aider/coders/base_coder.py:1792` · `self.io.tool_error()`
- `aider/coders/base_coder.py:1793` · `self.io.tool_error(str(err), strip=False)`
- `aider/coders/base_coder.py:1795` · `self.reflected_message = str(err)`
**실행 설정이 가리키는 모듈**
- `pyproject.toml:30`  · `aider = "aider.main:main"` → `aider/main.py`

```mermaid
flowchart TD
    A["Package configuration"] --> B["Build backend"]
    A --> C["CLI entry point"]
    C --> D["Discover the local Git repository"]
    D --> E["Chat with the LLM using selected files and the repository map"]
    E --> F["Pass the model response to the editing layer"]
    F -.->|"Exact call sequence not established"| G["Write changes to local files"]
    G --> H["Generate a commit message"]
    H --> I{"Does the Git commit succeed?"}
    I -->|"Yes"| J["Record changes in Git history"]
    I -->|"No"| K["Clean up after the failed commit"]
```

# 편집 전략과 세션 상태를 중심으로 연결된 Python 모듈

## 조립 계층과 편집 계층
`pyproject.toml`은 외부 명령 `aider`를 `aider/main.py::main`에 연결한다. 같은 모듈에 Git 루트 탐색, 설정 파일 후보 생성, 선택적 GUI 기동 헬퍼가 있다. 편집 전략은 `aider/coders/base_coder.py::Coder.create`에서 선택한다. 이 팩터리는 `aider.coders.__all__`을 조회하여 `edit_format`이 일치하는 클래스를 생성하고, 등록된 형식이 없으면 `ValueError`를 발생시킨다. `Coder.apply_updates`는 공통 처리 순서를 유지하면서 `get_edits`와 `apply_edits`를 선택된 구현에 위임한다.

### 터미널 입출력과 명령
`aider/io.py::InputOutput`은 입출력 및 입력·채팅·LLM 기록 경로를 구분한다. 같은 파일의 `AutoCompleter`는 `Commands`가 노출하는 명령 및 인자 후보에 파일명과 Pygments 추출 식별자를 더한다. `aider/commands.py::Commands`는 명령을 찾아 실행하며, `cmd_model`은 모델을 생성하고 검사한 뒤 `SwitchCoder(main_model=model)`을 발생시킨다. `cmd_chat_mode`도 등록 형식을 검증한 뒤 같은 방식으로 변경을 요청한다. 예외를 받아 세션을 교체하는 상위 루프는 제공된 범위에서 확인되지 않았다.

### 모델과 저장소 어댑터
`aider/models.py::Model`은 모델별 입력 한도, 편집 형식, 환경 검사 결과와 경량 모델 설정을 다룬다. `aider/llm.py::LazyLiteLLM`은 공급자 연동에 쓰이는 LiteLLM을 첫 속성 접근에서 로드한다. `aider/sendchat.py`는 완료 요청의 인자와 응답 처리를 별도로 두며, 확인된 커밋 메시지 경로에서는 `GitRepo.get_commit_message`가 이 계층을 사용한다. `aider/repo.py::GitRepo`는 GitPython 객체를 감싸 diff, 스테이징, 커밋을 다룬다. 명령 모듈과 자동 커밋 헬퍼는 모두 저장소 작업을 이 객체에 위임한다.

### 보조 컨텍스트와 세션 상태
`aider/help.py`는 패키지 문서를 색인하고 질문과 관련된 문서 블록을 만든다. 웹 자료는 `Commands.cmd_web`이 `Scraper`를 통해 가져오므로 도움말 검색과는 별도 경로다. `Coder.create`로 기존 세션을 교체할 때 편집·읽기 전용 파일 목록, 이전·현재 메시지, 커밋 해시 집합, 누적 비용이 이관된다. 형식이 바뀌면 조건에 따라 완료 메시지를 요약한다. `aider/utils.py::split_chat_history_markdown`이 다루는 디스크 기록, `Help`의 버전별 인덱스 캐시, `Coder`가 이관하는 인메모리 상태는 저장 대상과 수명 주기가 서로 다르다.

```mermaid
flowchart LR
    User[Developer] <--> IO[Terminal I/O]
    IO <--> Coder[Coder Session]
    IO --> Commands[Command Handler]
    Commands -->|Requests model or mode switch| Coder
    Coder <-->|Sends context and receives responses| Model[Language Model]
    Coder -->|Delegates response handling| Strategy[Edit Format Subclasses]
    Strategy -->|Applies file edits| Repo[Local Git Repository]
    Repo --> Map[Repository Map]
    Map -->|Supplies codebase context| Coder
```

# 프롬프트 컨텍스트 분리, 전략 팩터리, 검색과 모델 라우팅

[확인 불가] 일반 채팅의 메시지 조립·스트리밍·재시도와 `reflected_message`가 후속 요청에 반영되는 흐름은 전체가 확인되지 않았다. 관찰된 구조는 모델이 편집안을 생성하고 호스트가 이를 처리하는 코드 편집 세션이다. 별도의 계획 에이전트, 다중 에이전트 협업, 모든 기능을 하나로 묶는 자율 실행 루프가 있다고 볼 근거는 없다.

### 컨텍스트를 나누고 처리 전략을 교체한다
`aider/coders/base_prompts.py::CoderPrompts`는 편집 가능한 파일의 현재 본문과 참고용 자료를 구분하도록 모델에 지시한다. `aider/coders/base_coder.py::Coder.create`는 `edit_format`에 맞는 클래스를 고르는 팩터리이며, `apply_updates`가 호출하는 파서와 적용 메서드는 고른 구현이 제공한다. 형식 변경 시 이전 완료 메시지를 `summarizer.summarize_all`로 요약할 수 있고, 편집 대상과 비용 등은 넘겨준다. 이는 처리 전략을 바꾸면서 세션 연속성을 유지하는 설계로 볼 수 있다.

### 모델별 예산과 작업별 모델 후보
`aider/models.py::Model.__init__`은 최대 입력 토큰이 32K 미만이면 채팅 히스토리 예산을 1024로, 그 이상이면 2048로 설정한다. `configure_model_settings`는 이름이 정확히 일치하는 설정을 우선하며, 이후 이름 기반 규칙으로 `diff`나 `udiff` 등을 고른다. `get_weak_model`은 별도 이름이 없거나 주 모델과 같으면 자기 자신을 사용하고, 다른 이름이면 `weak_model=False`로 생성해 연쇄 구성을 막는다. `commit_message_models`는 경량 모델을 주 모델 앞에 둔다. 이는 목적별 모델 선택이지 모델 간 협업을 의미하지 않는다.

### 검색 보강과 도구 호출을 구분한다
`aider/help.py::Help`는 임베딩으로 관련 문서를 찾고 결과를 `<doc>` 블록으로 전달할 컨텍스트를 만든다. 확인된 검색 보강은 도움말 문서 범위에 적용된다. 한편 `/web`과 `/commit`은 `aider/commands.py::Commands`에서 처리하는 터미널 명령이다. 커밋 메시지 경로에서 `aider/sendchat.py::simple_send_with_retries`가 `functions=None`과 `stream=False`를 넘긴다는 사실은 그 호출이 비스트리밍 텍스트 생성임을 보여 준다. 이 호출의 인자를 일반 대화 전체에 확대 적용하거나 CLI 명령을 곧바로 모델의 함수 호출 기능으로 해석해서는 안 된다.

# 제품 계약부터 편집·커밋 구현까지 우선 읽을 여섯 파일

1. **`README.md` — 사용자 관점의 동작 계약.** `Getting started`에서 Python 설치와 공급자 키 예시를, `Features`에서 편집 파일 지정, 자동 커밋, 저장소 맵과 외부 입력 기능을 확인할 수 있다. 설치·모델·Git 문서로 이어지는 링크는 실사용 조사에 적합하다. 기능의 공개 설명을 내부 구현까지 증명하는 자료로 사용하지는 않는다.

2. **`pyproject.toml` — 빌드와 공개 진입점.** 6–39행의 프로젝트 설정에는 배포명과 Python 요구 범위, 콘솔 엔트리, 기본 및 선택 의존성 선언이 있다. 64–69행은 `setuptools.build_meta`와 `aider/__version__.py` 생성 설정을 보여 준다. 패키지 데이터 선언도 확인할 수 있어, 배포판에 도움말용 마크다운을 제공하는 구조를 조사할 때 출발점이 된다.

3. **`aider/main.py` — 실행 초기화 후보와 특수 경로.** 27행의 `get_git_root`부터 저장소 탐색·초기화 헬퍼가 이어진다. 136–175행 부근에는 Streamlit 설치 확인과 GUI 기동 코드가 있고, 211–230행 부근에는 설정 파일 탐색 후보를 만드는 코드가 있다. 632–634행은 응답을 `coder.partial_response_content`에 저장한 뒤 편집을 적용하고 반환하는 별도 분기를 보여 준다.

4. **`aider/coders/base_coder.py` — 세션 팩터리와 편집 경계.** 99–164행의 `Coder.create`에서 편집 형식 선택과 세션 이관을 확인할 수 있다. 1177–1179행은 편집 결과 저장과 메시지 갱신 순서를 보여 준다. 1778행의 `apply_updates`부터는 파싱·준비·적용과 예외 처리를, 뒤의 `auto_commit`에서는 저장소로 보내는 인자와 성공 시 기록하는 상태를 볼 수 있다.

5. **`aider/commands.py` — 터미널 명령을 동작으로 연결.** 60–117행의 모델·모드 교체, 135–158행의 URL 처리, 172–217행의 명령 발견과 디스패치, 222–234행의 커밋 진입부를 순서대로 보면 입력이 어떻게 전달되는지 파악할 수 있다. `cmd_` 규칙으로 노출되는 메서드와 `SwitchCoder`처럼 상위 제어 흐름에 변경을 요청하는 동작을 구별해 읽는다.

6. **`aider/repo.py` — 변경 기록과 모델 호출 사이의 경계.** 94–162행의 `GitRepo.commit`은 diff 확인, 메시지 결정, 스테이징, 커밋과 환경 정리를 담당한다. 170–205행의 `GitRepo.get_commit_message`는 선택적 컨텍스트와 diff로 메시지를 만들고 모델의 입력 한도를 고려한다. 명시적 메시지를 넘긴 경우와 모델 생성이 필요한 경우를 비교하면 코드가 모델 요청을 만드는 조건을 알 수 있다.

# Python 패키지 설치, 공급자 설정, Git 작업 디렉터리 실행

## 기존 저장소에서 시작
제공된 `pyproject.toml`의 Python 요구 조건은 `>=3.9,<3.13`이다. 다음은 README의 Anthropic 사용 예시다. Git 작업 디렉터리로 이동하고, 실제 키는 예시 문자열 대신 현재 셸의 환경에 설정한다. OpenAI를 쓸 때는 README에 따라 `export OPENAI_API_KEY=your-key-goes-here`를 설정하고 `aider`를 실행한다. `aider/models.py::Model.fast_validate_environment`는 이러한 공급자 키를 우선 검사하지만, 키가 설정돼 있다는 사실만으로 API 요청까지 성공한다고 볼 수는 없다.

```sh
python -m pip install aider-chat
cd /to/your/git/repo
export ANTHROPIC_API_KEY=your-key-goes-here
aider
```

### 파일 지정과 Git 상태
첫 요청은 `aider <file1> <file2> ...`의 자리표시자를 실제 경로로 바꿔 편집 파일을 명시하는 것이 좋다. 기능 추가나 리팩터링을 요청한 뒤 `git status`, `git diff`, `git log -1 --oneline`으로 작업 트리와 최근 기록을 구분해 확인한다. 커밋이 이미 만들어졌다면 작업 트리 diff만으로는 변경 내용을 볼 수 없으므로 최근 커밋도 확인한다. `aider/main.py::setup_git`에는 저장소가 없을 때 생성 여부를 묻고, Git 작성자 이름과 이메일이 없으면 예시 값을 설정하는 코드가 있다. 실제 작업에 앞서 프로젝트에 적합한 작성자 정보인지 확인한다.

### 설정 파일과 선택 기능
`aider/main.py::generate_search_path_list`가 모으는 후보 순서는 홈, Git 루트, 현재 디렉터리, 명시적 CLI 파일이다. 경로를 정규화하고 중복의 마지막 위치를 보존하지만, 이 순서만으로 실제 설정값 병합 우선순위를 단정할 수는 없다. 브라우저 추가 의존성은 `python -m pip install 'aider-chat[browser]'`로 설치할 수 있다. `launch_gui`는 Streamlit의 실행 대상에 `gui.__file__`을 지정하고 원래 인자를 `--` 뒤에 전달한다. 해당 모드를 선택하는 CLI 플래그는 제공된 코드 조각에 없으므로 사용 문서에서 확인한다.

### 린트 예시와 확인되지 않은 배포 방식
`aider/main.py::parse_lint_cmds`의 파서 예시는 `--lint-cmd "python: flake8 --select=E9"`이다. 언어 키로 명령을 저장하고 명령 본문이 비면 오류를 보고한다. 이 예시를 실제로 사용하려면 작업 환경에서 `flake8`을 실행할 수 있어야 하며, 파서 증거만으로 린트의 전체 실행 타이밍까지 확인되지는 않는다. 매니페스트에 `dev`, `help`, `browser`, `playwright` extras가 선언되어 있다. Docker 이미지 빌드·게시 절차와 태그는 검증되지 않았으므로 이 보고서에서 재현 가능한 명령으로 제시하지 않는다.

# 작은 Git 변경부터 도입하고 필요한 경계만 확장하기

[확인 불가] 외부 프로젝트에서 Aider 내부 Python 클래스를 호출하는 방식이 안정적인 공개 API로 지원되는지와, 확장 구현을 검증하는 개별 테스트는 확인되지 않았다. 아래는 확인된 CLI와 내부 경계를 바탕으로 한 적용 권고이며, 별도 서비스나 플러그인 런타임이 제공된다는 뜻은 아니다.

### 기존 저장소에 도입하기
처음에는 검토하기 쉬운 브랜치에서 관련 소스와 테스트를 `aider`의 파일 인자로 명시하고, 성공 조건이 분명한 작은 변경을 요청한다. 이 방식은 `aider/coders/base_prompts.py::CoderPrompts`의 현재 파일 우선 정책과 잘 맞는다. 세션 전후 Git 상태를 비교해 사용자가 기존에 수정한 파일과 도구가 새로 바꾼 파일을 구분한다. 커밋 메시지를 생성할 때 diff와 선택적 컨텍스트가 모델 입력이 되므로, 비공개 저장소에서는 공급자에 전달할 수 있는 데이터 범위를 먼저 결정해야 한다.

### 팀의 검증 규칙에 맞추기
팀 공통 린터가 있다면 `aider/main.py::parse_lint_cmds`가 받는 `언어: 명령` 형태로 기존 명령을 연결하는 방안을 검토할 수 있다. 다만 `aider/repo.py::GitRepo.commit`에는 `--no-verify`가 포함되므로, Git 훅에서만 검사하던 규칙은 이 커밋 경로에서 실행된다고 가정하면 안 된다. 중요한 검증은 별도 테스트 명령이나 CI 단계에서도 실행하고, 자동 생성된 커밋을 병합 승인과 동일하게 취급하지 않는 것이 좋다.

### 자체 도구를 확장할 때 가져올 설계
터미널 명령을 추가하는 변경과 모델 출력 형식을 추가하는 변경을 분리한다. 전자는 `aider/commands.py::Commands.get_commands`가 `cmd_` 접두사를 발견하고 밑줄을 하이픈으로 바꾸는 규칙을 참고한다. 후자는 고유한 `edit_format`의 클래스를 `aider.coders.__all__`에 등록하고 `Coder.create`가 고르는 전략 패턴을 참고한다. Aider를 포크해 확장한다면 정상 응답뿐 아니라 미등록 형식, 파서 오류, 기존 세션의 파일과 메시지 이관, 커밋 전후 결과를 각각 테스트 항목으로 두는 편이 좋다. 이 항목들은 권고이며 기존 테스트가 이미 보장한다고 확인된 사항은 아니다.

# 프롬프트 정책, 실제 파일 변경, Git 검증을 서로 구분해야 한다

[확인 불가] 저장소 탐색과 실행 검증 없이 README, 검증된 소스 발췌, 설정 증거를 분석했다. 전체 `main` 본문, 구체 편집기의 쓰기 구현, 공급자 요청의 재시도 조건, 자동 커밋의 상위 호출 순서는 추가로 확인해야 한다. 아래 주의사항은 관찰된 코드와 그 코드만으로 보장할 수 없는 속성을 구분한다.

### 편집 범위와 반환값
`aider/coders/base_prompts.py::CoderPrompts`가 읽기 전용 파일과 저장소 요약을 편집하지 않도록 지시해도 그 문구 자체가 파일 접근 통제는 아니다. 실제 범위는 `aider/coders/base_coder.py::Coder.apply_updates`가 호출하는 `prepare_to_edit`과 구체 `apply_edits`를 읽어 검증해야 한다. 또한 `edited` 집합을 적용 전에 만들므로 예외 시 반환되는 집합은 파일 쓰기의 성공 목록이 아닐 수 있다. dry run 안내 출력만으로 모든 구체 편집기가 디스크에 쓰지 않는다고 단정할 수 없다.

### Git과 외부 데이터 흐름
`aider/repo.py::GitRepo.commit`은 지정 경로를 스테이징하며, 경로 목록이 없으면 `-a`를 사용한다. 커밋에는 `--no-verify`가 들어가므로 로컬 Git 훅이 필수인 운영 정책에는 별도 검증이 필요하다. 모델로 메시지를 생성하는 분기의 입력에는 diff와 선택적 컨텍스트가 포함된다. `aider/io.py::InputOutput`은 입력·채팅·LLM 기록 경로를 구분하지만, 제공 범위에서는 각 경로의 세부 저장 내용이나 보존 주기를 확인하지 못했다. 키와 민감 정보는 코드, 사용자 메시지, 기록 파일에 섞이지 않도록 관리한다.

### 문서와 테스트 증거의 수준
`pytest.ini`에서 기본 수집 범위를 확인했지만 실제 테스트 본문, 통과 여부, 커버리지는 확인하지 않았다. README의 SWE Bench 소개도 보고된 성능 설명이지 이번 분석에서 재현한 실험이 아니다. `aider/sendchat.py::simple_send_with_retries`의 명칭은 재시도 횟수나 대기 정책의 근거가 되지 않으며, Docker와 릴리스 배포 역시 재현하지 않았다. 프로덕션 도입 판단에는 대상 버전을 고정한 설치 검증과 작은 저장소에서의 편집·커밋 점검을 별도로 수행하는 것이 좋다.

# 진입점에서 쓰기까지 연결하고 테스트로 호출 계약을 검증하는 순서

[확인 불가] 아래는 제공된 근거에서 끊긴 호출 경계를 메우기 위한 후속 조사 계획이다. 이미 확인된 파일과 메서드를 출발점으로 삼되, 제시한 검증을 수행했거나 결과가 보장된다는 뜻은 아니다.

1. **시작과 종료의 호출자를 찾는다.** `pyproject.toml`에서 `aider = "aider.main:main"`을 확인한 뒤 `aider/main.py::main` 전체를 읽는다. `get_git_root`, `generate_search_path_list`, `setup_git`의 호출 위치와 실제 전달값부터 기록한다. 이어 `Coder.create`의 첫 생성 인자, 단일 메시지 모드와 대화 모드의 분기, `SwitchCoder`를 받는 위치, 종료·반환 경로를 연결한다. 설정 파일의 실제 병합은 후보 생성이 아니라 파서 구성부에서 검증한다.

2. **응답 형식별 편집 경계를 연결한다.** `aider/coders/base_coder.py:1177`을 포함하는 메서드와 그 호출자를 찾는다. `aider/main.py:632–634`의 별도 분기에서 사용되는 `content`의 생성 지점도 추적한다. `Coder.create`의 `edit_format`별 선택 결과를 기준으로 구체 `get_edits`와 `apply_edits`를 읽고, `prepare_to_edit`이 경로를 검증하는 위치와 dry run 검사가 쓰기 호출보다 앞에 있는지 기록한다. 실패 시 `edited`와 `reflected_message`가 뒤에서 어떻게 해석되는지도 확인한다.

3. **모델 요청과 Git 호출을 독립적으로 검증한다.** `aider/sendchat.py::send_completion` 본문을 확인해 공급자 호출 지점, 전달 인자, 스트리밍 분기, 재시도 정책을 찾는다. `aider/repo.py::GitRepo.get_commit_message`에서는 토큰 한도 초과와 무응답 시 모델 후보가 어떻게 넘어가는지 읽는다. 명시적 커밋 메시지와 생성 메시지의 두 경로를 분리하고, `Coder.auto_commit`의 실제 호출 위치와 커밋 오류 후 환경 복원까지 비교한다.

4. **소스 확인 후 관찰 가능한 결과로 비교한다.** `pytest.ini`가 지정한 `tests/basic`, `tests/help`, `tests/browser`, `tests/scrape`에서 관련 단언을 먼저 찾고, 테스트 환경을 구성한 뒤 결과를 기록한다. 임시 Git 저장소와 비민감한 자료를 사용해 정상 편집, 형식 오류, dry run, 깨끗한 저장소, 수동·자동 커밋을 서로 분리한다. 각 사례에서 터미널 출력만 보지 말고 실제 파일 내용, 작업 트리 diff, 커밋 유무를 함께 확인하면 소스에서 읽은 호출 계약과 관찰한 결과를 구분할 수 있다.
