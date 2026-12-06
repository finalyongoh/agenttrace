# 함수 검색과 실제 보고서 답변 품질

## 실제 보고서 비교 결과

새 키로 고정 커밋 5개 중 4개의 대응 비교를 완료했다. 기존 AgentTrace 파일 검색을 쓰는 조건과, 동일한 검색에 함수 범위를 추가해 플래너가 선택할 수 있는 조건을 비교했다. 두 조건에서 GPT-6.2 Sol, low reasoning, 질문을 모르는 보고서 생성기와 보고서만 읽는 독자 모델을 사용했다. 공급자가 Chat Completions에서 함수 도구와 low의 조합을 거절해 양쪽 플래너를 Responses로 실행했다. 합성과 독자 모델은 Chat Completions를 사용했다.

| 저장소 | 기존 검색 | 함수 검색 선택 가능 | 도구가 실제 함수 범위를 쓴 횟수 |
|---|---:|---:|---:|
| CrewAI | 8/8 | 8/8 | 0 |
| Aider | 8/8 | 8/8 | 1 |
| OpenHands | 7/8 | 7/8 | 2 |
| Dify | 6/8 | 7/8 | 1 |
| 합계 | 29/32 | 30/32 | 4 |

각 주제에서 독자의 답변에 구체적 행동, 실제 파일, 이를 지지하는 본문 인용이 있어야 점수를 줬다. 검색 조건을 가린 뒤 정답을 소스와 대조했다. 모델은 독립적으로 보고서를 작성했으므로 실행별 변동도 포함한다. 4개 저장소 중 3개 동점, 1개 +1이며 대응 양측 순열검정 p=1.00이다. Dify의 기존 답변은 내부 시험 실행 API 호출까지만 설명했다. 개선 조건은 HTTP 노드에서 헤더·인증·타임아웃을 설정하는 지점을 설명했다. 외부 서비스 연동 문항에서 내부 호출만으로도 점수를 허용하면 양쪽은 동점이다. Dify의 함수 검색은 단일 노드 실행을 질의했고, 그 뒤 텍스트 검색도 사용했다. 관측한 1점 차이를 함수 검색 단독의 인과 효과로 추정할 수 없다.

기존 개발자 이슈 질문의 세 연결 가운데 근거까지 맞힌 합계는 3/12 대 3/12였다. 세 연결 모두 맞힌 보고서는 양쪽 모두 0/4였다. 정확한 본문 인용과 함께 다음에 읽을 파일을 고른 질문은 1/4에서 2/4가 됐다. OpenHands에서 개선 조건은 허용 경로인 `frontend/package.json`을 골랐고 기존 조건은 허용 목록 밖의 `Development.md`를 골랐다. 두 조건 모두 `dist`가 없을 때 백엔드 기동이 왜 실패하는지 확정하지 못했다. [눈가림 채점과 판정 이유](paired-results.json) · [스냅샷, 도구 호출, 비용](run-audit.json)

총 9개 보고서가 각각 8개 영역·11개 최종 섹션으로 생성됐고 중대 품질 오류가 없었다. 대응 비교에 포함된 네 쌍은 소스 해시가 같다. browser-use는 개선 조건의 보고서와 독자 답변만 완성되어 집계에서 제외했다. 이 연구의 유효 응답 63회의 사용량 추정액은 $3.09, 이전 작업 포함 전체 사용량 추정액은 $15.74다. 확인된 캐시만 할인하고 미정산 예약 $0.63을 포함한 보수적 장부는 $19.6755다. 확정적으로 인증 거절된 이전 요청의 예약 $0.3503은 로그와 대조해 해제했다. 마지막 비교군의 첫 요청은 기존 예산 방식을 적용하면 $0.3858을 예약해야 해서 잔여 $0.3245를 넘었다. 중단 시 진행 중인 유료 호출은 없었다. 청구서 대조는 수행하지 못했다.

| 저장소 | 파일 검색 보고서 | 함수 검색 선택 가능 보고서 |
|---|---|---|
| CrewAI | [기존](reports/crew/file/report.md) | [개선](reports/crew/current/report.md) |
| Aider | [기존](reports/aider/file/report.md) | [개선](reports/aider/current/report.md) |
| OpenHands | [기존](reports/openhands/file/report.md) | [개선](reports/openhands/current/report.md) |
| Dify | [기존](reports/dify/file/report.md) | [개선](reports/dify/current/report.md) |
| browser-use | 미생성 | [개선](reports/browser/current/report.md) |

