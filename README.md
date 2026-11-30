# 도수치료 관리급여 변화 분석 AI Agent

도수치료의 관리급여 전환 전후에 환자 의료비, 의료기관의 진료·운영, 물리치료 인력 및 시장에 나타나는 변화를 공공데이터로 분석하는 프로젝트입니다.

## 핵심 기능
- 공공기관에서 공개하는 원자료(CSV) 수집 및 데이터 품질 검증
- 제도 전환 시점(2026-07-01)을 기준으로 전후 지표 비교
- 환자 부담, 이용량, 의료기관 공급, 지역·기관 종별 차이 분석
- 분석 결과와 데이터 한계를 함께 표시하는 Streamlit 대시보드
- 매월 1일(UTC 기준 00:00, 한국시간 09:00) 자동 업데이트

## 현재 단계와 중요한 제한
이 저장소는 분석 파이프라인의 초기 골격입니다. 현재 저장소에는 검증된 관측 데이터가 없으므로 수치나 효과를 임의로 만들지 않습니다. 데이터가 연결되기 전 대시보드에는 분석 결과 대신 데이터 연결 안내가 표시됩니다.

관리급여 제도 기준은 보건복지부 및 건강보험심사평가원 공지에 따라 관리합니다. 현재 기준 참고 링크:
- [보건복지부: 비급여 적정 관리체계 추진](https://mohw.go.kr/menu.es?mid=a10716010000)
- [심평원: 도수치료 급여기준(고시 제2026-136호)](https://www.hira.or.kr/rc/insu/insuadtcrtr/InsuAdtCrtrPopup.do?brdBltNo=&brdScnBltNo=4&isPopupYn=Y&mtgHmeDd=20260701&mtgMtrRegSno=1&sno=4)

## 실행
```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

## 데이터 연결
공식 자료 후보와 자료별 해석상 주의점은 [데이터 소스 안내](docs/data_sources.md)를 참고하세요.
1. 공개 데이터 제공기관에서 도수치료 이용량·진료비·기관 현황 등 원자료를 확보합니다.
2. 공공데이터포털에서 받은 HIRA CSV를 `data/raw/hira_by_region.csv` 또는 `data/raw/hira_by_specialty.csv`로 저장해 저장소에 업로드합니다. 표준 형식 CSV는 `data/raw/observations.csv` 또는 `PUBLIC_DATA_CSV_URL`로 연결할 수 있습니다.
3. CSV 필드는 `docs/data_dictionary.md`를 따릅니다.
4. GitHub Actions에서 `Monthly public data update`를 수동 실행해 먼저 확인한 뒤, 월간 실행 결과와 `data/processed/summary.json`을 확인합니다.

개인 식별정보, 환자 단위 진료기록, 비공개 의료정보는 수집하거나 저장하지 않습니다. 집계된 공개 통계만 사용합니다.

## 원자료 업로드 방법
1. 저장소에서 `data/raw/` 폴더를 엽니다.
2. Add file → Upload files를 선택합니다.
3. HIRA CSV를 `hira_by_region.csv` 또는 `hira_by_specialty.csv`라는 이름으로 업로드합니다.
4. 업로드 후 Actions 탭에서 `Monthly public data update`를 선택해 Run workflow를 실행합니다.
5. 실행이 성공하면 `data/processed/`에 변환 데이터와 분석 결과가 생성됩니다.

상세한 데이터셋 링크와 주의사항은 [공식 데이터 소스 안내](docs/data_sources.md)를 참고하세요.

## 분석 시 주의
- 제도 시행일 전후의 단순 차이는 제도 효과의 인과적 증거가 아닙니다.
- 계절성, 환자 구성, 의료기관 구성, 다른 정책 변화 등을 통제해야 합니다.
- 관리급여 적용 데이터와 비급여 데이터의 정의·집계 기준이 달라질 수 있으므로 직접 비교 전 데이터 정의를 확인합니다.
- 물리치료사 고용 변화는 고용보험·사업체·직종 통계 등 별도 자료가 연결되기 전까지 추정하지 않습니다.

## 프로젝트 구조
```
app.py
src/
  ingest.py
  analysis.py
  agent.py
data/raw/
data/processed/
docs/
.github/workflows/monthly-update.yml
```
