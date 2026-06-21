# START HERE — CABI 프로젝트 빠른 시작

> **지역 문화접근성 사각지대 지수** (Cultural Accessibility Blind-spot Index)  
> 프로젝트 경로: `~/Developement/culture-accessibility`

---

## 1분 요약

| 항목 | 상태 |
|------|------|
| 분석 스크립트 (R + Python) | ✅ 준비됨 |
| 설정 (`config/config.yml`) | ✅ 준비됨 |
| 샘플 데이터 | ✅ `python3 scripts/01_download.py --sample` |
| 분석 보고서 초안 | ✅ `report/분석보고서.md` |
| 실데이터 가이드 | ✅ `report/실데이터_가이드.md` |
| 시군구 지도 (shapefile) | 선택 — `data/geo/` (없어도 버블 지도 생성) |

---

## 바로 실행 (샘플 데이터)

터미널에서 아래를 **순서대로** 복사·실행하세요.

```bash
cd ~/Developement/culture-accessibility

# Python 의존성 (최초 1회)
python3 -m pip install --user -r requirements.txt

# R 패키지 (최초 1회)
Rscript scripts/install_packages.R

# 샘플 데이터 생성 (52개 시군구)
python3 scripts/01_download.py --sample

# 전체 분석 파이프라인
Rscript scripts/00_run_all.R
```

### 완료 후 확인

```bash
open output/figures/06_cabi_map.png
open output/tables/cabi_results.csv
open report/분석보고서.md
```

---

## 산출물 위치

| 파일 | 설명 |
|------|------|
| `output/tables/cabi_results.csv` | 시군구별 CABI·등급 |
| `output/tables/gini_coefficients.csv` | Gini 계수 |
| `output/tables/blind_spot_priority.csv` | 사각지대 우선순위 |
| `output/figures/06_cabi_map.png` | CABI 공간 분포 지도 |
| `report/분석보고서.md` | 공모전 분석보고서 초안 |

---

## 실데이터로 전환 (공모전 제출용)

상세 절차는 [`report/실데이터_가이드.md`](report/실데이터_가이드.md) 참고.

```bash
cd ~/Developement/culture-accessibility

# 1) (권장) 공공데이터 자동 수집
python3 scripts/fetch_incoming_data.py
#    performance/ · population/ · facilities/ (MCST XLSX + 도서관·박물관 CSV)

# 2) (선택) API 키
cp .env.example .env
# .env 에 DATA_GO_KR_KEY=발급키 입력

# 3) 준비 상태 확인 (선택)
python3 scripts/01_download.py --check

# 4) 실데이터 병합
python3 scripts/01_download.py --build

# 5) 분석 재실행
Rscript scripts/00_run_all.R

# 6) 보고서 수치 갱신
#    output/tables/ 결과 → report/분석보고서.md 4~5장 반영
```

### 실데이터 출처

| 데이터 | URL |
|--------|-----|
| 전국공연행사정보 | https://www.data.go.kr/data/15013106/standard.do |
| MCST 문화기반시설 총람 (2025) | https://www.mcst.go.kr/site/s_policy/dept/deptView.jsp?pSeq=2078 |
| 도서관·박물관 표준데이터 (fallback) | https://www.data.go.kr/data/15013109 · 15017323 |
| 시군구 인구·고령화 | KOSIS e-지방지표 API 또는 CSV |
| 시군구 경계 (선택) | https://www.data.go.kr/data/15063424/fileData.do |

---

## 폴더 구조

```
culture-accessibility/
├── START_HERE.md          ← 이 파일
├── config/config.yml      ← 가중치·분석연도
├── data/
│   ├── raw/               ← 원본 CSV (수집 결과)
│   ├── raw/incoming/      ← 실데이터 원본 배치
│   ├── processed/         ← 전처리·집계
│   ├── geo/               ← 시군구 경계 (선택)
│   └── reference/         ← 행정코드 마스터 (자동 생성)
├── scripts/               ← Python·R 파이프라인
├── output/figures|tables/ ← 차트·결과표
└── report/                ← 보고서·가이드
```

---

## 단계별 실행 (선택)

```bash
Rscript scripts/02_clean_events.R
Rscript scripts/03_merge_population.R
Rscript scripts/04_calc_cabi.R
Rscript scripts/05_visualize.R
```

---

## 문제 해결

| 증상 | 해결 |
|------|------|
| `pip not found` | `python3 -m pip install --user -r requirements.txt` |
| R 패키지 오류 | `Rscript scripts/install_packages.R` |
| incoming 넣었는데 샘플 그대로 | `--build` 필수: `python3 scripts/01_download.py --build` |
| 지도가 버블로 나옴 | 정상 — `data/geo/` 에 shapefile 넣으면 choropleth 생성 |

더 자세한 내용: [`README.md`](README.md)
