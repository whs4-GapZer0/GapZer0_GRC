# Google Drive 증적 수집기 (치뽀 PoC)

치뽀컴퍼니의 Drive 문서와 대장을 GRC Evidence Version으로 보관한다. 현재 GRC의 통제와 Test Run이 판정의 기준이며, 기존 `sheet_rules` 탭은 원본 자료로만 보존한다. 수집기는 이 탭을 읽거나 자동 판정하지 않는다.

## 동작 흐름

```
담당자 ──(편집)──> 구글 드라이브 (raw xlsx · DOCX/HaanDocX · PDF 증적)
                         │
          수집 워커(15분마다) ─┼─ ① 주기가 도래한 Drive 문서·대장 검증을 실행
                         ├─ ② 원본 파일을 GRC Evidence Version으로 보관
                         └─ ③ 그 정확한 Evidence Version을 같은 Test Run에 연결
```

- 자동 Drive 검증은 `document_presence_checks`, `ledger_due_date_checks`, `personnel_iam_lifecycle_checks` 또는 `ledger_rule_checks`의 `(통제 코드, 파일, scope=all_active_instances)`로 선언한다. 실제로 활성 상태이며 그 통제를 가진 모든 Instance Control에만 조회·증적 연결·Test Run을 만든다. 통제가 없거나 inactive·archived인 인스턴스는 대상이 아니다.
- **통제별 대장·문서 규칙(`ledger_rule_checks`)**: 기존 규칙 엔진(필수칸·값·값아님·값포함·비교·최근갱신·행없음·두열같음·행에값필요·다른탭대조)을 통제별 검토된 설정으로 실행한다. 규칙 하나 = `rule_id`(`통제코드.번호`), 통제, 범위(`scope: instances` + 12자리 `instance_ids` 또는 `all_active_instances`), 파일, 탭(XLSX 탭 이름 또는 DOCX 표 `표: 머리글1, 머리글2`), 종류, 열, 값, 조건, 검사 범위(전체/마지막 행), 설명이다. 형식이 틀린 규칙은 설정을 읽을 때 거부한다.
    - 위반 행마다 `failed`(행 링크 포함), 위반이 없으면 `passed`, 파일·탭·머리글·표를 읽지 못하면 그 규칙만 `inconclusive`다. 한 통제의 여러 규칙과 기존 시스템 수집(예: AST-C-06 Trivy, IAM-E-01 Entra)은 같은 Test Run에서 AND로 판정된다.
    - 규칙 파일(및 `다른탭대조` 대상 파일)은 그 인스턴스 통제의 판정 원본(`judgment_basis`)으로 Evidence Version에 고정된다. PDF는 보조 증적(`global_supporting_documents`)으로만 연결한다.
    - 제품 규칙은 코드와 함께 배포되며, 런타임 targets 덮어쓰기가 같은 `rule_id`를 바꾸거나 지울 수 없다(추가만 가능). 규칙이 참조하는 대장은 증적 폴더의 정확한 파일명으로 찾으며, 판정과 원본 보관이 같은 업로드를 쓴다.
    - 통제·문서·탭 매핑과 기대 결과는 기획 문서 '1003 수동 점검 — 연결 없음 통제 증적·검증 매핑'을 따른다.
    - 시스템 통제(CON·SUP·AST)를 사내 HR·자산관리처럼 플랫폼 밖 시스템 인스턴스에서 판정할 때는 `14_시스템_운영기록.xlsx`(복구시험·용량·공급자 활동·HW·데이터 수명주기)의 그 인스턴스 행만 쓴다. 규칙마다 인스턴스 하나와 조건 `관련 인스턴스 = <GRC 인스턴스 이름>`을 둔다.
