# Aider: 로컬 Git 저장소에서 파일을 직접 편집하는 터미널 페어 프로그래머

## 프로젝트 개요
Aider는 터미널에서 자연어로 변경을 요청하면 LLM의 제안을 해석해 로컬 파일에 반영하는 페어 프로그래밍 도구다. 배포 패키지 이름은 `aider-chat`, 설치 후 실행 명령은 `aider`다. README는 새 프로젝트와 기존 Git 저장소 모두를 사용 대상으로 제시하며, 기능 추가, 테스트 작성, 리팩터링, 문서 수정을 대표 작업으로 든다. 답변에서 코드를 복사해 붙이는 대신, 도구가 변경을 적용하고 개발자가 실제 diff를 검토하는 방식이다.

### 추천 독자
가장 직접적인 독자는 터미널과 Git으로 작업하면서 변경 대상 파일과 검토 범위를 직접 관리하고 싶은 개발자다. 예를 들어 구현 파일과 테스트 파일을 함께 지정해 인터페이스를 변경하거나, 코드와 문서의 설명을 한 번에 고칠 수 있다. 도구를 설계하는 엔지니어라면 `aider/coders/base_coder.py`의 `get_chat_files_messages`와 `get_repo_messages`를 먼저 볼 만하다. 두 메서드는 편집 대상의 전체 내용과 저장소 탐색을 위한 읽기 전용 요약을 별도 문맥으로 다룬다.

### 핵심 기술과 구조
Python CLI를 중심으로 Git과 LLM 공급자를 연결한다. `pyproject.toml`은 콘솔 진입점을 `aider.main:main`으로 선언하고, `aider/coders/base_coder.py:98`의 `Coder.create`는 모델 또는 세션에 지정된 `edit_format`에 맞는 구현을 선택한다. `aider/coders/editblock_coder.py`는 `SEARCH/REPLACE` 편집을 해석하고, `aider/io.py`는 파일 입출력 경계를, `aider/repo.py`는 Git 기록을 담당한다. `aider/llm.py`는 LiteLLM을 지연 로드한다. GPT-4o와 Claude 3.5 Sonnet은 제공된 README의 권장 예시이며, 현재의 모델 순위를 뜻하지 않는다.

### 도입 판단
확인된 장점은 대화, 파일 편집, 변경 기록을 한 작업 흐름에 묶는다는 점이다. 편집 후 코드에는 변경 파일이 있을 때 자동 커밋을 요청하고 설정에 따라 린트·테스트를 확인하는 분기가 있다. 다만 그 분기가 모든 환경에서 성공한다는 뜻은 아니며, 자동 커밋 역시 변경의 정확성을 보증하지 않는다. 첫 사용에서는 작은 브랜치에 파일 두세 개를 지정하고, 모델 답변보다 실제 diff와 테스트 결과를 기준으로 채택 여부를 판단하는 편이 적절하다.

# 자연어 변경 요청을 저장소 문맥과 검토 가능한 파일 수정으로 연결

## 코드 제안과 실제 수정 사이의 간극
일반적인 LLM 대화에서 개발자는 코드와 오류를 직접 옮겨 주고, 답변에서 필요한 조각을 찾아 로컬 작업 트리에 적용해야 한다. 여러 파일이 얽힌 변경이라면 각 조각이 서로 맞는지 확인하는 일도 사용자에게 남는다. Aider는 사용자가 파일과 작업 의도를 지정하면 모델 응답을 파일 편집으로 변환한다. `aider/coders/editblock_coder.py:21`의 `EditBlockCoder.get_edits`와 같은 파일 38행부터의 `apply_edits`가 제안과 실제 수정 사이를 연결하는 구현 사례다.

### 코드베이스 전체를 보되 편집 범위를 구분하는 문제
모델에 일부 파일만 주면 호출 관계나 주변 식별자가 빠질 수 있지만, 모든 파일의 전문을 편집 대상으로 취급할 필요는 없다. `aider/coders/base_coder.py:625`의 `get_repo_messages`와 652행 이후의 `get_chat_files_messages`는 저장소 요약과 편집 대상 전체 내용을 분리한다. `get_repo_map`은 사용자 메시지에서 얻은 파일명과 식별자를 힌트로 쓰고, 결과가 없으면 저장소 범위를 넓힌 뒤 마지막에는 힌트를 제거한다. 저장소 맵에 이름이 나타난다는 사실 자체는 해당 경로에 편집 권한을 부여한다는 뜻이 아니다.

### 모델의 의도를 로컬 파일에 맞추는 문제
문법상 그럴듯한 답변도 현재 파일과 기준 텍스트가 맞지 않으면 그대로 적용할 수 없다. `EditBlockCoder.apply_edits`는 경로를 해석해 현재 내용을 읽고 검색 블록에 대응하는 치환 결과를 구한다. 지정 파일에서 결과를 얻지 못한 경우에는 다른 대화 파일도 대조한다. 공통 계층인 `Coder.apply_updates`는 파싱과 편집 준비, 적용 오류를 다루며, 형식 오류로 처리된 `ValueError`는 후속 요청에 쓸 `reflected_message`가 될 수 있다. 따라서 실패를 단순히 화면에 표시하는 것과 수정 요청으로 다시 전달하는 것이 구분된다.