각 보고서와 같은 디렉터리의 `reader.json`에 독자의 8개 답과 실제 이슈 답변을 보관했다.

28개 미충족 판정의 전달 단계를 실제 영역 요청 해시와 대조했다. [오답별 원인 분석](miss-analysis.md)

## 실제 보고서 경로와 기존 본문

다섯 개 고정 커밋을 실제 그래프에 전달하고, 네트워크를 차단한 채 모델의 첫 도구 선택 직전까지 실행했다. 모두 초기 파일 15개를 읽었고 플래너에 `locate_files`를 제공했다. 기본 프롬프트와 스키마를 제외한 탐색 여유는 저장소별 5,667~14,254토큰이었다. 제품은 질문을 받지 않은 상태에서 README의 대표 동작을 조사한다. 실제 도구 선택 횟수는 위 대응 비교 표에 기록했다. [경로 재생](eligibility.json)

기존 최종 보고서 5개의 Markdown 해시로 당시 생성 실행을 식별했다. CrewAI는 최종 보고서와 일치하는 재실행 기록을 사용했다. 8개 영역과 5개 저장소의 40조합 중 16조합에서 해당 영역의 원래 finding에 연결된 근거의 해시·행 범위·발췌문이 커밋과 일치하고 그 파일 경로가 보고서 본문에 등장했다. 실행 흐름은 2/5, 예제·테스트·확장 지점은 0/5였다. 이는 기존 근거가 독자에게 보일 가능성을 검사하는 보조지표다. 본문이 질문에 바르게 답했는지는 별도 채점이 필요하다. 당시 공개한 독자 채점에서 실제 이슈의 실행 연결은 0/15, 근거 있는 다음 파일은 1/5였다. [당시 독자 평가](../grounded-calls/scores.json) · [이번 8개 영역별 점검](offline.json)

## 두 검색 방식의 직접 비교

동일한 제품 도구에 기존 실제 질문 다섯 개를 그대로 입력했다. 평가용 질문을 직접 아는 도구의 성능을 측정한 것으로, 독자에게 보여 주는 일반 보고서는 평가용 질문을 받지 않는다.

| 5개 실제 질문 | 파일 검색 | 함수 검색 강제 |
|---|---:|---:|
| 첫 번째 정답 파일 적중 | 2/5 | 2/5 |
| 상위 열 후보에서 허용 파일 하나 이상 | 5/5 | 2/5 |
| 회수한 서로 다른 정답 파일 합계 | 6/11 | 3/11 |
| 2,048토큰 내 확인된 지정 기준 행 | 2/11 | 0/11 |

OpenHands의 실행 설정, CrewAI의 재시도 지점, Dify의 화면 표시 질문에서 함수 검색은 정답 파일을 하나도 반환하지 못했다. 질문 종류에 따라 검색 단위 선택이 중요한 이유다. [질문별 근거](offline.json)

## 대응 실험 재현

스냅샷과 누적 장부는 AgentTrace 루트의 기존 로컬 데이터에 있다. 원본 검색은 현재 파일 검색과 함수 옵션 도입 전 설명을 사용한다. 개선 검색에는 함수 범위 선택을 허용한다. 양쪽 모두 나머지 코드와 모델 설정을 공유한다. 각 저장소에서 8개 주제별로 파일과 행위에 근거한 답변을 비교하고 기존 5개 질문의 실행 연결과 다음 파일도 따로 평가한다. 독자는 보고서 원문과 질문만 받는다. [사전 채점 기준](protocol.md)

```sh
rtk uv run --locked python docs/evaluation/report-only-first-read/function-search/study.py prepare
rtk uv run --locked python docs/evaluation/report-only-first-read/function-search/offline.py
rtk uv run --locked python docs/evaluation/report-only-first-read/function-search/eligibility.py
rtk uv run --locked python docs/evaluation/report-only-first-read/function-search/study.py run
rtk uv run --locked python docs/evaluation/report-only-first-read/function-search/study.py blind
```

`run`은 먼저 인증 상태를 확인하고 완료된 보고서·독자 답변은 재사용한다. `blind`로 만든 임의 ID별 보고서·독자 답변을 고정 커밋과 대조한다. 채점자는 각 ID에 대해 주제별 불리언 8개(`topics`), 기존 질문의 관계별 불리언 3개(`anchors`), 근거 있는 다음 파일(`next_file`) 및 판정 이유를 `tmp/report-function-study/blind-grades.json`에 저장한다. `study.py score`가 쌍별 점수와 양측 순열검정을 계산한다.
