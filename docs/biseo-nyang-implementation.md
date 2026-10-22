# AI 비서냥 (상주형 보안 비서)

GapZer0의 모든 화면 오른쪽 아래에 비서냥이 앉아 있다. 비서냥은 매일 쌓이는 판정·기한·증적을 계속 확인하다가 **로그인한 사람이 오늘 먼저 볼 일 3건**을 골라 먼저 말을 건다. 고치는 방법을 찾아 주고, 초안까지 준비한다. 순위는 규칙이 정하고, 판정과 쓰기는 사람이 한다.

기획 배경과 레퍼런스는 프로젝트 문서 `claude/biseo-nyang-pivot-plan-2026-10-22.md`에 있다. 기존 [AI 운영 보조 기능](ai-assist-implementation.md)의 통제 요약은 그대로 두었다. 대시보드의 운영 브리핑 패널은 비서냥으로 바꿨다.

## 화면

| 요소 | 동작 |
| --- | --- |
| 런처 | 오른쪽 아래의 고양이 머리. 배지는 오늘 할 일 수(최대 3)이고, 기한 초과나 미판정 실패가 있으면 빨간색이다. |
| 말풍선 | 브라우저 세션당 한 번 인사하고, 이후에는 새로 들어온 항목이 있을 때만 먼저 말한다. 귀를 한 번 흔든다. 15초 뒤 사라진다. |
| 표정 | 기한 초과=걱정(!), 미판정 실패=식은땀, 할 일 없음=반짝 웃음, 확인 중=생각(?), 밤 22~07시=졸림(zzz), 쓰다듬기=하트. |
| 패널 | 화면을 가리지 않는 오른쪽 도킹 패널이다. 비서냥 카드와 상태 막대(기한 초과·판정 기다리는 실패·재시험 대기·기한/만료 임박), 오늘 할 일, 효과 지표, 대화 순서로 배치한다. |
| 오늘 할 일 | 순위, 통제 번호, 한 줄 설명, 이유 칩을 보여 주고 [열기] [방법 찾기] [초안 만들기] 버튼을 둔다. 내 담당/전체를 바꿀 수 있다. |
| 대화 | 빠른 질문 칩과 입력창이 있다. 통제 번호(예: SNS-C-01), CVE 번호, "오늘 뭐부터", "왜 이게 먼저야", "이번 주 기한"을 알아듣는다. |
| 초안 | 대화상자에서 고친 뒤 [승인하고 등록]을 누르면 기존 쓰기 API가 실행된다. 담당자가 아니면 버튼이 꺼진다. |
| 숨기기 | "잠깐 숨기기"를 누르면 작은 알약 버튼으로 줄어든다. 이 설정은 이 브라우저에만 기억된다. |

`prefers-reduced-motion`이면 깜박임·귀·말풍선 애니메이션을 끈다. 모바일(40rem 이하)에서는 패널이 화면 아래를 채운다.

## 상시 수집과 실시간 갱신

- 수집은 기존 스케줄러와 수집기가 계속 한다. 비서냥은 그 결과가 쌓인 DB를 지켜본다.
- FE는 탭이 보일 때 30초마다 `GET /api/v1/buddy/feed`를 부른다. 창에 포커스가 오거나 같은 페이지에서 `grc-workflow-changed`·`grc-evidence-changed` 이벤트가 나면 바로 다시 부른다.
- 응답에는 약한 ETag가 붙는다. 바뀐 것이 없으면 본문 없는 304가 돌아온다. FE 프록시(`app/api/v1/[...path]/route.ts`)는 `If-None-Match`와 `ETag`를 그대로 전달한다.
- 피드에 처음 보는 CVE가 있으면, `GAPZERO_BUDDY_WEB_RESEARCH=true`일 때 백그라운드에서 공개 정보를 한 번 조회해 캐시한다. 다음 갱신 때 KEV 여부와 CVSS가 순위에 반영된다. 한 번에 최대 3건, 하루 상한이 있다.
- 조회는 응답과 상관없이 시도할 때마다 하루 상한에 센다. NVD에 없는 CVE는 6시간 동안 다시 묻지 않는다. NVD가 실패하거나 시간 초과되면 10분, 403·429·503으로 거절하면 30분 동안 쉰다. 이 동안 백그라운드 보강도 멈춘다. 이 기억은 프로세스마다 따로 둔다.
- 30초 폴링이 비밀 저장소나 등록 잠금을 반복해서 건드리지 않도록 했다. DB 접속 정보는 프로세스당 한 번만 읽는다(`gapzero/db.py`). 이름이 바뀌지 않은 활성 사용자는 잠금과 갱신 없이 인증을 통과한다(`integration_auth.resolve_principal`).

## 우선순위 규칙 (`gapzero/buddy/priority.py`)

대상은 기본 "내 담당"이다. 담당은 다음 순서로 정한다.
- 통제: 통제 담당자 → 인스턴스 담당자
- 개선과제: 개선과제 담당자 → 통제
- 증적 요청: 요청 수신자
- 검토 알림: 알림 수신자

모든 조회는 호출자가 읽을 수 있는 인스턴스로 제한한다.

