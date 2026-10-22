# 연동 설정 (증적 연결을 화면에서)

지금까지 증적 수집기의 접속 정보는 운영자가 AWS Secrets Manager JSON과 환경변수를 직접 고쳐서 넣었다.
`/connections` 화면은 같은 값을 사람이 적은 클릭과 입력으로 넣고, 넣은 값이 실제로 통하는지 바로 확인하게 한다.
수집기 코드는 바뀌지 않는다. 화면이 저장하는 곳이 수집기가 원래 읽던 곳이기 때문이다.

## 한눈에

| 항목 | 내용 |
| --- | --- |
| 화면 | 사이드바 SETTINGS › 연동 설정 (`/connections`, `?system=<id>`로 카드 바로 열기) |
| 단위 | 시스템 카드 13개 (키 80여 개를 사람이 연결하는 단위로 묶음). 공개 통제 33개를 모두 덮는다 |
| 저장 위치 | `gapzero/security-connectors`, `gapzero/wazuh-connector` (기존 Secrets Manager JSON). `WAZUH_`로 시작하는 키만 Wazuh 비밀 |
| 적용 시점 | 다음 수집부터. 지금 확인하려면 통제 화면의 '검증 결과 저장' |
| 권한 | 로그인한 누구나 상태(연결됨·일부만·연결 안 됨, 빈 칸 이름)를 본다. 값·힌트·테스트·목록·저장은 연동 관리자만 |
| 이력 | `connections.setting_events` (append-only): 누가 언제 어떤 키를 바꿨는지, 비밀은 끝 네 글자 힌트만 |

## 카드

| 카드 | 핵심 입력 | 편의 기능 |
| --- | --- | --- |
| AWS 클라우드 | 12자리 계정 ID | 클릭 한 번 역할 만들기(CloudFormation 빠른 생성 · 템플릿 · CloudShell 한 줄), 리전·Flow Logs 로그 그룹 목록 |
| 직원 계정(Entra ID) | 앱 JSON 붙여 넣기 | `az ad sp create-for-rbac` 출력 JSON → 세 칸 자동, 도메인으로 테넌트 ID 찾기 |
| 코드 저장소(GitHub) | 토큰 | 조직·저장소 목록에서 고르기 |
| 서버 보안 감시(Wazuh) | 함께 배포한 Wazuh는 노드가 이미 채움 | 관리 서버·경보 저장소 따로 테스트 |
| 증적 문서함(Google Drive) | 폴더 주소 붙여 넣기 | 주소에서 폴더 ID 추출, 서비스 계정 이메일 복사, 관리대장 19개 존재 확인 |
| 네트워크 자산 대장(NetBox) | 주소·토큰 | 기준선(Config Context)·테넌트 목록에서 고르기 |
| 취약점 점검 보고서 | 기본 폴더면 입력 없음 | 보고서가 있는지, 허용 시간보다 오래됐는지 확인 |
| AWS 백업 | 백업돼야 할 자원 | 보호 중인 자원 목록에서 고르기 |
| Dependency-Track | 주소·키 | 프로젝트 목록에서 고르기 |
| OpenSourceMalware | 키 | Dependency-Track 먼저 안내 |
| OpenSSF Scorecard | 저장소 | GitHub 공개 저장소 목록에서 고르기 |
| Azure 백업 | 앱 JSON 붙여 넣기 | 구독을 돌며 Recovery Services 보관소 목록 |
| 출입문 신호(ThingsBoard) | 주소·키·짝 목록 | NetBox 먼저 안내 |

목록 화면은 "스스로 확인되는 통제 N/33"과 **다음으로 연결하면 좋은 것**(연결하면 새로 자동 확인되는 통제가 가장 많은 카드)을 보여 준다.
통제 수는 `live.CONTROL_PROFILES`의 선언 원천으로 계산하므로 손으로 세지 않는다.

## 값의 규칙