- `08_침해사고대응_및_복구절차서.docx` 존재 확인은 `IEM-C-03`·`IEM-C-18`·`IEM-E-04`에 같은 자동 증적 원본을 쓰되, 각각의 활성 Instance Control에만 별도 Test Run을 만든다.
- `IAM-C-03`의 자동 절반은 `05_인원·권한_관리대장.xlsx`의 `personnel` 탭에서 사번·퇴사일을 읽고, IAM 사람 계정의 `EmployeeId`·`AccountType=human` 태그와 대조한다. 기준일(KST)이 `퇴사일 + offboarding_sla_days`를 지난 뒤 콘솔 비밀번호, Access Key, 서비스별 자격증명, CodeCommit SSH 키 또는 서명 인증서가 하나라도 활성 상태이면 `failed`다. 최소권한·직무분리는 같은 통제의 수동 체크리스트로 계속 검토하므로 `hybrid_collection`이다.
- 이름·이메일·IAM username 추정 매칭은 하지 않는다. 사번·퇴사일·IAM 계정 유형 태그·EmployeeId 태그가 없거나 모호하면 `inconclusive`이며, 서비스 계정은 `AccountType=service`로 명시해 이 사람-퇴직 대조에서 제외한다.
- 인증·권한·네트워크·형식 오류는 `inconclusive`이다. 파일의 실제 누락·휴지통·이름 불일치는 `failed`로 남는다.
- `control_links`는 수동 체크리스트에서 고를 수 있는 보조 증적을 해당 인스턴스 통제에만 연결한다. 수동 검토자가 파일 버전을 선택하면 그 버전이 그 Test Run에 직접 연결된다.
- `tvm_checks`는 TVM-C-06/E-03/E-04의 원본 대조를 인스턴스별로 실행한다. 모든 판정 원본을 보관하고 migration 0038 이후에는 자동 대조로 최종 판정한다. 수동 체크리스트를 기다리지 않는다. 설정·표 계약·운영 범위는 [TVM 자동 검증](tvm-hybrid-verification.md)을 따른다.

## 코드 위치

| 파일 | 역할 |
|---|---|
| `BE/gapzero/verification/connectors/google_sheets.py` | Drive 읽기, 자동 문서 존재·대장 기한·personnel 원장 검증, 보조 증적 연결 |
| `BE/gapzero/verification/connectors/google_sheets_targets.json` | 파일 ID, 자동 검증 범위, 수동 `control_links`용 인스턴스 이름 → instance_id |
| `BE/gapzero/verification/sheet_documents.py` | 드라이브 파일을 증적 버전으로 보관·연결 |
| `BE/gapzero/verification/live.py` | IAM 태그·자격증명 대조와 `collect_for_instance`, `instance_collector_targets` (인스턴스 단위 수집) |
| `BE/gapzero/verification/snapshots.py` | 자동 관측 스냅샷과 그 Test Run의 원본 Evidence Version 연결 |
| `BE/gapzero/verification/service.py`, `BE/gapzero/retests/service.py` | 화면에서 인스턴스별 Test Run·재시험 증적을 표시 |

## 운영 설정 순서

1. **원본 형식 유지**: 관리대장과 증적목록은 raw `.xlsx` 또는 native Google Sheet로, 문서는 `.docx`·HaanDocX·`.pdf`로 둔다. 수집기는 Drive metadata의 MIME을 확인한 뒤 native Sheet와 raw `.xlsx`를 모두 읽고, DOCX/HaanDocX/PDF는 원본 바이트를 Evidence Version으로 보관한다. raw XLSX를 Google Sheet로 변환할 필요가 없다.
   - 파서는 파일명이 아니라 Drive/Evidence Version에 기록된 MIME으로 고른다. HaanDocX(`application/haansoftdocx`)는 저장본 재판정(TVM 등)에서도 항상 DOCX 파서로 읽고 XLSX 파서로 넘어가지 않는다.
   - DOCX·HaanDocX·XLSX는 압축 해제 전에 항목 수(2,000개)와 선언된 압축 해제 크기(100MB)를 제한한다. 암호화·미지원 압축·손상 XML·비 OOXML 페이로드는 모두 원본 읽기 실패(`inconclusive`)로 정규화한다.
   - PDF는 **보조 증적 전용**이다. 원본은 Evidence Version으로 보관·연결하지만 표 규칙 검사에 쓰지 않고, 존재 확인 대상이 PDF로 해석되면 `passed`가 아니라 `inconclusive`로 남긴다. 자동 판정 항목이 PDF를 가리켜도 Test Run의 판정 원본(`judgment_basis`)으로 고정하지 않고 `supporting`으로 내린다.
