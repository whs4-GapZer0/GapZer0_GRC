# PR #57 배포 후 원격 E2E 검증 런북

## 목적과 실행 경계

이 런북은 치뽀 PoC의 **Drive → collector → snapshot → Evidence Version → Test & Review** 흐름을 한 개의 전용 검증 인스턴스에서 검증한다. 목표는 운영 데이터에 예기치 않은 쓰기를 만들지 않고, 예상한 검증 증거만 남기는 것이다.

이 문서는 2026-10-03 KST에 PR #57의 실제 head `9615280294c014d71efb50e322244b5ed566f342`를 읽어 작성했다. 작성 시점에는 어떤 SSM 명령, worker, DB 변경, Drive 권한 변경도 실행하지 않았다. SSH, 전체 셸, 포트 포워딩은 이 런북의 허용 수단이 아니다.

원격 실행은 다음만 사용한다.

- 대상 태그를 제한한 SSM 문서의 정해진 읽기/일회성 검증 action
- 암호화된 CloudWatch 및 S3 명령 로그
- 읽기 전용 DB/API 리포트와 Test & Review UI

SSM 문서는 임의 인자, 임의 셸, 임의 SQL을 받아서는 안 된다. 입력은 배포 SHA, 이미지 digest, 검증 instance ID, 고정 시각, 승인된 targets-manifest digest뿐이어야 한다. 비밀값, service-account JSON, OAuth token, DB URL은 출력·스크린샷·명령 파라미터에 절대 포함하지 않는다.

## 확인된 코드 사실 및 현재 판정