- **우선순위는 수집기와 같다.** 환경변수 › 저장한 값 › 기본값. 환경변수가 정한 칸은 화면에서 잠기고("환경변수가 정함"), 저장하려 하면 409 `CONNECTION_ENV_OVERRIDE`.
  `AWS_REGION`, `EVIDENCE_BUCKET`, `GOOGLE_APPLICATION_CREDENTIALS`, 한도 값은 배포 설정이라 보여 주기만 한다.
- **비밀은 쓰기 전용.** 응답에는 `설정됨 …1a2b`(끝 네 글자, 12자 이상일 때만)만 온다. 비밀 칸을 비워 두면 "그대로 두기", 지우기는 명시적으로(`clear`).
- **수집기가 거절할 값은 저장 전에 거절한다.** 숫자는 수집기와 같은 범위·정수 규칙(예: Prowler 허용 시간 1~168 정수, RPO 0.1~8760)을 따르고 `inf`·`nan`·지수 표기를 받지 않는다.
  목록 길이 제한도 같다(리전 20, Flow Logs 로그 그룹 50, 조건부 액세스 예외 20). 줄바꿈·제어 문자가 섞인 토큰은 422(요청 헤더를 깨뜨리고 로그에 남을 수 있어서).
- **사람이 붙여 넣은 그대로 받는다.** 계정 ID → `arn:aws:iam::<id>:role/GapZer0Collector`, Drive 폴더 주소 → 폴더 ID, 한 줄에 하나 → JSON 배열 또는 쉼표 목록.
  Azure 비밀값 칸에 비밀 **ID**(GUID)를 넣으면 422 `CONNECTION_SECRET_ID_NOT_VALUE`로 "'값'을 넣어 주세요"라고 알려 준다.
- **바뀐 키만 합친다.** 저장은 현재 JSON을 읽어 바뀐 키만 바꿔 다시 쓴다(새 버전). Wazuh 노드가 쓴 키처럼 화면에 없는 키는 그대로 남는다.
  쓰기 직전에 비밀의 버전이 읽을 때와 같은지 다시 보고, 그사이 바뀌었으면(노드·수동 수정) 덮지 않고 409.
  Wazuh 노드(`infra/aws/wazuh.yml`)도 이제 비밀 전체를 갈아 끼우지 않고 자기 키만 합친다(화면에서 넣은 `WAZUH_SCF_C_02_POLICY_JSON` 등이 남음).
- **이력과 쓰기의 순서.** 이력 행을 먼저 넣고(같은 트랜잭션) 비밀을 쓴다. 두 비밀을 쓰는 저장(예: Wazuh 카드의 `IEM_C06_MIN_RULE_LEVEL`)에서
  뒤 쓰기가 실패하면 앞 쓰기를 되돌리고 이력도 롤백한다. 커밋 뒤 다시 읽기가 실패해도 저장은 유지되고, 같은 키로 재전송하면 결과를 돌려준다.
- **동시 편집.** 카드마다 값 지문(`version`, 세션 키로 HMAC해서 비밀을 추측하는 데 쓸 수 없음)이 있고 저장은 `base_version`을 보낸다. 그사이 바뀌었으면 409 `CONNECTION_VERSION_CONFLICT` → "새로 불러오기".
  읽기-합치기-쓰기와 이력 기록은 PostgreSQL advisory lock(730046) 안에서 한다. `Idempotency-Key`로 같은 요청을 다시 보내면 첫 결과를 돌려준다(지문은 세션 키로 HMAC, 비밀을 추측할 수 없게).
- **AWS 역할과 확인값은 함께 움직인다.** 역할 이름이 `GapZer0Collector`면 GapZer0의 External ID를 함께 저장한다.
  예전에 손으로 만든 역할은 이미 저장된 External ID를 유지한다. 역할을 비우면 확인값도 지운다.

## 연결 테스트

저장하지 않고, 화면에 있는 값(저장 전 값 포함)으로 읽기 요청만 보낸다. 단계마다 사람 말로 결과·할 일·고칠 칸을 돌려준다.

