# AI 비서냥 (상주형 보안 비서)

GapZer0의 모든 화면 오른쪽 아래에 비서냥이 앉아 있다. 비서냥은 매일 쌓이는 판정·기한·증적을 계속 확인하다가 **로그인한 사람이 오늘 먼저 볼 일 3건**을 골라 먼저 말을 건다. 121개 통제 어디서든 **길잡이**를 열면 왜 그런 판정인지, 우리 인프라·절차의 어디를 어떻게 고치는지, 고친 뒤 무엇으로 다시 확인되는지를 보여 준다. 초안까지 준비한다. 순위와 길잡이는 규칙과 검토된 플레이북이 만들고, 판정과 쓰기는 사람이 한다.

물어보면 비서냥은 **에이전트**로 일한다. 지금 보는 화면과 질문을 받아 계획을 세우고, 권한 안에서 기록·길잡이·[GapZer0 가이드라인](https://docs.whs4-gapzer0.kro.kr)·공개 정보를 차례로 읽는다. 그다음 근거를 붙여 답하고, 바꿀 일은 승인 대기 초안으로 내놓는다. 할 일 목록은 AI가 규칙 순위를 기준으로 다시 정렬하고 첫 작업을 제안한다. 아래 "에이전트" 절을 본다.

기획 배경과 레퍼런스는 프로젝트 문서에 있다.
- `claude/biseo-nyang-pivot-plan-2026-10-22.md`(1차)
- `claude/biseo-nyang-guide-plan-v2-2026-10-22.md`(길잡이)
- `claude/biseo-nyang-agent-plan-v3-2026-10-23.md`(에이전트)
- `claude/biseo-nyang-agent-ux-research-2026-10-23.md`(조사) 기존 [AI 운영 보조 기능](ai-assist-implementation.md)의 통제 요약은 그대로 두었다. 대시보드의 운영 브리핑 패널은 비서냥으로 바꿨다.

## 화면

| 요소 | 동작 |
| --- | --- |
| 런처 | 오른쪽 아래에 앉아 있는 "반반 치즈"(주황 모자에 흰 얼굴의 고양이). 스스로 돌아다니지 않는다. 배지는 오늘 할 일 수(최대 3)이고, 기한 초과나 미판정 실패가 있으면 빨간색이다. |
| 말풍선 | 브라우저 세션당 한 번 인사하고, 이후에는 새로 들어온 항목이 있을 때만 먼저 말한다. 새 1순위가 생기면 제자리에서 한 번 뛴다. 15초 뒤 사라진다. |
| 어디예요? | 말풍선의 항목이 지금 화면에 있으면(`data-buddy-target="control:<id>"`) [어디예요?]가 뜬다. 누르면 그 카드의 오른쪽 위 모서리로 한 번 뛰어가 앉고 7초 뒤(또는 [돌아가]·Esc) 돌아온다. "위치 알려 줄 때 움직이기"를 끄거나 `prefers-reduced-motion`이면 고양이는 움직이지 않고 카드 테두리만 깜박인다. 화면에 없으면 [지금 볼게요]로 패널을 연다. |
| 길잡이 | 오늘 할 일·대화·통제 상세 머리글의 [어떻게 고치나요?]에서 연다. 패널 안에서 열리므로 화면 배치는 바뀌지 않는다. 아래 "길잡이" 절 참고. |
| 표정 | 기한 초과=걱정(!), 미판정 실패=식은땀, 할 일 없음=반짝 웃음, 확인 중=생각(?), 밤 22~07시=졸림(zzz), 쓰다듬기=하트. |
| 패널 | 화면을 가리지 않는 오른쪽 도킹 패널이다. 비서냥 머리글(내 담당/전체) 아래에 **대화**와 **오늘 할 일** 탭이 있고, 입력창은 맨 아래에 있다. 런처로 열면 대화, 말풍선으로 열면 오늘 할 일이 열린다. |
| 이 화면 | 대화 탭 맨 위 카드다. 서버가 지금 화면에서 계산한 사실(예: 사내 관리의 불안정한 수집 원천과 필요한 설정)과 그 화면에 맞는 추천 질문을 보여 준다. 대화가 시작되면 사실은 접힌다. |
| 대화 | 질문 하나가 실행(run) 하나다. 비서냥의 계획, 도구 단계마다 한 줄과 "살펴본 것"(출처), 답, 근거 칩, 초안 제안, 이어서 물어볼 질문을 보여 준다. 진행 중에는 단계가 0.6초마다 차례로 나타난다. 바닥 칩은 "AI가 계획" 또는 "규칙으로 계획"이다. |
| 문맥 칩 | 입력창 위의 "이 화면: 사내 관리 ×". ×를 누르면 다음 질문은 화면 정보 없이 간다. |
| 기억 | "이 대화를 기억해요 · 요청 n개"와 [새 대화]. 대화는 사람별로 서버에 남는다. |
| 오늘 할 일 | 상태 막대(기한 초과·판정 기다리는 실패·재시험 대기·기한/만료 임박), "비서냥 순서 / 규칙 순서" 전환, 맨 위 "먼저 이것부터" 카드가 있다. 항목마다 순위, 통제 번호, AI가 붙인 이유(또는 규칙 문장), 이유 칩, 규칙 순위와 다르면 "규칙 N위" 배지, [길잡이] [초안] [열기]가 있다. 효과 지표와 설정은 "효과와 설정"에 접혀 있다. |
| 초안 | 길잡이·오늘 할 일·대화의 초안 제안에서 [검토하고 승인]을 누르면 같은 대화상자가 열린다. 고친 뒤 [승인하고 등록]을 눌러야 기존 쓰기 API가 실행된다. 담당자가 아니면 버튼이 꺼진다. |
| 숨기기 | "잠깐 숨기기"를 누르면 작은 알약 버튼으로 줄어든다. 이 설정은 이 브라우저에만 기억된다. |
| 물고기(선택) | 기본은 꺼져 있다. 켜면 오늘 **통과한 시험으로 닫힌 실패** 수만큼 물고기를 보여 준다(`effect.verified_today`). 연속 기록·순위표는 없다. |

`prefers-reduced-motion`이면 깜박임·귀·꼬리·말풍선·점프 애니메이션을 끈다. 모바일(40rem 이하)에서는 패널이 화면 아래를 채운다.

패널·길잡이·초안·참고 카드는 GRC가 쓰는 shadcn 컴포넌트로만 만든다: Card, Tabs, ToggleGroup, Item, Badge, Alert, Collapsible, Progress, Empty, Message·Bubble, Spinner, Switch. 판정 색은 `judgment-*` 토큰을 쓴다(`components/buddy/buddy-ui.tsx`의 `ToneBadge`). `globals.css`에 남은 비서냥 전용 CSS는 고양이 그림, 도크·런처·말풍선, 패널 위치, 점프·깜박임 애니메이션뿐이다.

목록 화면은 사람이 고른 기록을 `announceBuddySelection`으로 알린다(통제 카탈로그의 열린 통제, 개선·예외의 선택 과제, 증적 관리의 열린 증적, 사내 관리의 선택 증적). 브라우저 밖으로 나가는 것은 화면 이름, 12자리 기록 ID, 통제 키, 제목뿐이다.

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

## 길잡이 (`gapzero/buddy/guide/`)

길잡이는 모델이 아니라 규칙이 만든다. 한 통제의 길잡이는 한 번의 `READ ONLY` 트랜잭션에서 읽은 기록과 검토된 플레이북으로 조립한다. 외부 서비스나 증적 저장소는 부르지 않는다.

| 부분 | 내용 | 출처 |
| --- | --- | --- |
| 왜 이런 판정인가요 | 원인별 묶음: 실제 위반, 증적 없음, 체크리스트 미확인, 증적 반려·만료·기한, 개선 기한 초과, 재시험 대기, 예외 재검토, 연동 설정 없음, 권한 부족, 연결 실패, 원천 없음·오래됨, 범위 미완, 형식 오류, 원인 미확인. 묶음마다 건수, 설명, 필요한 설정 이름·권한, 관측(최대 8건)을 보여 준다. | 최신 자동 수집의 **실패 이유 색인**(0044), 수동 체크리스트, 증적 검토, 개선과제·증적 요청·예외 |
| 이렇게 고쳐요 | 최대 12단계. 원인마다 먼저 공평하게 나눈 뒤 남는 칸을 앞 원인에 준다. 원인 안에서는 구체적인 순서대로 고른다: ① 우리 조직의 고칠 곳 지도 ② 관리대장 규칙(파일·탭·열) ③ 수집 원천별 플레이북(원천마다 두 단계씩 번갈아) ④ 통제 플레이북 ⑤ 원인별 기본. | `playbooks/*.json`, 고칠 곳 지도 |
| 확인 | 마지막 단계는 항상 다시 확인하는 방법이다: 다음 자동 수집(예정 시각), 같은 이름으로 다시 올리기, 체크리스트 저장, 재시험, 새 증적 검토. | 원인·관리대장 종류 |
| 고칠 곳 | 저장소 경로·클래스·구성 요소(검토한 커밋으로 GitHub 링크), Drive 파일·탭·열, 외부 콘솔 화면, GapZer0 연동 설정 이름. 반영 경로(PR·배포)와 자산 번호를 함께 적는다. | 기본 지도(코드) + 인스턴스별 버전(DB) |
| 통과 조건 | 검증 프로필의 통과 기준, 관리대장 규칙(지금 어긋난 규칙 표시), 문서 존재 점검, 체크리스트, 증적 요구사항 | 카탈로그·검증 정의 |
| 다음에 할 일 | 개선과제로 넘기기, 예외로 검토하기, 조치 시작, 재시험 요청, 증적 요청 초안. **변경 요청 문구**는 저장소 변경 요청에 붙여 넣을 본문이다. 저장소가 공개일 수 있으므로 관측 원문(서버 이름, 주소, 계정)은 넣지 않는다. | 업무 기록 |
| 참고 | ISMS-P 인증기준(항목명), 공개 식별자(CVE·GHSA·CWE·Prowler 점검), 허용된 문서 링크 | 카탈로그 매핑, 플레이북 |

### 실패 이유 색인 (마이그레이션 `0044_buddy_guide.sql`)

자동 수집 시험의 `finding_summary`는 건수뿐이고, 이유는 증적 저장소의 스냅샷 JSON에만 있다. 그래서 스냅샷을 저장할 때 문제 관측(실패·보류, 최대 200건)을 `testing.live_verification_snapshot_findings`에 함께 적는다. 각 행에는 원천, 대상, 요약, 원인(`cause`), 필요한 설정 이름(`setup_keys`)이 들어간다. 이 표와 `..._finding_scans`는 바꿀 수 없다(트리거). 이전 스냅샷은 스냅샷 워커가 원천 색인처럼 한 번씩 채운다(`index_missing_snapshot_findings`). 저장소를 읽지 못하면 다음 실행 때 다시 시도한다. 원인은 수집기가 `cause`를 주면 그대로 쓰고, 없으면 문구로 분류한다(`verification/findings.py`).

같은 색인으로 피드의 실패 설명과 개선과제 초안의 "검증 실패 내용"도 건수 대신 실제 이유를 보여 준다.

### 플레이북 (`gapzero/buddy/guide/playbooks/`)

| 파일 | 내용 |
| --- | --- |
| `causes.json` | 17개 원인의 이름, 설명, 기본 단계, 확인 방법 |
| `sources.json` | 수집기가 내는 55개 원천 이름별·원인별 단계, 필요한 설정·권한, 공개 식별자, 문서 링크 |
| `ledger_kinds.json` | 10가지 관리대장 규칙 종류별 고치는 법과 확인 방법(실제 판정 코드와 같은 말로) |
| `controls.json` | 121개 통제의 중요한 이유, 흔한 원인, 통제 고유 단계, 영향, 선행 조건, 하지 말 것, 공개 식별자, 링크 |
| `fix_locations_seed.json` | 기본 고칠 곳 지도 361곳(검토 커밋 `fe3ed5d`의 virtual_chibbo 기준). `confirmed`는 코드·설정에서 확인한 것, `inferred`는 코드로 추정한 것이다. |
| `isms_p_items.json` | ISMS-P 인증기준 번호와 항목명 |

`python -m gapzero.buddy.guide.playbook_schema`가 모든 파일을 검사한다: 길이, 자리표시자, 허용 문서 호스트(https), 공개 식별자 형식, 사내 식별자(IP·계정 ID·ARN·이메일 등) 금지. 문서 링크는 작성할 때 실제로 열어 확인한 것만 넣었다. KISA 자료는 공공누리 4유형이라 링크와 요약만 쓰고, 고시 본문만 인용한다.

### 고칠 곳 지도

기본 지도는 코드(시드)에 있고, 인스턴스마다 덮어쓰기·추가·숨기기를 `buddy.fix_location_versions`에 버전으로 쌓는다(추가만 가능, 트리거로 수정·삭제 금지). 저장은 그 통제의 담당자만 할 수 있고, Idempotency-Key와 편집자가 본 버전(`base_version`)이 필요하다. 그사이 다른 사람이 고쳤으면 409다. 이 지도는 변경 요청 문구에도 들어가므로 비밀값과 서버 주소를 적지 않도록 화면에서 안내한다.

### 공개 식별자 조회 (`references.py`)

| 종류 | 보내는 곳 | 보내는 것 |
| --- | --- | --- |
| CVE | services.nvd.nist.gov | `cveId=CVE-…` (기존 패치 리서처) |
| GHSA | api.osv.dev | `/v1/vulns/GHSA-…` |
| CWE | cwe-api.mitre.org | `/api/v1/cwe/weakness/<번호>` |
| Prowler 점검 | hub.prowler.com | `/api/check/<점검 ID>` |

식별자는 엄격한 형식에 맞아야 하고 템플릿 URL 하나만 나간다. 리다이렉트를 따르지 않고 크기·시간 제한을 둔다. 화면에는 실제로 보낸 경로를 보여 준다. 응답은 정해진 필드만 읽고 지시문·마크업을 지운다. 링크는 허용 문서 호스트만 https로 남긴다. 식별자별로 7일 캐시(`buddy.reference_cache`)하고, 하루 상한은 CVE 조회와 함께 센다. 없는 식별자는 6시간, 실패한 호스트는 10분(거절이면 30분) 다시 묻지 않는다. 원문은 영어 그대로 "영문 원문"으로 표시하고 기계 번역하지 않는다. Prowler Hub 내용은 Apache-2.0 출처를 붙인다.

### 쉬운 말로 보기 (`polish.py`)

AI는 **검토된 플레이북 단계의 문장만** 다듬는다. 모델에 가는 것은 값을 채우기 전의 플레이북 문장이고, 영문·숫자·자리표시자·조직 이름(인스턴스·사람 이름과 그 첫 단어)은 모두 `⟦n⟧` 토큰으로 바꾼다. 조직이 직접 적은 고칠 곳 단계는 보내지 않는다. 결과는 토큰을 같은 횟수로 지켰고, 숫자·링크·판정어를 새로 넣지 않았고, 짧을 때만 쓴다. 아니면 그 단계는 원래 문장을 쓴다. 받아들인 문장은 프로세스 안에 문장별로 캐시한다. AI가 꺼져 있거나 한도를 넘으면 "원래 문장을 보여 드려요"라고 말한다.

## 에이전트 (`gapzero/buddy/agent/`)

### 실행 흐름

1. `POST /buddy/agent/runs {question, context, thread_id?}`를 부르면 실행을 만들고 바로 202를 돌려준다. 실행은 백그라운드 스레드(최대 4개)에서 돈다. 한 사람은 실행을 한 번에 하나만 가질 수 있다(그 밖에는 409 `BUDDY_AGENT_BUSY`, 3분 지나면 끝난 것으로 본다).
2. 서버가 화면 문맥을 계산한다(`pages.py`, 모델 없음). 대화 기억(최근 6발화)과 최근 실행의 관련 통제 키(focus)도 함께 쓴다.
3. AI가 켜져 있고 한도 안이면 **LLM 루프**를 돈다(`runner.py`). 모델은 매 턴 `{plan, action}` JSON(strict schema)을 낸다. `action.kind`는 `tool`(도구 이름과 인자) 또는 `answer`(답, 인용 출처 ID, 초안 참조, 이어질 질문)다. 도구는 최대 5번, 답은 1번이다.
4. 각 도구의 결과는 `buddy.agent_steps`에 한 단계로 남는다. FE는 0.6초마다 `GET /buddy/agent/runs/{runId}`로 진행을 그린다.
5. 답을 검증한다. 하나라도 걸리면 같은 관찰로 **규칙 에이전트**(`rules.py`)가 답하고, 그 사실을 바닥 칩에 적는다. AI가 꺼져 있거나 한도를 넘어도 규칙 에이전트가 같은 도구로 답한다.
   - 모르는 토큰이 없다.
   - 모델이 만든 링크가 없다.
   - 판정을 단정하는 말이 없다(`VERDICT`).
   - 숫자는 읽은 것 안에 있어야 한다. 12 이하의 작은 수만 예외다.
   - 1500자 이하다.

### 도구 (`tools.py`, 모두 읽기 전용, 사용자 범위)

| 도구 | 하는 일 |
| --- | --- |
| `page_context` | 지금 화면의 사실과 기록 |
| `work_queue(filter, scope)` | 피드 항목(기한 초과·임박·실패·증적·검토·재시험) |
| `find_controls(query)` | 질문에 맞는 통제(가이드라인 색인 검색) |
| `control_guide(control_key\|instance_control_id)` | 길잡이 요약: 원인, 단계, 확인, 고칠 곳, 초안 |
| `guideline_search(query, control_key)` | GapZer0 가이드라인 본문 검색 |
| `connection_health(instance_id)` | 최근 스냅샷 기준 불안정한 수집 원천 |
| `public_lookup(id)` | 공개 식별자 조회(기존 `references.py`, 공개 ID만 밖으로 나간다) |
| `prepare_draft(kind, target_id)` | 승인 대기 초안(기존 `drafts.py`). 승인은 도구로 주지 않는다. |

### 가림(masking, `masking.py`)

실행마다 `Masker` 하나를 쓴다. 같은 값(대소문자 무시)은 같은 타입 토큰이 된다(`⟦HOST1⟧`, `⟦IP1⟧`, `⟦PERSON1⟧`, `⟦ORG1⟧`, `⟦ACCOUNT1⟧`…). 같은 값에 같은 토큰을 써야 모델이 여러 단계에서 같은 대상을 따라갈 수 있다.
- 가리는 대상: 인스턴스·조직 이름, 사람 이름, 그리고 아웃바운드 가드가 찾는 모든 사내 식별자.
- 가리지 않는 것: 통제 키, 규칙 ID, CVE·GHSA. 공개 어휘로 보호한다.
- 토큰을 되돌리는 곳: 화면에 보일 때, 그리고 도구 인자로 쓸 때. 12자리 기록 ID도 계정 번호처럼 가려지고, 모델이 토큰을 돌려주면 그 자리에서 되돌린다.
- 탐지 정규식의 경계는 ASCII로 정했다. 그래서 "chibbo-prod-db와"처럼 한글 조사가 붙은 식별자도 잡는다. 이 수정은 기존 아웃바운드 가드에도 적용된다.
- 도구 결과의 문자열은 지시처럼 읽히는 문장을 지우고 길이를 자른 뒤 모델에 보낸다.

### 화면 문맥 (`pages.py`)

브라우저는 URL에서 읽은 화면 이름과 ID만 보낸다(`lib/buddy-page-context.ts`). 서버는 알려진 키와 형식만 남긴다(`clean_context`).

| 화면 | 비서냥이 아는 것 |
| --- | --- |
| 운영 개요·인스턴스 목록 | 내 큐 집계와 상위 3건 |
| 인스턴스 상세 | 판정 분포, 이 인스턴스의 불안정한 수집 원천 |
| 통제 상세 | 길잡이 요약(원인, 첫 단계, 확인), 가이드라인 링크 |
| 프레임워크 항목·통제 카탈로그 | 가이드라인의 이행 단계·증적, 내 인스턴스의 해당 통제 상태 |
| 증적 관리·감사 증적 묶음 | 2주 안에 만료되는 증적, 반려·보완 요청, 선택한 증적의 연결 통제 |
| **사내 관리** | 최근 스냅샷에서 불안정한 수집 원천(아래 원인)과 필요한 설정 이름, 실패 통제가 많은 증적. 지도에서 고른 증적(연결 통제·실패 수)이나 수집 원천(연결 상태)을 맨 위에 둔다. |
| 개선·예외 | 기한 지난 개선과제, 재시험 단계, 2주 안에 재검토할 예외 |

사내 관리의 불안정 원인은 다음과 같다: 설정 없음, 권한 부족, 연결 실패, 원천 없음, 오래됨, 범위 미완, 형식 오류, 미연결, 수집 밀림. "수집 밀림"은 `snapshots.next_scheduled_at`이 지났는데 새 스냅샷이 없는 경우다.

### 기억 (`store.py`, 마이그레이션 `0045_buddy_agent.sql`)

- `buddy.agent_threads`: 사람별 대화.
- `buddy.agent_messages`: 질문과 답. 추가만 된다.
- `buddy.agent_runs`: 질문, 화면 문맥, 방식, 상태, 답.
- `buddy.agent_steps`: 계획·도구·답 단계. 추가만 된다.

모델에는 최근 6발화를 가려서 보낸다. 다른 사람의 실행과 대화는 읽을 수 없다(404). [새 대화]는 새 스레드를 만든다.

### 할 일 AI 정렬 (`queue.py`, `POST /buddy/queue/order`)

모델은 가린 항목만 본다: 종류, 통제 키, 규칙 순위·점수, 이유, 기한까지 남은 일수, 심각도, KEV 여부, 할 수 있는 동작. 모델은 모든 항목을 한 번씩 담은 순서와 항목별 이유, 첫 작업 하나를 낸다. 아래 검증을 하나라도 통과하지 못하면 결과 전체를 버리고 규칙 순서를 쓴다.
- 이유에는 그 항목의 사실 안에 있는 숫자만 쓴다.
- 판정어와 링크를 쓰지 않는다.
- 어떤 항목도 규칙 순위에서 4칸 넘게 움직이지 않는다.
- 기한이 지난 일은 아래로 내려가지 않는다.
- 첫 작업은 그 항목에 있는 동작(길잡이·초안·열기) 중 하나다.

결과는 피드 지문별로 `buddy.queue_orders`에 캐시한다. 화면에는 AI 순서와 함께 "규칙 N위"를 보여 주고, "규칙 순서"로 바로 돌아갈 수 있다.

### 비용

실행 한 번은 AI 요청 한 건으로 예약된다(`operation='buddy_agent'`). 입력·출력·시간 한도는 호출 6번분이다. 사람별·전체 하루 상한에 `GAPZERO_BUDDY_AGENT_DAILY_LIMIT`(기본 40)를 더한다. 큐 정렬은 피드가 바뀔 때만 한 번 부른다(`operation='buddy_queue'`).

## 쉬운 말 중간다리 (`gapzero/buddy/glossary/`)

비서냥이 읽는 기록에는 수집 원천 이름(`NetBox network baseline`), 원인 코드, 설정 키(`NETBOX_API_TOKEN`), 보안 약어(KEV, CVSS)가 그대로 들어 있다. 비서냥은 이것을 처음 보는 사람도 읽을 수 있는 말로 옮긴다. 기술 이름은 사람이 직접 입력해야 할 때만 괄호 안에 남긴다.

**용어 사전.** 사전 항목은 네 군데에서 온다. 모든 풀이는 사람이 쓰거나 검토한 글이고, 모델이 만든 문장은 없다.

| 출처 | 내용 |
| --- | --- |
| `terms.json` | 시스템·보안 용어·GapZer0 상태 81개, 수집 원천 55개의 쉬운 이름, 원인 19개의 "무엇이 / 할 일" |
| 길잡이 플레이북 `causes.json` | 원인 설명 |
| GapZer0 가이드라인 "주요 용어" 쪽 | 문서 링크 포함 |
| 설정 키 풀이 | 이름의 앞(시스템)과 뒤(접속 주소·접속 토큰·인증서 묶음…)를 나눠 만든다 |

`find()`는 글에 나온 용어를 찾는다.
- 순서: 설정 키를 먼저 찾고, 그다음 시스템, 보안 용어, 원인, 상태 순이다.
- 한글 용어는 단어 시작에서만 찾는다. 그래서 "리포트" 안의 "포트"는 잡지 않는다.
- 늘 쓰는 말(증적, 인스턴스)은 사람이 물을 때만 풀이한다.

**수집 원천 상태 문장.** `describe_health()`·`group_health()`는 불안정한 수집 원천을 "무엇이 / 할 일" 한 줄로 쓰고, 같은 문제끼리 묶는다. "이 화면" 사실, 규칙 답, 모델에 보내는 관찰이 모두 같은 문장을 쓴다.

| 예전 | 지금 |
| --- | --- |
| `NetBox network baseline: 연동 설정 없음 4, 미연결 1, 수집이 밀림 1 · 필요한 설정 NETBOX_API_TOKEN, …` | `네트워크 자산 대장의 승인 기준선(NetBox): 접속 설정이 비어 있어 아직 확인을 못 하고 있어요. NetBox 접속 주소·접속 토큰·기준선 범위 ID 등을 연동 설정 화면에서 채워야 해요` |

**프롬프트.** `runner.INSTRUCTIONS`는 비서냥의 첫째 일을 "기술 기록과 사람 사이의 중간다리"로 정한다. 답의 형식은 다음과 같다.

1. 첫 줄은 일상어로 무슨 일인지 쓴다. 도구 이름, 코드, 영어 약어는 쓰지 않는다.
2. 업무에 어떤 영향인지 1~2문장으로 쓴다.
3. `할 일` 아래에 번호를 붙여 3개까지 쓴다. 쉬운 말을 먼저 쓰고, 정확한 이름은 괄호 안에 넣는다.
4. 기술 용어가 처음 나오면 `glossary` 항목으로 짧게 풀이한다. 정의를 지어내지 않는다.
5. 원본 목록이나 "라벨 숫자" 쌍을 그대로 붙이지 않고, 비슷한 것끼리 묶는다.

프롬프트에는 나쁜 예와 좋은 예가 함께 들어 있다. 모델에 보내는 것과 화면에 보이는 것은 다음과 같다.
- 모델은 가린 글에서 찾은 용어 사전 최대 20개를 함께 받는다. 사전 항목에 링크는 넣지 않는다.
- 모델은 쓴 용어의 ID를 `terms`에 담는다. 화면에는 받은 사전에 있던 ID만 "용어 풀이"로 보인다(최대 6개). 사전 풀이 속 숫자는 답 검증에서 "읽은 숫자"로 친다.
- 큐 정렬 이유, "왜 먼저야" 한마디, 쉬운 말로 보기 프롬프트에도 같은 규칙을 넣었다(예: KEV 대신 "실제 공격에 쓰이는 취약점이라 먼저예요").

**AI가 꺼져 있을 때.** 규칙 에이전트와 로컬 데모 플래너도 같은 형식으로 답한다: 요약, 의미, `할 일`, 괄호 속 설정 이름.

**화면.** 답은 문단·목록·`할 일` 머리로 나눠 보여 준다(`AnswerText`). 답 아래와 길잡이 머리글 아래에는 "용어 풀이: NetBox · 접속 주소 …"가 접혀 있다(`TermList`). 가이드라인 용어에는 문서 링크가 붙는다.

## GapZer0 가이드라인 색인 (`gapzero/buddy/guideline/`)

[docs.whs4-gapzer0.kro.kr](https://docs.whs4-gapzer0.kro.kr)의 원본 저장소 `whs4-GapZer0/GapZer0_Guideline`(Jekyll GitBook)을 색인한 `guideline_index.json`을 저장소에 함께 둔다. 실행 중에는 외부 요청을 하지 않는다.
- 121개 통제마다 다음 필드를 담는다: 목적, 통제 문장, 적용 조건, 범위, 법령(링크), 책임, 이해관계자, ISMS-P·CSF 매핑, Implementation Guide 단계, Evidence.
- 용어집·활용 방법·자가 진단 등 21쪽도 담는다.
- 인용 링크는 kramdown 자동 앵커로 만든다(예: `…/controls/identity-access-management/common/#iam-c-03`).

검색(`search.py`)은 한글 2글자 조각과 영문 단어에 대한 BM25다. 동의어를 더하고 제목에는 가중치 2를 준다. 길잡이에는 "GapZer0 가이드라인 기준" 절(목적, 적용 조건, 책임, 이행 단계, 남길 증적, 관련 법령, 문서 링크)이 들어간다.

문서가 바뀌면 저장소를 받아 다시 만든다. 결과 파일에는 원본 커밋이 기록된다.

```bash
git clone https://github.com/whs4-GapZer0/GapZer0_Guideline /tmp/guideline
cd BE && python -m gapzero.buddy.guideline.sync /tmp/guideline
```

플레이북 링크 허용 호스트에 `docs.whs4-gapzer0.kro.kr`을 더했다. 길잡이가 플레이북 링크를 버리던 문제(`guards.allowed_reference`를 잘못 쓰던 것)도 `engine.doc_link`로 고쳤다.

## 하네스(가드레일)

| 장치 | 위험(OWASP LLM 2026) | 구현 |
| --- | --- | --- |
| 판정 엔진 | LLM03 권한 남용 | 피드·대화·초안은 `READ ONLY` 트랜잭션에서만 읽는다. 비서냥 API에는 업무 테이블을 바꾸는 코드 경로가 없다. |
| 아웃바운드 가드 (`guards.py`) | LLM02 사내 정보 유출 | 외부 요청은 `https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-…` 템플릿 하나뿐이다. 질문이나 실패 근거에서 IP·호스트명·사내 도메인·이메일·계정 ID·ARN·비밀값·인스턴스/사용자 이름을 탐지해 걸러 낸다. 기록에는 범주만 남기고 원문은 남기지 않는다. |
| 인바운드 가드 | LLM01 오염된 지시, LLM07 오답 | 정해진 필드만 읽는다: 설명, CVSS, KEV, CWE, CPE 범위, 참고 링크. 지시처럼 읽히는 문장과 HTML은 지운다. 링크는 허용 도메인(NVD·CVE.org·CISA·KISA)이나 NVD의 Patch·Vendor Advisory·Mitigation 태그가 붙은 것만 남기고, Exploit·Broken Link는 버린다. 링크는 모두 https로 바꿔 내보내고, FE도 https가 아니면 받지 않는다. 정해진 모양이 아닌 응답은 통째로 쓰지 않는다(`malformed`). 조치 단계는 모델이 아니라 이 필드로 규칙이 만든다. |
| 승인 게이트 (`drafts.py`) | LLM03 | 초안은 기존 API 요청 데이터일 뿐이다(`requires_approval: true`). 사람이 승인하면 FE가 Idempotency-Key를 붙여 기존 쓰기 API를 부르고, 그 API가 담당자를 다시 검사한다. 키는 창 하나에 하나라서, 응답을 못 받고 다시 눌러도 두 번 등록되지 않는다. 읽을 수 없는 인스턴스의 대상은 상태와 관계없이 404다. 409는 범위 안의 대상에만 돌려준다. |
| 에이전트 도구 (`agent/tools.py`) | LLM06 과도한 권한 | 도구는 모두 읽기 전용이고 로그인한 사람의 범위 안에서만 돈다. 인자는 문서화된 이름의 짧은 문자열만 받는다. 범용 SQL·임의 URL·셸·승인 API는 도구로 주지 않는다. 초안은 승인 대기로만 나온다. |
| 가림·답 검증 (`agent/masking.py`, `runner.py`) | LLM02, LLM07 | 사내 식별자는 타입 토큰으로 가린다. 모르는 토큰, 모델이 만든 링크, 판정 단정, 읽지 않은 숫자가 있으면 답을 버리고 규칙 답을 쓴다. 모델의 추론 전문은 보이지 않고 단계 라벨만 보인다. |
| AI 한마디 (`narrator.py`, 선택) | LLM07 | `GAPZERO_AI_*`가 켜져 있을 때만 쓴다. 불투명 토큰과 신호 코드만 보내 "왜 먼저인지"를 한 문장으로 받는다. NFKC 정규화 뒤 숫자·한글 수사·판정어를 막고, 실패하면 규칙 문장으로 대신한다. 예산은 기존 `ai_assist.requests`를 함께 쓴다(`operation='buddy'`). |

## API (OpenAPI `Buddy` 태그)

| 경로 | 설명 |
| --- | --- |
| `GET /buddy/feed?scope=mine\|all` | 순위가 매겨진 항목(최대 10), 상태 집계, 표정(`happy`·`normal`·`worried`·`sweat`), 효과 지표, `fingerprint`. ETag와 304를 지원한다. |
| `POST /buddy/ask {question}` | 의도(`research`·`control`·`why`·`due`·`today`·`thanks`·`help`)와 답을 돌려준다. 질문 속 사내 식별자는 `kept_inside`에 범주로만 알린다. |
| `POST /buddy/research {query}` | 첫 번째 CVE만 조회한다. `status`는 `fresh`·`cached`·`fixture`·`disabled`·`rate_limited`·`unavailable`·`not_found`·`blocked`·`no_identifier` 중 하나다. `outbound.sent`에는 실제로 보낸 값만 들어간다. |
| `POST /buddy/drafts {kind, target_id}` | `issue_from_alert`(POST /issues), `exception_from_alert`(POST /exceptions), `issue_start`·`retest_request`(POST /issues/{id}/status-transitions), `evidence_request`(POST /evidence-requests) 초안을 만든다. 개선과제·예외 초안의 내용에는 길잡이 단계와 고칠 곳이 들어간다. 예외 초안의 사유는 비워 두어 담당자가 직접 적어야 하고, 보완 통제는 그 종류를 고를 때만 필요하다. |
| `GET /buddy/guide/{instanceControlId}` | 길잡이. 읽을 수 없는 인스턴스의 통제는 404다. |
| `POST /buddy/guide/{instanceControlId}/fix-locations` | 고칠 곳 지도의 새 버전(담당자만, Idempotency-Key, `base_version`). 201·403·404·409·422. |
| `POST /buddy/guide/{instanceControlId}/polish` | 쉬운 말로 보기. `source`는 `ai` 또는 `rules`. |
| `POST /buddy/references {id: "kind:identifier"}` | 공개 식별자 하나를 조회한다. `outbound`에는 호스트와 실제로 보낸 경로만 들어간다. |
| `POST /buddy/agent/runs {question, context, thread_id?, new_thread?}` | 에이전트 실행을 시작한다. 202 `{run_id, thread_id, status: "running"}`. 409 `BUDDY_AGENT_BUSY`. |
| `GET /buddy/agent/runs/{runId}` | 실행 상태, 단계(`plan`·`tool`·`answer`·`note`, 라벨, 출처), 답(본문, 인용, 초안 제안, 이어질 질문, 방식). |
| `GET /buddy/agent/thread`, `POST /buddy/agent/thread` | 최근 대화(실행 최대 12개) 읽기, 새 대화 시작(201). |
| `POST /buddy/page-context {context}` | 화면 문맥: 사실(최대 8, 어조·앱 안 링크), 기록, 추천 질문, 가이드라인 출처. |
| `POST /buddy/queue/order {scope}` | 할 일 AI 정렬: `source`(`ai`·`rules`), 순서와 이유, 규칙 순위, 첫 작업. |

효과 지표는 다음 세 가지다.
- 지난 90일 동안 실패가 시작된 커밋부터 첫 통과 커밋까지 걸린 평균 일수
- 지금 기한을 넘긴 건수
- 최근 30일 동안 아웃바운드 가드가 막거나 걸러 낸 건수. 로그인한 사람 본인의 질문만 센다.

피드의 항목마다 `{"type": "guide", "target_id": 통제 ID}` 동작이 붙고, `effect.verified_today`(오늘 통과로 닫힌 실패 수)가 더해졌다. 통제 번호 질문의 답에는 길잡이 요약(`guide`: 첫 세 단계와 확인 방법)이 들어간다.

DB를 읽지 못하면 모든 비서냥 API가 503 `BUDDY_DATA_UNAVAILABLE`을 돌려준다.

## 설정

| 환경변수 | 기본값 | 의미 |
| --- | --- | --- |
| `GAPZERO_BUDDY_WEB_RESEARCH` | `false` | `true`일 때만 NVD를 조회한다. 꺼져 있으면 캐시된 결과만 보여 준다. |
| `GAPZERO_BUDDY_RESEARCH_DAILY_LIMIT` | `40` | 사람별 하루 외부 조회 상한. 백그라운드 보강은 이 값의 3배까지 쓴다. |
| `GAPZERO_BUDDY_NVD_API_KEY` | 없음 | NVD 공개 API 키(선택). 조회 한도를 늘린다. |
| `GAPZERO_BUDDY_REFERENCE_SOURCES` | `osv,mitre,prowler_hub` | 켜 둘 공개 식별자 출처. CVE(NVD)는 `GAPZERO_BUDDY_WEB_RESEARCH`를 따른다. |
| `GAPZERO_AI_*` | 기존과 같음 | 켜져 있으면 에이전트가 LLM으로 계획하고, 할 일을 AI로 정렬하고, "왜 먼저야?"에 AI 한마디를 쓰고, 길잡이의 "쉬운 말로 보기"를 쓸 수 있다. 꺼져 있으면 모두 규칙으로 동작한다. |
| `GAPZERO_BUDDY_AGENT_DAILY_LIMIT` | `40` | 에이전트 실행에 더해 주는 사람별 하루 AI 요청 상한. |

마이그레이션 `0043_buddy_harness.sql`은 다음을 만든다.
- `buddy.cve_cache`: 공개 CVE 필드
- `buddy.guard_events`: 방향, 결정, 범주, 호스트, CVE 번호만 기록하며 원문은 남기지 않는다.
- `ai_assist.requests.operation`에 `buddy` 값을 추가한다.

마이그레이션 `0044_buddy_guide.sql`은 실패 이유 색인 두 표, `buddy.fix_location_versions`, `buddy.reference_cache`를 만들고 `buddy.guard_events`에 `identifier`(예: `prowler:s3_bucket_public_access`)를 더한다.

마이그레이션 `0045_buddy_agent.sql`은 `buddy.agent_threads`, `buddy.agent_runs`, `buddy.agent_steps`(추가만), `buddy.agent_messages`(추가만), `buddy.queue_orders`를 만들고 `ai_assist.requests.operation`에 `buddy_agent`, `buddy_queue`를 더한다.

## 로컬에서 확인하기

```bash
docker compose -f docker-compose.ai-local.yml up -d --wait   # 127.0.0.1:15441 가상 PostgreSQL
python BE/buddy_local.py --reset                              # 마이그레이션 + 덱 장면 시드 + http://127.0.0.1:5081
python BE/buddy_local.py --reset --stub-ai                    # 위와 같고, 에이전트를 로컬 데모 플래너로 돌린다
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
- CON-C-02: Google Drive 관리대장 규칙 `CON-C-02.5`(반기 복구 시험) 위반

자동 수집 장면(IAM-C-03, TVM-C-01, SNS-C-01, TVM-E-03, IEM-C-07, CON-C-02)은 실제 스냅샷과 같은 모양이다: 건수만 적힌 시험 결과, 스냅샷 문서, 원천 색인, 실패 이유 색인. 로컬에는 증적 버킷이 없으므로 `buddy_local.py`가 데모 DB의 `gapzero.buddy_demo_objects`에서 `synthetic/` 문서만 대신 읽어 준다.

`--stub-ai`를 주면 키 없이 에이전트 경로 전체를 확인할 수 있다: 계획, 도구 호출, 가림, 답 검증, 인용, 초안 제안, 큐 정렬 가드. `BE/buddy_stub_ai.py`의 고정 규칙이 모델 대신 답하고, 모든 계획은 "데모 플래너"로 시작한다. **모델이 아니다.** 실제 모델로 보려면 `GAPZERO_AI_*`를 설정하고 `--stub-ai` 없이 실행한다. 이 옵션이 없고 AI 설정도 없으면 규칙 에이전트가 답한다("규칙으로 계획").

`--offline`을 주면 NVD와 공개 식별자 출처를 부르지 않고 `BE/tests/fixtures/nvd`·`BE/tests/fixtures/references`의 실제 응답 사본을 쓴다. 화면에는 "오프라인 예시 데이터"로 표시된다. `--check`는 피드를 출력하고 끝난다. 승인하면 데모 DB에 실제로 쓰이므로 다시 시작할 때는 `--reset`을 쓴다.

## 검증

- BE: `test_buddy_glossary`(모든 수집 원천·원인·설정 키에 쉬운 말이 있음, 풀이에 숫자·링크 없음, 단어 경계, 상태 문장, 프롬프트 규칙), `test_buddy_agent`(가림·검증·규칙 계획), `test_buddy_agent_postgres`(화면 문맥·규칙 에이전트·초안 제안·모델 루프 가림과 인용·검증 실패 시 규칙 답·기억과 사생활·실행 하나씩·큐 정렬 검증과 캐시·로컬 데모 플래너 전체 경로), `test_buddy`(가드·파서·우선순위·내레이터·HTTP), `test_buddy_postgres`(실제 마이그레이션·범위·읽기 전용·보강·승인 흐름·예외 초안), `test_buddy_guide_postgres`(길잡이·고칠 곳 버전·쉬운 말로 보기·공개 조회), `test_buddy_guide_coverage`(121개 통제 전부, 모든 원천×원인 조합이 화면 제약 안), `test_buddy_references`, `test_snapshot_findings`. Postgres 테스트는 `FRAMEWORK_TEST_ADMIN_DSN`이 필요하다.
- FE: `npm run test:ai`(buddy.test.mjs: 화면 문맥 URL 매핑, 실행·출처 스키마, 큐 정렬 동작 제한 포함), `npx tsc --noEmit`, `npm run lint`, `npm run build`, `npm run qa:design-system`
- 브라우저: `GRC_TEST_BASE_URL=http://localhost:5173 node tests/browser-buddy.mjs`(`buddy_local.py --reset --stub-ai` + FE 서버 필요, `BUDDY_SCREENSHOTS`로 캡처 저장)

## 한계

- KISA 보호나라는 직접 조회하지 않는다. 링크가 NVD 참고 목록에 있을 때만 보여 준다. 벤더 사이트 본문은 읽지 않는다.
- 기본 고칠 곳 지도 중 46곳은 코드로 추정한 것(`inferred`)이다. 특히 기본 NACL, Entra·GitHub·NetBox·Wazuh·ThingsBoard 콘솔 경로는 실제 계정·화면에서 확인하지 않았다. 담당자가 화면에서 고치면 그 인스턴스의 버전으로 남는다.
- 관측 행에 `connection_state="unconnected"`를 남기는 수집기만 15분 재시도(setup_retry) 대상이다. 그 밖의 연동 설정 문제는 '검증 결과 저장'을 누르거나 다음 정기 수집을 기다려야 한다고 길잡이가 안내한다.
- SCF-C-01은 Prowler 기준선 행이 늘 보류로 남게 되어 있어 지금은 통과할 수 없다. 길잡이가 그렇게 말한다.
- 일부 원천의 권한 이름은 문서를 열 수 없어 단계 문장에만 적고 `permissions` 목록에는 넣지 않았다(Wazuh, NetBox, GitHub 일부, Azure Backup).
- 서버 푸시(SSE) 대신 30초 폴링을 쓴다. gunicorn 스레드를 오래 잡지 않기 위해서다.
- 판정·담당자 지정·재시험 실행은 기존 화면과 API의 규칙을 그대로 따른다. 비서냥은 그 규칙을 바꾸지 않는다.
- 에이전트의 LLM 경로는 로컬 데모 플래너와 각본 모델(테스트)로만 검증했다. 실제 모델의 계획 품질은 키를 넣고 확인해야 한다. 검증에 걸리면 규칙 답으로 돌아간다.
- 가이드라인 색인은 커밋 `72cebf0` 기준이다. 문서가 바뀌면 `sync`로 다시 만들어야 한다. 실행 중에 문서 사이트를 읽지는 않는다.
- 실행은 프로세스 안의 스레드에서 돈다. 서버가 실행 도중 재시작되면 그 실행은 3분 뒤 끝난 것으로 보고 새로 물을 수 있다.
- 비서냥은 먼저 말을 걸 때 지금처럼 규칙만 쓴다. 화면에 들어올 때마다 AI를 부르지 않는다.
