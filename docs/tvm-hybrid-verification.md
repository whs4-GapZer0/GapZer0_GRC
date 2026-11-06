# TVM 변경·도입·이벤트 자동 검증

`TVM-C-06`, `TVM-E-03`, `TVM-E-04`는 자동 원본 대조만으로 판정한다. 기존 Drive/XLSX 읽기, 증적 버전 보관, 일일 스냅샷을 재사용한다. `sheet_rules`는 실행하지 않는다.

> 2026-10-04 migration 0038부터 수동 체크리스트를 쓰지 않는다. 0030의 하이브리드(자동 대조 + 수동 검토) 계약은 이전 revision과 시험 이력으로만 남는다. 아래 표의 한계 열은 자동 대조가 입증하지 않는 범위다. 기존 파일명은 링크 호환을 위해 유지한다.

## 자동 검증 범위

| 항목 | 현재 자동 확인 | 자동 대조로 입증하지 않는 범위 |
|---|---|---|
| TVM-C-06 | 실제 실행과 변경대장의 자산·시각 일치, 평가→승인→실행 순서, 승인되지 않은 실행, 예외 필수 항목·기한·종결 | 위험 영향평가·보완조치의 적절성, 승인권한, 실행 범위의 완전성 |
| TVM-E-03 | 승인 공급자, 동일 산출물의 SHA-256 또는 CI 서명 검증 결과, SBOM 근거, 검증→인수검사→최초 사용 순서, 배포 누락·불일치, HW 자산·시리얼·봉인 검사 기록 | 제조사·배포처·서명자 신뢰, 검증 보고서 원본, HW 실물·봉인·유통 경로 |
| TVM-E-04 | 분석 당시 유효한 CTI, 자산·취약점·업무 영향·위협 수준에 따른 규칙 매칭, 실제 우선순위·대응 수준, 오탐·미탐 개선 검토 기록 | CTI 품질, 조사·대응 판단, 규칙·플레이북 개선의 적절성 |

이 수집기는 **기존 시스템의 내보낸 기록 또는 관리대장**을 자동 대조한다. GitHub·ECR·Wazuh·NetBox·Greenbone·Dependency-Track API를 새로 직접 호출하거나 서명 검증 프로그램을 실행하는 기능은 포함하지 않는다. 공급원별 내보내기 결과는 원본 참조와 수집 범위 증명을 함께 제공해야 한다. `signature` 방식은 신뢰할 수 있는 CI 검증기의 결과를 읽는다. 보고서 진위·서명자 신뢰는 자동 대조가 입증하지 않는 범위이며 현행 Test & Review에 수동 체크리스트가 있다는 뜻은 아니다. SBOM 존재만으로 진위·무결성을 통과시키지 않는다.

## 대상 설정

기존 `GOOGLE_SHEETS_TARGETS_JSON`의 `files`, `instances`에 실제 파일·GRC 인스턴스 ID를 등록하고 `tvm_checks`를 추가한다. [설정 예시](tvm-targets.example.json)는 배포 설정에 병합할 템플릿이며 자동으로 활성화되지 않는다. `INSTANCE_ID`와 `DRIVE_FILE_ID`는 실제 값으로 교체한다. 사용자에게 제공된 `/control-items/...` ID는 **Instance Control ID**이며 설정의 `instance_id`와 다르다.

`schema`는 `gapzero.tvm/v1`, `window_days`는 1~365일(기본 30), `max_age_hours`는 1~168시간(기본 24)이다. 같은 `(control_key, instance_id)`를 중복 등록할 수 없다. 모든 sources의 file은 기존 files 설정에 있어야 하며, instance_id는 instances에 등록된 12자리 ID여야 한다. 대상이 없는 다른 인스턴스는 읽거나 연결하지 않는다.

### 치뽀컴퍼니 Drive 구성

제품 기본 설정(`google_sheets_targets.json`)은 치뽀컴퍼니 증적 폴더(`1rUwCNFcTfw7c9KPVfUveZ8eDyteRn2bm`)의 raw XLSX 3개를 등록한다. 런타임 secret에 `tvm_checks`가 없어도 이 10개 대상과 필요한 파일·인스턴스 ID가 병합된다. secret이 같은 인스턴스 이름에 다른 ID를 지정했거나 같은 `(control_key, instance_id)`를 직접 설정했으면 그 기본 대상은 병합하지 않는다.