| 신호 | 기본 점수 | 출처 |
| --- | --- | --- |
| 기한 지난 개선과제 | 60 | `workflow.issues` open·in_progress |
| 재시험 기한 초과 | 58 | resolved 과제 + 알림의 `retest_due_at`, 통과한 재시험 없음 |
| 후속 판정이 필요한 실패 | 50 | 미처리 `workflow.verification_alerts`, 이후 통과가 없을 때 |
| 기한 지난 증적 요청 | 48 | `evidence.evidence_requests` open·rejected |
| 만료된 증적 | 45 | 연결된 사용 가능 버전의 `valid_until` |
| 재검토일 지난 예외 | 44 | active 예외의 `LEAST(expires_at, review_at)` |
| 재시험 기한 임박(7일) | 40 | |
| 기한 다가오는 개선과제(7일) | 38 | |
| 만료 임박 증적(14일) | 35 | 이미 열린 증적 요청이 있으면 빼고 |
| 보완 요청받은 증적 | 32 | 읽지 않은 `evidence_changes_needed` 알림 |
| 증적 요청 기한 임박 / 예외 재검토 임박 | 30 | |
| 검토할 증적 | 28 | 읽지 않은 `evidence_review_needed` 알림 |
| 판정 보류 | 25 | 최신 완료 시험이 blocked·inconclusive |
| 재시험 대기 / 열린 증적 요청 / 진행 중 개선과제 | 22 / 20 / 18 | |

가산점은 다음과 같다. 점수마다 이유 칩이 하나씩 붙는다.
- 기한 초과 일수 ×2, 최대 +20
- 기한 1·3·7일 이내: +15·+10·+5
- 심각도 critical·high: +15·+10. 캐시된 CVE의 CVSS 9 이상이나 KEV는 critical, CVSS 7 이상은 high로 본다.
- KEV: +10
- 실패·보류 지속 일수: 최대 +10
- ISMS-P 매핑 통제: +5

동점이면 기한이 빠른 순, 그다음 오래된 순으로 정렬한다. 날짜는 서울 달력 기준이고, 자정에 끝나는 기한은 그 전날로 센다.

## 하네스(가드레일)

| 장치 | 위험(OWASP LLM 2026) | 구현 |
| --- | --- | --- |
| 판정 엔진 | LLM03 권한 남용 | 피드·대화·초안은 `READ ONLY` 트랜잭션에서만 읽는다. 비서냥 API에는 업무 테이블을 바꾸는 코드 경로가 없다. |
| 아웃바운드 가드 (`guards.py`) | LLM02 사내 정보 유출 | 외부 요청은 `https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-…` 템플릿 하나뿐이다. 질문이나 실패 근거에서 IP·호스트명·사내 도메인·이메일·계정 ID·ARN·비밀값·인스턴스/사용자 이름을 탐지해 걸러 낸다. 기록에는 범주만 남기고 원문은 남기지 않는다. |
| 인바운드 가드 | LLM01 오염된 지시, LLM07 오답 | 정해진 필드만 읽는다: 설명, CVSS, KEV, CWE, CPE 범위, 참고 링크. 지시처럼 읽히는 문장과 HTML은 지운다. 링크는 허용 도메인(NVD·CVE.org·CISA·KISA)이나 NVD의 Patch·Vendor Advisory·Mitigation 태그가 붙은 것만 남기고, Exploit·Broken Link는 버린다. 링크는 모두 https로 바꿔 내보내고, FE도 https가 아니면 받지 않는다. 정해진 모양이 아닌 응답은 통째로 쓰지 않는다(`malformed`). 조치 단계는 모델이 아니라 이 필드로 규칙이 만든다. |
| 승인 게이트 (`drafts.py`) | LLM03 | 초안은 기존 API 요청 데이터일 뿐이다(`requires_approval: true`). 사람이 승인하면 FE가 Idempotency-Key를 붙여 기존 쓰기 API를 부르고, 그 API가 담당자를 다시 검사한다. 키는 창 하나에 하나라서, 응답을 못 받고 다시 눌러도 두 번 등록되지 않는다. 읽을 수 없는 인스턴스의 대상은 상태와 관계없이 404다. 409는 범위 안의 대상에만 돌려준다. |
| AI 한마디 (`narrator.py`, 선택) | LLM07 | `GAPZERO_AI_*`가 켜져 있을 때만 쓴다. 불투명 토큰과 신호 코드만 보내 "왜 먼저인지"를 한 문장으로 받는다. NFKC 정규화 뒤 숫자·한글 수사·판정어를 막고, 실패하면 규칙 문장으로 대신한다. 예산은 기존 `ai_assist.requests`를 함께 쓴다(`operation='buddy'`). |

## API (OpenAPI `Buddy` 태그)

