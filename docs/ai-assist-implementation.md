# AI 운영 보조 기능

통제 인스턴스 상세와 메인 대시보드에서 사용자가 요청한 시점의 운영 DB 기록을 요약한다. 통제 판정, 증적 검토, 개선과제와 예외의 상태를 변경하지 않는다. 아래 두 화면을 구현하며 알림·전역 검색·자동 조치는 포함하지 않는다. 초기 개인 기획과 일정은 [개발 이력 요약](development-history-summary.md)에 분리했다.

**운영 기본 상태는 비활성화다.** OpenAI Responses·`gpt-6-luna`·일일 $5를 기본 설정으로 선택했다.
가상 데이터 로컬 검증을 먼저 진행하고, 실제 운영 메타데이터 전송은 팀 내부 승인 후 허용한다.
API 키·비용은 홍석현님, AWS 설정·배포는 육은서님이 담당한다. [실연결 가이드](./ai-api-connection-guide.md)를 참고한다.

## 화면과 생성 흐름

| 화면 | 동작 | 출력 |
| --- | --- | --- |
| `/control-items/{itemId}` 개요 | `AI 요약 생성` 한 번 클릭 | 증적·검증·개선·이력 네 카드의 설명, 서버 집계, 근거 |
| `/` 운영 개요 | 2026-10-22부터 대시보드 패널 대신 [AI 비서냥](biseo-nyang-implementation.md)이 담당 | 인스턴스 브리핑 API(`ai-briefing`)는 그대로 남아 있음 |

페이지 진입, 탭 이동, 인스턴스 변경, 새로고침으로 모델을 호출하지 않는다. 처리 중에는 버튼을 비활성화한다. 같은 통제의 탭 이동 동안에는 결과를 유지하며, 대상 변경·페이지 이탈 때 메모리 결과를 지우고 요청을 취소한다. 브라우저의 요청 취소가 이미 시작한 제공자 호출의 과금을 취소한다는 뜻은 아니다.

대시보드의 `AiAssistantSheet`는 열림 상태와 생성 세션을 보관하고, 닫을 때 사라지는 패널 본문은 `AiBriefingContent`로 분리한다. 열기·닫기에는 AI 요청이 발생하지 않고, 닫혀 있는 동안에도 진행 중 요청·결과·기록 변경 표시를 유지한다. 인스턴스 미선택 시 생성할 수 없으며 대시보드 지표 조회 오류가 AI 패널을 제거하지 않는다. 네 결과 영역은 세로로 표시하고 패널 본문만 스크롤한다. 닫기·Esc·바깥 클릭과 포커스 복귀를 지원한다. 통제 상세의 기존 네 카드는 유지한다.

현재 페이지에서 `grc-workflow-changed` 또는 실제 증적 작업의 `grc-evidence-changed` 이벤트를 받으면 기존 결과를 오래된 요약으로 표시한다. 생성 도중 변경된 기록도 같은 표시를 한다. 자동 재생성은 하지 않는다. 다른 브라우저·사용자의 변경을 실시간으로 탐지하는 기능은 없으므로 항상 DB 기준 시각을 함께 확인한다.

기존 고정 `AI Copilot` 문구·샘플 건수·샘플 날짜는 상세 개요에서 제거했다. 생성 전에는 일반 안내와 조회된 검증 결과만 표시한다. 생성 후 네 카드의 설명·집계·근거는 같은 AI 응답의 DB 스냅샷을 사용한다. 별도로 조회한 검증 결과는 별도 문구로 표시하며 카드 설명이나 집계를 덮어쓰지 않는다. 조회 불가 집계는 미조회로 표시하며 0건으로 처리하지 않는다. 도넛의 조각 크기는 준수율이나 진행률이 아니다.

미완료 개선과제에는 재시험 대기(`resolved` 저장 상태, 공개 상태 `pending_retest`)를 포함하며 실제 `closed`만 제외한다. 재시험 대기 항목의 향후 기한·기한 초과는 기존 개선 기한 대신 연결된 알림의 재시험 기한을 사용한다. 통과한 재시험이 있으면 재시험 기한 집계에서 빠지지만 명시적으로 종결할 때까지 미완료 과제로 유지한다. 최신 시험은 `grc.instance_control_states`와 같은 기준으로 DB 기준 시각 이전에 완료된 `passed/failed/blocked/inconclusive` 중 완료 시각·ID 역순으로 선택하며 예정·진행 중 시험을 완료 판정으로 취급하지 않는다. 브리핑 우선순위도 같은 개선과제·시험 조회를 사용한다.

