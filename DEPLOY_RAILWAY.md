# Railway Quick Deploy

도메인 없이 바로 공개 링크를 받아 테스트하려면 Railway가 가장 간단합니다. Railway는 서비스에 `*.up.railway.app` 주소를 생성해 줍니다.

공식 참고:

- [Public Networking](https://docs.railway.com/guides/public-networking)
- [Working with Domains](https://docs.railway.com/networking/domains/working-with-domains)
- [Using Volumes](https://docs.railway.com/guides/volumes)

## 1. GitHub에 올리기

먼저 이 프로젝트를 GitHub 저장소에 올립니다.

예시:

```bash
git init
git add .
git commit -m "Prepare Railway deployment"
git branch -M main
git remote add origin <YOUR_GITHUB_REPO_URL>
git push -u origin main
```

## 2. Railway 프로젝트 만들기

1. Railway에 로그인합니다.
2. `New Project` 선택
3. `Deploy from GitHub repo` 선택
4. 방금 올린 저장소 선택

Railway는 저장소에 `Dockerfile`이 있으면 Docker 방식으로 배포를 시도합니다.

## 3. 환경 변수 확인

현재 앱은 기본적으로 다음 값을 사용합니다.

- `HOST=0.0.0.0`
- `PORT`는 Railway가 자동 주입하는 값을 사용 가능
- `COOKIE_SECURE=true` 권장

Railway Variables에 아래 값을 넣는 것을 권장합니다.

```text
COOKIE_SECURE=true
```

## 4. 공개 링크 생성

Railway 문서 기준으로:

1. 서비스 설정으로 이동
2. `Networking`
3. `Public Networking`
4. `Generate Domain`

그러면 Railway가 `*.up.railway.app` 주소를 생성합니다.

## 5. SQLite 데이터 유지

이 프로젝트는 현재 `insta_manager.db`를 사용합니다. Railway 문서 기준으로 영속 저장이 필요하면 Volume을 붙여야 합니다.

권장 방식:

1. Railway 프로젝트에서 `Volume` 생성
2. 이 서비스에 연결
3. Mount Path를 `/app` 으로 설정

이 앱은 `/app/insta_manager.db` 를 사용하므로 `/app` 마운트가 가장 단순합니다.

참고:
- Railway는 볼륨을 서비스에 붙이면 해당 경로를 영구 저장합니다.
- 앱 파일은 `/app` 아래에 배치됩니다.

## 6. 첫 로그인

앱이 처음 실행되면 기본 관리자 계정이 자동 생성됩니다.

- 아이디: `admin`
- 비밀번호: `ChangeMe123!`

로그인 후 바로 아래 작업을 권장합니다.

1. 관리자 비밀번호 변경
2. 회사용 관리자 계정 추가
3. 기본 admin 계정 비활성화 또는 보조용으로 유지

## 7. 중요한 운영 주의

테스트용으론 SQLite + Volume 조합으로 충분할 수 있습니다.

하지만 회사에서 본격 운영하려면 다음 전환을 권장합니다.

- SQLite -> PostgreSQL
- Railway Volume 백업 정책 마련
- 관리자 계정 최소화
- 강한 비밀번호 사용

## 8. 가장 빠른 사용 경로

1. GitHub에 업로드
2. Railway에서 저장소 연결
3. Deploy 완료 대기
4. Public Networking -> Generate Domain
5. 링크 접속 후 `admin / ChangeMe123!` 로그인