| 파일 | 통제 · 인스턴스 | 탭 |
|---|---|---|
| `11_TVM-C-06_변경·예외_검증원본.xlsx` | TVM-C-06 · 치뽀컴퍼니 주식회사(`033957805657`), 사내 HR 시스템(`033659450142`), 자산관리 시스템(`032037214549`) | changes, executions, exceptions, coverage |
| `12_TVM-E-03_도입·무결성_검증원본.xlsx` | TVM-E-03 · 사내 HR·자산관리 시스템 | intakes, suppliers, verifications, hardware, deployments, coverage |
| `13_TVM-E-04_보안이벤트_분석원본.xlsx` | TVM-E-04 · 사내 HR·자산관리 시스템 | events, cti, assets, rules, tuning, coverage |
| `s3://…/exports/tvm/chibbo/chibbo-tvm-<UTC>.xlsx` (`chibbo_tvm_export`) | TVM-C-06·E-03·E-04 · 채용관리 플랫폼 시스템(`038485873836`) | 위 세 파일의 데이터 탭 전부 + coverage |

- 각 파일의 첫 탭 `안내`는 사람이 읽는 설명이며 수집기는 읽지 않는다. 데이터 탭은 1행 머리글, 모든 셀은 텍스트, 시각은 `+09:00` ISO 8601이다.
- 기간은 90일, 최신성은 24시간이다. 파일마다 `drive_folder_id`가 있으므로 같은 이름으로 폴더에 다시 올리면 GRC가 가장 최근 파일을 Evidence Version으로 보관해 판정한다. **coverage는 매일 00:00 KST 이후 다시 내보내야** 하며, 갱신하지 않으면 다음 날부터 평가 불가가 된다.
- 행 데이터는 00·06·07 관리대장과 같은 인물·자산·변경(CHG)·취약점(VUL) ID를 쓴다. 07 change_log의 긴급 변경 CHG-005·CHG-007은 사후 승인이므로 TVM-C-06(플랫폼)은 자동 대조에서 실패한다. 이는 의도된 실제 발견사항이다.
- 시스템 인스턴스마다 자기 범위의 행(`instance_id`)으로 판정한다. 사내 HR 시스템은 Microsoft 365·Entra ID(A-09) 변경·FIDO2 키 도입·Entra 로그인 이벤트, 자산관리 시스템은 NetBox(A-13)·노트북(A-12) 변경·이미지 도입·NetBox 이벤트다. 다른 인스턴스의 원본으로 판정하지 않는다.
- 생성기는 grc 프로젝트 문서 `claude/chippo-ledgers.py`(openpyxl)이다. `python chippo-ledgers.py OUT_DIR 033957805657 038485873836 033659450142 032037214549`로 11~14를 만들고 같은 이름으로 폴더에 올린다.

### 치뽀 채용관리 플랫폼 — 실데이터 내보내기

채용관리 플랫폼(`038485873836`)의 TVM 3건은 가상 11~13이 아니라 치뽀 저장소(virtual_chibbo)의 `tvm-export` 워크플로가 매일 00:40 KST에 만드는 XLSX로 판정한다. 내보내기는 치뽀의 GitHub OIDC 역할로 `exports/tvm/chibbo/`에 쓰고, GRC는 읽기만 한다.

- 원본: main에 병합된 PR(양식의 대상 자산·위험 평가, 작성자가 아닌 사람의 승인 리뷰), chibbo-dev 배포 기록, 파이프라인 밖 수동 변경(CloudTrail 쓰기 이벤트, 서울 + us-east-1), ECS 서비스 배포와 이미지 digest, 배포 전 cosign 검증 보고서, `risk-acceptance` 이슈, 저장소 `governance/` 대장(공급자·자산·CTI·우선순위 규칙·튜닝).
- 검사 기간은 89일이다. CloudTrail 이력 조회가 90일까지라 90일 창의 첫 몇 분을 증명할 수 없다.
- E-04 events는 아직 수집하지 않는다(치뽀 자산이 Wazuh에 연결되지 않음). 내보내기가 events coverage 행을 내지 않으므로 E-04는 평가 불가다.
- 내보내기가 하루 이상 실패하면 coverage 최신성에서 평가 불가가 된다.

### 원천 시스템의 S3 내보내기

`files` 항목에 `s3_prefix`를 주면 Drive 대신 증적 버킷(`EVIDENCE_BUCKET`)의 그 prefix 바로 아래에서 `local_file`과 확장자가 같은 **가장 최근 파일**을 읽는다. 예: `"chibbo_tvm_export": {"s3_prefix": "exports/tvm/chibbo/", "local_file": "chibbo-tvm-export.xlsx"}`.