대시보드 AI 입력은 기존 데모 통계나 브라우저 로컬 개선과제가 아니다. 기존 대시보드 조회가 실패해도 선택 인스턴스의 AI 영역은 독립적으로 표시한다. 증적 화면이 `mock` 설정이면 근거의 DB 메타데이터를 펼쳐 볼 수 있지만, 실제 증적처럼 보일 수 있는 탭 이동 링크는 제공하지 않는다. `NEXT_PUBLIC_EVIDENCE_API=live`일 때 관련 작업으로 이동할 수 있다.

## API 계약과 권한

- `POST /api/v1/instance-controls/{instanceControlId}/ai-summary`
- `POST /api/v1/instances/{instanceId}/ai-briefing`

요청 본문과 쿼리는 받지 않는다. 클릭마다 UUID `Idempotency-Key`를 보낸다. 로그인·활성 계정·기존 읽기 범위와 같은 출처의 POST 검사를 유지한다. AI 생성은 읽기 기능이므로 쓰기 역할을 요구하는 기존 가드에서 이 두 operation만 제외한다. 다른 쓰기 API의 권한은 유지한다. 대상이 없거나 읽기 범위 밖이면 동일하게 `404`를 반환한다.

응답은 `status`, `target_id`, `generated_at`, `data_as_of`, `sections`, `references`, `facts`, `unavailable_sources`, `window`를 포함하며 `Cache-Control: no-store`를 설정한다. 통제 섹션 키는 `evidence/verification/improvement/history`, 인스턴스 섹션 키는 `attention/recent_changes/upcoming_actions/priority_controls`다. 정확한 형식은 [OpenAPI](./gapzero-openapi-v1.yaml)를 따른다.

통제 상세의 각 섹션에는 모델 설명인 `summary`와 함께 서버가 DB에서 만든 `details`를 표시한다. 증적명·미완료 요청명, 최신 완료 시험명, 개선과제명, 예외의 관련 과제명, 변경 종류와 관련 기록명을 상태와 함께 설명한다. 예: `증적 ‘패치 현황 보고서’ 외 6건: 검토 승인·유효기간 등 사용 가능 조건을 충족했습니다.` 각 설명의 `reference_ids`를 통해 실제 기록의 근거를 확인할 수 있다. 이름이 없으면 이름 미등록으로 표시하며 이름을 추정하지 않는다.

`외 N건`은 같은 소스·상태의 전체 DB 집계에서 대표 기록 하나를 뺀 값이다. 표본 20건이나 모델이 선택한 근거 수로 계산하지 않는다. 상태별 대표 기록을 표본에 먼저 포함하므로 실패 기록이 많아도 통과/사용 가능 기록을 숨기지 않는다. 설명은 카드당 최대 8개이며 더 많은 상태가 있으면 `details_truncated`로 일부 내역임을 표시한다. 소스 조회 실패와 실제 기록 없음은 기존처럼 구분한다.

최신 완료 시험의 전체 판정과 그 시험에 저장된 검증 소스별 판정을 별도 문장으로 표시한다. `0039`의 `testing.live_verification_snapshot_sources` 인덱스에서 소스 이름과 판정을 읽어 `검증 소스 ‘Trivy’ 외 6개 소스: 통과 상태입니다.`처럼 설명한다. 여기서 개수는 **검증 소스 수**이며 개별 점검·대상 수가 아니다. 인덱스가 없는 과거/수동 시험은 시험명과 전체 판정만 설명한다. 원본 스냅샷 파일을 읽거나 실시간 검증을 다시 실행하지 않는다.

FE API 프록시는 이 두 생성 경로에만 60초 타임아웃을 사용한다. 다른 API의 기존 15초 제한은 유지한다. 프록시가 세션·Origin·Idempotency-Key와 캐시 금지 응답을 전달하는 경로도 테스트한다.