### 변경을 검토하고 기록하는 문제
편집을 자동화하면 누가 어떤 요청으로 무엇을 바꿨는지 확인할 수 있어야 한다. README가 설명하는 자동 Git 커밋은 변경을 이력에서 검토할 수 있게 하는 기능이며, `aider/coders/base_coder.py:1156` 이후 후처리에는 자동 커밋 및 조건부 린트·테스트가 포함된다. `aider/repo.py`의 `GitRepo.commit`은 실제 Git 기록을 맡는다. 핵심은 파일 변경의 적용과 검증 기회를 연결하는 것이지, 모델의 제안이나 커밋 메시지를 사람의 리뷰 대신 사용하는 것이 아니다.

# 다중 파일 편집부터 저장소 탐색과 변경 검증까지 다섯 가지 기능

### 1. 자연어 기반 다중 파일 편집
README의 `aider <file1> <file2> ...`는 관련 파일을 함께 지정하는 방식이다. 구현과 테스트를 함께 바꾸는 요청에서 `aider/coders/editblock_coder.py:21`의 `EditBlockCoder.get_edits`는 응답에서 `SEARCH/REPLACE` 편집과 셸 명령 항목을 분리한다. `apply_edits`는 각 편집의 경로와 기존 텍스트, 새 텍스트를 사용해 로컬 내용을 대조하고 성공한 결과를 기록한다. 셸 명령을 응답에서 분리한다는 사실만으로 그것을 항상 실행한다고 볼 수는 없다.

### 2. 저장소 맵으로 주변 코드 탐색
`aider/coders/base_coder.py`의 `get_repo_map`은 파일명과 식별자를 단서로 요약을 구하고, 빈 결과에 대해 범위와 힌트를 조정한다. `get_repo_messages`는 이를 읽기 전용 문맥으로 제시하며, `get_chat_files_messages`는 편집 가능 파일의 전문을 별도로 제공한다. 예를 들어 호출자가 많은 함수를 리팩터링할 때 전체 저장소를 편집 목록에 올리지 않고도 관련 이름을 문맥에 제공할 수 있다.

### 3. Git 기록과 선택적 검증
`aider/coders/base_coder.py:1156` 이후의 편집 후처리는 변경된 파일이 있을 때 `auto_commit`을 호출하고, 설정에 따라 린트와 테스트 결과를 확인한다. 오류 수정에 대한 후속 요청에는 사용자 확인이 개입할 수 있다. `aider/repo.py`의 `GitRepo.commit`에는 diff를 참고한 커밋 메시지 생성 경로도 있다. 대표 사용 사례는 작은 리팩터링을 수행한 뒤 Git diff와 검증 결과를 함께 비교하는 작업이다. 자동 커밋 내부에서 `GitRepo.commit`으로 이어지는 직접 호출은 제공된 범위에서 확인되지 않았다.

### 4. 이미지와 웹 페이지를 요청 문맥으로 추가
`aider/coders/base_coder.py:652–701` 구간의 `get_images_message`는 지원하는 모델에 이미지 데이터를 Base64 데이터 URL로 제공한다. 화면 의도를 스크린샷으로 전달할 때 유용하다. 웹 문서는 `aider/commands.py:133–155`의 `Commands.cmd_web`이 Scraper를 초기화한 뒤 내용과 원본 URL을 함께 반환한다. `Coder.check_for_urls`에는 텍스트에서 발견한 URL을 대화에 추가할지 사용자에게 확인하는 분기가 있다.

### 5. 세션에서 모델 또는 편집 모드 변경
`aider/commands.py:57–115`의 `cmd_model`과 `cmd_chat_mode`는 전환 인자를 `SwitchCoder`에 담는다. `aider/coders/base_coder.py:98`의 `Coder.create`는 `from_coder`가 있으면 편집·읽기 전용 파일 목록, 진행 및 완료 메시지, 커밋 해시, 비용을 승계할 수 있다. 같은 작업 문맥에서 모델이나 응답 형식을 비교하는 데 유용한 구조다. 형식 전환 시 과거 완료 메시지를 요약하는 분기는 이전 형식의 응답 예시가 새 형식의 지시를 방해하는 문제를 줄이기 위한 것이다.

# 패키지 설치와 CLI 진입점에서 입력·편집·Git 기록까지의 호출 추적