| 실패 | 화면 문장 | 가리키는 칸 |
| --- | --- | --- |
| DNS | 주소의 이름을 찾지 못했어요 | 주소 |
| 연결·시간 초과 | 방화벽이나 보안 그룹에서 GapZer0 서버가 들어갈 수 있는지 확인해요 | 주소 |
| 인증서 | 사내 인증서면 고급의 '인증서 묶음'에 PEM을 붙여 넣어요 | 인증서 묶음 |
| 401 | 열쇠(토큰·비밀번호)가 맞지 않아요 | 비밀 칸 |
| 403 | 접속은 됐지만 읽을 권한이 모자라요 + 필요한 권한 이름 | 비밀 칸 |
| AWS AssumeRole 거부 | 신뢰 정책에 GapZer0 실행 역할과 External ID가 있는지 | 역할 ARN |

권한이 일부만 모자라면(예: Entra 로그인 수단 보고서) 실패가 아니라 "살펴볼 것"으로 표시한다. 결과는 이력에 남는다(값 없이 결과와 요청을 보낸 호스트 이름만).

**주소를 바꾸면 저장된 열쇠는 보내지 않는다.** 화면에서 주소 칸(NetBox·Wazuh·Dependency-Track·ThingsBoard·Graph 주소)을 저장된 값과 다르게 바꿔
테스트하거나 목록을 부르면, 그 카드의 저장된 비밀은 빼고 보낸다. 새 주소로 시험하려면 열쇠도 다시 넣어야 한다("주소를 바꾸면 저장된 열쇠를 새 주소로 보내지 않아요").
그래서 관리자라도 저장된 토큰을 자기가 고른 호스트로 빼낼 수 없다.

**요청 가드 (`gapzero/connections/http.py`)**: https만, 주소에 계정·비밀번호 금지, 리디렉션을 따라가지 않는다(토큰이 다른 호스트로 가지 않게).
loopback·link-local(인스턴스 메타데이터 169.254.169.254)·멀티캐스트·예약 주소와 그 IPv4-mapped/6to4 형태는 막는다. 사내 사설 대역은 NetBox·Wazuh가 있어 허용한다.
검사한 주소로 바로 연결하고(SNI·인증서 검증은 원래 호스트 이름으로) 두 번째 DNS 응답이 다른 곳을 가리킬 수 없게 한다. 출구 프록시를 쓰는 배포는 프록시가 이름을 푼다.
테스트·목록은 연동 관리자만 쓸 수 있다.

## 클릭 한 번 AWS 역할 만들기

1. 연동 관리자가 AWS 카드를 처음 열 때 GapZer0가 External ID(`gz-` + 32 hex)를 한 번 만든다. `connections.aws_external_id`는 바꾸거나 지울 수 없다.
   (제3자인 GapZer0가 만들어야 혼동된 대리인 문제를 막는다.)
2. 신뢰할 주체는 실행 역할의 `sts:GetCallerIdentity`(assumed-role → role ARN) 또는 `GAPZERO_RUNTIME_ROLE_ARN`.
3. `GAPZERO_AWS_ROLE_TEMPLATE_URL`(S3에 올린 템플릿 https 주소)이 있으면 CloudFormation **빠른 생성** 링크(`#/stacks/create/review?templateURL=…&param_ExternalId=…`)를 연다.
   없으면 값이 미리 채워진 템플릿 내려받기(`GET /connections/aws/role-template`)와 CloudShell 한 줄(`aws cloudformation deploy …`)을 보여 준다.
4. 만든 계정의 12자리 ID만 넣고 테스트 → 저장.

템플릿은 `GapZer0Collector` 역할 하나: 신뢰 = 실행 역할 + `sts:ExternalId` 일치, 권한 = AWS 관리형 `SecurityAudit` + `logs:StartQuery/GetQueryResults/StopQuery`, `iam:GenerateCredentialReport/GetCredentialReport`, `cloudtrail:LookupEvents`. 쓰기 권한은 없다. 스택을 지우면 접근이 끊긴다.

## 배포에 필요한 것