| 결과·오류 | 의미 |
| --- | --- |
| `complete` | 사용 가능한 운영 소스에서 생성 |
| `partial` | 일부 소스 조회 실패. 누락 소스 명시 |
| `insufficient_data` | 실제 운영 기록이 없음. 모델 호출·사용량 예약 없음 |
| `401/403/404` | 로그인·요청 출처·읽기 범위 확인 필요 |
| `409` | 동일 사용자·키의 생성 요청이 이미 예약됨. 응답 재사용·재호출 없음 |
| `422` | 본문·쿼리·요청 키 또는 최소 입력 크기 제한 위반 |
| `429` | 사용자/대상 동시 생성 또는 일일 호출·토큰·예산 제한 |
| `502` | 모델 출력의 형식·문장 길이·숫자·근거 검증 실패 |
| `503` | 비활성화·설정 누락·제공자 또는 DB/사용량 저장소 오류 |

운영 기록 없는 요청은 유료 호출을 하지 않아 요청 키를 저장하지 않는다. 같은 키로 빈 결과를 다시 읽어도 모델 호출이 발생하지 않는다. 오류가 발생해도 제공자 호출을 자동 재시도하지 않는다.

## 실제 데이터 출처

한 요청에서 읽기 전용 `REPEATABLE READ` 트랜잭션과 서울 시간대를 사용한다. 조회 후 연결을 닫고 제공자를 호출한다. 대상·권한 조회는 실패 시 중단하며, 개별 운영 소스는 savepoint로 분리해 일부 조회 실패를 기록 없음으로 바꾸지 않는다.

| 소스 | 기준 |
| --- | --- |
| 증적 | 활성 `control_evidence_links`의 연결 버전. snapshot은 지정 버전, rolling은 사용 가능 버전 우선. 사용 가능 조건은 available·최신 accepted 검토·유효기간 |
| 증적 요청 | accepted/cancelled 이외의 요청과 기한 |
| 검증 | 통제별 최신 완료 `testing.test_runs`. DB 기준 시각 이내의 completed_at 내림차순·ID 내림차순으로 선택. 시험 정의의 이름과 해당 시험의 저장된 소스별 결과를 함께 설명 |
| 개선 | closed 이외의 `workflow.issues`. resolved는 재시험 대기로 포함 |
| 예외 | rejected/expired/cancelled 이외의 예외. 만료·재검토 중 빠른 기한 사용 |
| 변경 이력 | 해당 통제의 `workflow.control_events` |
| 증적 감사 이력 | 해당 인스턴스 audit stream의 통제·증적 연결·요청·연결된 버전 사건. 다른 인스턴스의 사건은 제외 |

집계 건수는 표본 제한 전에 계산한다. 소스당 최근/기한순 기록은 최대 20건, 우선 통제 근거는 최대 3건이다. 입력 한도를 넘으면 표본을 추가로 줄이고 `truncated`를 표시한다. 표본에 없는 사건을 문장으로 추정하지 않는다. 변경/감사 이력은 서로 다른 소스로 표시하며 중복 사건을 합산한 업무 건수로 사용하지 않는다.

최근 변화는 서울 오늘 00시의 7일 전부터 DB 기준 시각까지, 향후 조치는 서울 오늘 00시부터 7일 후 00시 미만까지다. 증적 유효 종료 날짜는 다음 날 서울 00시에 만료하는 것으로 처리한다. 기한 집계는 전체 조회 대상 기준이며 문장의 근거는 제한된 표본이다. 우선 통제는 서버가 미완료 과제의 기한 초과, 최신 시험 실패, 미완료 과제, 미완료 증적 요청 순으로 선택한다. AI가 위험 점수나 준수 판정을 만들지 않는다.

## 모델 입력과 검증

제공자에는 건수·표본 여부·상태·일시·유효기간·불투명 근거 토큰만 전송한다. 실제 대상/기록 ID, 사용자 이름·이메일, 원본 증적, 로그, 파일 경로, 제목·설명·검토 의견·실패 원인의 자유 텍스트는 첫 버전에서 제외한다. 임의 이벤트 문자열도 알려진 상태값으로 제한한다. 따라서 실패 원인의 본문이나 개선 계획의 세부 내용까지 요약하는 기능은 아니다.