[확인 불가] 소스 릴리스의 실제 빌드 명령, `main`에서 대화 루프로 들어가는 호출, 일반 편집 요청의 공급자 호출은 제공된 범위에 없다. **시작 경로**에서 확인된 명령은 README의 `python -m pip install aider-chat`과 설치 후의 `aider`다. 전자는 배포 패키지를 설치해 콘솔 스크립트를 제공하며, 소스 빌드가 매번 실행된다는 뜻은 아니다. `pyproject.toml`의 소스 빌드 백엔드는 `setuptools.build_meta`, 버전 모듈 출력 경로는 `aider/__version__.py`, 실행 대상은 `aider.main:main`이다. 초기화 구성 요소로 `Coder.create`의 `coder(main_model, io, **kwargs)`가 확인되지만, `main`이 어떤 값으로 팩터리를 호출하고 생성된 객체의 `run`을 실행하는지는 미확인이다.

### 1. 입력에서 메시지 전송까지
`aider/coders/base_coder.py:714–772`의 `Coder.run`은 일회 입력이 있으면 `self.io.user_input(with_message)` 후 `self.run_one(with_message, preproc)`를 호출하고 `self.partial_response_content`를 반환한다. 대화 루프의 EOF는 정상 종료된다. `run_one`은 `self.init_before_message()` 후 `preproc`가 참이면 `self.preproc_user_input(user_message)`의 반환값을, 아니면 원본을 `message`로 쓴다. 일반 입력은 파일·URL 확인을 거친다. 명령 입력은 전처리에서 `aider/commands.py`의 `Commands.run`으로 분기한다. 그 안에서 `!` 입력은 `self.do_run("run", inp[1:])`, 단일 일치 슬래시 명령은 `self.do_run(matching_commands[0][1:], rest_inp)`로 전달된다. 모호하거나 잘못된 명령은 오류를 출력하며, 일반 입력이나 명령 결과가 비어 있으면 전송 루프에 들어가지 않는다.

### 2. 응답 이후 편집 적용
`run_one`은 `self.reflected_message = None`으로 초기화하고 `list(self.send_message(message))`로 현재 메시지의 전송 결과를 소비한다. 일반 요청의 모델 호출과 응답 조립은 확인되지 않았으며, `aider/coders/base_coder.py:1156–1222` 후처리 발췌에도 메서드 선언이 없다. 확인된 후처리에서는 컨텍스트 소진 또는 사용자 중단 시 편집 전에 반환한다. 편집 경로는 `Coder.apply_updates` → `EditBlockCoder.get_edits` → `Coder.prepare_to_edit` → `EditBlockCoder.apply_edits`다. `aider/coders/editblock_coder.py:38–81`은 편집을 `path, original, updated`로 풀고, `self.io.read_text(full_path)`의 결과를 `do_replace(full_path, content, original, updated, self.fence)`에 전달한다. 치환이 성립하면 경로와 결과가 `aider/io.py`의 `InputOutput.write_text`로 넘어간다. 쓰기의 내부 부작용과 `dry_run` 처리 방식은 미확인이다.

### 3. 재시도와 Git 기록
형식 오류가 `reflected_message`로 돌아오면 `run_one`은 한도 비교 후 `self.num_reflections += 1`, `message = self.reflected_message` 순으로 다음 요청을 준비한다. 검증 결과는 기본 최대 3회 반영으로 설명하지만 `reflection-limit` 발췌에는 상수 선언이 보이지 않으므로 값 자체는 원문 재확인 대상이다. 편집 후처리에서 `Coder.auto_commit` 호출은 확인되나 내부에서 `GitRepo.commit`을 호출하는 부분은 미확인이다. 수동 `/commit`의 경우 `aider/commands.py`의 `cmd_commit`에서 `self.coder.repo.commit(message=commit_message)`가 보인다. 별도로 확인된 메시지 생성 경로는 `GitRepo.commit` → `GitRepo.get_commit_message` → `simple_send_with_retries` → `send_completion(**kwargs)`다. `aider/sendchat.py:95–109`에서 이 호출은 모델명과 메시지, `functions=None`, `stream=False`를 넘긴다. 성공한 Git 커밋은 해시와 메시지를 반환하고, 실패는 출력하며 변경한 작성자·커미터 환경 변수는 `finally`에서 복구한다.

### 소스에서 따라갈 위치

