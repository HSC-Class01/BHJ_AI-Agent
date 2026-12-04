# Streamlit Community Cloud 배포

이 저장소의 대시보드는 Streamlit 앱(`app.py`)과 독립 실행형 HTML로 열 수 있습니다. 두 방식 모두 `data/processed/observations.csv`를 사용합니다.

## 브라우저에서 HTML로 열기

```bash
python -m pip install -r requirements.txt
python -m src.dashboard dashboard-preview.html
```

생성된 `dashboard-preview.html`을 브라우저에서 열면 지표 선택, 범주 비교, 상세 표 및 CSV 다운로드를 이용할 수 있습니다. HTML에는 생성 시점의 관측치가 포함됩니다. 저장소 데이터가 바뀌면 HTML을 다시 생성하세요.

## 최초 배포

1. [Streamlit Community Cloud](https://share.streamlit.io/)에 접속합니다.
2. **Continue with GitHub**로 로그인합니다.
3. Workspaces 메뉴에서 GitHub 계정을 연결하고 공개 저장소 접근을 승인합니다.
4. **Create app → Yup, I have an app**을 선택합니다.
5. 다음 값을 입력합니다.
   - Repository: `HSC-Class01/BHJ_AI-Agent`
   - Branch: `main`
   - Main file path: `app.py`
6. App URL에 원하는 사용 가능 주소를 정하고 **Deploy**를 누릅니다.

## 배포 후 업데이트

GitHub의 `main` 브랜치에 코드가 반영되면 Community Cloud가 앱을 자동으로 업데이트합니다. 배포 상태와 로그는 Community Cloud의 앱 관리 화면에서 확인합니다.

## 데이터 API 키 설정

자동 원자료 수집을 사용하려면 GitHub 저장소의 **Settings → Secrets and variables → Actions → New repository secret**에서 아래 Secret을 추가합니다.

- Name: `DATA_GO_KR_SERVICE_KEY`
- Secret: 공공데이터포털에서 발급받은 일반 인증키(Decoding 키 권장)

키를 코드, README, 이슈, 커밋에 직접 입력하지 마세요. Secret이 비어 있으면 자동 수집기는 기존 `data/raw/` CSV를 유지하고 나머지 분석 파이프라인을 계속 실행합니다.

선택적으로 표준 스키마 CSV를 외부에서 제공하는 경우 `PUBLIC_DATA_CSV_URL` Secret도 사용할 수 있습니다.

## 유의사항

- HIRA 두 자료는 연간 갱신 데이터입니다. 월간 스케줄은 새 파일 공개 여부를 확인하는 주기이지, 월별 진료 통계가 생성된다는 뜻은 아닙니다.
- 최초 배포는 GitHub/Streamlit 계정 권한 승인이 필요하므로 에이전트가 대신 완료할 수 없습니다.