| 무엇 | 어디 |
| --- | --- |
| 연동 관리자 목록 | GitHub secret `GAPZERO_CONNECTION_ADMINS` (이메일 또는 SAML subject, 쉼표) → 배포 설정 `connection_admins_b64` → `/opt/gapzero/auth/connection-admins` → `GAPZERO_CONNECTION_ADMINS_FILE`. 비우면 아무도 바꿀 수 없다(보기만) |
| 저장용 역할 | `bootstrap.yml` `ConnectorSettingsWriterRole`(`gapzero-connector-settings-writer`). API 컨테이너에 `GAPZERO_CONNECTOR_WRITER_ROLE_ARN`으로 전달. 없으면 화면은 "저장은 잠겨 있어요"(보기·테스트만) |
| 비밀 잠금 | `SecurityConnectorSecretWriteLock`(bootstrap), `WazuhConnectorSecretWriteLock`(wazuh.yml). `gapzero/security-connectors`가 아직 없는 계정은 `ManageSecurityConnectorSecretPolicy=false`로 먼저 만들고 켠다. 손으로 고칠 비상용 역할이 있으면 `ConnectorSecretOperatorPrincipalArn` |
| 컨테이너 망 | 배포 스크립트가 `gapzero-backend`·`gapzero-web`(internal)·`gapzero-ingress`를 만들고 `gapzero-imds-guard.service`를 켠다. 예전 `gapzero-network`는 지운다 |
| 다른 계정 역할 빌리기 | `AssumeOnlyChibboPostureReadRole`에 `arn:aws:iam::*:role/GapZer0Collector` 추가(고정 이름 + 상대 계정의 External ID 조건). 실행 역할은 이 이름과 배포에서 지정한 역할만 빌릴 수 있어서, 다른 이름의 역할 ARN을 저장하면 테스트가 그 이유를 알려 준다 |
| 빠른 생성 링크(선택) | 템플릿을 공개 읽기 S3에 올리고 `GAPZERO_AWS_ROLE_TEMPLATE_URL` 설정 |
| DB | 마이그레이션 `0046_connections.sql` |

`bootstrap.yml`·`wazuh.yml`의 IAM·비밀 정책·SSM 문서 변경은 스택 업데이트로 반영해야 한다(앱 배포만으로는 바뀌지 않는다).
순서: ① bootstrap 스택 업데이트(저장용 역할·잠금·배포 문서) → ② wazuh 스택 업데이트(Wazuh 비밀 잠금·노드 합치기) → ③ 앱 배포(새 망·IMDS 차단·저장용 역할 ARN).
③에서 배포 스크립트가 "프런트 컨테이너가 인스턴스 메타데이터에 닿는지", "API가 역할을 받는지"를 확인하고, 하나라도 어긋나면 배포를 실패시킨다.

## 보안 구조

**지키려는 것**: 커넥터 비밀(수집기가 어디를 어떤 열쇠로 읽는지). 바뀌면 수집기가 공격자 서버를 보거나 판정이 조작된다.

**위협과 막는 방법**

