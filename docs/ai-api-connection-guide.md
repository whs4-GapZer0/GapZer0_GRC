# AI API 실연결 및 로컬 검증

확정 기준: OpenAI Responses API 유지, `gpt-6-luna`, 전체 일일 예산 기본 **$5**.
가상 데이터로 먼저 검증하고 실제 운영 메타데이터는 팀 내부 승인 후 전송한다.
원본 문서·개인정보는 전송하지 않는다. **홍석현**님이 OpenAI API 키·비용을 관리하고,
**AWS 서버 담당 팀원**이 서버 설정과 운영 배포를 담당한다.

## 구현 범위

기존 통제 상세의 `AI 요약 생성`과 운영 개요의 `운영 브리핑 생성` 버튼을 사용한다.
두 내부 POST API가 서버 DB 메타데이터를 정규화한 뒤 OpenAI를 호출한다. 조회/패널 열기는 유료 호출을 만들지 않는다.
자유 질문형 챗봇과 원본 문서 검색은 이 작업의 범위에 포함되지 않는다.

`gpt-6-luna`에는 일반 처리(`service_tier=default`)와 `reasoning.effort=none`을 명시한다. 비서냥 에이전트의 계획 단계(`buddy_agent_step`)만 `low`다(`provider.TASK_EFFORT`).
GPT-6 모델은 한 응답에 어시스턴트 메시지를 둘 낼 수 있다(`phase: commentary` 중간 설명과 `phase: final_answer` 최종 답). `final_answer` 메시지만 답으로 읽고, 거절이 하나라도 있으면 전체를 버린다. 2026-10-24 이전 코드는 출력 텍스트가 둘이면 실패로 처리해서 **AI를 켜도 모든 호출이 실패했다.**
`store=false`, strict JSON schema, 섹션별 근거 검증 및 자동 재시도 없음 정책을 유지한다.
키와 제공자 원문은 브라우저나 오류 안내에 전달하지 않는다. FE에는 고정된 오류 코드에 맞는 한국어 안내만 표시한다.

