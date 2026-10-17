# GapZer0 최종 백업 (2026-10-17)

2026-10-17 최종 발표 뒤 AWS 리소스를 정리하기 전에 남긴 백업입니다. 계정 992764023398, 리전 ap-northeast-2입니다.
이 브랜치는 코드와 이력이 없는 orphan 브랜치라서 배포나 GitHub Actions가 돌지 않습니다.

## 들어 있는 것

| 경로 | 내용 |
|---|---|
| `captures/grc/` | GRC 웹(whs4-gapzer0.kro.kr) 주요 화면 8장. 운영 개요, Instance 목록·상세, 프레임워크 카탈로그, 통제 상세(TVM-C-06), 증적 관리, 개선·예외, 사내 관리 |
| `captures/aws/` | AWS 콘솔 4장. CloudFormation 스택 15개, EC2 7대, RDS 3개, 2026년 10월 청구서 |
| `backup/` | DB 덤프와 S3 증적 파일. 두 번째 커밋에서 추가됨 |

## backup/ 구성 (추가 예정)

- `dumps/rds/`
  - `grc-gapzero-rds.tgz`: GRC RDS(PostgreSQL 18.3). `gapzero.dump`, `postgres.dump`, `globals.sql`
  - `netbox-rds.tgz`: NetBox RDS(PostgreSQL 18.3). `netbox.dump`
  - `chibbo-rds.tgz`: 치뽀 RDS(PostgreSQL 16.15). `chibbo.dump`
- `dumps/practice/`
  - Dependency-Track·ThingsBoard PostgreSQL 덤프
  - Greenbone gvmd 덤프(NVT·SCAP 피드 데이터 제외)
  - Wazuh manager 설정과 alerts
- `s3/`
  - `gapzero-evidence`: 증적 버킷의 현재 버전
  - `chibbo-audit`, `chibbo-confighistory`: 치뽀 감사 버킷과 Config 이력 버킷

덤프는 `pg_dump -Fc`(custom 형식)로 받았습니다. 역할 비밀번호는 넣지 않았습니다(`--no-role-passwords`).

## 복원 예시

```bash
tar xzf grc-gapzero-rds.tgz        # d/gapzero.dump 등이 풀림
createdb gapzero
pg_restore -d gapzero --no-owner d/gapzero.dump
```

100MB를 넘는 파일은 GitHub 제한 때문에 `.part*`로 나눠 두었습니다. `cat 파일.part* > 파일`로 합친 뒤 사용하세요.