- 원천 시스템이 자기 신원으로 그 prefix에 쓰고, GRC 런타임 역할은 목록·읽기만 한다(`infra/aws/bootstrap.yml`의 `ListOnlyProwlerSourceArtifacts`에 prefix 등록 필요). GRC는 가장 최근 파일을 믿으므로, 버킷 정책 `OnlyChibboExporterWritesTvmExports`가 `exports/tvm/chibbo/`에는 치뽀 내보내기 역할(`ChibboTvmExporterRoleName`) 외의 쓰기를 모두 거부한다. GRC 런타임 역할도 쓸 수 없다.
- 최신 파일이 48시간(`S3_EXPORT_MAX_AGE_HOURS`, 1~168)보다 오래됐거나, 같은 수정 시각의 파일이 둘 이상이거나, 하위 폴더에만 있으면 판정하지 않는다. 표의 최신성은 coverage가 따로 검사한다.
- 읽은 바이트는 Drive 파일과 같은 경로로 Evidence Version에 복사·고정한다. 원본 링크는 `s3://버킷/키?versionId=…`이다. `exports/`는 하루 뒤 수명주기로 지워지지만 판정 근거는 GRC 보관본으로 남는다.
- `s3_prefix`는 `drive_id`·`drive_folder_id`와 함께 쓸 수 없고 `exports/name/` 형식이어야 한다. 로컬 시험(`GOOGLE_SHEETS_LOCAL_DIR`)에서는 같은 폴더의 `local_file`을 읽는다.

검사 기간은 **당일 00:00 KST 이전의 완료된 N일**이다. 당일 진행 중인 이벤트는 다음 일일 수집에서 검사한다. 예외의 만료·재검토는 현재 실행 시각으로 판단한다. 기존 공식 주기 C-06/E-04 `ad_hoc`, E-03 `event_driven`은 유지하며, 설정된 대상의 스냅샷은 기존 워커가 매일 수집한다.

## 원본 표 계약

모든 표는 `instance_id` 머리글을 포함한다. 한 파일에 여러 인스턴스가 있어도 동일 instance_id의 행끼리만 연결한다. 행의 instance_id가 없거나 형식이 잘못되면 판정 불가다. 표는 native Google Sheet 또는 raw XLSX의 탭을 사용한다.

아래 영문 머리글은 수집 계약이다. 머리글 누락·중복 식별자·날짜 형식 오류는 `inconclusive`, 필수 값 누락·실제 불일치는 `failed`이다. 날짜/시각은 ISO 8601을 권장한다. 시간대 없는 Excel 시각은 KST로 해석하며 같은 날 안의 순서도 시각으로 비교한다. SHA-256은 접두사 없는 64자리 hex다.

### 공통 coverage

각 수집원 역할마다 한 행을 둔다. `source`는 설정의 역할 이름(`changes`, `events` 등), `period_start`, `period_end`는 완전히 수집한 범위, `collected_at`은 실제 수집 시각, `status`는 `complete`, `source_ref`는 원본 내보내기 작업 참조다.

검사 기간 전체를 포함해야 하며 수집 시각은 period_end 이상, 현재 시각 이하, max_age_hours 이내여야 한다. 누락·부분 수집·오래된 내보내기는 통과하지 않는다. 과거 도입·평가·자산 같은 참조 정보도 검사 기간에 발생한 사건을 해석할 수 있도록 포함한다. 자동 검증 대상이 0건이면 `inconclusive`다. 실제 운영에서 경보가 없었다는 사실과 분석 통제의 유효성을 입증하는 것은 구분한다.

### TVM-C-06

- `changes`: change_id, asset_id, risk_ref, assessed_at, approver, approved_at, executed_at, result_ref
- `executions`: execution_id, change_id, asset_id, executed_at, source_ref
- `exceptions`: exception_id, asset_id, risk_ref, approver, approved_at, expires_at, compensating_control, review_at, status, closure_ref

changes/executions는 양방향으로 대조한다. 예외 status는 승인된 `active` 또는 `closed`를 사용한다. 활성 예외는 만료·재검토 기한을 넘기면 실패하며, 재검토일은 만료일 이하여야 한다. 종결 예외는 closure_ref가 필요하다. 아직 실행하지 않은 변경은 운영 효과성 표본으로 세지 않는다. GitHub 밖에서 수행한 변경도 executions에 포함해야 한다.

### TVM-E-03

- `intakes`: intake_id, kind, asset_id, supplier_id, artifact_id, inspected_at, first_used_at, inspection_ref
- `suppliers`: supplier_id, status, source_ref
- `verifications`: intake_id, artifact_id, verified_at, method, expected_sha256, actual_sha256, trusted_source_ref, report_ref, result, sbom_ref
- `hardware`: intake_id, asset_id, serial, expected_serial, manufacturer_ref, seal_result, inspected_at, inspection_ref
- `deployments`: deployment_id, intake_id, artifact_id, deployed_at, source_ref

