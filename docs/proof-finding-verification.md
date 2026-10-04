# PF(Proof/Finding) 검증 기준

이 문서는 Test & Review 행별 PF(Proof/Finding) 검증 기준을 추가하는 형식이다. 증적의 실제 내용이나 인증 정보는 이 문서에 저장하지 않는다.

자동 존재 확인은 본문의 적절성·서명 진위를 판정하지 않는다.
PDF는 보조 증적 전용이므로 파일이 존재해도 자동 `passed`가 아니라 `inconclusive`다.
원본 보관·MIME·사용 범위는 [Drive 수집기 계약](google-sheets-ledger-collector.md)을 함께 확인한다.

## Google Drive 인증 경계

Drive/XLSX 수집기는 AWS external-account WIF 구성으로만 인증한다. 이 구성에는 Workload Identity Pool, AWS provider, 서비스 계정 impersonation 경로만 담고 private key·access token은 넣지 않는다. EC2 instance profile이 해당 pool에서 허용되고, impersonated Google 서비스 계정이 증적 폴더의 Viewer여야 한다. 이 조건을 확인할 수 없으면 결과는 `inconclusive`다.

## 행 추가 템플릿

| 항목 | 작성 기준 |
| --- | --- |
| 통제 코드·대상 인스턴스 | 어떤 Instance Control인지 ID와 이름으로 한정한다. |
| 증적 위치 | 파일명·Drive/시스템 참조만 적고 토큰·비밀번호·개인정보는 쓰지 않는다. 자동 판정 원본은 같은 Test Run에 Evidence Version으로 직접 연결할지 적는다. |
| Pass | 관측으로 확인할 수 있는 결정적 상태를 한 문장으로 적는다. |
| Failed | 실제 불일치·누락·비활성처럼 통제 실패로 확정되는 상태만 적는다. |
| Inconclusive | 인증·권한·TLS·네트워크·시간초과·응답 형식 오류처럼 판정 불가 상태를 적는다. |
| 주기·스냅샷 | 첫 관측과 이후 주기, 저장할 관측값·참조를 적는다. |
| 회귀·음성 시험 | 정상 통과, 실제 실패, 연동 불가, 다른 인스턴스 미영향을 각각 적는다. |
| 재검증 | 조치 후 어떤 동일한 관측을 다시 실행하는지와, 통과·실패·판정 불가 때 Issue/재시험 상태를 적는다. |

## GOV-C-02 — 정책서 존재 확인

| 항목 | 기준 |
| --- | --- |
| 통제 코드·대상 인스턴스 | `GOV-C-02`가 실제로 등록된 모든 활성 Instance Control에 적용한다. targets에는 인스턴스 ID를 적지 않으며, inactive·archived 또는 `GOV-C-02`가 없는 인스턴스에는 새 증적·스냅샷·Test Run을 만들지 않는다. |
| 증적 위치 | Google Drive 정책서 (`12isZXD46L8xgPXJnCThUfiRyHj_-Eb44`) 및 치뽀 증적 폴더에서 `01_정보보호및개인정보보호_정책서.docx`를 정확한 이름으로 찾는다. WIF로 인증한 collector 서비스 계정은 해당 폴더의 읽기 전용 Viewer여야 한다. 수집한 DOCX Evidence Version은 같은 Test Run에 `source_document`로 직접 연결한다. |
| Pass | Drive 메타데이터상 폴더 안에 휴지통이 아닌 정확한 이름의 비 PDF 파일이 있다. 동명이본은 수정 시간이 가장 최근인 하나만 선택한다. 메타데이터 형식을 확인하되 문서 본문의 적절성·서명 진위는 판정하지 않는다. |
| Failed | 조회는 성공했지만 해당 폴더에 활성 상태의 정확한 파일명이 없다. |
| Inconclusive | AWS WIF 구성·임시 자격증명·권한 거부(403/404), TLS·네트워크·시간초과, 검색 응답 형식 오류 또는 최신 수정 시간이 동률인 동명이본이다. |
| 주기·스냅샷 | 최초 1회 저장 후 **직전 자동 스냅샷**을 기준으로 달력상 1개월마다 실행한다. 수동 재시험은 다음 정기 실행일을 바꾸지 않는다. 관측값·Drive 참조·판정은 불변 스냅샷에 남긴다. |
| 회귀·음성 시험 | 정상 활성 파일은 각 활성 `GOV-C-02` Instance Control에서 `passed`; 휴지통/이름 불일치는 `failed`; 인증·네트워크·malformed 응답은 `inconclusive`; 통제가 없거나 inactive·archived인 Instance에는 수집·스냅샷을 만들지 않는다. |
| 재검증 | 파일 복구·이름 정정·동일 이름의 새 업로드 후에는 동일한 Drive 폴더·정확한 파일명 검색을 자동 재실행한다. 활성 파일이 있으면 `passed` 재시험으로 기록하고, 파일이 없으면 `failed`, 인증·권한·네트워크·응답 형식 문제는 `inconclusive`로 보존한다. `passed`가 아닌 재시험은 해결 완료 근거가 되지 않는다. |