| 위협 | 막는 방법 |
| --- | --- |
| 같은 서버의 프런트·프록시 컨테이너가 뚫려 인스턴스 역할을 얻는다 | 세 갈래 망. 인스턴스 메타데이터(169.254.169.254)는 `gz-backend`(API·마이그레이션·스냅샷 작업)에서만 닿고, 나머지 망(기본 `bridge` 포함)은 mangle 표의 `PREROUTING`에서 버린다. Docker가 손대지 않는 표라 Docker 규칙 변화와 무관하고, 부팅 때 Docker보다 먼저 들어간다(이 규칙 없이는 Docker가 뜨지 않음). 프런트는 internal 망이라 인터넷도 없다 |
| API·작업 컨테이너가 뚫린다 | 인스턴스 역할은 비밀 읽기만, 모든 비밀 쓰기는 명시적 Deny라 바로 쓰지는 못한다. 다만 저장용 역할은 API가 빌리는 것이라 같은 컨테이너의 코드도 빌릴 수 있다(IAM은 둘을 구별하지 못함). 그래서 막기가 아니라 좁히기와 알아채기다: 할 수 있는 일은 두 비밀에 새 버전을 더하는 것뿐(15분), 모든 변경을 SNS로 알리고(`ConnectorSecretChangeTopicArn`) 화면 이력과 맞춰 볼 수 있으며, 이전 버전으로 되돌릴 수 있다 |
| 인스턴스 역할에 실수로 쓰기 권한이 붙는다 | 각 커넥터 비밀의 리소스 정책이 저장용 역할·Wazuh 노드·IAM Identity Center 운영자·루트 외에는 값 변경을 거절(이중 잠금) |
| 저장용 역할을 다른 곳에서 빌린다 | 신뢰 정책: 인스턴스 역할만, 세션 이름 `gapzero-connection-save-*`, 이메일 형식의 source identity 필수. 권한은 두 비밀의 `PutSecretValue` 하나, 세션 15분 |
| 누가 바꿨는지 모른다 | 저장할 때 연동 관리자의 이메일을 STS source identity로 넣어 CloudTrail의 `PutSecretValue`에 남긴다. 이 값은 부르는 쪽이 정하는 것이라 증명이 아니라 기록이다. 앱 이력(`setting_events`)과 CloudTrail이 어긋나면 화면 밖에서 바뀐 것이다 |
| 관리자가 저장된 토큰을 다른 호스트로 빼낸다 | 주소를 바꾸면 저장된 열쇠를 보내지 않는다(위 '연결 테스트') |
| 화면에 없는 키를 덮는다(Wazuh 노드, 수동 수정) | 바뀐 키만 합치고, 쓰기 직전 버전 재확인 |

**실패할 때**: 저장용 역할이 없거나 빌리지 못하면 저장을 거절한다(503, 이력·비밀 모두 그대로). 이메일(ASCII)이 없는 계정은 저장할 수 없다(403).
한 번 저장에는 저장용 역할을 한 번만 빌려, 두 비밀 쓰기와 실패 시 되돌리기에 같은 세션을 쓴다.
배포는 `gapzero-ingress`·기본 `bridge`의 임시 컨테이너와 프런트 컨테이너가 메타데이터에 닿지 않는지(연결 실패 코드 3만 통과),
API가 역할을 받는지 확인하고, 하나라도 어긋나면 실패한다. 메타데이터 규칙을 못 넣으면 Docker 자체가 뜨지 않는다(열린 채로 뜨지 않음).

## API

| operationId | 경로 | 권한 |
| --- | --- | --- |
| `listConnections` | `GET /connections` | 로그인 |
| `getConnection` | `GET /connections/{systemId}` | 로그인 (값·힌트·AWS 설정은 관리자만) |
| `testConnection` | `POST /connections/{systemId}/test` | 연동 관리자 |
| `discoverConnectionOptions` | `POST /connections/{systemId}/discover` | 연동 관리자 |
| `saveConnection` | `PUT /connections/{systemId}` (`Idempotency-Key`, `base_version`, `values`, `secrets`, `clear`) | 연동 관리자 |
| `getAwsCollectorRoleTemplate` | `GET /connections/aws/role-template` | 로그인 (관리자에게는 기본값이 채워짐) |

비서냥의 "접속 설정이 비어 있어요" 안내는 이제 "연동 설정 화면에서 채워요"로 이 화면을 가리킨다.

## 코드

| 파일 | 역할 |
| --- | --- |
| `BE/gapzero/connections/catalog.py` | 카드·칸 정의(설명, 비밀 여부, 형식, 기본값, 고르기 목록), 카드별 통제 계산 |
| `settings.py` | 값의 출처 판단, 보여 줄 값/힌트, 상태, 정규화, 저장 계획 |
| `store.py` | Secrets Manager 읽기·쓰기(`AwsSecretStore`), 로컬 데모(`LocalSecretStore`, 데모 DB 전용 테이블), 테스트용(`MemorySecretStore`) |
| `http.py` | 테스트용 HTTP 가드(위 '요청 가드') |
| `probes.py` | 카드별 단계 테스트와 목록 찾기 |
| `aws_role.py` | External ID, 신뢰 주체, 빠른 생성 링크, 템플릿 |
| `handlers.py` | API, 관리자 확인, 버전·멱등·이력 |
| `FE/components/connections/*`, `FE/lib/connections-*.ts` | 목록·카드 Sheet·칸 입력, 응답 검증(zod), 바뀐 값 계산 |