**`create` 정의 부근의 호출** (`aider/coders/base_coder.py:98`)
- `aider/coders/base_coder.py:113` · `main_model = models.Model(models.DEFAULT_MODEL_NAME)`
- `aider/coders/base_coder.py:127` · `use_kwargs = dict(from_coder.original_kwargs)  # copy orig kwargs`
- `aider/coders/base_coder.py:135` · `done_messages = from_coder.summarizer.summarize_all(done_messages)`
- `aider/coders/base_coder.py:138` · `update = dict(`
- `aider/coders/base_coder.py:139` · `fnames=list(from_coder.abs_fnames),`
- `aider/coders/base_coder.py:140` · `read_only_fnames=list(from_coder.abs_read_only_fnames),  # Copy read-only files`
- `aider/coders/base_coder.py:144` · `commands=from_coder.commands.clone(),`
- `aider/coders/base_coder.py:148` · `use_kwargs.update(update)  # override to complete the switch`
- `aider/coders/base_coder.py:149` · `use_kwargs.update(kwargs)  # override passed kwargs`
- `aider/coders/base_coder.py:154` · `if hasattr(coder, "edit_format") and coder.edit_format == edit_format:`
**`run_one` 정의 부근의 호출** (`aider/coders/base_coder.py:763`)
- `aider/coders/base_coder.py:764` · `self.init_before_message()`
- `aider/coders/base_coder.py:767` · `message = self.preproc_user_input(user_message)`
- `aider/coders/base_coder.py:773` · `list(self.send_message(message))`
- `aider/coders/base_coder.py:779` · `self.io.tool_error(f"Only {self.max_reflections} reflections allowed, stopping.")`
**`run` 정의 부근의 호출** (`aider/commands.py:208`)
- `aider/commands.py:209` · `if inp.startswith("!"):`
- `aider/commands.py:210` · `return self.do_run("run", inp[1:])`
- `aider/commands.py:212` · `res = self.matching_commands(inp)`
- `aider/commands.py:216` · `if len(matching_commands) == 1:`
- `aider/commands.py:217` · `return self.do_run(matching_commands[0][1:], rest_inp)`
- `aider/commands.py:219` · `return self.do_run(first_word[1:], rest_inp)`
- `aider/commands.py:220` · `elif len(matching_commands) > 1:`
- `aider/commands.py:221` · `self.io.tool_error(f"Ambiguous command: {', '.join(matching_commands)}")`
- `aider/commands.py:223` · `self.io.tool_error(f"Invalid command: {first_word}")`
**실행 설정이 가리키는 모듈**
- `pyproject.toml:30`  · `aider = "aider.main:main"` → `aider/main.py`

```mermaid
flowchart TD
    A["Package build backend"] --> B["Installed Aider CLI"]
    B --> C["CLI entry point and initialization"]
    C -.->|"Call path not shown"| D["Coder.run"]
    D --> E["Read user input"]
    E --> F["Prepare request with current files and repository map"]
    F -.->|"Provider call not shown"| G["LLM returns proposed edits"]
    G --> H["Apply edits to local files"]
    H --> I["Automatically commit changes to Git"]
    I --> E
```

# 공통 대화 오케스트레이터와 편집 형식별 구현의 분리

## 실행과 공통 제어
루트 `pyproject.toml`은 패키지와 콘솔 진입점을 정의하고, `aider/main.py`는 진입 대상으로 지정된다. 핵심 작업 절차는 `aider/coders/base_coder.py`의 `Coder`에 모여 있다. 이 클래스는 대화 상태와 파일 목록을 들고 입력 전처리, 문맥 구성, 편집 준비, 후속 처리를 조율한다. `Coder.create`는 `aider.coders.__all__`을 조회해 일치하는 `edit_format`의 클래스를 생성하고, 일치하지 않으면 `ValueError`를 발생시킨다. 진입점 선언과 팩터리 구현은 확인됐지만, CLI가 이 팩터리를 사용하는 구체적인 초기화 호출은 별도로 확인해야 한다.

### 편집 전략과 파일 I/O
`aider/coders/editblock_coder.py`의 `EditBlockCoder`는 검색·치환 블록을 해석하고 기존 파일과 대조하는 쪽에 특화되어 있다. `aider/coders/wholefile_coder.py:122–126`의 `WholeFileCoder.apply_edits`는 `new_lines`를 `"".join(new_lines)`로 조합하고 `self.io.write_text(full_path, new_lines)`를 호출한다. 두 구현 모두 파일 기록 자체를 `aider/io.py`의 I/O 객체에 맡긴다. 따라서 공통 제어 계층은 각 형식의 응답 문법을 직접 처리하지 않고, 하위 구현은 대화 루프를 별도로 복제하지 않는다.

### 명령, 모델 설정, 공급자 연동
`aider/commands.py`의 `Commands`는 `cmd_` 메서드를 슬래시 명령으로 노출한다. 모델·모드 전환 명령은 `SwitchCoder`로 전환 인자를 전달하고, `Coder.create`는 기존 Coder가 주어지면 명령 객체를 복제하고 필요한 상태를 이어받는다. `aider/models.py`는 이름별 설정과 환경 검증을 담당하며, `aider/llm.py`의 `LazyLiteLLM`은 첫 속성 접근까지 외부 라이브러리 로드를 미룬다. `aider/sendchat.py`에서는 커밋 메시지 생성에 쓰이는 비스트리밍 전송 래퍼와 `send_completion`의 연결이 확인된다.

