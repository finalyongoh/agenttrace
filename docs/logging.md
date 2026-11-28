# Central Logging Guide

이 문서는 AgentTrace의 structlog 기반 구조화 JSON 로깅 설정 및 운영 환경에서의 로그 분석 방법에 대한 가이드입니다.

---

## 1. 중앙 로깅 아키텍처

로깅 초기화는 `setup_logging()` ([logging_config.py](../src/agenttrace/logging_config.py))을 통해 애플리케이션 시작 시 단 **1회만** 초기화되어야 합니다.

* **API 서버**: `lifespan()` 진입 시 호출
* **Worker 데몬**: `main()` 진입 시 호출

외부 라이브러리(`httpx`, `openai`, `langchain`, `langgraph`, `uvicorn.access`)의 무분별한 디버그 로그 노이즈는 `setup_logging()`에서 `WARNING` 레벨 이상만 노출되도록 필터링되어 고정되어 있습니다.

---

## 2. 로그 출력 포맷 (JSON)

구조화된 애플리케이션 로그는 표준 오류(stderr)에 JSON 스트림으로 기록됩니다. 개발 kit는
stdout/stderr를 서비스별 로그에 함께 수집하며 Docker도 두 스트림을 `logs`로 제공합니다.

### 실제 덤프 예시
```json
{"node":"collect_inputs","run_id":"abc-123","event":"완료","source_files":42,"mode":"normal","level":"info","timestamp":"2026-06-23T04:00:00Z"}
```

이 방식은 운영 환경의 클라우드 로깅 시스템(Splunk, Datadog, CloudWatch, Stackdriver 등)이나 로컬 터미널에서 `jq` 도구를 활용하여 필요한 키값을 추출하고 통계를 낼 때 매우 강력합니다.

---

## 3. 로그 추적 명령어 모음

명령은 `agenttrace/`에서 실행합니다. native 개발 스택의 로그는 sibling backend 개발 kit로
조회합니다. `logs api`와 `logs worker`를 사용하며, 기본 모드와 systemd 모드의 조회 방법은
kit가 선택합니다. JSON 외의 시작 메시지는 `fromjson?` 필터가 건너뜁니다.

### 특정 분석 작업(run_id) 조회

```bash
python3 ../agenthub-backend/dev/manage.py logs worker | jq -Rrc 'fromjson? | select(.run_id == "RUN_ID")'
```

### API 에러 조회

```bash
python3 ../agenthub-backend/dev/manage.py logs api | jq -Rrc 'fromjson? | select(.level == "error")'
```

### Worker 노드별 완료 소요 시간

```bash
python3 ../agenthub-backend/dev/manage.py logs worker | jq -Rrc 'fromjson? | select(.event == "완료") | {node,run_id,duration_ms}'
```

### 모든 앱이 컨테이너인 운영 스택

운영 설정은 sibling `agenthub-backend/deploy/docker-compose.prod.yml`입니다. native 개발용
`.env` 대신 [배포 가이드](../../agenthub-backend/deploy/README.md)의 서버 비공개 env 파일을
명시적으로 전달합니다. 서비스 이름은 `agenttrace`, `agenttrace-worker`입니다.

```bash
# agenttrace/에서 sibling checkout의 공통 부모 AgentHub/로 이동
cd ..
# env 파일은 서버의 실제 비공개 절대 경로로 지정
docker compose --project-name agenthub --project-directory "$PWD" \
  --env-file /absolute/private/path/agenthub.env \
  -f agenthub-backend/deploy/docker-compose.prod.yml \
  logs --no-log-prefix agenttrace agenttrace-worker
```

자동 배포된 서버에서는 release 루트의 `docker-compose.prod.yml`과 release 밖의 비공개
`.env` 경로를 사용합니다. `--project-directory`도 해당 release 루트로 지정합니다.

---

## 4. 로깅 주의 사항

* **보안 제한**: 로그 메시지 및 바인딩 키값에 API Key, 원본 소스코드 전체 텍스트, 개인정보(이메일, 비밀번호 등)가 포함되지 않도록 특별히 주의하십시오.
* **컨텍스트 바인딩 사용**: 전역 Logger 객체는 스레드/태스크 세이프한 컨텍스트(run_id 등)를 담지 못하므로, 반드시 호출 초기에 `log = logger.bind(...)`로 인스턴스를 받아 획득한 함수 로컬 변수 `log`를 통해 메시지를 남겨야 합니다.
