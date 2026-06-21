# 실데이터 수집 폴더

아래 폴더에 원본 파일을 넣은 뒤 프로젝트 루트에서 실행하세요.

```bash
# (권장) 자동 수집
python3 scripts/fetch_incoming_data.py

# 병합 + 분석
python3 scripts/01_download.py --build
Rscript scripts/00_run_all.R
```

## 1. `performance/` — 전국공연행사정보

**출처:** https://www.data.go.kr/data/15013106/standard.do

```bash
python3 scripts/fetch_incoming_data.py --performance-only
```

파일명 예: `서울특별시_공연행사정보.csv`, `전국공연행사정보.csv`

## 2. `facilities/` — 문화기반시설

**우선순위:** MCST 2025 총람 XLSX → 도서관·박물관 표준 CSV (fallback)

```bash
python3 scripts/fetch_incoming_data.py --facilities-only
```

| 순위 | 출처 | 파일 |
|------|------|------|
| 1 | [MCST 2025 문화기반시설 총람](https://www.mcst.go.kr/site/s_policy/dept/deptView.jsp?pSeq=2078) | `mcst_2025_문화기반시설_총람.xlsx` |
| 2 | [전국도서관·박물관 표준데이터](https://www.data.go.kr/data/15013109) | `*.csv` (514개) |

MCST XLSX가 있으면 `--build` 시 **방문·이용자수** 기반 시설활용도를 사용합니다.

## 3. `population/` — 시군구 인구·고령화

**인구 CSV (수동):** KOSIS `DT_1B040A3` → `kosis_population_2025.csv`

**고령화 (자동):**

```bash
python3 scripts/fetch_incoming_data.py --aging-only
# → kosis_aging_2025.csv
```

## API 키로 자동 수집

`.env.example`을 `.env`로 복사 후 키 입력:

```bash
cp .env.example .env
python3 scripts/fetch_incoming_data.py
python3 scripts/01_download.py --build
```
