# 인스타그램 DB 추출 & DM 관리 프로그램 v1.0

## 설치 방법

### 1. Python 설치
Python 3.11 이상이 필요합니다.
https://www.python.org/downloads/

### 2. 라이브러리 설치
터미널(cmd)에서 아래 명령어 실행:

```bash
pip install -r requirements.txt
```

또는 개별 설치:
```bash
pip install PyQt6 instagrapi openpyxl
```

### 3. 실행
```bash
python main.py
```

---

## 사용 방법

### 1. 계정 관리 탭
- [+ 계정 추가] 버튼으로 인스타그램 계정 등록
- [▶ 로그인] 버튼으로 로그인 (초록색 = 활성)
- 계정당 일일 DM 한도 설정 가능 (권장: 30~50건)

### 2. DB 추출 탭
- 키워드/해시태그, 팔로워, 팔로잉 중 추출 방식 선택
- 키워드는 쉼표(,)로 여러 개 입력 가능
- 딜레이 최소 3초 이상 권장 (계정 보호)

### 3. DB 관리 탭
- 수집된 유저 목록 확인 및 필터
- "미발송만 보기" 체크 시 아직 DM 안 보낸 계정만 표시
- CSV/Excel 내보내기 및 가져오기 지원

### 4. DM 발송 탭
- 발송 계정, 템플릿 선택
- [대상 불러오기] 후 [▶ DM 발송 시작]
- 발송 성공/실패 실시간 로그 표시
- 중복 발송 자동 방지

### 5. 발송 이력 탭
- 발송 기록 조회 (성공/실패 필터)
- 계정별, 날짜별 확인 가능

### 6. 설정 탭
- DM 템플릿 생성 및 관리
  - `{username}` = 상대방 인스타 아이디로 자동 치환
  - `{nickname}` = 닉네임으로 자동 치환
- 프록시 등록 및 관리

---

## 폴더 구조

```
insta_manager/
├── main.py              # 실행 파일
├── database.py          # DB 관리 (SQLite)
├── instagram_client.py  # 인스타그램 API
├── style.py             # 다크 테마
├── requirements.txt
├── insta_manager.db     # 실행 후 자동 생성
└── ui/
    ├── main_window.py
    ├── account_tab.py
    ├── extract_tab.py
    ├── db_tab.py
    ├── dm_tab.py
    ├── history_tab.py
    └── settings_tab.py
```

---

## 주의사항
- Instagram 이용약관상 자동화 도구 사용은 계정 정지 위험이 있습니다.
- 계정당 하루 DM은 30~50건 이하로 유지하세요.
- 신규 계정은 10~20건으로 시작 후 점진적으로 늘리세요.
- 동일 IP에서 여러 계정 사용 시 프록시를 반드시 설정하세요.