### 저장과 보조 문맥
상태의 수명도 모듈 경계를 이해하는 기준이다. 현재·완료 메시지와 비용은 Coder 상태이고, `aider/io.py:193–210`은 입력·대화·LLM 이력 경로를 보관한다. 코드 변경의 기록은 `aider/repo.py`의 `GitRepo.commit`이 맡는다. `aider/help.py`는 패키지 Markdown을 버전별 벡터 인덱스로 저장하고 검색 결과를 `<doc>` 문맥으로 반환한다. 웹 페이지는 `Commands.cmd_web`이 별도의 Scraper를 통해 가져온다. 도움말 인덱스, 사용자 대화 이력, Git 이력은 목적과 저장 위치가 다른 데이터다.

```mermaid
flowchart TD
    User["Developer"] --> IO["Terminal I/O"]
    IO <--> Coder["Base Coder: conversation and edit orchestration"]
    Coder --> Commands["Command dispatcher"]
    Coder --> Config["Model configuration"]
    Coder <-->|"Prompts and responses"| LLM["LLM provider"]
    Coder -->|"Delegates response parsing and edits"| Editors["Edit-format subclasses"]
    Editors -->|"Update files"| Files["Local working tree"]
    Coder --> Git["Git integration"]
    Git -->|"Commits changes"| Files
```

# 모델별 편집 전략, 선택적 문맥 구성, 제한된 피드백 루프

[확인 불가] 일반 편집 요청의 최종 메시지 조립, 공급자 API 파라미터, 스트리밍 응답 집계는 확인되지 않았다. 확인된 범위에서 Aider의 Agent 동작은 사용자 요청을 받아 문맥을 구성하고, 모델 응답을 파싱해 편집을 시도한 뒤 필요하면 오류를 다음 요청으로 되돌리는 구조다. `aider/coders/base_coder.py:763`의 `run_one`은 그 반복을 직접 보여 준다. 독립적인 하위 에이전트들이 작업을 분담한다거나 외부 도구 서버가 실행을 지휘한다는 근거는 없다.

### 팩터리와 교체 가능한 편집 전략
`aider/models.py:503–542`의 `Model.configure_model_settings`는 정확히 일치하는 모델 설정을 먼저 채택하고, 없으면 이름 패턴을 적용한다. 검증 결과의 예로 GPT-4 Turbo 계열 패턴은 `udiff`와 저장소 맵을 선택한다. `Coder.create`는 지정 형식이나 세션·모델 기본값에 맞는 하위 구현을 선택한다. 이 구조는 같은 대화 루프에서 응답 형식을 교체하는 전략 패턴으로 해석할 수 있다. 형식 변경 시 `from_coder.summarizer.summarize_all(done_messages)`를 조건부 호출하는 점은 이전 응답 문법이 새 문법의 예시처럼 남는 문제를 줄인다.

### 문맥 선택과 검색 증강
`Coder.get_repo_map`은 파일명과 식별자를 단서로 저장소 요약을 고르고, `Coder.get_images_message`는 지원 모델에만 이미지 데이터 URL을 구성한다. 저장소 맵은 패키지 문서를 임베딩으로 검색하는 `aider/help.py`의 `Help.ask`와 다른 기능이다. 후자는 `HuggingFaceEmbedding(model_name="BAAI/bge-small-en-v1.5")`와 LlamaIndex 검색기를 사용하고 `similarity_top_k=20`으로 결과 수를 요청한다. 출처를 알 수 있는 검색 결과에는 `from_url`을 포함한다. 둘 다 문맥을 보강하지만 대상 데이터와 검색 방법이 다르다.

### 제한된 반영과 사용자 확인
`Coder.apply_updates`는 편집 형식 문제로 처리한 `ValueError`의 문자열을 `reflected_message`로 전달한다. `run_one`은 그 값이 없으면 반복을 끝내고, 값이 있어도 `self.num_reflections >= self.max_reflections`면 중단한다. 린트나 테스트 오류를 후속 수정 요청으로 전달하는 분기에는 사용자 확인이 있다. 이는 실패를 그대로 재시도하는 네트워크 정책과 다르다. 하나는 편집 결과의 문제를 모델에 새 메시지로 전달하는 절차이고, 다른 하나는 공급자 요청 실패를 다루는 절차인데 후자의 구체적인 조건은 확인되지 않았다.

# 설치 계약, 대화 루프, 편집기, 명령, Git을 보여 주는 핵심 파일 여섯 개

### 1. `README.md` · 2. `pyproject.toml`
`README.md`에는 `python -m pip install aider-chat`, 공급자 키 설정, `aider <file1> <file2> ...` 사용법이 있다. 제품의 의도를 이해하는 출발점이지 모든 기능의 세부 호출을 검증하는 자료는 아니다. `pyproject.toml:23–39`는 Python `>=3.9,<3.13`, `aider.main:main` 진입점 및 동적 의존성을 확인하는 근거다. 61행 이후 빌드 설정과 전체 매니페스트의 `write_to` 항목은 `setuptools.build_meta`와 버전 모듈 `aider/__version__.py`를 지정한다.