| 경로 | 설명 |
| --- | --- |
| `GET /buddy/feed?scope=mine\|all` | 순위가 매겨진 항목(최대 10), 상태 집계, 표정(`happy`·`normal`·`worried`·`sweat`), 효과 지표, `fingerprint`. ETag와 304를 지원한다. |
| `POST /buddy/ask {question}` | 의도(`research`·`control`·`why`·`due`·`today`·`thanks`·`help`)와 답을 돌려준다. 질문 속 사내 식별자는 `kept_inside`에 범주로만 알린다. |
| `POST /buddy/research {query}` | 첫 번째 CVE만 조회한다. `status`는 `fresh`·`cached`·`fixture`·`disabled`·`rate_limited`·`unavailable`·`not_found`·`blocked`·`no_identifier` 중 하나다. `outbound.sent`에는 실제로 보낸 값만 들어간다. |
| `POST /buddy/drafts {kind, target_id}` | `issue_from_alert`(POST /issues), `issue_start`·`retest_request`(POST /issues/{id}/status-transitions), `evidence_request`(POST /evidence-requests) 초안을 만든다. |

효과 지표는 다음 세 가지다.
- 지난 90일 동안 실패가 시작된 커밋부터 첫 통과 커밋까지 걸린 평균 일수
- 지금 기한을 넘긴 건수
- 최근 30일 동안 아웃바운드 가드가 막거나 걸러 낸 건수. 로그인한 사람 본인의 질문만 센다.

DB를 읽지 못하면 네 API 모두 503 `BUDDY_DATA_UNAVAILABLE`을 돌려준다.

## 설정

| 환경변수 | 기본값 | 의미 |
| --- | --- | --- |
| `GAPZERO_BUDDY_WEB_RESEARCH` | `false` | `true`일 때만 NVD를 조회한다. 꺼져 있으면 캐시된 결과만 보여 준다. |
| `GAPZERO_BUDDY_RESEARCH_DAILY_LIMIT` | `40` | 사람별 하루 외부 조회 상한. 백그라운드 보강은 이 값의 3배까지 쓴다. |
| `GAPZERO_BUDDY_NVD_API_KEY` | 없음 | NVD 공개 API 키(선택). 조회 한도를 늘린다. |
| `GAPZERO_AI_*` | 기존과 같음 | 켜져 있으면 "왜 먼저야?"에 AI 한마디를 쓴다. |

마이그레이션 `0043_buddy_harness.sql`은 다음을 만든다.
- `buddy.cve_cache`: 공개 CVE 필드
- `buddy.guard_events`: 방향, 결정, 범주, 호스트, CVE 번호만 기록하며 원문은 남기지 않는다.
- `ai_assist.requests.operation`에 `buddy` 값을 추가한다.

## 로컬에서 확인하기

```bash
docker compose -f docker-compose.ai-local.yml up -d --wait   # 127.0.0.1:15441 가상 PostgreSQL
python BE/buddy_local.py --reset                              # 마이그레이션 + 덱 장면 시드 + http://127.0.0.1:5081
cd FE && GRC_API_ORIGIN=http://127.0.0.1:5081 npm run dev     # http://localhost:5173
```

시드 장면은 모두 가상 데이터다. 로그인 사용자는 육은서다.
- IAM-C-03: 퇴사자 계정 개선 기한 3일 초과
- TVM-C-01: WebLogic 실패. 근거에 IP·호스트명과 CVE-2017-10271이 섞여 있다.
- SNS-C-01: SSH 개방 조치 후 내일 재시험
- CON-C-07: 백업 증적 4일 뒤 만료
- CON-C-02: 증적 요청 기한 초과
- CON-C-03: 진행 중 개선과제
- TVM-E-03: 판정 보류
- AST-C-07: 예외 재검토 임박
- 검토 알림 1건
- IEM-C-07: 동료 담당이라 '전체'에서만 보인다.

`--offline`을 주면 NVD를 부르지 않고 `BE/tests/fixtures/nvd`의 실제 NVD 응답 사본을 쓴다. 화면에는 "오프라인 예시 데이터"로 표시된다. `--check`는 피드를 출력하고 끝난다. 승인하면 데모 DB에 실제로 쓰이므로 다시 시작할 때는 `--reset`을 쓴다.

## 검증

- BE: `test_buddy`(가드·파서·우선순위·내레이터·HTTP)와 `test_buddy_postgres`(실제 마이그레이션·범위·읽기 전용·보강·승인 흐름). `FRAMEWORK_TEST_ADMIN_DSN`이 필요하다.
- FE: `npm run test:ai`(buddy.test.mjs 포함), `npx tsc --noEmit`, `npm run lint`, `npm run build`
- 브라우저: `GRC_TEST_BASE_URL=http://localhost:5173 node tests/browser-buddy.mjs`(로컬 실행기 + FE 서버 필요, `BUDDY_SCREENSHOTS`로 캡처 저장)

## 한계

- KISA 보호나라는 직접 조회하지 않는다. 링크가 NVD 참고 목록에 있을 때만 보여 준다. 벤더 사이트 본문은 읽지 않는다.
- 서버 푸시(SSE) 대신 30초 폴링을 쓴다. gunicorn 스레드를 오래 잡지 않기 위해서다.
- 판정·담당자 지정·재시험 실행은 기존 화면과 API의 규칙을 그대로 따른다. 비서냥은 그 규칙을 바꾸지 않는다.
