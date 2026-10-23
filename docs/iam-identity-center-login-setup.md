# GapZer0 내부 로그인: AWS IAM Identity Center 설정

이 문서는 GapZer0 내부 실험 환경에서 AWS IAM Identity Center를 SAML 2.0 IdP로 쓰는 방법이다. 기존 IAM User의 콘솔 비밀번호나 access key는 GapZer0 로그인에 사용하지 않는다.

## 접근 모델

```text
팀원 → IAM Identity Center 사용자/그룹 → GapZer0 SAML 애플리케이션
                                             → GapZer0 앱 허용 목록
                                             → 내부 화면·API
```

IAM Identity Center 애플리케이션에 할당된 사용자 또는 그룹만 SAML assertion을 받을 수 있다. 앱도 별도의 이메일/도메인 allowlist를 검사한다. 따라서 애플리케이션 URL을 아는 외부 사용자는 로그인하거나 내부 화면과 API 문서를 볼 수 없다.

현재 내부 서비스는 allowlist와 검증된 SAML 세션을 사용하며, 이메일을 `iam.users`의 업무 담당자 디렉터리에 연결한다. 전체 조회·담당자 실행·세션 만료 경계는 [SAML·담당자 권한](saml-assignee-authorization.md)을 따른다. 다중 테넌트 멤버십·Instance grant 확장은 현재 구현과 별개다.

## 1. IAM Identity Center 활성화

1. AWS Organizations 관리 계정에서 관리자 권한으로 AWS Console에 로그인한다.
2. **IAM Identity Center**를 열어 **organization instance**를 활성화한다. GapZer0 같은 customer-managed SAML 애플리케이션에는 이 구성이 적합하다.
3. 별도 AD를 만들지 말고 기본 **Identity Center directory**를 identity source로 사용한다. AWS Managed Microsoft AD는 이 로그인에 필요하지 않다.
4. **Users**에서 팀원별 사용자를 만든다. 사용자별 초대 메일이 발송되므로 각자 비밀번호와 MFA를 등록한다.
5. **Groups**에서 `gapzero-internal` 그룹을 만들고, GapZer0 사용이 허가된 팀원만 직접 구성원으로 추가한다. 중첩 그룹은 애플리케이션 할당에 사용하지 않는다.

IAM 계정 접근 권한은 이 단계와 별개다. GapZer0 로그인만 필요한 사용자에게 AWS account permission set을 줄 필요가 없다.

## 2. GapZer0 SAML 애플리케이션 생성

IAM Identity Center → **Applications** → **Customer managed** → **Add application**에서 다음과 같이 만든다.

| 항목 | 값 |
| --- | --- |
| Setup preference | I have an application I want to set up |
| Application type | SAML 2.0 |
| Display name | `GapZer0 Internal` |
| Application start URL | `https://whs4-gapzer0.kro.kr/api/auth/login` |
| Application ACS URL | `https://whs4-gapzer0.kro.kr/api/auth/acs` |
| Application SAML audience | `https://whs4-gapzer0.kro.kr/saml/metadata` |
| Session duration | 1 hour |

**Configure application** 화면에서 제출하기 전에 표시되는 **IAM Identity Center SAML metadata file**을 내려받는다. 이 파일은 IdP signing certificate와 endpoint를 담은 공개 메타데이터이지만, 배포 구성과 한곳에서 관리하기 위해 GitHub Secret으로 전달한다. 제출 후 상세 화면에는 이 다운로드 항목이 보이지 않을 수 있으므로, 놓쳤다면 애플리케이션을 다시 만들면서 이 단계에서 내려받는다.

제출 후 애플리케이션의 **Actions → Edit attribute mapping**에서 다음을 설정한다.

| Application attribute | IAM Identity Center 값 | Format |
| --- | --- | --- |
| Subject | `${user:email}` | `emailAddress` |
| `email` | `${user:email}` | `unspecified` |
| `display_name` | `${user:name}` | `unspecified` |

`Subject`는 표시 이름이 아니라 로그인 식별자다. 현재는 이메일로 allowlist와 업무 디렉터리를 연결하며, 별도 외부 subject 기반 매핑을 구현했다고 가정하지 않는다.

## 3. 팀원에게 로그인 권한 주기

IAM Identity Center → **Applications** → **GapZer0 Internal** → **Assigned users** → **Assign users**에서 `gapzero-internal` 그룹을 할당한다.

새 팀원을 추가할 때는 아래만 수행한다.

1. **Users**에서 사용자를 추가하고 초대 메일을 보낸다. 기존 Identity Center 사용자는 생략한다.
2. 사용자를 `gapzero-internal`의 직접 구성원으로 넣는다.
3. 팀원은 초대 메일에서 MFA를 등록한 뒤 `https://<directory-alias>.awsapps.com/start` AWS access portal에 로그인하거나 GapZer0 주소를 직접 연다.