2. **인증**: AWS runtime role과 Google Workload Identity Federation(WIF)을 사용한다. Google 서비스 계정 개인 키와 access token은 만들거나 저장하지 않는다.
3. **공유**: 증적 폴더를 WIF가 impersonate하는 Google 서비스 계정 이메일에 **Viewer**로 공유한다. EC2는 IMDSv2를 요구하며, Docker에서 metadata를 읽으려면 IMDS hop limit이 2 이상이어야 한다.
4. **targets 설정**: `google_sheets_targets.json`의 `files.*.drive_id`와 자동 항목의 `scope: all_active_instances`를 채운다. IAM-C-03은 `personnel_iam_lifecycle_checks`에 실제 `personnel` 머리글과 IAM 태그 키를 명시한다. 교체 업로드될 수 있는 문서·대장은 `drive_folder_id`와 정확한 `local_file` 이름을 함께 지정한다. 이 경우 존재 확인, 대장 표 읽기(예: IAM-C-03의 `05_인원·권한_관리대장.xlsx`), 증적 보관이 모두 그 폴더 바로 아래에서 가장 최근 수정된 동일 이름 파일을 고르고 `drive_id`는 쓰지 않는다. 하위 폴더(예: `백업`)는 보지 않으며, 이름이 다르면(예: `…의 사본`) 없는 것으로 판정한다. 최신 시간이 동률이면 임의 통과하지 않고 `inconclusive`로 남긴다. `instances`와 `control_links`는 수동 검토용 보조 증적을 특정 인스턴스에 연결할 때만 쓴다.
5. **AWS 읽기 권한·태그**: 실행 Role에는 `iam:GenerateCredentialReport`, `iam:GetCredentialReport`, `iam:ListUserTags`, `iam:ListAccessKeys`, `iam:ListServiceSpecificCredentials`, `iam:ListSSHPublicKeys`, `iam:ListSigningCertificates`만 부여한다. 사람 IAM 사용자에는 `AccountType=human`와 `EmployeeId=<사번>`, 서비스 계정에는 `AccountType=service`를 둔다. 태그 값과 자격증명 값은 로그·fixture에 기록하지 않는다.

### WIF 배포 설정

- 배포 이미지는 `GOOGLE_APPLICATION_CREDENTIALS=/etc/gapzero/google-wif-credentials.json`만 사용한다. 이 파일은 WIF provider·서비스 계정·AWS IMDSv2 주소만 담는 **비밀이 아닌** 설정 파일이며, 저장소의 리뷰 대상 JSON에서 이미지 빌드 시 `root:gapzero`, `0440`으로 설치한다. AWS identity material의 전송 대상을 정하므로 앱 계정 외에는 쓸 수 없다. 개인 키 JSON이나 long-lived OAuth 토큰을 AWS Secrets Manager, 이미지, 환경변수, fixture, 로그에 넣지 않는다.
- 동일한 파일을 Google Cloud CLI로 재생성해야 할 때는 아래 명령을 쓴다. 생성 결과가 저장소의 승인된 값과 한 글자라도 다르면 배포하지 않는다.

  ```bash
  gcloud iam workload-identity-pools create-cred-config \
    projects/314667826377/locations/global/workloadIdentityPools/gapzero-aws-prod/providers/gapzer0-aws-ec2 \
    --service-account=gapzer0-drive-collector@gapzer0.iam.gserviceaccount.com \
    --aws --enable-imdsv2 \
    --output-file=/etc/gapzero/google-wif-credentials.json
  ```

- 수집 프로세스는 EC2 instance profile `gapzero-ec2-runtime`의 단기 자격증명으로만 토큰을 교환한다. WIF 파일의 endpoint·provider·서비스 계정이 승인된 값과 하나라도 다르면 시작하지 않고 `inconclusive`로 기록한다.
- 배포 smoke gate에서는 워커 Unix 사용자로 `test -r /etc/gapzero/google-wif-credentials.json`은 성공하고 `test -w /etc/gapzero/google-wif-credentials.json`은 실패하는지 확인한다. 실제 서비스 계정 이름이 다르면 위의 `gapzero` group 이름만 그 전용 group으로 치환한다.

## 로컬 확인

```bash
cd BE
.venv\Scripts\python -m gapzero.verification.connectors.google_sheets --local-dir "<증적 폴더>" --today 2026-10-03
.venv\Scripts\python -m unittest tests.test_google_sheets_connector -v
```

### 화면까지 확인 (로컬 DB + 워커 + FE)

1. BE 환경변수 (저장소 파일은 고치지 않고 환경변수로만 설정)
   - `GOOGLE_SHEETS_LOCAL_DIR=<증적 폴더 복사본>`: 구글 드라이브 대신 로컬 파일을 읽는다.
   - `GOOGLE_SHEETS_TARGETS_JSON=<targets JSON>`: 자동 항목은 `scope: all_active_instances`를 쓴다. 명시 `instance_id` 자동 항목은 호환 파서가 읽더라도 운영 병합에서 제외한다. `instances`는 수동 `control_links`가 있을 때만 **로컬 DB의** 인스턴스 ID를 넣는다.
