# 지역 문화접근성 사각지대 지수 (CABI)

> 공연·축제·문화시설 기반 시·군·구별 문화접근성 격차 분석 및 정책 우선순위 제안

## 프로젝트 개요

전국공연행사정보, 문화기반시설 통계, 시군구 인구·고령화율을 결합하여 **문화접근성 사각지대 지수(CABI, Cultural Accessibility Blind-spot Index)** 를 산출합니다. CABI가 낮을수록 문화 행사·시설에 대한 1인당 접근성이 부족한 **사각지대** 지역입니다.

### CABI 산식

```
CABI = 0.4 × Z(행사밀도) + 0.4 × Z(시설활용도) + 0.2 × Z(무료공연비율)
```

| 지표 | 산식 |
|------|------|
| 행사밀도 | 연간 공연·축제 건수 ÷ 주민수 × 10,000 |
| 시설활용도 | 문화기반시설 방문객 ÷ 주민수 × 10,000 |
| 무료공연비율 | 무료 공연 건수 ÷ 전체 공연 건수 |

## 폴더 구조

```
culture-accessibility/
├── config/config.yml          # 가중치·경로·데이터 출처
├── data/
│   ├── raw/                   # 원본 CSV (수집·다운로드)
│   ├── processed/             # 전처리·집계 결과
│   └── geo/                   # 시군구 경계 shapefile (선택)
├── scripts/
│   ├── 01_download.py         # Python: 데이터 수집
│   ├── 02_clean_events.R      # R: 행사 전처리
│   ├── 03_merge_population.R  # R: 인구·시설 병합
│   ├── 04_calc_cabi.R         # R: CABI·Gini·통계검정
│   ├── 05_visualize.R         # R: 지도·그래프
│   └── 00_run_all.R           # R: 전체 파이프라인
├── output/
│   ├── figures/               # PNG 시각화
│   └── tables/                # 결과 CSV
└── report/
    └── 분석보고서.md            # 공모전 분석보고서 초안
```

## 재현 방법

### 1. 환경 설정

```bash
# Python (데이터 수집)
cd ~/Developement/culture-accessibility
python3 -m pip install --user -r requirements.txt
# (선택) 가상환경 사용 시:
# python3 -m venv .venv && source .venv/bin/activate
# python3 -m pip install -r requirements.txt

# R (분석·시각화) — R 4.2+ 권장
Rscript scripts/install_packages.R
```

### 2. 데이터 수집

**샘플 데이터 (테스트):**
```bash
python3 scripts/01_download.py --sample
```

**실데이터 (공모전 제출):**  
상세 절차 → [`report/실데이터_가이드.md`](report/실데이터_가이드.md)

```bash
# 0) 준비 상태 점검
python3 scripts/01_download.py --check

# 1) data/raw/incoming/ 에 CSV·XLSX 배치 후
python3 scripts/01_download.py --build

# 2) API 키(.env)가 있으면
python3 scripts/01_download.py --fetch-api --build
```

API 키 설정 (선택):

```bash
export DATA_GO_KR_KEY="your_key"
export CULTURE_API_KEY="your_key"
```

**실제 데이터 교체:**

| 파일 | 출처 |
|------|------|
| `data/raw/performance_events.csv` | [전국공연행사정보표준데이터](https://www.data.go.kr/data/15013106/standard.do) |
| `data/raw/cultural_facilities.csv` | [문화기반시설 통계](https://www.culture.go.kr/data/openapi/openapiView.do?id=416) |
| `data/raw/population.csv` | [KOSIS 시군구 인구·고령화](https://kosis.kr) |

### 3. 분석 실행

```bash
Rscript scripts/00_run_all.R
```

또는 단계별:

```bash
Rscript scripts/02_clean_events.R
Rscript scripts/03_merge_population.R
Rscript scripts/04_calc_cabi.R
Rscript scripts/05_visualize.R
```

### 4. 시군구 지도 (선택)

`data/geo/` 에 행정구역 경계 파일을 넣으면 choropleth 지도가 생성됩니다.

- [행정구역(시군구) 경계](https://www.data.go.kr/data/15063424/fileData.do) → `sigungu.shp` 또는 GeoJSON

없을 경우 행사 좌표 기반 **버블 지도**가 자동 생성됩니다.

## 주요 산출물

| 산출물 | 설명 |
|--------|------|
| `output/tables/cabi_results.csv` | 시군구별 CABI·등급 |
| `output/tables/gini_coefficients.csv` | Gini 계수 |
| `output/tables/capital_region_comparison.csv` | 수도권 vs 비수도권 |
| `output/tables/blind_spot_priority.csv` | 사각지대 우선순위 |
| `output/figures/06_cabi_map.png` | CABI 공간 분포 지도 |
| `report/분석보고서.md` | 분석보고서 초안 |

## 데이터 출처 (참가신청서용)

- 전국공연행사정보표준데이터: https://www.data.go.kr/data/15013106/standard.do
- 문화기반시설 통계정보: https://www.culture.go.kr/data/openapi/openapiView.do?id=416
- 시군구 인구·고령화율: https://kosis.kr

## 라이선스

분석 코드: MIT. 공공데이터 이용 시 각 출처의 이용약관을 따릅니다.