사용자를 이 그룹에서 제거하면 다음 IAM Identity Center 로그인부터 접근할 수 없다. 앱의 1시간 세션이 이미 발급된 경우에는 최대 한 시간 안에 만료된다. 즉시 차단이 필요한 경우 앱을 재배포하면서 해당 사용자를 `GAPZERO_AUTH_ALLOWED_SUBJECTS`에서 제거한다.

## 4. 인프라 반영과 GitHub Actions 설정

Flask session-signing secret은 GitHub Secret으로 만들거나 복사하지 않는다.
첫 배포 시 EC2가 `/opt/gapzero/auth/session-secret`에 난수 값을 만들고, API
컨테이너 사용자만 읽을 수 있도록 읽기 전용 mount한다. 이 값은 EC2의 암호화된
root volume에만 남으며 GitHub Actions와 SSM Run Command에는 전달되지 않는다.
기존에 `GAPZERO_SESSION_SECRET`을 등록했다면 이 구현에서는 사용하지 않으므로
삭제해도 된다.

아래 값은 GitHub repository의 **Settings → Secrets and variables → Actions → Secrets**에 저장한다. 실제 값을 저장소나 이미지에 커밋하지 않는다.

| Secret | 값 |
| --- | --- |
| `GAPZERO_SAML_IDP_METADATA_B64` | 내려받은 IdP metadata XML을 Base64 한 줄로 인코딩한 값 |
| `GAPZERO_AUTH_ALLOWED_EMAIL_DOMAINS` | 허용할 내부 메일 도메인. 예: `example.com` |
| `GAPZERO_AUTH_ALLOWED_SUBJECTS` | 도메인 예외가 필요한 정확한 이메일의 쉼표 목록. 예: `partner@example.org` |
| `GAPZERO_CONNECTION_ADMINS` (선택) | [연동 설정](connections-implementation.md)에서 값을 보고·시험하고·저장할 연동 관리자 이메일(또는 SAML subject)의 쉼표 목록. 비우면 모두 보기 전용 |

도메인과 사용자 목록 중 하나 이상은 반드시 설정한다. 둘 다 비어 있으면 앱은 **fail closed**로 동작해 어떤 사용자도 로그인시키지 않는다.

Mac 또는 Linux에서 metadata 값을 준비하는 예시는 다음과 같다.

```bash
base64 < iam-identity-center-metadata.xml | tr -d '\n'
```

배포 workflow는 metadata와 allowlist를 EC2의 `/opt/gapzero/auth/`에 쓰고,
Flask 컨테이너에 읽기 전용으로 mount한다. session secret의 값은 GitHub Actions나
SSM Run Command에 전달되지 않는다. workflow가 SAML 설정 또는 allowlist 없이 실행되면 배포 단계에서 실패한다.

## 5. 확인 절차

1. `gapzero-internal`에 속한 사용자로 GapZer0 주소를 열어 IAM Identity Center 로그인 화면으로 이동하는지 확인한다.
2. 인증 후 원래 화면으로 돌아오는지 확인한다.
3. 그룹에 속하지 않은 별도 테스트 사용자는 AWS access portal에 `GapZer0 Internal` 카드가 보이지 않는지 확인한다.
4. 그 테스트 사용자가 GapZer0 URL을 직접 열어도 화면·`/api/docs/`·`/api/v1/*`를 볼 수 없는지 확인한다.
5. 허용 그룹의 사용자를 제거해 다시 테스트한다.

## 보안 경계와 운영 주의사항

- AWS IAM User credentials, root credentials, access key는 절대 GapZer0에 입력하지 않는다.
- Nginx는 frontend를 proxy하기 전에 `/api/auth/session`을 확인하고, Flask는 API와 Swagger에도 동일한 세션 검사를 적용한다.
- SAML assertion은 IAM Identity Center metadata의 signing certificate로 검증하며, 서명되지 않은 assertion과 IdP-initiated unsolicited response는 거부한다.
- SAML ACS는 IdP의 cross-site POST를 받아야 하므로, assertion 요청 ID와 난수 RelayState를 검증한다. 로그인 뒤 POST·PUT·PATCH·DELETE 요청은 GapZer0 HTTPS origin에서만 받도록 CSRF를 방어한다.
- session-signing secret은 EC2의 `/opt/gapzero/auth/session-secret`에만 보관한다. EC2가 교체되거나 해당 파일을 안전하게 교체한 뒤 재배포하면 이전 로그인 session은 즉시 무효화된다.
- IAM Identity Center는 사용자별 할당보다 그룹 할당이 운영에 적합하다. 중첩 그룹은 애플리케이션 할당에서 지원되지 않는다.
- 현재 담당자 기반 정책에는 독립 승인 분리가 강제되지 않는다. 조직 멤버십·역할·Instance 범위·독립 승인은 상용화 목표이며, 현재 SAML 설정만으로 그 요건을 충족했다고 판단하지 않는다.
