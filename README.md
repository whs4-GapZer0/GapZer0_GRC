# GapZer0_GRC

GapZer0 Framework 기반의 GRC 운영 대시보드와 업무 API 프로젝트입니다.
기능별 공식 문서는 [프로젝트 문서 안내](docs/README.md),
팀원 PC의 실행 환경은 [로컬 개발 안내](docs/local-development-guide.md)를 참고하세요.


과거 기획·Sprint·QA·스크럼 자료는 [개발 이력 요약](docs/development-history-summary.md)에 통합했습니다.

### 커밋 메세지 양식

```
[TYPE] 간결한 제목
ex. [DOCS] README 커밋 컨벤션 추가
```
GitHub Issues는 CI 실패 자동화에 사용하므로 커밋 메시지에는 이슈 번호를 강제하지 않습니다.

| TYPE         |                               | 
| ------------ | ------------------------------------ | 
| **FEAT**     | 새로운 기능 추가                            | 
| **FIX**      | 버그 수정                                |
| **DOCS**     | 문서 수정(README, 가이드, 주석 등)             |  
| **STYLE**    | 코드 포맷/세미콜론/공백 등, 로직 변경 없음        |
| **REFACTOR** | 리팩터링(동작 동일, 구조 개선/성능 향상)             | 
| **TEST**     | 테스트 코드 추가/수정                         | 
| **CHORE**    | 빌드/배포/의존성/스크립트 등 개발환경(패키지 매니저 포함) 변경 |