### 3. `aider/coders/base_coder.py`
98행의 `Coder.create`에서는 기본 모델과 편집 형식을 고르고 기존 Coder의 상태를 어떻게 이어받는지 확인할 수 있다. 625행 및 652행 이후에는 저장소 요약과 편집 대상 파일 문맥을 나누는 메서드가 있다. 714행 이후의 `run`과 763행의 `run_one`을 읽으면 단일 입력, 대화 입력, 후속 반영의 관계를 파악할 수 있다. 1778행의 `apply_updates`는 편집 파싱·준비·적용을 연결하는 공통 지점이다. 1156행 이후 후처리 발췌에는 메서드 선언이 없으므로 해당 블록의 소속을 행 번호만으로 확정하지 않는다.

### 4. `aider/coders/editblock_coder.py`
21행의 `EditBlockCoder.get_edits`는 응답에서 검색·치환 편집을 추출하는 진입점이다. 38–81행의 `apply_edits`에서는 대상 경로를 절대 경로로 바꾸고 현재 내용을 읽은 다음 `do_replace`를 호출한다. 지정한 파일에서 결과를 얻지 못할 때 다른 대화 파일도 시도하므로, 예상한 파일과 실제로 변경된 파일이 다를 가능성을 검토할 때 이 분기가 중요하다. 성공·실패 목록을 따로 취급하며, 기록 호출은 I/O 객체로 넘긴다.

### 5. `aider/commands.py` · 6. `aider/repo.py`
`aider/commands.py:57–115`에는 모델·모드 전환, 133–155행에는 URL 처리, 171–215행에는 명령 탐색과 디스패치가 있다. 208행부터의 `Commands.run`은 `!` 단축 입력, 슬래시 명령의 단일 일치와 정확 일치, 모호한 입력을 구별한다. `cmd_commit`은 저장소가 있고 변경이 있을 때 `self.coder.repo.commit(message=commit_message)`를 호출하는 명시적인 연결점이다. 이어 `aider/repo.py:86–187` 부근에서 `GitRepo.commit`과 커밋 메시지 생성 경로를 살펴보면 변경 확인, 메시지 생성, Git 기록 및 환경 변수 복구의 책임을 구분할 수 있다.

# Python 패키지 설치와 공급자 키 설정으로 시작하는 CLI 사용법

[확인 불가] Docker 실행·빌드, 릴리스 파이프라인, 설정 파일과 CLI 값의 최종 병합 순서는 확인되지 않았다. 확인된 기본 경로는 Python 패키지 설치와 Git 작업 디렉터리에서의 실행이다. 제공된 `pyproject.toml`의 요구 범위는 `>=3.9,<3.13`이며, 기본 의존성은 `requirements.txt`, 브라우저·도움말 등 선택 의존성은 `requirements/` 아래의 별도 파일에서 읽는다. 이 스냅샷의 요구 범위를 다른 릴리스에 그대로 적용하지 말고 설치할 버전의 메타데이터를 확인하는 것이 좋다.

### 설치와 터미널 실행
```sh
python -m pip install aider-chat
cd /to/your/git/repo
# Anthropic 사용 예시
export ANTHROPIC_API_KEY=your-key-goes-here
aider
```
README의 OpenAI 예시는 대신 `export OPENAI_API_KEY=your-key-goes-here`를 설정한 후 `aider`를 실행한다. 두 키를 모두 설정해야 한다는 의미는 아니다. 위 `export` 예시는 이를 지원하는 셸 기준이며 실제 키는 소스 파일이나 커밋에 넣지 않는다. `aider/models.py:631–667`의 `fast_validate_environment`는 주요 공급자 키가 있는지 우선 확인하지만, 값이 설정됐다는 사실이 공급자 인증이나 사용 권한까지 보장하지는 않는다.

### 작업 파일과 검토 절차
README에 따라 실제 경로를 인수로 전달한다. 예를 들어 해당 파일이 존재하는 프로젝트에서는 `aider src/example.py tests/test_example.py`로 구현과 테스트를 함께 지정할 수 있다. 세션에서 기대 동작과 보존할 동작을 설명하고, 적용 후 `git status`, `git diff`, `git log -1 --stat` 등으로 작업 트리와 최근 이력을 확인한다. 자동 커밋이 이미 생성됐다면 작업 트리의 `git diff`가 비어 있어도 수정이 없었다고 단정할 수 없다. 생성된 커밋의 실제 변경도 별도로 검토한다.

### 선택 설치와 설정 경로
브라우저 기능 의존성은 `python -m pip install 'aider-chat[browser]'`로 설치할 수 있다. `aider/main.py:134–171`의 `check_streamlit_install`은 이 extra를 안내하며, `launch_gui`는 Streamlit CLI의 실행 대상으로 `aider/gui.py`를 전달하고 사용 통계 수집 및 저장 시 자동 재실행을 끈다. GUI를 요청하는 최상위 CLI 플래그는 제공된 발췌에서 확인하지 못했다. `generate_search_path_list`는 홈, Git 루트, 현재 위치, 명시적 파일 순으로 설정 후보를 모으고 중복이면 뒤쪽 항목을 남긴다. 후보 목록의 순서를 실제 설정 적용 우선순위로 해석하기 전에는 `main`과 인자 파서를 추가로 확인해야 한다.

