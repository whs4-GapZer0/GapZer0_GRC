# PF 검증 방법

이 문서는 Test & Review 행별 PF(Proof/Finding) 검증 기준을 추가하는 형식이다. 증적의 실제 내용이나 인증 정보는 이 문서에 저장하지 않는다.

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
| 통제 코드·대상 인스턴스 | `GOV-C-02`, 치뽀컴퍼니 주식회사 (`031662278927`)에만 적용한다. |
| 증적 위치 | Google Drive 정책서 (`12isZXD46L8xgPXJnCThUfiRyHj_-Eb44`) 및 치뽀 증적 폴더에서 `01_정보보호및개인정보보호_정책서.docx`를 정확한 이름으로 찾는다. WIF로 인증한 collector 서비스 계정은 해당 폴더의 읽기 전용 Viewer여야 한다. 수집한 DOCX Evidence Version은 같은 Test Run에 `source_document`로 직접 연결한다. |
| Pass | Drive 메타데이터상 폴더 안에 휴지통이 아닌 정확한 이름의 파일이 하나 있다. 동명이본은 수정 시간이 가장 최근인 하나만 선택한다. MIME 형식과 본문 파싱은 판정 대상이 아니다. |
| Failed | 조회는 성공했지만 해당 폴더에 활성 상태의 정확한 파일명이 없다. |
| Inconclusive | AWS WIF 구성·임시 자격증명·권한 거부(403/404), TLS·네트워크·시간초과, 검색 응답 형식 오류 또는 최신 수정 시간이 동률인 동명이본이다. |
| 주기·스냅샷 | 최초 1회 저장 후 **직전 자동 스냅샷**을 기준으로 달력상 1개월마다 실행한다. 수동 재시험은 다음 정기 실행일을 바꾸지 않는다. 관측값·Drive 참조·판정은 불변 스냅샷에 남긴다. |
| 회귀·음성 시험 | 정상 활성 파일은 `passed`; 휴지통/이름 불일치는 `failed`; 인증·네트워크·malformed 응답은 `inconclusive`; 다른 Instance에는 수집·스냅샷을 만들지 않는다. |
| 재검증 | 파일 복구·이름 정정·동일 이름의 새 업로드 후에는 동일한 Drive 폴더·정확한 파일명 검색을 자동 재실행한다. 활성 파일이 있으면 `passed` 재시험으로 기록하고, 파일이 없으면 `failed`, 인증·권한·네트워크·응답 형식 문제는 `inconclusive`로 보존한다. `passed`가 아닌 재시험은 해결 완료 근거가 되지 않는다. |

## AST-C-07 — 기기 반납일 경과 확인

| 항목 | 기준 |
| --- | --- |
| 통제 코드·대상 인스턴스 | `AST-C-07`, 치뽀컴퍼니 주식회사 (`031662278927`)에만 적용한다. |
| 증적 위치 | Google Drive XLSX `05_인원·권한_관리대장.xlsx` (`1n3teCXwya7jxQgbpzvJmLtL2_rc6sbO5`)의 `device_assignment` 탭 `반납일` 열이다. 수집한 XLSX Evidence Version은 같은 Test Run에 `source_document`로 직접 연결한다. |
| Pass | 비어 있지 않은 모든 `반납일`이 KST 기준일과 같거나 이후다. 빈 반납일은 이 기한 검사의 대상이 아니다. |
| Failed | 해석 가능한 `반납일`이 KST 기준일보다 이전이다. 경과한 행마다 관측값을 남긴다. |
| Inconclusive | Drive 인증·권한·네트워크·시간초과·응답 형식 오류, `device_assignment` 탭 또는 `반납일` 머리글 누락, 비어 있지 않은 반납일 값의 날짜 해석 실패다. |
| 주기·스냅샷 | GRC Instance Control 주기를 `daily`로 두고 매일 due snapshot을 만든다. worker의 실행 간격은 중앙 scheduler가 정하지만, 실제 실행 여부는 이 daily 주기와 마지막 자동 snapshot이 결정한다. |
| 회귀·음성 시험 | 전일 반납일은 `failed`; 기준일과 다음 날은 `passed`; 빈 값은 무시한다. 날짜 형식 오류·탭/머리글 누락·403·timeout은 `inconclusive`다. 다른 Instance에는 조회·Evidence Version·control link·Test Run이 생기지 않는다. |
| 재검증 | 경과 항목의 반납일을 기준일 이후로 정정한 뒤 같은 XLSX를 다시 수집한다. 새 또는 재사용 Evidence Version을 새 daily Test Run에 연결한다. `failed`는 실제 경과가 해소될 때까지 유지하고, 연동 실패는 `inconclusive`로 별도 보존한다. |

새 행은 위 템플릿을 복사해 추가하고, `failed`와 `inconclusive`를 섞지 않는다.