2026-10-05 확인 단가: 100만 토큰당 입력 $0.10, 캐시 쓰기 $0.125, 출력 $0.50.
입력 전체를 더 높은 캐시 쓰기 단가로 예약하므로 캐시 할인 여부에 의존하지 않는다.
전체 요청 JSON의 UTF-8 크기와 메시지 여유분을 제한하고 출력 상한을 더해 비용을 예약한다.
기본 요청당 최대 예약은 **25,200토큰 / $0.0036**이다. 실제 청구액은 이 예약과 다를 수 있다.
[모델·단가](https://developers.openai.com/api/docs/models/gpt-6-luna), [캐시 쓰기 과금](https://developers.openai.com/api/docs/guides/prompt-caching)

## 설정

운영 서버는 `BE/.env`를 자동 로딩하지 않는다. 로컬 일반 개발 예시는 `BE/.env.example`에 있다.
새 가상 검증 실행기는 해당 파일을 읽지 않고 전용 로컬 DB와 프로세스 환경만 사용한다.

| 환경변수 | 기본값 / 의미 |
| --- | --- |
| `GAPZERO_AI_ENABLED` | `false`; 운영 활성화 |
| `GAPZERO_AI_DATA_POLICY_APPROVED` | `false`; 실제 운영 메타데이터 전송·보관 정책 승인 |
| `GAPZERO_AI_PROVIDER` / `GAPZERO_AI_MODEL` | `openai` / `gpt-6-luna` |
| `GAPZERO_AI_API_KEY` | 기본값 없음. 홍석현님이 관리하는 전용 API 프로젝트의 키 |
| `GAPZERO_AI_DAILY_BUDGET_USD` | `5`; 전체 일일 예약 비용, 추후 변경 가능 |
| `GAPZERO_AI_USER_DAILY_LIMIT` / `GAPZERO_AI_GLOBAL_DAILY_LIMIT` | `10` / `50`; 조정 가능한 보수적 시작값 |
| `GAPZERO_AI_DAILY_TOKEN_LIMIT` | `1260000`; 전체 일일 예약 토큰 |
| `GAPZERO_AI_INPUT_USD_PER_MILLION` | `0.10` |
| `GAPZERO_AI_CACHE_WRITE_USD_PER_MILLION` | `0.125` |
| `GAPZERO_AI_OUTPUT_USD_PER_MILLION` | `0.50` |
| `GAPZERO_AI_MAX_INPUT_BYTES` / `GAPZERO_AI_MAX_OUTPUT_TOKENS` | `24000` / `1200` |
| `GAPZERO_AI_TIMEOUT_SECONDS` | `20` |

호출·토큰·금액 제한 중 먼저 도달한 제한이 적용된다. 기본 50회는 예약 비용 합계 최대 $0.18이므로 $5를 반드시 쓰는 설정이 아니다.
서울 날짜별로 검사하고 한국시간 자정에 다음 날짜로 넘어간다. 여러 API 워커는 PostgreSQL 잠금과 동일 사용량 테이블을 공유한다.
이미 호출했거나 과금 여부가 불확실한 실패·시간 초과는 환불하지 않는다. 재시작으로 사용량을 초기화하지 않는다.

이 한도는 **같은 DB에 기록하는 GRC API 호출**을 제어한다. 다른 서비스/PC/DB에서 같은 API 프로젝트를 사용하는 비용까지 합산하지 못한다.
실API 로컬 검증은 홍석현님이 관리하는 하나의 검증 환경에서 진행하고, OpenAI 프로젝트 사용량과 예약 기록을 함께 확인한다.
모델을 바꾸면 입력·캐시 쓰기·출력 단가를 모두 지정한다. 알려진 Luna 단가보다 낮게 설정하면 활성화를 거부한다.
가격 변경 시 설정 단가도 갱신한다. AWS 비용·세금·다른 API 호출은 이 $5 제한에 포함되지 않는다.

## 1. 로컬 가상 DB 준비

Windows에서는 Docker Desktop의 Linux 컨테이너만 준비하면 아래 스크립트가
Python 3.14 검증 이미지를 빌드하고 전용 PostgreSQL을 준비한다.
로컬 Python이나 `BE/.venv` 의존성을 바꾸지 않는다.

```powershell
# 저장소 루트
./scripts/test-ai-openai.ps1 -Mode Check
./scripts/test-ai-openai.ps1 -Mode Fixture
```

`Check`는 생성 없이 준비 상태를 확인하고, `Fixture`는 두 내부 API를 가짜 제공자로 검증한다.
둘 다 OpenAI 키를 전달하지 않으며 유료 호출을 만들지 않는다.
가상 예약은 기존 전용 볼륨에 유지된다.

직접 설치하여 실행하는 경우:

Python 3.14, Node.js 22 이상, Docker Desktop의 Linux 컨테이너와 Compose v2를 사용한다.
아래 명령은 저장소 루트에서 실행한다. 일반 개발 DB와 분리된 `gapzero-ai-local` 프로젝트이며 `127.0.0.1:15441`만 연다.

```powershell
python -m venv BE/.venv
BE/.venv/Scripts/python.exe -m pip install -r BE/requirements-dev.txt
docker compose -f docker-compose.ai-local.yml up -d --wait
BE/.venv/Scripts/python.exe BE/ai_assist_local.py --check
BE/.venv/Scripts/python.exe BE/ai_assist_local.py --smoke
```

최초 실행은 고정 이름 `gapzero_ai_synthetic` DB에 실제 마이그레이션과 가상 사용자·인스턴스·증적 상태·실패 시험을 만든다.
기존 DB가 가상 검증 표식을 갖고 있지 않으면 사용을 거부한다. RDS 주소와 일반 개발 DB 이름도 거부한다.
원본 파일은 만들거나 업로드하지 않는다. 검증 서버는 고정 가상 데이터의 조회와 AI 생성만 허용한다.

`--check`는 설정·스키마·오늘의 예약을 확인하고 모델을 호출하지 않는다.
`--smoke`는 고정 응답 제공자로 두 실제 내부 API를 각 한 번 검증한다. 출력의 `http_status=200`, `result=complete`, 종료 코드 0을 확인한다.
가짜 제공자도 기존 예약 경로를 거치므로 호출 횟수와 예약 금액에는 포함되지만 실제 OpenAI 요금은 발생하지 않는다.

사용량은 별도 named volume에 유지된다. 검증이 끝나면 아래 명령으로 서버만 중지한다.
`down --volumes`로 볼륨을 삭제하면 당일 예약도 사라지므로 실API 검증 중에는 사용하지 않는다.

```powershell
docker compose -f docker-compose.ai-local.yml stop
```

## 2. 화면 연결

가짜 응답부터 확인한다. 첫 터미널:

```powershell
BE/.venv/Scripts/python.exe BE/ai_assist_local.py
```

다른 터미널:

```powershell
cd FE
$env:GRC_API_ORIGIN = 'http://127.0.0.1:5081'
$env:NEXT_PUBLIC_EVIDENCE_API = 'live'
npm ci
npm run dev
```

`http://localhost:5173`의 인스턴스 목록에서 `AI 가상 데이터 검증`을 선택한다.
운영 브리핑과 통제 상세의 AI 요약 생성, 네 섹션, DB 기준 시각과 근거를 확인한다.
메인 페이지의 기존 데모 통계/브라우저 과제는 AI 입력으로 전송하지 않는다.
가상 증적은 상태만 존재하므로 원본 파일 다운로드는 제공하지 않는다.

## 3. 실제 OpenAI 연결 검증 — 홍석현님

전용 OpenAI 프로젝트 키를 발급한다. 키는 채팅·GitHub·FE `.env`에 붙여넣지 않는다.
Docker 실행 스크립트는 `GAPZERO_AI_API_KEY`의 프로세스 환경, Windows 사용자 환경 순서로
키를 확인하고, 없으면 숨김 입력을 요청한다. 키 값은 명령줄 인자나 빌드 인자로 넣지 않는다.

```powershell
./scripts/test-ai-openai.ps1 -Mode Live
# 자동 실행에서는 숨김 입력을 기다리지 않고, 키가 없으면 호출 전에 종료한다.
./scripts/test-ai-openai.ps1 -Mode Live -NonInteractive
```

`Live`만 실제 OpenAI를 호출하며, 전용 가상 DB의 메타데이터로 최대 두 번 호출한다.
각 결과에는 상태 코드, 결과 상태와 `elapsed_ms`를 표시한다. 생성 문장 원문은 출력하지 않는다.
실패 시 자동 재시도하지 않으며, 키가 없으면 이미지 빌드와 DB 준비 전 종료한다.
스크립트는 사용한 프로세스 키를 실행 전 상태로 복원하고 사용자 환경변수는 변경하지 않는다.

실패 결과의 `result`는 내부 오류 코드다. `AI_PROVIDER_UNAVAILABLE`일 때는 로컬 검증에만
`provider_diagnostic`을 추가하여 OpenAI HTTP 상태, 허용된 오류 코드·타입·파라미터·누락 권한을 표시한다.
키, 오류 메시지 원문, 모델 입력/응답, 응답 헤더는 출력하지 않으며 운영 API 오류 응답에는 추가하지 않는다.

| 진단 | 확인할 내용 |
| --- | --- |
| `401` / `invalid_api_key` | 입력한 키의 프로젝트, 유효 여부, 폐기 여부 |
| `401` 또는 `403` / `missing_scopes` | 표시된 권한과 프로젝트 사용자 역할. 권한 변경 후 반영 시간을 두고 확인 |
| `404` / `model_not_found` | 같은 프로젝트 키로 해당 모델에 접근할 수 있는지 |
| `429` / `insufficient_quota` 또는 `credit_balance_exhausted` | OpenAI 크레딧과 조직·프로젝트 사용 한도 |
| `429` / `rate_limit_exceeded` | OpenAI 분당 토큰·호출 한도 |
| `400` / `param` | 표시된 요청 필드의 모델 지원 여부 및 스키마 |
| `tls_certificate_error`, `dns_error`, `connection_error`, `timeout` | 테스트 컨테이너의 인증서·DNS·HTTPS 연결 |
| `invalid_response` | 응답 JSON, 완료 상태 또는 거절 여부. 유료 요청 이후 발생할 수 있음 |

원인을 확인하고 수정한 뒤 다시 실행한다. `reserved_today_usd`는 가짜 호출과 실패도 포함하는
애플리케이션의 보수적 예약 금액이며 실제 OpenAI 청구액이 아니다. 실패해도 예약은 유지한다.
진단 출력만으로 원인이 확인되지 않으면 원문 로그나 키 대신 안전한 진단 결과를 공유한다.
OpenAI 오류 및 권한 기준: [오류 코드](https://developers.openai.com/api/docs/guides/error-codes),
[프로젝트 권한](https://developers.openai.com/api/docs/guides/rbac).

직접 설치한 Python을 사용하는 경우에는 아래 PowerShell 명령으로 키 입력을 가리고,
프로세스 환경에만 전달한 뒤 제거한다.
한 번의 live smoke는 가상 메타데이터로 최대 두 유료 호출을 실행한다. 실패 시 자동 재시도하지 않는다.

```powershell
$taskAiKey = Read-Host 'OpenAI 프로젝트 API 키' -AsSecureString
$taskAiPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($taskAiKey)
try {
    $env:GAPZERO_AI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($taskAiPointer)
    BE/.venv/Scripts/python.exe BE/ai_assist_local.py --live --smoke
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($taskAiPointer)
    Remove-Item Env:\GAPZERO_AI_API_KEY -ErrorAction SilentlyContinue
}
```

화면으로 확인하려면 같은 `try` 블록에서 마지막 Python 명령을 `BE/ai_assist_local.py --live`로 바꾼다.
`--live`가 없으면 키가 있어도 가짜 제공자를 사용한다. 로컬에서 가상 데이터 전송을 허용하는 설정은 해당 프로세스에만 적용되며 운영 승인을 바꾸지 않는다.
키가 없으면 실API 검증을 시작하지 않는다. 모델의 실제 계정 접근 권한·지연·한국어 출력 품질은 이 단계에서 확인한다.

검증 결과는 실행 시각, 두 API의 상태 코드·결과 상태, 모델명, 예약 금액, 응답 시간 및 화면 근거 일치 여부로 남긴다.
키와 모델 입력/응답 원문은 검증 로그에 남기지 않는다.

## 4. AWS 배포 준비 — AWS 서버 담당 팀원

`infra/aws/bootstrap.yml`에 독립 비밀값 `gapzero/ai-assist`를 추가했다. 초기값은 AI 비활성화다.
EC2 런타임 역할에는 해당 비밀값의 읽기만 허용하고, GitHub 배포 역할에는 AI 키를 쓰는 권한을 추가하지 않는다.
기존 TLS/SAML 비밀값과 분리하여 일반 배포가 AI 키와 예산을 덮어쓰지 않는다.

고정 SSM 문서는 EC2에서 비밀값을 직접 읽고, 네트워크 없는 API 컨테이너에서 JSON을 검증한다.
검증 완료 후 임시 0600 env 파일을 `gapzero-api`에만 전달하고 삭제한다. 프론트엔드와 스케줄러에는 전달하지 않는다.
잘못된 설정은 실행 중 API 컨테이너를 중지하기 전에 거부한다. SSM 명령 파라미터/이미지 빌드 인자/CI 로그에는 키를 넣지 않는다.
EC2 또는 Docker 관리자 권한으로는 실행 중 컨테이너 환경을 볼 수 있으므로 해당 권한은 기존 운영 담당 범위로 유지한다.

### 운영 화면에 “AI 기능이 아직 활성화되지 않았습니다”가 표시될 때

이 안내는 백엔드의 `AI_DISABLED` 오류이며 실행 중 API 컨테이너의 `GAPZERO_AI_ENABLED`가
`true`로 적용되지 않았다는 뜻이다. 프론트엔드에서 생성 기능을 막는 별도 활성화 스위치는 없다.
로컬 `Live`의 숨김 키 입력은 그 로컬 프로세스에만 적용되고 AWS 비밀값이나 서버 설정을 변경하지 않는다.

최신 점검 코드가 포함된 이미지를 배포한 뒤 아래 명령으로 **실행 중 컨테이너**의 상태를 확인한다.
DB 및 OpenAI에 접속하지 않고 활성화·전송 승인·키 존재 여부와 설정 유효성만 출력한다.

```bash
docker exec gapzero-api python ai_assist_check.py --config-only
```

| 결과 | 서버 담당자의 조치 |
| --- | --- |
| `enabled=false` / `AI_DISABLED` | `gapzero/ai-assist`의 `GAPZERO_AI_ENABLED`를 확인하고 재배포 |
| `data_policy_approved=false` | 팀의 운영 데이터 전송 승인 확인 후 비밀값에 승인 설정 반영 |
| `api_key_present=false` | 키 관리 담당자가 준비한 실제 프로젝트 키를 비밀값에 등록하고 재배포 |
| `AI_NOT_CONFIGURED` | 모델·키·예산·단가 등 비밀값의 설정 형식과 값 확인 |
| `configuration_ready=true` | 아래 전체 준비 상태 검사로 DB 마이그레이션과 사용량 권한까지 확인 |

CloudFormation의 AI 비밀값·EC2 읽기 권한·SSM 문서를 먼저 적용해야 한다.
`main` 푸시만으로 이 인프라는 갱신되지 않는다. 비밀값 수정 후에는 기존 배포 워크플로를 다시
실행하여 API 컨테이너를 재생성한다. **기존 컨테이너의 단순 재시작은 변경된 비밀값을 읽지 않는다.**
Secrets Manager 값이 활성화 상태여도 컨테이너가 비활성 상태이면 SSM 문서 버전과 이미지 revision,
비밀값 ARN 및 API의 env 파일 주입 경로를 확인한다. 키 확인을 위해 환경변수 전체를 출력하지 않는다.

첫 적용 순서:

1. 로컬 가상 실API 검증 결과를 확인한다.
2. CloudFormation 변경 세트를 생성해 새 비밀값, 해당 비밀값의 읽기 권한, 고정 SSM 문서 변경만 포함하는지 확인한 뒤 적용한다. 기존 EC2/RDS 교체는 이 작업에 필요하지 않다.
3. 이후 앱 이미지를 배포한다. `main` push는 현재 워크플로에서 마이그레이션을 실행한다. 템플릿 파일의 커밋만으로 CloudFormation이 자동 갱신되지는 않는다.
4. `0019_ai_assist_usage.sql` 및 런타임 계정의 사용량 권한을 아래 명령으로 확인한다.
5. 실제 운영 메타데이터 전송 범위와 제공자 보관 정책의 팀 내부 승인을 기록한다.
6. 홍석현님이 준비한 키와 합의한 한도를 AWS 담당자가 Secrets Manager에 아래 형식으로 등록하고 앱을 재배포한다.
7. 활성 사용자 SSO 세션으로 승인된 대상 하나를 수동 생성하고 근거·한도·오류 안내를 확인한다.

API 컨테이너의 읽기 전용 준비 상태 점검:

```bash
docker exec gapzero-api python ai_assist_check.py --schema-only
# 활성화 후 모델/한도 설정도 검사. OpenAI 호출은 하지 않는다.
docker exec gapzero-api python ai_assist_check.py
```

Secrets Manager JSON 형식(이 예시는 키가 비어 있어 활성화 검증에 통과하지 않는다):

```json
{
  "schema_version": 1,
  "GAPZERO_AI_ENABLED": "true",
  "GAPZERO_AI_DATA_POLICY_APPROVED": "true",
  "GAPZERO_AI_PROVIDER": "openai",
  "GAPZERO_AI_MODEL": "gpt-6-luna",
  "GAPZERO_AI_API_KEY": "",
  "GAPZERO_AI_DAILY_BUDGET_USD": "5",
  "GAPZERO_AI_USER_DAILY_LIMIT": "10",
  "GAPZERO_AI_GLOBAL_DAILY_LIMIT": "50",
  "GAPZERO_AI_DAILY_TOKEN_LIMIT": "1260000",
  "GAPZERO_AI_INPUT_USD_PER_MILLION": "0.10",
  "GAPZERO_AI_CACHE_WRITE_USD_PER_MILLION": "0.125",
  "GAPZERO_AI_OUTPUT_USD_PER_MILLION": "0.50"
}
```

### 비서냥 에이전트와 함께 켤 때의 권장값

비서냥 에이전트·할 일 AI 정렬·왜 먼저야·쉬운 말로 보기도 같은 키와 같은 사용량 표를 쓴다. 호출 횟수 상한은 **기능을 가리지 않고 사람별·전체로 합산**한다. 기본값(사람 10회, 전체 50회)이면 비서냥에 열 번 물은 사람은 그날 할 일 AI 정렬과 AI 요약이 규칙으로 돌아간다. 에이전트 실행 한 번은 최악의 경우(6회 호출 × 32KB 입력 + 2000토큰 출력)로 약 20만 토큰·$0.03을 먼저 예약하고, 끝나면 낮춘다. 응답에 사용량이 온 호출은 그 값(실측 평균 실행당 약 1만 토큰)으로, 실패했거나 사용량이 없는 호출은 그 한 번의 최악(약 3만4천 토큰·$0.005)으로, 하지 않은 호출은 0으로 친다. 그래서 공급자 장애로 실행이 계속 실패하면 실행마다 약 3만4천 토큰이 그날 남는다. 기본 126만이면 약 30번, 권장 500만이면 약 140번 실패하면 그날(서울 자정까지) 조직 전체의 AI 기능(AI 요약 포함)이 규칙으로 돌아간다. 실행 중인 예약(약 20만)도 상한 안에 들어가야 하므로 기본 126만으로는 동시에 몇 건만 돌 수 있다. 팀 규모(10명 이내) 기준 권장값:

| 설정 | 권장값 | 이유 |
| --- | --- | --- |
| `GAPZERO_AI_USER_DAILY_LIMIT` | `60` | 사람별 모든 AI 기능 호출 합계. 비서냥은 이 값과 `GAPZERO_BUDDY_AGENT_DAILY_LIMIT`(기본 40) 중 큰 값까지 쓸 수 있어서, 비서냥만 따로 낮게 묶을 수는 없다. 60이면 한 사람이 하루 60번 안에서 비서냥·정렬·요약을 함께 쓴다(기본 10이면 비서냥 열 번에 정렬·요약까지 멈춘다) |
| `GAPZERO_AI_GLOBAL_DAILY_LIMIT` | `600` | 전체 호출 횟수. 금액 상한이 먼저 걸리도록 넉넉히 |
| `GAPZERO_AI_DAILY_TOKEN_LIMIT` | `5000000` | 실행 중인 예약(약 20만), 그날 실제 사용량, 실패한 호출이 남기는 예약(호출당 약 3만4천)을 함께 담도록 |
| `GAPZERO_AI_DAILY_BUDGET_USD` | `5` | 그대로. 실측 비용은 비서냥 1회 약 $0.0015 |

나머지 값(모델, 단가, 입력·출력 상한, 시간 제한)은 위 JSON 그대로 둔다. 비서냥의 한 단계는 출력과 입력 상한으로 관리자 값과 2000토큰·32KB 중 큰 값을 쓰고, 예약도 그 값으로 한다.

**적용 순서:** 이 수정(최종 답 메시지 처리)이 들어간 이미지를 먼저 배포한 뒤 비밀값을 켠다. 수정 전 이미지에서 켜면 모든 AI 호출이 실패하고 비서냥은 "AI 응답을 받지 못해 규칙으로 마무리했어요"만 보인다. 켠 뒤에는 비서냥 패널 답 아래 칩이 "AI가 계획"인지 확인한다. "규칙으로 계획" 옆의 안내 문구가 원인을 알려 준다(꺼짐·전송 승인 없음·설정 오류·한도·응답 실패).

예산 변경은 비밀값의 `GAPZERO_AI_DAILY_BUDGET_USD`를 바꾸고 재배포해 적용한다. 기존 당일 예약은 유지된다.
중지하려면 `GAPZERO_AI_ENABLED=false`로 바꾸고 재배포한다. 이미 보낸 요청의 과금 취소나 사용량 삭제는 하지 않는다.

## 데이터 범위와 보관

모델에는 정해진 상태값·건수·날짜·유효 여부와 불투명 근거 토큰만 전송한다.
사용자 이름/이메일, 실제 대상·기록 ID, 자유 텍스트, 원본 증적, 로그, 경로와 비밀값은 정규화 과정에서 제외한다.
API는 기본적으로 학습에 사용되지 않지만 악용 방지 로그 등은 보관될 수 있다. `store=false`를 무보관 보장으로 해석하지 않는다.
[공식 데이터 정책](https://developers.openai.com/api/docs/guides/your-data)

## 자동 검증

```powershell
$env:PYTHONPATH = 'BE;BE/tests'
BE/.venv/Scripts/python.exe -m unittest discover -s BE/tests -p 'test_ai_assist*.py' -v
BE/.venv/Scripts/python.exe -m unittest discover -s BE/tests -p 'test_deployment_secret_boundary.py' -v
cd FE
npm run test:ai
npx tsc --noEmit
npm run lint
npm run build
```

실제 PostgreSQL 예약·동시 호출 테스트는 기존 `docker-compose.ai-test.yml`로도 실행할 수 있다.
실API 호출을 대체하는 테스트와 실제 OpenAI 연결 검증은 구분해서 결과를 기록한다.

## 구현 검증 기록과 활성화 경계

2026-10-05의 로컬 테스트 건수·가상 smoke·미실행 범위는
[개발 이력 요약](development-history-summary.md#1-ai-기획과-로컬-검증)에 분리했다.
과거 고정 제공자 테스트 통과는 실제 OpenAI 호출 성공이나 운영 배포 완료를 뜻하지 않는다.
활성화 전 홍석현님의 가상 데이터 실API 검증과 실제 운영 메타데이터 전송의 팀 내부 승인을 별도로 확인한다.

AWS 서버 담당자에게 전달할 적용 순서·설정·완료 기준은
이 문서의 AWS 배포 준비 절에 정리했다. 운영 화면의 비활성화 안내를 해결하는 점검 명령과
Secrets Manager JSON 형식도 같은 절에서 확인한다.