2. 워커 canary 실행: `--instance-id`는 반드시 `--only-instance-rules`와 함께 쓴다. 전역 자동 항목이라도 이 조합에서는 지정한 활성 Instance Control 하나에만 Drive 검증과 증적 동기화를 수행하고 AWS·SaaS 연동 및 queued retest를 건너뛴다.
   ```bash
   cd BE
   python live_verification_snapshot_worker.py --only-instance-rules --instance-id "<GRC_INSTANCE_ID>" --at 2026-10-03T00:00:00Z
   ```
   출력의 `errors`가 비어 있고 종료 상태가 0이어야 한다. 통제·문서 하나가 실패해도 이미 성공한 통제·문서는 보존되며, 실패는 구조화된 `errors`에 남는다. canary에서 `errors`가 있으면 worker는 비정상 종료하므로 성공으로 간주하지 않는다.
3. FE는 **`NEXT_PUBLIC_EVIDENCE_API=live`** 를 넣고 띄운다. 이 값이 없으면 증적 탭이 목업 데이터를 보여 줘서 Drive 문서 증적이 0건으로 보인다.
4. 로컬 폴더 모드에서는 원본 참조가 `파일명 · 탭!A4` 텍스트라서 링크가 생기지 않는다. 클릭할 수 있는 링크는 구글 드라이브에 연결했을 때(https 주소)만 나온다.

## 알아둘 점

- **반영 시점**: Drive 문서를 교체 업로드하면 폴더의 최신 동일 이름 파일을 판정과 Evidence Version 저장에 함께 사용한다. 원본 바이트가 변하면 새 Evidence Version이 생기고, 바이트가 같으면 같은 Evidence Version을 새 Test Run이 참조할 수 있다.
- **수집 주기**: 실제 실행 여부는 GRC Instance Control의 주기와 마지막 자동 snapshot이 결정한다. EventBridge Scheduler는 worker를 실행할 뿐 통제별 일정을 별도로 갖지 않는다.
- 서명 진위와 근거의 적절성은 수동 체크리스트에서 사람이 확인한다.

## 운영 Canary·중단·복구

운영 systemd worker를 무옵션으로 실행해 canary를 대신하지 않는다. 배포 전후 외부 설정·권한·시크릿을 이 절차로 바꾸지 않는다.

1. **배포 확인**: 실행 이미지/커밋 SHA와 targets 설정 버전을 기록한다. 자동 항목이 `scope: all_active_instances`인지와 canary 대상이 활성 Instance Control인지 확인한다.
2. **사전 기준선**: canary 인스턴스의 snapshot, Test Run, Evidence Version, control evidence link의 건수와 최신 ID를 기록한다. 다른 활성 대상 인스턴스의 수치는 canary 중 불변이어야 한다.
3. **한 번만 실행**: 위의 `--only-instance-rules --instance-id` 명령을 허용 명령 SSM 문서로 1회 실행한다. 전체 scheduler/timer는 이 단계에서 시작·재시작하지 않는다.
4. **성공 기준**: `errors`가 비어 있고, 지정한 Drive 문서·인스턴스 통제·Test & Review의 원본 Evidence Version 링크가 예상과 일치해야 한다. 같은 입력으로 한 번 더 실행해 새 Evidence Version이 생기지 않고(내용 fingerprint 동일), 중복 링크·snapshot이 없는지 확인한다.
5. **부분 실패 시험**: 비운영 또는 승인된 전용 자료에서 파일 하나의 읽기 실패를 재현한다. 이미 성공한 파일의 증적은 남고 실패는 `errors`에 관측되어야 한다. 401/403/timeout은 Pass가 아니라 inconclusive 또는 worker 오류다.
6. **중단 기준**: inactive·archived 또는 통제가 없는 인스턴스에 쓰기, 예상 밖의 규칙/Fail, `errors` 존재, 중복 버전, 원본 링크 누락, non-zero 종료가 있으면 즉시 확장을 중단한다.
7. **복구**: 새 worker 실행을 중단하고 이전 검증 이미지/설정으로 되돌린 뒤 scheduler/timer 상태를 원래대로 복원한다. 생성된 Evidence Version, Test Run, snapshot은 immutable 감사 기록이므로 삭제·수정하지 않는다. 복구 실행과 사전/사후 건수를 별도 증적으로 남긴다.
