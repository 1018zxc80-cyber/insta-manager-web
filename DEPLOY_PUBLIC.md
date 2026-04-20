# Public Deployment Guide

이 문서는 `insta_manager`를 회사 내부 전용이 아니라 외부에서도 접속 가능한 사이트로 배포하는 기준입니다.

## 1. 권장 배포 구조

- 앱 서버: `web_app.py`
- 리버스 프록시 / HTTPS: `Caddy`
- 도메인: 예) `manager.yourcompany.com`
- 배포 방식: `Docker Compose`

이 구성은 도메인만 정상 연결되면 HTTPS 인증서를 자동으로 발급받아 사이트를 올릴 수 있습니다.

## 2. 배포 전 준비

필수 준비물:

- 리눅스 서버 1대 (Ubuntu 22.04 이상 권장)
- Docker / Docker Compose 설치
- 도메인 1개
- 도메인의 DNS A 레코드를 서버 공인 IP로 연결

권장 서버 사양:

- CPU 2코어 이상
- RAM 4GB 이상
- SSD 20GB 이상

## 3. 파일 준비

프로젝트 루트에서 아래 파일들을 사용합니다.

- `Dockerfile.web`
- `docker-compose.public.yml`
- `deploy/Caddyfile`
- `.env.public.example`

`.env.public.example`를 복사해서 `.env`로 만드세요.

예시:

```env
DOMAIN=manager.yourcompany.com
SITE_EMAIL=admin@yourcompany.com
```

## 4. 서버에서 실행

```bash
docker compose -f docker-compose.public.yml up -d --build
```

실행 후 접속:

- `https://manager.yourcompany.com`

## 5. 초기 로그인

앱이 처음 실행되면 기본 관리자 계정이 자동 생성됩니다.

- 아이디: `admin`
- 비밀번호: `ChangeMe123!`

첫 로그인 후 반드시 다음 작업을 하세요.

1. `설정 > 사내 사용자 관리`에서 회사용 관리자 계정을 새로 만듭니다.
2. 기본 관리자 비밀번호를 변경합니다.
3. 가능하면 기본 `admin` 계정은 비활성화하거나 별도 관리용으로만 남깁니다.

## 6. 데이터 보관

현재 버전은 SQLite 파일 `insta_manager.db`를 사용합니다.

장점:

- 빠르게 배포 가능
- 별도 DB 서버가 없어도 됨

주의:

- 사용자 수가 많아지면 PostgreSQL로 이전하는 것이 더 안정적입니다.
- 반드시 주기적으로 `insta_manager.db` 백업을 하세요.

간단 백업 예시:

```bash
cp insta_manager.db backups/insta_manager-$(date +%F-%H%M).db
```

## 7. 운영 권장 사항

- 관리자 계정은 최소 인원만 유지
- 서버 방화벽에서 80/443만 외부 공개
- SSH는 허용 IP 제한 권장
- 정기 백업 필수
- 공개 서비스라면 추후 PostgreSQL 전환 권장

## 8. 비밀번호 재설정

관리자 비밀번호를 잊었을 경우:

```bash
python reset_admin_password.py --username admin --password "NewStrongPassword123!"
```

컨테이너 내부에서 실행해야 할 경우:

```bash
docker exec -it insta_manager_app python reset_admin_password.py --username admin --password "NewStrongPassword123!"
```

## 9. 다음 권장 단계

공개 사이트로 장기 운영하려면 다음을 추가하는 것이 좋습니다.

- PostgreSQL 전환
- 로그인 실패 횟수 제한
- 감사 로그 저장
- 관리자 2단계 인증
- 백업 자동화