| 항목 | PR #57 실제 구현 | 런북상의 의미 |
| --- | --- | --- |
| PR 상태 | Open, head `9615280294c014d71efb50e322244b5ed566f342`, 공개된 CI check 없음 | 배포 SHA와 별도 테스트 증거가 필수다. |
| 격리 인자 | [`live_verification_snapshot_worker.py`](https://github.com/whs4-GapZer0/GapZer0_GRC/blob/9615280294c014d71efb50e322244b5ed566f342/BE/live_verification_snapshot_worker.py)에 `--only-instance-rules`가 있다. | AWS/SaaS provider 및 queued retest는 건너뛴다. |
| 격리 범위 | [`run_due_snapshots`](https://github.com/whs4-GapZer0/GapZer0_GRC/blob/9615280294c014d71efb50e322244b5ed566f342/BE/gapzero/verification/snapshots.py)는 targets에 있는 **모든** `(control_key, instance_id)` pair를 실행한다. `--instance-id` 인자는 없다. | 단일 인스턴스 안전성은 반드시 런타임 targets-manifest가 정확히 한 instance ID만 활성화함으로써 보장해야 한다. |
| 배포 unit | PR head의 [`deploy-ec2.yml`](https://github.com/whs4-GapZer0/GapZer0_GRC/blob/9615280294c014d71efb50e322244b5ed566f342/.github/workflows/deploy-ec2.yml) `ExecStart`는 위 인자를 전달하지 않는다. | **현재는 No-Go.** 배포된 일회성 실행 경로가 인자를 실제 전달하고 target manifest를 검증하기 전에는 `gapzero-snapshot-worker.service` 실행 절차를 사용하거나 작성하지 않는다. 이 문서도 service 시작 절차를 포함하지 않는다. |
| snapshot 격리 | snapshot asset key는 instance-control ID, Test Run과 snapshot은 `instance_control_id`에 연결된다. | 선택한 instance-control 밖의 snapshot/Test Run이 생기면 즉시 실패다. |
| Drive 증거 격리 | Drive asset은 `(instance_id, file)` 단위이며, 문서 fingerprint가 같으면 새 Evidence Version을 만들지 않는다. | 동일 입력 재실행에서 Evidence Version/active control link 증가가 없어야 한다. |
| 공유 정의 위험 | test definition은 common control 단위다. 기존 정의가 snapshot 기본 제목이면 수집이 제목을 갱신할 수 있다. | 다른 인스턴스와 common control을 공유하는 정의의 before/after도 비교한다. 허용되지 않은 공유 정의 변경은 No-Go다. |
| 파일 오류 보고 | `sync_documents`는 파일별 savepoint로 계속 진행하지만, 문서 오류는 결과의 `documents[]`에 `unavailable` 또는 `error`로 나타난다. worker 최상위 `errors[]`는 snapshot 오류만 수집한다. | “오류 기록”은 `documents[]`와 명령 로그를 모두 보존해야 한다. 정책이 모든 문서 오류의 최상위 `errors[]` 수록을 요구한다면 PR #57은 수정 전 No-Go다. |

추가 제약도 확인됐다. PR의 bundle targets에는 Drive ID가 비어 있고 네 인스턴스 ID도 비어 있다. 또 원본이 raw `.xlsx`이면 이 collector는 Sheets API로 직접 읽을 수 없다. native Google Sheet로 변환된 정본을 쓰거나 raw XLSX reader를 별도 구현해야 한다. raw XLSX가 유일한 원본인데 변환 계보를 증명할 수 없으면 Drive 원본 링크 조건은 No-Go다.

## Go / No-Go 게이트

모든 게이트가 Go여야만 아래의 조건부 일회성 검증 단계로 간다. 하나라도 No-Go 또는 inconclusive이면 실행하지 않고 해당 증거를 보존한다.

| 게이트 | Go 조건 | No-Go / 중단 기준 |
| --- | --- | --- |
| G0 — 배포 동일성 | EC2 이미지 digest, 실행 파일 SHA, migration 상태가 PR head `961528...f342`와 일치하고, 배포 승인 기록이 있다. | 다른 SHA, 확인 불가, migration 미적용, PR CI/단위 테스트 증거 부재. |
| G1 — 실행 격리 | 승인된 **일회성** SSM action이 `--only-instance-rules`를 실제 전달하고, 실행 직전 targets-manifest가 검증 instance 하나만 활성화했다고 자체 검증한다. timer/동시 작업은 release owner가 격리 창 동안 새 실행을 만들지 않게 통제한다. | service의 일반 실행 경로, `--only-instance-rules` 미전달, 둘 이상의 활성 instance ID, queued retest/provider 호출 가능성, 동시 실행 가능성. |
| G2 — 저장 격리 | 허용 쓰기 목록이 검증 instance의 instance-control, 그 snapshot/Test Run/evidence/link, 해당 instance의 Drive evidence, 대응 audit event로 한정됨을 코드·배포물·before manifest로 확인한다. 공유 test definition은 변경되지 않거나, 검증 instance 전용 common control임을 증명한다. | 다른 instance ID의 row/asset/link/event 변경 가능성, 허용되지 않은 test definition/revision 변경, 코드/배포물 증명 불가. |
| G3 — Drive 입력 계약 | 서비스 계정은 Viewer, targets는 승인된 Drive ID만 포함, native Sheet/Docx MIME와 변환 계보가 확인된다. `sheet_rules`는 62개 유효 규칙이고 `control_links`를 읽을 수 있다. | 빈/다른 Drive ID, raw XLSX만 존재, 규칙 수가 62가 아님, source 파일·tab·cell·mode manifest를 만들 수 없음, 권한/연결 실패. |
| G4 — 예상 결과 계약 | 동결한 Drive manifest에서 예상 Fail은 규칙 **1–7, 25, 29**이고 나머지 각 규칙의 기대 판단 및 자동/하이브리드 방식이 승인되어 있다. | 날짜 의존 규칙을 고정 시각 없이 비교, 기대 Fail이나 source 위치가 미승인, 결과를 단지 Pass로 축약. |
| G5 — 관측·복구성 | SSM document version/대상/명령 ID, 암호화 로그, before/after 읽기 리포트, UI/API 증거, 중단 담당자와 보존 기간이 준비돼 있다. | 감사 로그 미암호화·미보존, 전체 셸/SSH/포트포워딩 의존, evidence 삭제를 rollback으로 제안. |

**현재 판정: No-Go.** G1은 PR head의 배포 unit이 인자를 전달하지 않아 미충족이고, G3도 실제 Drive IDs·62개 규칙·원본 MIME/계보를 아직 증명하지 않았다. 이 상태에서 `gapzero-snapshot-worker.service`를 실행하지 않는다.

## 실행 전 입력 manifest

release owner와 검증 책임자는 다음 한 장의 불변 입력 manifest를 만들고 SHA-256을 기록한다. 값은 추정하거나 이름만으로 대체하지 않는다.

| 필드 | 기록할 값 | 검증 방법 |
| --- | --- | --- |
| `deployment_sha`, `image_digest` | PR #57 head와 일치하는 값 | 배포 artifact와 컨테이너 metadata의 읽기 전용 조회 |
| `validation_instance_id` | 실제 GRC instance ID 하나. 예: bundle의 `031662278927`은 후보일 뿐 DB/API에서 이름·환경을 재확인해야 한다. | instance 상세 읽기 리포트 |
| `active_instance_ids` | 정확히 `[validation_instance_id]` | Secrets Manager 값 자체가 아니라 redacted targets 구조·digest와 runtime validation output |
| `collected_at_utc` | RFC3339 고정 시각; rule date 판단에는 그에 대응한 KST 날짜도 기록 | 두 실행에 완전히 같은 값 사용 |
| Drive 파일 manifest | 파일명, Drive file ID, canonical URL, MIME, modified time/version, raw-XLSX가 있다면 원본 URL 및 native Sheet 변환 URL | Drive metadata 읽기 결과 |
| rule manifest | 규칙 번호 1–62, control key, 인스턴스명/ID, 파일, tab/표, 규칙 유형, 검사 열, 예상 judgment, 자동/하이브리드 mode | `sheet_rules` 읽기 결과의 canonical JSON/CSV hash |
| link manifest | `control_links`의 파일·control key·연결 instance와 유효 instance-control ID | read-only GRC/Drive 대조 |
| `P`, `Q`, `L` | `P`=고유 `(control key, validation instance)` 수, `Q`=고유 `(validation instance, file)` 수, `L`=첫 실행에서 생성될 고유 active control-link 수 | rule/link manifest로 계산; **62와 P는 같을 필요가 없다.** |

각 예상 Fail(1–7, 25, 29)은 아래 행을 채워야 한다. 이 표가 비어 있거나 셀 참조가 원본과 맞지 않으면 G4 No-Go다.

| 규칙 | control key | 자동/하이브리드 | source file | tab 또는 표 | 예상 cell/range | canonical Drive URL | 예상 판단 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | manifest 값 | manifest 값 | manifest 값 | manifest 값 | manifest 값 | manifest 값 | failed |
| 2–7 | 동일 형식으로 한 행씩 |  |  |  |  |  | failed |
| 25 | manifest 값 | manifest 값 | manifest 값 | manifest 값 | manifest 값 | manifest 값 | failed |
| 29 | manifest 값 | manifest 값 | manifest 값 | manifest 값 | manifest 값 | manifest 값 | failed |

## 단계별 절차

아래 action은 모두 승인된 allowlisted SSM 문서 또는 읽기 전용 API 화면의 **논리 action 이름**이다. 실행 가능한 셸/SSM 명령은 이 문서에 싣지 않는다.

| 단계 | 입력 | 행동 | 기대 결과 | 실패 시 중단 기준 |
| --- | --- | --- | --- | --- |
| 1. 배포·격리 사전점검 | deployment SHA/digest, unit/action definition, target tags | `preflight-isolation` 읽기 리포트로 실제 실행 artifact, 일회성 인자 전달, timer/concurrency 보호, active instance IDs, provider/retest 비활성화를 대조한다. | G0/G1 모두 Go. 실행 계획에 `validation_instance_id` 외 ID가 없다. | 인자 누락, 일반 service 경로만 존재, 다중 ID, provider/retest 가능성, SHA 불일치면 **실행 금지**. |
| 2. before 기준선 고정 | validation instance ID, 제외한 모든 instance ID 목록 | `baseline-read`로 아래 네 entity의 count와 ID/hash 목록을 export한다. (a) `live_verification_snapshots`, (b) snapshot에 연결된 `test_runs`, (c) snapshot/Drive `evidence_versions`, (d) active `control_evidence_links`. 같은 형식으로 모든 다른 instance의 목록도 export한다. shared test definition/revision과 각 instance의 effective collection mode도 포함한다. | timestamp·manifest digest가 있는 before artifact. 전용 신규 instance라면 target의 네 count는 0이어야 하며, 그렇지 않다면 예상 delta를 별도 승인한다. | before artifact 누락, 다른 instance baseline 누락, target에 이전 예상 밖 자료, shared definition 영향 미판정. |
| 3. Drive·규칙 읽기 검증 | Drive/rule/link manifest | `drive-contract-read`로 동일 service-account 경로에서 source metadata와 `sheet_rules`, `control_links`를 읽기만 한다. 62개 유효 규칙을 세고 1–7/25/29의 Fail source file/tab/cell을 확정한다. 모든 mode(자동/하이브리드)와 `P/Q/L`을 계산한다. | 원본 링크가 spreadsheet는 `docs.google.com/spreadsheets/d/<id>/...#gid=...&range=...`, Docx는 `drive.google.com/file/d/<id>/view` 형식으로 resolve된다. raw XLSX→native Sheet 계보도 manifest에 있다. | 403/404/timeout, XLSX 호환성 실패, 62개 아님, control_links 누락, source 링크/셀/mode 미확정이면 **inconclusive 및 중단**. |
| 4. 조건부 첫 수집 | G0–G5 Go artifact, 고정 `collected_at_utc`, target manifest digest | release owner가 `run-sheet-rules-once` 일회성 action을 호출한다. 이 action은 G1의 배포된 검증 경로만 사용하며, 시작 전에 target ID/digest를 재검증하고 결과 JSON을 그대로 보존한다. `gapzero-snapshot-worker.service`는 시작하지 않는다. | 결과의 모든 `instance_control_id`가 validation instance에 속한다. 첫 실행의 delta는 snapshot/Test Run/snapshot Evidence Version 각각 `P`, Drive Evidence Version `Q`, active link `L`(모두 신규 target이라는 전제)과 일치한다. 결과 JSON의 `retests`는 비어 있다. | 다른 instance ID, 예상 밖 provider/retest, count가 `P/Q/L`과 다름, 오류/권한/timeout, 대상 외 write가 있으면 즉시 새 실행을 중단하고 9단계로 간다. |
| 5. Evidence·Test & Review 대조 | 첫 실행 JSON, 생성 ID, rule/link manifest | `evidence-read`와 Test & Review API/UI에서 snapshot→test run→test-run evidence→evidence version→active control link 연결을 각 target control에 대해 대조한다. snapshot JSON의 observation을 62개 rule manifest와 비교한다. | 규칙 1–7/25/29은 `failed`; 각 observation의 source file/tab/cell 및 Drive URL이 manifest와 정확히 일치한다. 해당 instance의 mode는 snapshot metadata 및 UI에서 automated/hybrid manifest 값과 일치한다. | Fail이 Pass가 됨, source link가 다른 file/ID/range, 누락/중복 observation, mode가 다른 instance에 번짐, UI/API가 불일치하면 중단. |
| 6. 동일 입력 재실행 (idempotency) | 동일 SHA, 동일 targets digest, 동일 Drive manifest hash, 동일 `collected_at_utc` | 같은 `run-sheet-rules-once` action을 정확히 한 번 더 호출하고 after-count를 다시 export한다. | target 및 다른 instance 모두 snapshot/Test Run/Evidence Version/active control link의 delta가 **0**이다. 기존 Evidence Version SHA, snapshot SHA, source-link가 유지된다. | 어느 count라도 증가, 새 storage object/version, 새 active link, 새 audit snapshot event가 생기면 중단; 중복 증거로 분류한다. |
| 7. 저위험 파일 오류 격리 | 운영과 분리된 `I_FAULT` instance, 사전에 만든 두 개 이상 fixture file, 하나는 읽기 실패(권한 거부 또는 timeout) fixture | 별도 저위험 환경에서 `fault-isolation-run`을 한 번 수행한다. rules registry 자체가 아니라 보조 source file 하나만 실패하게 하며, 다른 파일 하나는 변경된 fingerprint로 준비한다. | 실패한 규칙/Test Run은 `inconclusive`이고 Pass가 아니다. 다른 파일은 stored되어 Evidence Version이 생기며, 실패 파일은 `documents[]`의 `unavailable`/`error`와 암호화 명령 로그에 남는다. 파일별 savepoint 때문에 성공 파일이 rollback되지 않는다. | 성공 파일이 저장되지 않음, 실패가 Pass, `documents[]`와 로그에 오류가 없음, target 외 write. “최상위 `errors[]`에도 문서 오류가 있어야 한다”가 필수 정책이면 PR #57은 이 단계에서 No-Go다. |
| 8. 권한 거부·timeout 판정 | 403 fixture와 timeout fixture의 미리 승인된 저위험 endpoint | 각각을 독립 실행해 snapshot observation, Test & Review API/UI, 명령 결과를 확인한다. rules registry 자체를 못 읽는 경우에는 새 snapshot이 생성되지 않을 수 있으므로 그 실행은 성공이 아니라 blocked/inconclusive로 기록한다. | 403/timeout/missing credential/network path는 `inconclusive` 또는 명시적 unavailable/error이며 결코 `passed`가 아니다. 실제 규칙 위반은 `failed` 그대로다. | Pass 표시, 오류를 성공으로 집계, 오류 상태가 보존되지 않음. |
| 9. 다른 인스턴스 불변성 | 단계 2 before artifact, 단계 4–8 after artifact | `invariance-diff`로 validation instance를 제외한 모든 instance의 네 count, latest snapshot/Test Run/Evidence Version pointer, active link, effective mode, 공통 test definition/revision을 비교한다. | 다른 instance의 값과 hash가 0 diff다. 검증 instance에서만 승인된 `P/Q/L` 변화가 있다. | 어느 다른 instance의 record/mode/link/evidence 또는 공유 definition이 변하면 No-Go; 새 실행을 즉시 중단한다. |

### count 기준

count는 단순 테이블 전체 건수가 아니라 다음 조건을 붙여 export한다.

- **snapshot**: `testing.live_verification_snapshots`에서 대상 instance-control에 연결된 행.
- **test run**: 위 snapshot의 `test_run_id`에 연결된 `testing.test_runs` 행.
- **evidence version**: 위 Test Run의 `test_run_evidence` 및 대상 instance의 Drive document asset에서 참조되는 버전. snapshot과 Drive document를 별도 count로도 남긴다.
- **control link**: `unlinked_at IS NULL`인 대상 instance-control의 `evidence.control_evidence_links`; snapshot link와 Drive document link를 purpose별로 분리한다.

첫 실행 delta는 `P/Q/L`처럼 manifest로 계산한 값으로 판정한다. 62개 규칙은 여러 규칙이 하나의 control snapshot으로 합쳐질 수 있으므로 snapshot/Test Run 건수와 동일하다고 가정하면 안 된다.

## 판정 규칙

- `failed`는 실제 관리대장 규칙 위반이다. 기대 Fail(1–7, 25, 29)은 숨기거나 Pass로 바꾸지 않는다.
- Drive/Google 권한 거부, 잘못된 ID, missing credential, 네트워크 오류, timeout, source schema 불일치는 `inconclusive` 또는 명시적 `unavailable/error`다. 이들은 Pass가 아니다.
- `sheet_rules` registry 자체를 읽지 못해 대상 pair를 식별할 수 없으면 실행 결과 0건이더라도 성공이 아니다. G3 실패로 기록한다.
- 다른 파일 오류가 있을 때에도 파일별 결과, JSON, SSM/CloudWatch 로그, before/after count가 남아야 한다. 오류를 삭제하거나 성공으로 재분류하지 않는다.

## 보존할 증거

각 artifact는 UTC timestamp, 실행자, deployment SHA/image digest, validation instance ID, targets/rule manifest digest를 포함하고, write-once 또는 접근 통제된 위치에 보관한다.

1. PR URL, head SHA, deployment approval, image digest, migration 상태, 정적 코드/배포 action 검증 결과.
2. SSM document 이름·version·allowlist, 대상 tag/instance, command ID, 암호화 CloudWatch/S3 log 위치와 retention, 전체 JSON 결과(비밀값 제거).
3. before/after count export: target과 모든 비대상 instance의 snapshot/Test Run/Evidence Version/control-link ID·hash 목록, shared definition/revision, mode diff.
4. Drive manifest: file ID/URL/MIME/modified time, raw XLSX→native Sheet 계보, `sheet_rules`/`control_links` canonical hash, 62-rule manifest, 기대 Fail source file/tab/cell/range 및 mode.
5. 생성된 snapshot JSON과 SHA-256, Evidence Version ID/version/storage reference/SHA, Test Run ID/status, test-run-evidence 및 active control-link ID, Drive `original_url`/`source_link`.
6. Test & Review API 응답 및 UI 화면: target instance, failed/inconclusive 상태, 각 source link, automated/hybrid mode. 링크는 권한 있는 reviewer가 원본 Drive의 동일 file/range로 열리는지를 확인한다.
7. idempotency 재실행의 delta-0 리포트와 실패/권한거부/timeout fixture의 `documents[]`/오류 로그/상태 판정.
8. 중단 또는 rollback 기록: 중단 시각, 마지막 안전 artifact, 보류된 scheduler/action, 영향 분석과 담당자.

## 중단 및 rollback

rollback은 evidence 삭제가 아니다. 다음 순서로만 수행한다.

1. 새 일회성 실행 요청과 새 scheduler 발화를 중단하거나 차단한다. 실행 중인 작업은 운영 승인 절차로 종료하되, 이미 생성된 audit event와 결과 JSON은 보존한다.
2. targets-manifest를 이전의 승인된 불변 버전으로 되돌리거나 검증 instance를 allowlist에서 제거한다. 이 변경 자체도 별도 감사 artifact로 남긴다.
3. 이미 만들어진 snapshot, Test Run, Evidence Version, object, active link, audit event를 삭제·수정·unlink하지 않는다. immutable evidence는 조사와 재현을 위해 남긴다.
4. before/after diff와 보존된 오류를 첨부해 원인을 분류하고, G1–G5를 다시 충족하기 전에는 재실행하지 않는다.

이 방식은 실패한 원격 검증도 증거로 보존하면서, 후속 새 실행만 멈춘다.
