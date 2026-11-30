# 도수치료 관리급여 변화 분석 AI Agent

도수치료의 관리급여 전환 전후에 환자 의료비, 의료기관의 진료·운영, 물리치료 인력 및 시장에 나타나는 변화를 공공데이터로 분석하는 프로젝트입니다.

## 핵심 기능
- HIRA 공개 API를 통한 지역별·의원급 표시과목별 원자료 자동 수집
- CSV 데이터 품질 검증 및 표준 데이터 변환
- 제도 전환 시점(2026-07-01)을 기준으로 시행 전·후 기술통계 산출
- 분석 결과와 자료의 한계를 함께 표시하는 Streamlit 대시보드
- 매월 1일(한국시간 09:00) 자동 업데이트 확인

## 현재 데이터와 한계
현재 확보된 기준선은 2025년 연간 자료입니다. 정책 시행 후 자료가 연결되기 전에는 정책 효과를 판단하지 않습니다. 청구금액은 환자 본인부담금과 같지 않으며, 지역 집계와 의원급 표시과목 집계는 서로 다른 모집단이므로 합산하지 않습니다. 상세 내용은 [데이터 소스 안내](docs/data_sources.md)를 참고하세요.

## 빠른 실행
```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m src.fetch_hira
python -m src.ingest
python -m src.analysis
python -m src.agent
streamlit run app.py
```

## 자동 수집 설정
GitHub 저장소의 Settings → Secrets and variables → Actions에서 아래 Secret을 등록하세요.

- DATA_GO_KR_SERVICE_KEY: 공공데이터포털에서 발급받은 서비스키(Decoding 키 권장)

Secret이 없으면 기존 data/raw CSV를 유지한 채 분석을 진행합니다. 인증키를 코드에 직접 쓰지 마세요. GitHub Actions는 매월 1일 09:00(한국시간)에 API를 조회합니다. 데이터셋의 실제 갱신주기는 연간이므로 매월 새 데이터가 생기는 것은 아닙니다.

## 대시보드 배포
Streamlit Community Cloud 최초 배포 절차는 [배포 안내](docs/deploy.md)를 참고하세요. 저장소와 앱 파일은 준비되어 있지만, 최초 배포는 사용자 계정의 GitHub 권한 승인이 필요합니다.

## 프로젝트 구조
```
app.py
src/
  fetch_hira.py
  ingest.py
  analysis.py
  agent.py
tests/
  test_fetch_hira.py
data/raw/
data/processed/
docs/
.github/workflows/monthly-update.yml
```

## 분석 시 주의
- 제도 시행 전후의 단순 차이는 제도 효과의 인과적 증거가 아닙니다.
- 계절성, 환자 구성, 의료기관 구성, 다른 정책 변화 등을 통제해야 합니다.
- MX122와 KR001~KR006은 코드·제도 정의가 달라 단순 연속 시계열로 연결하지 않습니다.
- 물리치료사 고용 변화는 별도 인력·고용 통계가 연결되기 전까지 추정하지 않습니다.