모델은 고정 섹션별 짧은 한국어 문장과 근거 토큰을 구조화 출력한다. 서버는 정확한 키·타입, 최대 2문장/400자, 해당 섹션에 속한 근거, 근거 없는 빈 섹션 출력을 검사한다. 숫자·날짜·ID·URL을 모델 문장에 허용하지 않고 서버 집계와 근거 정보에서 표시한다. 준수·합격·인증 완료 등 새로운 결론 문구도 거부한다. 링크와 근거 메타데이터는 서버가 만든다.

통제 상세의 이름·상태별 건수 설명인 `details`는 이 검증을 통과한 뒤 같은 DB 스냅샷에서 서버가 별도로 구성한다. 제목과 검증 소스 이름은 모델 입력에서 계속 제외한다. 화면용 이름은 100자 이내로 제한하고 이메일·URL·비밀값 형식은 가린다. `details`의 숫자는 모델의 추정이 아니라 서버 집계이며 각 문장은 실제 기록의 근거 토큰을 포함한다. 개인정보·원본 로그·검토 의견·실패 사유 전문을 추가 전송하지 않고 기존 요청당 한 번의 모델 호출과 사용량 예약을 유지한다.

이 검증은 형식과 근거 범위를 제한한다. 자연어의 모든 의미를 자동으로 사실 증명하는 것은 아니며, 생성 설명은 실제 기록과 비교해 검토해야 한다. 제공자 요청·응답·비밀키를 로그나 운영 DB에 저장하지 않는다. OpenAI 어댑터는 `store=false`를 사용하지만 이는 제공자의 모든 로그 보존을 없앤다는 보장이 아니다. 활성화 전 선택한 제공자의 [데이터 처리 정책](https://developers.openai.com/api/docs/guides/your-data)을 확인한다. 구조화 요청은 [공식 Structured Outputs 계약](https://developers.openai.com/api/docs/guides/structured-outputs)을 따른다.

## 활성화 설정과 비용 제한

2026-10-05 확정: Responses 유지, `gpt-6-luna`, 전체 일일 예산 기본 $5,
가상 데이터 우선 검증, 실제 운영 메타데이터는 내부 승인 후 전송.
API 키·비용은 홍석현님, AWS 운영 배포는 육은서님이 담당한다.
실행 명령과 키 전달 절차는 [AI 연결 가이드](./ai-api-connection-guide.md)를 따른다.

BE 프로세스 환경변수만 사용한다. `.env`는 애플리케이션이 자동 로딩하지 않으므로 기존 실행 방식으로 전달한다. FE에 비밀키를 넣지 않는다.

| 환경변수 | 설정 |
| --- | --- |
| `GAPZERO_AI_ENABLED` | 기본 `false`; 실제 활성화 때만 `true` |
| `GAPZERO_AI_DATA_POLICY_APPROVED` | 제공자의 데이터 전송·보존 정책 확인 후에만 `true` |
| `GAPZERO_AI_PROVIDER` | 어댑터 키. 현재 기본 어댑터는 `openai` |
| `GAPZERO_AI_MODEL` / `GAPZERO_AI_API_KEY` | 기본 모델 `gpt-6-luna` / BE 비밀키 기본값 없음 |
| `GAPZERO_AI_USER_DAILY_LIMIT` / `GAPZERO_AI_GLOBAL_DAILY_LIMIT` | 조정 가능한 시작값 10 / 50. 서울 날짜별 사용자·전체 호출 제한 |
| `GAPZERO_AI_DAILY_TOKEN_LIMIT` | 전체 일일 예약 토큰 한도. 기본 1260000 |
| `GAPZERO_AI_DAILY_BUDGET_USD` | 전체 일일 예약 비용 한도. 기본 $5, 설정 변경 가능 |
| `GAPZERO_AI_INPUT_USD_PER_MILLION` / `GAPZERO_AI_OUTPUT_USD_PER_MILLION` | Luna 기본 $0.10 / $0.50. 다른 모델은 명시적으로 설정. 자동 가격 조회 없음 |
| `GAPZERO_AI_CACHE_WRITE_USD_PER_MILLION` | Luna 기본 $0.125. 입력과 캐시 쓰기 중 높은 단가로 예약 |
| `GAPZERO_AI_MAX_INPUT_BYTES` | 기본 24000. 지시·스키마·메시지 여유분을 포함한 입력 상한 |
| `GAPZERO_AI_MAX_OUTPUT_TOKENS` | 기본 1200, 허용 128~2000 |
| `GAPZERO_AI_TIMEOUT_SECONDS` | 기본 20, 허용 1~20. 제공자 네트워크 타임아웃 |

요청 전에 입력 바이트로 토큰 상한을 보수적으로 예약하고, 출력 상한과 설정 단가로 비용 상한을 계산한다. 이는 실제 청구액 측정이 아닌 보수적인 사용량 제한이다. 성공·실패·시간 초과 모두 예약 한도를 차감하며 자동 환불하지 않는다. 과금 여부가 불확실한 호출의 재시도를 막는다. 실제 모델 가격이 설정 단가보다 높아지면 설정을 갱신해야 비용 상한의 의미가 유지된다.

`0019_ai_assist_usage.sql`은 `ai_assist.requests`에 사용자·요청 키·대상·시각·예약 비용·처리 상태만 추가한다. PostgreSQL advisory transaction lock으로 여러 워커가 한도와 중복 키를 함께 검사한다. 사용자 또는 동일 대상의 진행 중 호출을 막고 장애로 남은 동시성 예약은 lease 만료 후 해제한다. 일일 비용 차감과 요청 키는 그대로 남는다. 마이그레이션과 런타임 계정의 이 스키마 SELECT/INSERT/UPDATE 권한이 준비되지 않으면 유료 호출 전에 중단한다. 메타데이터는 키 재사용 방지를 위해 자동 삭제하지 않으며 운영 보존 정책은 별도로 결정한다.

새 제공자는 `generate(settings, sections)` 인터페이스를 구현하고 `handlers.py`의 어댑터 선택에 등록하면 된다. 테스트는 `AI_PROVIDER_ADAPTER`, `AI_READER`, `AI_USAGE_STORE` 주입을 사용하며 인메모리 한도 저장소를 운영 기본값으로 쓰지 않는다.

## 검증

팀원 PC의 Python·Node·기존 설치 폴더에 의존하지 않는 검증은 저장소 루트에서 다음과 같이 실행한다. Docker Engine/Docker Desktop의 Linux 컨테이너와 Compose v2, 최초 이미지·패키지 다운로드를 위한 인터넷이 필요하다. 배포와 같은 Node 22·Python 3.14, PostgreSQL 16을 사용한다.

```bash
docker compose -f docker-compose.ai-test.yml build backend frontend-checks
docker compose -f docker-compose.ai-test.yml run --rm backend
docker compose -f docker-compose.ai-test.yml run --rm --no-deps frontend-checks
docker compose -f docker-compose.ai-test.yml --profile integration run --build --rm backend-stack
docker compose -f docker-compose.ai-test.yml --profile browser run --build --rm browser
docker compose -f docker-compose.ai-test.yml --profile integration --profile browser down --volumes
```

각 테스트 명령의 종료 코드가 0인지 확인한다. 실패해도 마지막 정리 명령은 실행한다. 백엔드 테스트는 실제 마이그레이션 전체와 시드를 일회용 DB에 적용한다. 두 사용자 세션의 독립적인 요청 키·사용자 한도, 공유 전체 한도·동시 생성 제한, 비활성 사용자 차단, 사용량 테이블 누락 시 유료 호출 전 중단도 포함한다. 프론트엔드 검증은 전체 `*.test.mjs`·타입·lint 검사와 클린 `npm ci`·배포 빌드를 포함한다.

기본 `backend` 실행은 S3 저장소 준비가 필요한 증적 API·명시적 Prowler E2E 테스트를 건너뛴다. `integration` 프로필의 `backend-stack`은 별도의 S3Mock과 매 실행 새로 만드는 임시 DB에 증적 시드를 준비하고 이 테스트들도 활성화한다. 테스트 DB는 실행 종료 시 삭제하며, 테스트 실패 또는 skip이 하나라도 있으면 0이 아닌 종료 코드를 반환한다. 저장소의 기존 개발 DB와 S3에 접속하지 않는다.

브라우저 프로필은 배포용 FE standalone 서버·FE API 프록시·고정 응답 제공자·임시 DB를 연결한다. 수동 생성, 통제의 네 카드, DB 근거, 기록 변경 표시, 다른 브라우저 세션에 결과가 공유되지 않음, 대상 변경·새로고침 시 결과 초기화와 자동 호출 없음을 검증한다. 대시보드 패널의 미선택 안내, 열기·닫기 무호출, 생성 중 닫기·결과 보존, 닫힌 동안 기록 변경, 키보드·포커스·바깥 클릭, 모바일 크기, 지표 조회 오류·AI 비활성 오류도 확인한다. 이 환경의 테스트 계정은 SSO를 대체하는 fixture이므로 실제 운영 SSO 연동 검증을 대신하지 않는다.

이 Compose 파일은 개발/운영 Compose와 분리된 `gapzero-ai-test` 프로젝트다. 호스트 포트를 열거나 운영 환경변수·인증정보·DB·볼륨을 가져오지 않는다. DB 데이터는 tmpfs에만 존재하고 manifest 볼륨도 정리 명령으로 삭제된다. 고정 응답 제공자를 주입하므로 모델 키나 유료 호출은 필요 없다. 기존 개발 DB를 삭제하는 명령이 아니다.

로컬 도구를 직접 사용하는 경우에는 다음 명령을 사용할 수 있다.

```bash
PYTHONPATH=BE python -m unittest discover -s BE/tests -v
cd FE
npm run test:ai
npx tsc --noEmit
npm run lint
npm run build
```

실제 마이그레이션·권한 범위·snapshot 버전·업무 테이블 무변경·여러 연결의 사용량 예약 테스트는 loopback 전용 `FRAMEWORK_TEST_ADMIN_DSN`을 지정한다. 테스트가 일회용 DB를 생성·삭제하므로 운영 DB 주소는 사용하지 않는다. 모델 호출은 고정 테스트 응답으로 대체한다.

브라우저 검증은 같은 로컬 DSN으로 `BE/tests/ai_assist_fixture_server.py`를 실행하고, `AI_TEST_MANIFEST`에 임시 manifest 파일 경로를 지정한다. FE에는 `GRC_API_ORIGIN=http://127.0.0.1:5081`을 전달해 5181 포트로 실행한다. 같은 manifest 경로와 필요 시 `PLAYWRIGHT_MODULE`을 지정해 `FE/tests/browser-ai-assist.mjs`를 실행하면 수동 생성·네 카드·근거·오래된 결과·대상 변경·빈 자료·새로고침 시 자동 호출 없음을 확인한다. 이 서버는 가짜 제공자와 테스트 계정만 쓰는 개발용 fixture이며 배포 실행 파일이 아니다.

AI는 [현행 SAML·담당자 정책](saml-assignee-authorization.md)을 따른다. SAML 허용 목록·세션과 서버가 확인한 읽기 범위를 사용하며 기존 DB 역할이나 디렉터리 상태만으로 새로운 실행 권한·즉시 차단을 추정하지 않는다. 업무 담당자 검사와 AI 사용량 한도는 별개다.

클린 설치 시 현재 lockfile의 `npm audit` 결과와 실제 노출·업데이트 호환성을 따로 검토한다. 과거 경고 수는 [개발 이력 요약](development-history-summary.md)에 기록하며 현재 취약점 수로 재사용하지 않는다. 검증 과정에서 자동 의존성 업데이트나 `npm audit fix --force`는 실행하지 않는다.

운영 활성화 전에는 홍석현님의 키 등록, 가상 데이터 실API 검증, `0019` 적용·앱 권한 확인,
실제 운영 메타데이터 전송의 팀 내부 승인, 실제 SSO 세션의 근거 이동 확인이 남는다.
키가 없는 자동 검증은 고정 제공자를 사용하며 실제 OpenAI 연결 검증의 성공을 의미하지 않는다.
