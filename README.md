# GapZer0 최종 백업 (2026-10-17)

2026-10-17 최종 발표 뒤 AWS 리소스를 정리하기 전에 남긴 백업입니다. 계정 992764023398, 리전 ap-northeast-2입니다.
이 브랜치는 코드와 이력이 없는 orphan 브랜치라서 배포나 GitHub Actions가 돌지 않습니다.

## 들어 있는 것

| 경로 | 내용 |
|---|---|
| `captures/grc/` | GRC 웹(whs4-gapzer0.kro.kr) 주요 화면 8장. 운영 개요, Instance 목록·상세, 프레임워크 카탈로그, 통제 상세(TVM-C-06), 증적 관리, 개선·예외, 사내 관리 |
| `captures/aws/` | AWS 콘솔 4장. CloudFormation 스택 15개, EC2 7대, RDS 3개, 2026년 10월 청구서 |
| `backup/` | DB 덤프와 S3 증적 파일(약 242MB, 6,084개) |

## backup/ 구성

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

100MB를 넘는 파일은 GitHub 제한 때문에 `.part*`로 나눠 두었습니다. 지금은 `dumps/practice/dependency-track.tgz`(131MB) 하나입니다.

```bash
cd backup/dumps/practice
cat dependency-track.tgz.part0 dependency-track.tgz.part1 > dependency-track.tgz
sha256sum -c dependency-track.tgz.sha256
```

## 백업 시점의 상태

- 덤프 시각: 2026-10-17 14:03~14:06 KST(UTC 05:03~05:06)
- 덤프를 받으려고 EC2 7대와 RDS 3개를 잠시 켰다가, 끝난 뒤 다시 중지했습니다.
- 치뽀 DB 덤프용으로 넣었던 임시 보안 그룹 규칙 2개(스캐너 → 치뽀 DB 5432)는 덤프 직후 지웠습니다.
- CloudShell에서 묶은 원본 tar의 SHA-256 앞부분은 `10c443823642958e`이고, 이 저장소의 파일은 그 tar를 풀어 그대로 옮긴 것입니다.
