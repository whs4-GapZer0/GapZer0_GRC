# 구글 시트 관리대장 수집기 (치뽀 PoC)

치뽀컴퍼니의 관리대장(구글 시트)과 문서(docx)를 GRC가 직접 읽어서 자동 판정하고, 원본 파일을 증적으로 보관한다.

## 동작 흐름

```
담당자 ──(편집)──> 구글 드라이브 (native Sheet 또는 raw xlsx · docx 문서)
                         │
          수집 워커(15분마다) ─┼─ ① 00 증적목록의 sheet_rules 탭에서 판정 규칙을 읽음
                         ├─ ② 규칙마다 해당 시트 탭 / 문서 표를 읽어 위반 행을 찾음 → 통제별 스냅샷(Pass/Fail)
                         └─ ③ 규칙·control_links에 연결된 파일을 GRC 증적으로 복사 (내용이 바뀐 경우만 새 버전)
```

- 규칙은 코드가 아니라 **sheet_rules 탭**에 있다. 규칙 종류와 작성법은 증적 폴더의 `규칙_종류.xlsx` 참고.
- 규칙의 `인스턴스` 이름을 `google_sheets_targets.json`의 `instances`로 instance_id에 매핑한다. **ID가 빈 인스턴스의 규칙은 실행하지 않는다.**
- 시트를 못 읽거나 머리글이 없으면 Fail이 아니라 `평가 불가(inconclusive)`.
- 수동 체크리스트는 GRC 안의 Evidence Version에만 저장할 수 있어서, ③으로 복사된 파일을 하이브리드 통제의 체크리스트에서 고를 수 있다.
- **검증 방식(자동/하이브리드)은 sheet_rules의 `검증 방식` 칸으로 정해진다.** 수집할 때 스냅샷에 기록하고, 화면·재시험은 그 인스턴스 통제의 최신 스냅샷 값을 쓴다. 통제 전체의 발행된 정의는 바꾸지 않으므로 **다른 인스턴스(데모 등)는 그대로**이고, 새 통제에 규칙을 추가해도 **코드·migration 없이** 다음 수집부터 반영된다. 발행된 시험 정의가 없는 통제는 수집할 때 기본 정의(manual_upload, 체크리스트 없음)를 한 번 만든다.

## 코드 위치

| 파일 | 역할 |
|---|---|
| `BE/gapzero/verification/connectors/google_sheets.py` | 규칙 엔진, 구글/로컬 읽기, 로컬 시험 CLI |
| `BE/gapzero/verification/connectors/google_sheets_targets.json` | 파일 ID, 인스턴스 이름 → instance_id |
| `BE/gapzero/verification/sheet_documents.py` | 드라이브 파일을 증적 버전으로 보관·연결 |
| `BE/gapzero/verification/live.py` | `collect_for_instance`, `instance_collector_targets` (인스턴스 단위 수집) |
| `BE/gapzero/verification/snapshots.py` | 규칙이 붙은 (통제, 인스턴스)만 매일 스냅샷, 인스턴스별 검증 방식 기록(`effective_collection_mode`) |
| `BE/gapzero/verification/service.py`, `BE/gapzero/retests/service.py` | 화면·재시험이 인스턴스별 검증 방식을 사용 |

## 운영 설정 순서

1. **원본 형식 유지**: 관리대장과 증적목록은 raw `.xlsx` 또는 native Google Sheet로, 문서는 `.docx`로 둔다. 수집기는 Drive metadata의 MIME을 확인한 뒤 native Sheet와 raw `.xlsx`를 모두 읽는다. raw XLSX는 Google Sheet로 변환할 필요가 없다. PDF는 표 판정 입력이 아니다.
2. **AWS WIF**: Google Cloud에 Workload Identity Pool과 AWS provider를 만들고, 전용 Google 서비스 계정에 해당 provider principal의 `roles/iam.workloadIdentityUser`만 부여한다. `gcloud iam workload-identity-pools create-cred-config --aws --enable-imdsv2 --service-account=<서비스 계정>`으로 만든 external-account config를 Secrets Manager `gapzero/security-connectors`의 `GOOGLE_WIF_CREDENTIAL_CONFIG_JSON`에 넣는다. 서비스 계정 JSON 키·access token은 만들거나 저장하지 않는다.
3. **공유**: 증적 폴더를 WIF가 impersonate하는 Google 서비스 계정 이메일에 **뷰어**로 공유한다. EC2는 IMDSv2를 요구하며, Docker에서 metadata를 읽으려면 IMDS hop limit이 2 이상이어야 한다.
4. **targets 설정**: 일반 Sheet/XLSX는 `google_sheets_targets.json`의 `files.*.drive_id`(native Google Sheet URL의 `/d/`와 `/edit` 사이 값 또는 raw `.xlsx` Drive 파일 ID)와 `instances`의 instance_id를 채운다. 교체 업로드되는 존재 확인 문서는 `drive_folder_id`와 정확한 `local_file` 이름을 함께 지정한다. 수집기는 폴더 안에서 가장 최근 수정된 동일 이름 파일을 고르고, 최신 시간이 동률이면 임의 통과하지 않고 `inconclusive`로 남긴다. 저장소를 고치지 않으려면 같은 JSON을 secret의 `GOOGLE_SHEETS_TARGETS_JSON`에 넣어도 된다.

## 로컬 확인

```bash
cd BE
.venv\Scripts\python -m gapzero.verification.connectors.google_sheets --local-dir "<증적 폴더>" --today 2026-10-03
.venv\Scripts\python -m unittest tests.test_google_sheets_connector -v
```

### v2 규칙 계약 점검