# 사용 도입, 편집기 확장, 모델 등록을 분리해 적용하는 방법

[확인 불가] Aider 내부 클래스가 독립 라이브러리용 안정 API라는 근거와 확장 예제의 실행 결과는 없다. **기존 프로젝트에 도입**할 때는 내부 통합 없이 CLI부터 적용하는 편이 검증하기 쉽다. 별도 브랜치에서 구현과 테스트처럼 변경 의도가 명확히 연결된 파일만 지정하고, 요청에 변경하지 말아야 할 동작도 함께 적는다. 적용 후에는 자동 기록 여부와 무관하게 diff와 테스트 결과를 검토한다. `get_repo_messages`와 `get_chat_files_messages`의 구분을 활용해, 탐색에 필요한 범위와 실제 편집할 범위를 동일하게 잡지 않는 것이 좋다.

### 새 편집 형식 또는 명령 추가
포크에서 편집 형식을 추가한다면 `aider/coders/base_coder.py:98`의 `Coder.create`가 열거하는 `aider.coders.__all__`에 등록하고, 고유한 `edit_format`과 편집 해석·적용 메서드를 구현하는 방식이 소스에서 추론된다. 비교 기준은 `EditBlockCoder.get_edits`와 `WholeFileCoder.apply_edits`다. 별도 운영 명령이라면 `aider/commands.py:171–215`의 `cmd_` 명명 규칙을 사용할 수 있다. 밑줄이 슬래시 명령 표시에서 하이픈으로 바뀌고 접두사 매칭이 있으므로, 기존 이름과 겹치거나 모호해지는 입력도 테스트하는 것이 좋다.

### 모델 동작과 공급자 등록 분리
`aider/models.py:669–705`의 `register_models`는 YAML에서 읽은 `ModelSettings`를 이름 기준으로 교체하고, `register_litellm_models`는 JSON5 모델 정의를 LiteLLM에 등록한다. 따라서 편집 형식이나 저장소 맵 활성화 같은 로컬 정책과 공급자 모델 정의를 각각 변경할 수 있다. `configure_model_settings`의 정확한 이름 일치와 이름 패턴 폴백을 비교해 새 모델이 의도한 형식을 선택하는지 먼저 확인한다. 두 등록 파일을 선택하는 실제 CLI 옵션과 적용 순서는 인자 처리부를 검토한 뒤 문서화해야 한다.

### 재사용할 설계와 검증 범위
다른 도구에 재사용할 만한 핵심은 모델 응답을 바로 파일에 쓰지 않고 파싱, 편집 허용 판단, 적용, 검증으로 나누는 구조다. `pytest.ini`에 지정된 `tests/basic` 등 테스트 디렉터리와 `aider/utils.py:17–75`의 `GitTemporaryDirectory` 및 `make_repo`를 참고할 수 있다. 확장 테스트는 정상 변경뿐 아니라 검색 실패, 모호한 명령, 검증 오류에 대한 사용자 거절, 작업 위치 복원 등을 포함하는 것이 좋다. 이는 적용 권고이며, 제공된 개별 테스트가 이 모든 사례를 이미 다룬다는 의미는 아니다.

# 정적 소스 근거의 범위와 실제 파일·데이터 변경 시의 주의점

[확인 불가] 이 보고서는 제공된 README, 검증 결과 및 발췌를 정적으로 종합한 것이다. 패키지 설치, 모델 호출, 파일 쓰기, Git 커밋, 브라우저 실행 및 pytest는 실제로 수행하지 않았다. `pyproject.toml`이 콘솔 진입점을 보장하는 구성 근거와 `aider/main.py:main`이 세션을 어떻게 초기화하는지에 대한 실행 근거는 다르다. 후자의 팩터리 호출과 `Coder.run` 연결, 일반 편집 요청을 보내는 모델 호출부는 제공되지 않았다.

### 증거 창이 뒷받침하는 범위
`aider/coders/base_coder.py:1156–1222`에서는 컨텍스트 소진과 편집 후 처리가 확인되지만 메서드 선언은 보이지 않는다. 또한 반영 횟수 기본값을 3으로 설명하는 검증 결과와 달리 `reflection-limit`의 발췌에는 그 선언이 없다. 반복 중단 조건 자체는 `run_one`에서 직접 확인할 수 있다. `auto_commit` 호출과 `GitRepo.commit` 구현도 각각 확인됐지만 중간 연결은 빠져 있다. 이런 경우 연속 실행을 검증했다고 표현하지 않고, 연결된 부분과 추가 소스가 필요한 부분을 나누어 해석해야 한다.