## 로컬에서 해 보기

```bash
python BE/buddy_local.py --reset --stub-ai        # 연동 설정 데모 포함
cd FE && GRC_API_ORIGIN=http://127.0.0.1:5081 npm run dev
```

데모 사람(육은서)이 연동 관리자다. 값은 데모 DB 전용 테이블(`gapzero.buddy_demo_secrets`)에 저장되고, 테스트·목록은
`BE/connections_demo.py`가 고정 응답(“데모”)으로 대신 답한다(실제 네트워크·AWS를 쓰지 않음). 데모용 값 예시:
NetBox 토큰 `nbt_demo_0123456789abcdef`, Entra 비밀값 `demo-entra-…`, 도메인 `buddy-demo.test`, AWS 계정 `123456789012`.
`DEPENDENCY_TRACK_URL`은 환경변수 잠금 예시다.

## 검증

- BE: `tests/test_connections.py`(카탈로그·정규화·저장 계획·요청 가드·단계 테스트·역할 템플릿), `tests/test_connections_postgres.py`(권한, 비밀이 응답·이력에 없음, 버전 충돌, 환경변수 잠금, 멱등 재전송, Wazuh 키 보존, External ID 불변)
- 인프라: `tests/test_connection_secret_boundary.py`(인스턴스 역할 쓰기 Deny, 저장용 역할 신뢰·권한, 두 비밀 잠금, Wazuh 노드 합치기, 세 갈래 망·IMDS 규칙·배포 자체 확인)
- FE: `tests/connections.test.mjs`, 브라우저 `tests/browser-connections.mjs`(NetBox 목록 고르기·테스트·저장, 틀린 토큰 → 칸으로 가기, AWS 역할, Entra JSON·도메인, 환경변수 잠금, 모바일, 응답에 비밀 없음)

## 한계

- 저장 즉시 재수집은 하지 않는다(선택하지 않은 범위). 다음 수집 또는 '검증 결과 저장'에서 반영된다.
- 비밀 저장소 쓰기와 이력 기록은 한 트랜잭션이 아니다. 비밀은 써졌는데 DB 커밋이 실패하면 이력이 빠질 수 있다(Secrets Manager 버전 기록에는 남는다).
- 연결 테스트는 사설 대역을 막지 않는다. 연동 관리자만 쓸 수 있게 한 이유다.
- API·작업 컨테이너 자체가 뚫리면 저장용 역할을 빌릴 수 있고, 남는 이름도 그 코드가 정한다(위 '보안 구조'). 막을 수 있는 것은 범위(두 비밀의 새 버전)와 시간(15분)이고, 나머지는 SNS 알림·이력 대조·버전 되돌리기로 다룬다.
- 비밀 잠금 정책은 운영자(IAM Identity Center·루트·비상용 주체)가 바꾸거나 지울 수 있다. IAM 사용자나 CloudFormation 서비스 역할로 이 비밀을 고치려면 `ConnectorSecretOperatorPrincipalArn`에 넣어야 한다.
- 서버의 root 권한을 얻으면 위 망·규칙을 모두 우회할 수 있다(호스트 경계는 이 설계의 범위 밖).
- Secrets Manager에는 조건부 쓰기가 없어, 버전 재확인과 실제 쓰기 사이의 아주 짧은 틈은 남는다.
- Google Drive 테스트는 배포 환경의 WIF 설정 파일이 있어야 한다. 로컬에서는 "배포된 GapZer0에서 다시 테스트해요"로 안내한다.