수집이나 증적 저장 전에 `sheet_rules`의 형식과 치뽀 PoC 계약만 읽기 전용으로 확인한다.
이 명령은 로컬 파일만 읽으며 Drive·데이터베이스·증적 저장소에는 쓰지 않는다.

```bash
cd BE
python -m gapzero.verification.connectors.google_sheets \
  --local-dir "<증적 폴더>" \
  --check-chibbo-contract
```

성공은 exit code 0과 `valid: true`이다. v1 형식, 62개 규칙 누락·중복, 기대 Pass/Fail 또는 Fail 통제 집합 불일치는 exit code 2로 차단한다.

### 화면까지 확인 (로컬 DB + 워커 + FE)

1. BE 환경변수 (저장소 파일은 고치지 않고 환경변수로만 설정)
   - `GOOGLE_SHEETS_LOCAL_DIR=<증적 폴더 복사본>`: 구글 드라이브 대신 로컬 파일을 읽는다.
   - `GOOGLE_SHEETS_TARGETS_JSON=<targets JSON>`: `instances`에 **로컬 DB의** 인스턴스 ID를 넣는다. 저장소 targets 파일의 ID는 운영 서버용이다.
2. 워커 canary 실행: `--instance-id`는 반드시 `--only-instance-rules`와 함께 쓴다. 이 조합은 지정한 인스턴스의 sheet rule snapshot과 Drive 문서 동기화만 수행하고 AWS·SaaS 연동 및 queued retest를 건너뛴다.
   ```bash
   cd BE
   python live_verification_snapshot_worker.py --only-instance-rules --instance-id "<GRC_INSTANCE_ID>" --at 2026-10-03T00:00:00Z
   ```
   출력의 `errors`가 비어 있고 종료 상태가 0이어야 한다. 통제·문서 하나가 실패해도 이미 성공한 통제·문서는 보존되며, 실패는 구조화된 `errors`에 남는다. canary에서 `errors`가 있으면 worker는 비정상 종료하므로 성공으로 간주하지 않는다.
3. FE는 **`NEXT_PUBLIC_EVIDENCE_API=live`** 를 넣고 띄운다. 이 값이 없으면 증적 탭이 목업 데이터를 보여 줘서 Drive 문서 증적이 0건으로 보인다.
4. 로컬 폴더 모드에서는 원본 참조가 `파일명 · 탭!A4` 텍스트라서 링크가 생기지 않는다. 클릭할 수 있는 링크는 구글 드라이브에 연결했을 때(https 주소)만 나온다.

## 알아둘 점

- **반영 시점**: 시트를 고친 내용은 다음 수집(워커 15분 주기, 규칙 캐시 5분) 이후 화면에 반영된다. 첫 스냅샷이 생기기 전까지는 통제의 원래 검증 방식으로 보인다.
- **규칙을 지운 경우**: 그 통제는 더 이상 수집 대상이 아니어서 마지막 스냅샷의 검증 방식이 남는다. 필요하면 "지금 수집"을 한 번 실행하거나 통제를 다시 확인한다.
- **수집 주기**: 규칙이 붙은 통제는 공식 주기가 `ad_hoc`이어도 매일 수집한다. 화면의 "검증 주기" 표시는 공식 주기를 그대로 보여 준다.
- 서명 진위, 근거의 적절성은 규칙으로 판단할 수 없으므로 하이브리드 통제의 체크리스트로 사람이 확인한다.

## 운영 Canary·중단·복구

운영 systemd worker를 무옵션으로 실행해 canary를 대신하지 않는다. 배포 전후 외부 설정·권한·시크릿을 이 절차로 바꾸지 않는다.

1. **배포 확인**: 실행 이미지/커밋 SHA와 targets 설정 버전을 기록한다. 대상 instance ID가 승인된 치뽀 인스턴스인지 확인한다.
2. **사전 기준선**: 그 인스턴스의 snapshot, Test Run, Evidence Version, control evidence link의 건수와 최신 ID를 기록한다. 다른 인스턴스의 같은 수치도 기록해 불변성을 비교한다.
3. **한 번만 실행**: 위의 `--only-instance-rules --instance-id` 명령을 허용 명령 SSM 문서로 1회 실행한다. 전체 scheduler/timer는 이 단계에서 시작·재시작하지 않는다.
4. **성공 기준**: `errors`가 비어 있고, 규칙 수·기대 Fail·각 source file/tab/cell·Test & Review의 원본 링크와 자동/하이브리드 모드가 예상과 일치해야 한다. 같은 입력으로 한 번 더 실행해 새 Evidence Version이 생기지 않고(내용 fingerprint 동일), 중복 링크·snapshot이 없는지 확인한다.
5. **부분 실패 시험**: 비운영 또는 승인된 전용 자료에서 파일 하나의 읽기 실패를 재현한다. 이미 성공한 파일의 증적은 남고 실패는 `errors`에 관측되어야 한다. 401/403/timeout은 Pass가 아니라 inconclusive 또는 worker 오류다.
6. **중단 기준**: 대상 외 인스턴스에 쓰기, 예상 밖의 규칙/Fail, `errors` 존재, 중복 버전, 원본 링크 누락, non-zero 종료가 있으면 즉시 확장을 중단한다.
7. **복구**: 새 worker 실행을 중단하고 이전 검증 이미지/설정으로 되돌린 뒤 scheduler/timer 상태를 원래대로 복원한다. 생성된 Evidence Version, Test Run, snapshot은 immutable 감사 기록이므로 삭제·수정하지 않는다. 복구 실행과 사전/사후 건수를 별도 증적으로 남긴다.