### 파일 변경과 데이터 취급
`EditBlockCoder.apply_edits`는 지정 파일에서 치환 결과를 얻지 못하면 다른 대화 파일도 시도한다. 특히 비슷한 코드가 반복된 저장소에서는 결과 경로와 diff를 확인하는 편이 안전하다. `aider/io.py:193–210`에 `dry_run` 저장과 이력 경로 보관이 나타나지만 `InputOutput.write_text`의 실제 쓰기 및 dry-run 동작, 대화 이력 기본 경로와 저장 본문은 미확인이다. 파일과 이미지, URL 내용이 모델용 문맥이 될 수 있으므로 외부 공급자를 사용할 때는 비밀정보나 비공개 코드의 전송·보관 정책을 확인하고, 검토 없이 민감한 자료를 추가하지 않는다.

### 기능·성능 주장 해석
README의 SWE Bench 성과와 사용자 인용문은 제품 소개 자료이며 이 분석에서 재현한 측정 결과가 아니다. `pytest.ini`는 탐색 디렉터리와 제외 대상을 보여 줄 뿐 테스트의 통과 여부나 커버리지를 보여 주지 않는다. Scraper의 HTTP·브라우저 선택과 오류 복구, GUI 내부 초기화, 릴리스 배포와 Docker 역시 확인하지 않았다. 도입 시에는 자체 저장소에서 반영 성공률, 예상 경로 이외 변경 여부, 실패 시 복구 절차를 점검하는 것이 문서의 모델 추천이나 벤치마크 순위에 의존하는 것보다 직접적인 판단 근거가 된다.

# 미확인 시작 경로와 파일 기록을 우선 검증하는 후속 조사 순서

[확인 불가] 아래는 아직 실행하거나 읽지 않은 부분을 해소하기 위한 조사 순서다. **1. 진입점과 설정을 연결한다.** `pyproject.toml`의 `aider.main:main`에서 출발해 `aider/main.py`의 `main` 본문과 `aider/args.py`의 `get_parser`를 먼저 확인한다. 입력 인자, Git 루트, 모델과 I/O 객체가 어디서 정해지고 어떤 실제 호출식으로 `Coder.create`와 `Coder.run`에 전달되는지 기록한다. `generate_search_path_list`가 반환한 후보 경로를 소비하는 위치도 함께 찾아, 후보 정렬과 값의 최종 덮어쓰기 순서를 구별한다.

### 2. 일반 모델 전송과 커밋 메시지 전송을 분리해 추적한다
`aider/coders/base_coder.py`의 `send_message` 정의를 찾아 `list(self.send_message(message))` 다음에 어떤 객체가 메시지를 조립하고 공급자로 넘기는지 확인한다. `aider/sendchat.py`의 `send_completion`에서는 스트리밍 플래그, 모델명, 선택 인자 및 오류 처리의 실제 전달값을 기록한다. `simple_send_with_retries`에서 확인된 `stream=False`는 커밋 메시지 생성에 쓰이는 경로의 근거이므로 일반 채팅에 그대로 적용하지 않는다. 응답 본문과 함수 호출 인자가 어떤 상태 필드에 저장되고, 1156행 이후 후처리로 어떻게 들어가는지도 추적한다.

### 3. 파일·Git 부작용과 실패 경로를 검증한다
`aider/io.py`의 `InputOutput.write_text`에서 쓰기 모드, `dry_run`, 오류 처리를 확인한다. `Coder.prepare_to_edit`의 경로별 허용 판정과 `EditBlockCoder.apply_edits`의 다른 대화 파일 탐색이 어떻게 만나는지 이어 읽는다. `Coder.auto_commit`에서는 `GitRepo.commit`의 실제 수신 객체와 파일 목록·문맥 인수를 추적해 수동 `cmd_commit` 경로와 비교한다. 그다음 `max_reflections` 선언을 직접 찾아 검증 결과의 기본값과 맞는지 확인한다. 성공 경로뿐 아니라 컨텍스트 소진, 사용자 중단, 매칭 실패 및 커밋 실패에서 어디까지 부작용이 남는지도 기록할 필요가 있다.

### 4. 테스트로 소스 해석을 대조한다
`pytest.ini`의 `tests/basic`, `tests/help`, `tests/browser`, `tests/scrape`를 기준으로 탐색하되, 후속 검토 후보인 `tests/basic/test_main.py`와 `tests/basic/test_editblock.py`의 실제 본문과 대상 함수를 먼저 확인한다. `aider/utils.py`의 `GitTemporaryDirectory`와 `make_repo`를 이용한 격리 패턴을 살펴본 뒤, 테스트가 모델을 대체하는지 실제로 호출하는지 구분한다. 최종 결과에는 설치 명령, 사용한 Python·패키지 버전, 테스트 선택 범위, 관찰한 파일과 Git 상태를 남기면 정적 분석으로 확인한 내용과 실제 실행에서 확인한 내용을 명확하게 나눌 수 있다.