## IEM-C-03 · IEM-C-18 · IEM-E-04 — 침해사고대응 및 복구 절차서 존재 확인

| 항목 | 기준 |
| --- | --- |
| 통제 코드·대상 인스턴스 | `IEM-C-03`·`IEM-C-18`·`IEM-E-04` 중 실제로 등록된 모든 활성 Instance Control에만 적용한다. 통제가 없거나 inactive·archived인 인스턴스에는 증적·스냅샷·Test Run을 만들지 않는다. |
| 증적 위치 | 치뽀 Drive 증적 폴더에서 `08_침해사고대응_및_복구절차서.docx`를 정확한 이름으로 찾는다. 파일 교체 업로드 시에도 최신 수정 파일을 사용하며, 수집한 DOCX Evidence Version은 해당 Test Run에 `source_document`로 직접 연결한다. |
| Pass | 조회한 폴더 안에 휴지통이 아닌 정확한 이름의 비 PDF 파일이 있고, 가장 최근 수정 파일을 하나로 결정할 수 있다. |
| Failed | Drive 조회는 성공했지만 활성 상태의 정확한 파일명이 없다. |
| Inconclusive | AWS WIF·권한(403/404)·TLS·네트워크·시간초과, 검색 응답 형식 오류 또는 최신 수정 시간이 동률인 동명이본으로 파일 존재를 판정할 수 없다. |
| 주기·스냅샷 | Drive 자동 존재 확인은 `daily`로 스케줄한다. 첫 실행과 이후 매일의 자동 snapshot은 관측값·Drive 참조·원본 Evidence Version을 불변으로 남긴다. |
| 회귀·음성 시험 | 세 통제 각각에서 활성 파일은 `passed`, 실제 파일 누락은 `failed`, 인증·네트워크·malformed 응답은 `inconclusive`다. 서로 다른 활성 Instance Control에는 해당 통제가 실제 있을 때만 별도 Test Run이 생긴다. |

## CON-C-02 · CON-C-08 · CON-E-02 — 복구시험 결과보고서 (전역 보조 증적)

| 항목 | 기준 |
| --- | --- |
| 적용 범위 | `09_점검·훈련·복구시험_결과보고서.docx`는 활성 상태이면서 해당 통제가 실제 적용된 모든 Instance Control에 rolling evidence로 연결한다. 따라서 `CON-C-02`·`CON-E-02`는 시스템 Instance에, `CON-C-08`은 시스템·서비스 Instance에만 연결된다. 보관(archived) Instance와 최신 `applicability_decisions`가 `not_applicable` 또는 `alternative_control`인 Instance Control에는 새 연결을 만들지 않는다. |
| 증적 위치 | 치뽀 Drive 증적 폴더 안의 정확한 파일명을 사용하고, AWS WIF collector가 원본을 private Evidence Version으로 복사한다. Drive URL·서비스 계정 키·토큰은 Test Run이나 문서에 저장하지 않는다. |
| 판정 경계 | 이 연결은 수동 검토자가 Test & Review에서 선택할 수 있는 보조 증적이다. 파일의 존재·표시만으로 `passed`가 되지 않으며, 수동 체크리스트와 복구·정상 운영 확인을 완료한 Test Run만 판정을 바꿀 수 있다. |
| 회귀·음성 시험 | 두 개 이상의 활성 Instance에 각각 별도 Evidence Asset으로 연결되는지, 서비스 Instance에 `CON-E-02`가 생기지 않는지, archived Instance에 새 링크가 생기지 않는지, 그리고 이 동기화가 `testing.test_run_evidence`나 자동 `passed`를 만들지 않는지를 확인한다. |

## 향후 자산대장 연동 범위

`06_자산·공급자_관리대장`과 NetBox·GitHub·AWS의 대조는 `AST-C-01`·`AST-C-02`에 한정해 별도 설계·구현한다. 현재 운영 대상에는 존재하지 않는 `AST-C-07` 기기 반납일 규칙을 등록하거나 스케줄하지 않는다. 이 분리는 정책서 존재 확인의 월간 결과와 자산대장 불일치의 `failed` 판정을 섞지 않기 위한 것이다.

새 행은 위 템플릿을 복사해 추가하고, `failed`와 `inconclusive`를 섞지 않는다.