kind는 `SW` 또는 `HW`, 공급자 status는 `approved`다. SW method는 `sha256` 또는 `signature`, result는 `passed`여야 한다. `sha256` 방식에서는 expected_sha256과 actual_sha256을 직접 비교한다. `signature` 방식에서는 CI 검증 보고서가 정확한 artifact_id에 대해 통과했는지 확인한다. 동일 산출물의 report_ref·신뢰된 출처·SBOM 근거가 모두 필요하다. 서명 방식의 해시 칸은 빈 값이어도 된다.

SW 최초 사용 시각은 제공된 최초 배포 이력과 일치해야 한다. HW는 실제 serial과 제조사 expected_serial, 자산 ID를 대조하며 seal_result는 `passed`여야 한다. 검사 기간에 HW/SW 중 하나가 없으면 해당 표는 머리글만 있는 빈 표로 제공한다. 빈 표를 만들어 실제 검증 보고서가 있는 것처럼 간주하지 않는다.

### TVM-E-04

- `events`: event_id, asset_id, cti_id, rule_id, analyzed_at, priority, response_level, analysis_ref, response_ref, outcome
- `cti`: cti_id, source_ref, approved_by, valid_from, expires_at, indicator_ref, threat_level
- `assets`: asset_id, criticality, business_impact, vulnerability_level, vulnerability_ref, context_ref
- `rules`: rule_id, criticality, business_impact, vulnerability_level, threat_level, priority, response_level, version, rule_ref, approved_by, approved_at
- `tuning`: event_id, rule_id, reviewed_at, disposition, rule_version, evidence_ref

rules는 `(rule_id, criticality, business_impact, vulnerability_level, threat_level)`마다 한 행인 승인된 우선순위 매트릭스다. 분석 전에 승인되어야 한다. 자산 맥락과 CTI의 조합에 대응하는 행의 priority/response_level을 실제 이벤트와 비교한다. 취약점이 없는 자산도 vulnerability_level과 최신 진단 결과 참조를 명시한다.

outcome은 `true_positive`, `false_positive`, `false_negative`, `investigating`이다. 오탐·미탐은 분석 이후의 tuning 기록이 필요하며 disposition은 `updated` 또는 `retained_with_reason`이다. evidence_ref에는 규칙·플레이북 변경 또는 유지 근거를 연결한다. 미탐은 사후 발견한 사건을 events에도 포함하여 검토한다.

## 증적과 전체 판정

모든 설정된 원본 파일은 기존 `judgment_basis` 경로로 GRC에 복사하고, 정확한 Evidence Version을 해당 자동 Test Run의 `source_document`로 연결한다. 스냅샷의 자동 판정은 복사한 바이트와 SHA-256을 확인한 뒤 그 고정 원본에서 수행한다. native Sheet도 보관한 XLSX를 읽으므로 복사 이후 편집이 시험 입력을 바꾸지 않는다. 원본 보관 실패도 판정 불가 관측으로 남긴다. 스냅샷은 원본 참조·기간·검사 건수·위반 관측과 `rule_version`을 보존한다.

스냅샷의 자동 대조 결과가 곧 전체 시험 결과다. 자동 대조가 통과하면 `passed`, 위반이 있으면 `failed`, 원본·기간·최신성이 부족하면 `inconclusive`다. 수동 체크리스트 저장은 받지 않는다.

기존 시험 정의가 없으면 migration 0030이 발행하고, migration 0038이 `automated_collection`·빈 체크리스트 revision을 추가한다. 시험 이력이 있는 이전 revision은 바꾸지 않고 보존한다. 개발 seed도 automated_collection과 일치한다.

## 검증 및 운영 반영

```powershell
$env:PYTHONPATH = 'BE'
BE/.venv/Scripts/python.exe -m unittest discover -s BE/tests -p 'test_tvm_verification.py' -v
```

운영에서는 실제 source 파일 및 instance_id 설정과 원본 내보내기가 필요하다. 자격증명·실제 검사 결과·가짜 대상 ID는 코드에 넣지 않는다. 설정 후 기존 워커의 `--only-instance-rules --instance-id <실제 ID>`로 canary를 실행하고 원본 Evidence Version 연결·자동 결과·다른 인스턴스 미영향을 확인한다. main 배포는 기존 workflow의 migration 경로로 시험 정의를 반영한다.
