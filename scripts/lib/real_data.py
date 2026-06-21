"""
실데이터 수집·병합 유틸리티
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import pandas as pd

# 표준데이터 / API 컬럼 → 내부 통일 컬럼
EVENT_COL_MAP = {
    "행사명": "행사명",
    "eventNm": "행사명",
    "장소": "장소",
    "opar": "장소",
    "행사내용": "행사내용",
    "eventCo": "행사내용",
    "행사시작일자": "행사시작일자",
    "eventStartDate": "행사시작일자",
    "행사종료일자": "행사종료일자",
    "eventEndDate": "행사종료일자",
    "관람요금": "관람요금",
    "admfee": "관람요금",
    "요금정보": "요금정보",
    "chrgeInfo": "요금정보",
    "소재지도로명주소": "소재지도로명주소",
    "rdnmadr": "소재지도로명주소",
    "소재지지번주소": "소재지지번주소",
    "lnmadr": "소재지지번주소",
    "위도": "위도",
    "latitude": "위도",
    "경도": "경도",
    "longitude": "경도",
    "데이터기준일자": "데이터기준일자",
    "referenceDate": "데이터기준일자",
}

FACILITY_COL_CANDIDATES = {
    "sido": ["시도", "시도명", "광역시도", "sido", "SIDO", "시·도"],
    "sigungu": ["시군구", "시군구명", "군구", "gungu", "GUNGU", "시·군·구"],
    "name": ["시설명", "facility_name", "문화시설명", "기관명", "명칭", "도서관명"],
    "address": ["소재지도로명주소", "소재지지번주소", "주소", "소재지"],
    "visitors": ["방문객수", "방문자수", "연간방문자수", "visitors", "이용객수", "관람객수", "연간이용자수"],
    "performances": ["공연건수", "공연횟수", "performances", "연간공연건수"],
    "exhibitions": ["전시건수", "전시횟수", "exhibitions", "연간전시건수"],
}

POP_COL_CANDIDATES = {
    "sigungu_code": ["행정구역코드", "행정기관코드", "법정동코드", "sigungu_code", "지역코드"],
    "sido": ["시도", "시도명", "sido"],
    "sigungu": ["시군구", "시군구명", "sigungu"],
    "population": ["총인구수", "인구수", "계", "population", "주민수", "총인구"],
    "aging_rate_65plus": [
        "고령화율", "65세이상비율", "aging_rate_65plus",
        "65세이상인구비율", "65세이상인구비율(%)",
    ],
}

SKIP_FILE_PREFIXES = ("kosis_template", "template", "example", "샘플_")
SKIP_FILE_NAMES = {"readme.md", ".gitkeep"}

MCST_SIDO_SHORT = {
    "서울": "서울특별시",
    "부산": "부산광역시",
    "대구": "대구광역시",
    "인천": "인천광역시",
    "광주": "광주광역시",
    "대전": "대전광역시",
    "울산": "울산광역시",
    "세종": "세종특별자치시",
    "경기": "경기도",
    "강원": "강원특별자치도",
    "충북": "충청북도",
    "충남": "충청남도",
    "전북": "전북특별자치도",
    "전남": "전라남도",
    "경북": "경상북도",
    "경남": "경상남도",
    "제주": "제주특별자치도",
}

MCST_SHEET_LAYOUTS: dict[str, dict[str, int]] = {
    "국립도서관": {"data_start": 6, "sido": 1, "sigungu": 2, "name": 4, "visitors": 35},
    "공공도서관": {"data_start": 6, "sido": 1, "sigungu": 2, "name": 4, "visitors": 35},
    "박물관": {"data_start": 8, "sido": 1, "sigungu": 2, "name": 5, "visitors": 46},
    "미술관": {"data_start": 8, "sido": 1, "sigungu": 2, "name": 5, "visitors": 46},
    "생활문화센터": {"data_start": 5, "sido": 1, "sigungu": 2, "name": 3, "visitors": 29},
    "문예회관": {"data_start": 5, "sido": 1, "sigungu": 2, "name": 3, "visitors": 41},
    "지방문화원": {"data_start": 6, "sido": 1, "sigungu": 2, "name": 3, "visitors": 27},
    "문화의집": {"data_start": 6, "sido": 1, "sigungu": 2, "name": 3, "visitors": 11},
    "문학관": {"data_start": 8, "sido": 1, "sigungu": 2, "name": 5, "visitors": 53},
}


def normalize_name(s: str) -> str:
    if pd.isna(s):
        return ""
    s = str(s).strip()
    s = re.sub(r"\s+", "", s)
    return s


def parse_sido_sigungu(addr: str) -> tuple[str, str]:
    """도로명/지번 주소에서 시도·시군구 추출"""
    if not isinstance(addr, str) or not addr.strip():
        return "", ""
    addr = addr.strip()
    # 세종특별자치시 세종시 ...
    m = re.match(
        r"^(세종특별자치시|세종시)\s+(.+?(?:읍|면|동|리|로|길|\d))",
        addr,
    )
    if m:
        return "세종특별자치시", "세종시"
    m = re.match(
        r"^(.+?(?:특별자치도|특별자치시|특별시|광역시|도))\s+(.+?(?:시|군|구))",
        addr,
    )
    if m:
        return m.group(1), m.group(2)
    return "", ""


def pick_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
    cols = {normalize_name(c): c for c in df.columns}
    for cand in candidates:
        key = normalize_name(cand)
        if key in cols:
            return cols[key]
    for cand in candidates:
        for col in df.columns:
            if cand in str(col):
                return col
    return None


def read_tabular(path: Path) -> pd.DataFrame:
    suf = path.suffix.lower()
    if suf in {".xlsx", ".xls"}:
        return pd.read_excel(path, engine="openpyxl")
    for enc in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
        try:
            return pd.read_csv(path, encoding=enc, low_memory=False)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, low_memory=False)


def iter_incoming_files(folder: Path) -> list[Path]:
    if not folder.exists():
        return []
    exts = {".csv", ".xlsx", ".xls", ".json"}
    out = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in exts:
            continue
        name_lower = p.name.lower()
        if name_lower in SKIP_FILE_NAMES:
            continue
        if any(name_lower.startswith(prefix) for prefix in SKIP_FILE_PREFIXES):
            continue
        out.append(p)
    return out


def rename_event_columns(df: pd.DataFrame) -> pd.DataFrame:
    rename = {}
    for col in df.columns:
        if col in EVENT_COL_MAP:
            rename[col] = EVENT_COL_MAP[col]
    out = df.rename(columns=rename)
    std_cols = list(dict.fromkeys(EVENT_COL_MAP.values()))
    for c in std_cols:
        if c not in out.columns:
            out[c] = pd.NA
    return out


def filter_analysis_year(df: pd.DataFrame, year: int) -> pd.DataFrame:
    if "행사시작일자" not in df.columns:
        return df
    dates = df["행사시작일자"].astype(str).str.replace(r"[^0-9]", "", regex=True)
    mask = dates.str[:4] == str(year)
    # 연도 없는 행은 유지
    mask = mask | (dates.str.len() < 4)
    return df[mask].copy()


def load_sigungu_master(ref_dir: Path) -> pd.DataFrame:
    path = ref_dir / "sigungu_master.csv"
    if path.exists():
        df = pd.read_csv(path, dtype=str)
        df["sido_norm"] = df["sido"].map(normalize_name)
        df["sigungu_norm"] = df["sigungu"].map(normalize_name)
        return df
    return pd.DataFrame(columns=["sigungu_code", "sido", "sigungu", "sido_norm", "sigungu_norm"])


def save_sigungu_master(df: pd.DataFrame, ref_dir: Path) -> None:
    ref_dir.mkdir(parents=True, exist_ok=True)
    df[["sigungu_code", "sido", "sigungu"]].drop_duplicates().to_csv(
        ref_dir / "sigungu_master.csv", index=False, encoding="utf-8-sig"
    )


def fetch_sigungu_master_api(api_key: str, ref_dir: Path) -> pd.DataFrame:
    """행정표준코드 API로 시군구 마스터 생성"""
    import requests

    url = "https://apis.data.go.kr/1741000/StanReginCd/service/StanReginCd"
    rows: list[dict[str, str]] = []
    page = 1
    while page <= 50:
        params = {
            "serviceKey": api_key,
            "pageNo": page,
            "numOfRows": 1000,
            "type": "json",
            "locatadd_nm": "",
        }
        r = requests.get(url, params=params, timeout=60)
        r.raise_for_status()
        data = r.json()
        body = data.get("StanReginCd", [{}])[0]
        items = body.get("row", [])
        if not items:
            break
        if isinstance(items, dict):
            items = [items]
        for it in items:
            code = str(it.get("region_cd", it.get("locatjumin_cd", "")))
            name = str(it.get("locatadd_nm", it.get("locatjijuk_nm", "")))
            # 시군구: 5자리 코드, 뒤 5자리 00000
            if len(code) >= 5 and code.endswith("00000") and not code.endswith("00000000"):
                sgg = code[:5]
                parts = name.split()
                if len(parts) >= 2:
                    rows.append({"sigungu_code": sgg, "sido": parts[0], "sigungu": parts[1]})
        total = int(body.get("totalCount", 0))
        if page * 1000 >= total:
            break
        page += 1
        time.sleep(0.2)

    if not rows:
        return load_sigungu_master(ref_dir)

    df = pd.DataFrame(rows).drop_duplicates("sigungu_code")
    df["sido_norm"] = df["sido"].map(normalize_name)
    df["sigungu_norm"] = df["sigungu"].map(normalize_name)
    save_sigungu_master(df, ref_dir)
    return df


def attach_sigungu_codes(events: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    events = events.copy()
    addr = events["소재지도로명주소"].fillna(events.get("소재지지번주소", ""))
    parsed = addr.map(parse_sido_sigungu)
    events["sido"] = [p[0] for p in parsed]
    events["sigungu"] = [p[1] for p in parsed]
    events["sido_norm"] = events["sido"].map(normalize_name)
    events["sigungu_norm"] = events["sigungu"].map(normalize_name)

    if master.empty:
        events["sigungu_code"] = ""
        return events

    merged = events.merge(
        master[["sigungu_code", "sido_norm", "sigungu_norm"]],
        on=["sido_norm", "sigungu_norm"],
        how="left",
    )
    # 세종 등 이름 불일치 보정
    sejong = master[master["sigungu_code"].astype(str).str.startswith("36")]
    if not sejong.empty:
        mask = merged["sido_norm"].isin({"세종특별자치시", "세종시"}) & merged["sigungu_code"].isna()
        merged.loc[mask, "sigungu_code"] = sejong.iloc[0]["sigungu_code"]
        merged.loc[mask, "sigungu"] = sejong.iloc[0]["sigungu"]
    merged.drop(columns=["sido_norm", "sigungu_norm"], inplace=True)
    merged["sigungu_code"] = merged["sigungu_code"].fillna("").astype(str)
    return merged


def merge_performance_files(incoming_dir: Path, year: int) -> pd.DataFrame:
    files = iter_incoming_files(incoming_dir)
    if not files:
        return pd.DataFrame()
    frames = []
    for f in files:
        try:
            raw = read_tabular(f)
            raw = rename_event_columns(raw)
            raw["source_file"] = f.name
            frames.append(raw)
            print(f"  [performance] {f.name}: {len(raw):,}건")
        except Exception as e:
            print(f"  [warn] {f.name} 읽기 실패: {e}")
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df = filter_analysis_year(df, year)
    df = df.drop_duplicates(subset=["행사명", "행사시작일자", "소재지도로명주소"], keep="first")
    return df


def fetch_performance_api(api_key: str, year: int) -> pd.DataFrame:
    import requests

    url = "http://api.data.go.kr/openapi/tn_pubr_public_pblprfr_event_info_api"
    rows: list[dict[str, Any]] = []
    page = 1
    while page <= 500:
        params = {
            "serviceKey": api_key,
            "pageNo": page,
            "numOfRows": 1000,
            "type": "json",
            "eventStartDate": f"{year}0101",
        }
        r = requests.get(url, params=params, timeout=90)
        r.raise_for_status()
        data = r.json()
        body = data.get("response", data)
        if isinstance(body, dict) and "body" in body:
            body = body["body"]
        items = body.get("items", body.get("item", []))
        if isinstance(items, dict) and "item" in items:
            items = items["item"]
        if not items:
            break
        if isinstance(items, dict):
            items = [items]
        rows.extend(items)
        total = int(body.get("totalCount", len(rows)))
        print(f"  [API performance] page {page}, 누적 {len(rows):,}/{total:,}")
        if len(rows) >= total:
            break
        page += 1
        time.sleep(0.15)

    if not rows:
        return pd.DataFrame()
    df = rename_event_columns(pd.DataFrame(rows))
    return filter_analysis_year(df, year)


def normalize_mcst_sido(value: Any) -> str:
    if pd.isna(value):
        return ""
    s = str(value).strip()
    if not s or s.lower() == "nan":
        return ""
    if s.endswith(("시", "도")):
        return s
    return MCST_SIDO_SHORT.get(s, s)


def parse_mcst_visitor(value: Any) -> float:
    if pd.isna(value):
        return 0.0
    s = str(value).replace(",", "").strip()
    if not s or s in {"-", "nan", "X", "O"}:
        return 0.0
    m = re.search(r"[\d.]+", s)
    return float(m.group()) if m else 0.0


def find_mcst_facility_xlsx(incoming_dir: Path) -> Path | None:
    if not incoming_dir.exists():
        return None
    candidates = sorted(
        p for p in incoming_dir.glob("*.xlsx")
        if p.is_file() and ("mcst" in p.name.lower() or "문화기반시설" in p.name or "총람" in p.name)
    )
    for path in candidates:
        if path.stat().st_size > 100_000:
            return path
    return None


def parse_mcst_facility_xlsx(path: Path, year: int) -> pd.DataFrame:
    """MCST 문화기반시설 총람 XLSX — 시트별 고정 레이아웃 파싱."""
    xl = pd.ExcelFile(path, engine="openpyxl")
    records: list[dict[str, Any]] = []
    for sheet in xl.sheet_names:
        layout = MCST_SHEET_LAYOUTS.get(sheet)
        if not layout:
            continue
        raw = pd.read_excel(path, sheet_name=sheet, engine="openpyxl", header=None)
        sheet_count = 0
        for i in range(layout["data_start"], len(raw)):
            row = raw.iloc[i]
            sigungu = row.iloc[layout["sigungu"]] if layout["sigungu"] < len(row) else pd.NA
            name = row.iloc[layout["name"]] if layout["name"] < len(row) else pd.NA
            sigungu_s = "" if pd.isna(sigungu) else str(sigungu).strip()
            name_s = "" if pd.isna(name) else str(name).strip()
            if not sigungu_s and not name_s:
                continue
            if sigungu_s in MCST_SIDO_SHORT and not name_s:
                continue
            if re.fullmatch(r"\d+", sigungu_s) and not name_s:
                continue
            sido = normalize_mcst_sido(row.iloc[layout["sido"]] if layout["sido"] < len(row) else "")
            if not sigungu_s:
                continue
            visitors = parse_mcst_visitor(
                row.iloc[layout["visitors"]] if layout["visitors"] < len(row) else 0
            )
            records.append({
                "year": year,
                "sido": sido,
                "sigungu": sigungu_s,
                "facility_name": name_s or sheet,
                "visitors": visitors,
                "performances": 0,
                "exhibitions": 0,
            })
            sheet_count += 1
        if sheet_count:
            print(f"  [MCST] {sheet}: {sheet_count:,}건")

    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    df = df[df["sigungu"].notna() & (df["sigungu"].astype(str).str.len() > 0)]
    print(f"  [MCST] {path.name}: {len(df):,}건 | 방문·이용 {df['visitors'].sum():,.0f}명")
    return df


def merge_facility_files(incoming_dir: Path, year: int) -> pd.DataFrame:
    mcst_path = find_mcst_facility_xlsx(incoming_dir)
    if mcst_path:
        df = parse_mcst_facility_xlsx(mcst_path, year)
        if not df.empty:
            return df

    files = iter_incoming_files(incoming_dir)
    if not files:
        return pd.DataFrame()
    records = []
    for f in files:
        if f.suffix.lower() in {".xlsx", ".xls"}:
            continue
        try:
            raw = read_tabular(f)
            sido_col = pick_column(raw, FACILITY_COL_CANDIDATES["sido"])
            sgg_col = pick_column(raw, FACILITY_COL_CANDIDATES["sigungu"])
            name_col = pick_column(raw, FACILITY_COL_CANDIDATES["name"])
            addr_col = pick_column(raw, FACILITY_COL_CANDIDATES["address"])
            if not name_col and not sido_col and not addr_col:
                print(f"  [warn] {f.name}: 시설 식별 컬럼 없음 — 스킵")
                continue
            vis_col = pick_column(raw, FACILITY_COL_CANDIDATES["visitors"])
            perf_col = pick_column(raw, FACILITY_COL_CANDIDATES["performances"])
            exh_col = pick_column(raw, FACILITY_COL_CANDIDATES["exhibitions"])

            if addr_col:
                parsed = raw[addr_col].map(parse_sido_sigungu)
                addr_sido = pd.Series([p[0] for p in parsed])
                addr_sgg = pd.Series([p[1] for p in parsed])
            else:
                addr_sido = pd.Series([""] * len(raw))
                addr_sgg = pd.Series([""] * len(raw))

            chunk = pd.DataFrame({
                "year": year,
                "sido": raw[sido_col] if sido_col else addr_sido,
                "sigungu": raw[sgg_col] if sgg_col else addr_sgg,
                "facility_name": raw[name_col] if name_col else f.name,
                "visitors": pd.to_numeric(raw[vis_col], errors="coerce").fillna(0) if vis_col else 0,
                "performances": pd.to_numeric(raw[perf_col], errors="coerce").fillna(0) if perf_col else 0,
                "exhibitions": pd.to_numeric(raw[exh_col], errors="coerce").fillna(0) if exh_col else 0,
            })
            empty_sgg = chunk["sigungu"].isna() | (chunk["sigungu"].astype(str).str.len() == 0)
            chunk.loc[empty_sgg, "sido"] = addr_sido[empty_sgg]
            chunk.loc[empty_sgg, "sigungu"] = addr_sgg[empty_sgg]
            records.append(chunk)
            print(f"  [facilities] {f.name}: {len(chunk):,}건")
        except Exception as e:
            print(f"  [warn] {f.name} 읽기 실패: {e}")

    if not records:
        return pd.DataFrame()
    df = pd.concat(records, ignore_index=True)
    df = df[df["sigungu"].notna() & (df["sigungu"].astype(str).str.len() > 0)]
    return df


def merge_population_files(incoming_dir: Path, year: int, master: pd.DataFrame) -> pd.DataFrame:
    files = iter_incoming_files(incoming_dir)
    if not files:
        return pd.DataFrame()
    frames = []
    for f in files:
        try:
            raw = read_tabular(f)
            pop_col = pick_column(raw, POP_COL_CANDIDATES["population"])
            sgg_col = pick_column(raw, POP_COL_CANDIDATES["sigungu"])
            sido_col = pick_column(raw, POP_COL_CANDIDATES["sido"])
            aging_col = pick_column(raw, POP_COL_CANDIDATES["aging_rate_65plus"])
            code_col = pick_column(raw, POP_COL_CANDIDATES["sigungu_code"])
            if not pop_col:
                print(f"  [warn] {f.name}: 인구 컬럼 없음 — 스킵")
                continue
            chunk = pd.DataFrame({
                "year": year,
                "sido": raw[sido_col] if sido_col else "",
                "sigungu": raw[sgg_col] if sgg_col else "",
                "population": pd.to_numeric(raw[pop_col], errors="coerce"),
                "aging_rate_65plus": pd.to_numeric(raw[aging_col], errors="coerce") if aging_col else pd.NA,
                "sigungu_code": raw[code_col].astype(str) if code_col else "",
            })
            frames.append(chunk)
            print(f"  [population] {f.name}: {len(chunk):,}건")
        except Exception as e:
            print(f"  [warn] {f.name} 읽기 실패: {e}")
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["sido_norm"] = df["sido"].map(normalize_name)
    df["sigungu_norm"] = df["sigungu"].map(normalize_name)
    if not master.empty:
        df = df.merge(
            master[["sigungu_code", "sido_norm", "sigungu_norm"]].rename(
                columns={"sigungu_code": "sigungu_code_master"}
            ),
            on=["sido_norm", "sigungu_norm"],
            how="left",
        )
        df["sigungu_code"] = df["sigungu_code"].fillna("").astype(str).str[:5]
        empty_mask = df["sigungu_code"].eq("")
        df.loc[empty_mask, "sigungu_code"] = df.loc[empty_mask, "sigungu_code_master"].fillna("")
        df.drop(columns=["sigungu_code_master"], inplace=True, errors="ignore")
    else:
        df["sigungu_code"] = df["sigungu_code"].fillna("").astype(str).str[:5]
    df = df.groupby(["sigungu_code", "sido", "sigungu"], as_index=False).agg({
        "year": "first",
        "population": "max",
        "aging_rate_65plus": "mean",
    })
    return df


def fetch_population_sgis(api_key: str, year: int, month: int = 12) -> pd.DataFrame:
    """
    SGIS/통계청 관심지역 월별 주민등록인구 (시군구 집계)
    활용신청: 행정안전부 관련 API (동일 serviceKey 사용 가능한 경우 많음)
    """
    import requests

    ym = f"{year}{month:02d}"
    url = "https://apis.data.go.kr/1741000/SttsInterestMmvPopulation/getSttsInterestMmvPopulation"
    params = {
        "serviceKey": api_key,
        "type": "json",
        "statsYm": ym,
        "schOrgType": "TO",
        "statsFld": "population",
        "rows": 1000,
        "page": 1,
    }
    r = requests.get(url, params=params, timeout=60)
    if r.status_code != 200:
        print(f"  [warn] 인구 API 실패 HTTP {r.status_code}")
        return pd.DataFrame()
    data = r.json()
    items = (
        data.get("SttsInterestMmvPopulation", [{}])[0].get("row")
        or data.get("response", {}).get("body", {}).get("items", {}).get("item")
        or []
    )
    if isinstance(items, dict):
        items = [items]
    if not items:
        print("  [warn] 인구 API 응답 비어 있음 — KOSIS CSV 수동 업로드 권장")
        return pd.DataFrame()

    rows = []
    for it in items:
        code = str(it.get("cd", it.get("adm_cd", "")))[:5]
        name = str(it.get("nm", it.get("adm_nm", "")))
        pop = pd.to_numeric(it.get("val", it.get("population", 0)), errors="coerce")
        if len(code) == 5 and pop and pop > 0:
            parts = name.split()
            sido = parts[0] if parts else ""
            sigungu = parts[1] if len(parts) > 1 else name
            rows.append({
                "year": year,
                "sigungu_code": code,
                "sido": sido,
                "sigungu": sigungu,
                "population": int(pop),
                "aging_rate_65plus": pd.NA,
            })
    return pd.DataFrame(rows)


def enrich_population_defaults(df: pd.DataFrame, capital_sido: list[str]) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.copy()
    df["is_capital_region"] = df["sigungu_code"].str[:2].isin(capital_sido)
    df["area_km2"] = pd.NA  # 면적은 KOSIS 별도 연계 시 보강
    if df["aging_rate_65plus"].isna().all():
        print("  [info] 고령화율 미포함 — KOSIS DT_1B040A7 CSV 추가 권장")
    return df


def build_master_from_population(pop_df: pd.DataFrame, ref_dir: Path) -> pd.DataFrame:
    """인구 CSV에서 시군구 마스터 생성."""
    if pop_df.empty or "sigungu_code" not in pop_df.columns:
        return pd.DataFrame()
    df = pop_df[["sigungu_code", "sido", "sigungu"]].copy()
    df["sigungu_code"] = df["sigungu_code"].astype(str).str[:5]
    df = df[df["sigungu_code"].str.len() == 5].drop_duplicates("sigungu_code")
    df["sido_norm"] = df["sido"].map(normalize_name)
    df["sigungu_norm"] = df["sigungu"].map(normalize_name)
    save_sigungu_master(df, ref_dir)
    return df


def build_from_incoming(
    root: Path,
    cfg: dict,
    api_key: str = "",
    fetch_api: bool = False,
) -> dict[str, Path]:
    raw = root / cfg["paths"]["raw"]
    ref = root / "data/reference"
    incoming = raw / "incoming"
    year = int(cfg["project"]["analysis_year"])
    capital = cfg.get("capital_region", {}).get("sido_codes", ["11", "28", "41"])

    print("=== 실데이터 빌드 ===\n")

    # 1) 인구 먼저 로드 → 시군구 마스터 구축
    print("[1/4] 시군구 코드·인구...")
    master = load_sigungu_master(ref)
    population_preview = merge_population_files(incoming / "population", year, master)
    if len(population_preview) >= 100:
        master = build_master_from_population(population_preview, ref)
        print(f"  인구 기반 마스터: {len(master)}개 시군구")
    elif master.empty and api_key:
        print("  시군구 코드 API 수집 시도...")
        try:
            master = fetch_sigungu_master_api(api_key, ref)
            print(f"  → {len(master)}개 시군구")
        except Exception as e:
            print(f"  [warn] 시군구 API 실패: {e}")

    # 2) 공연행사
    print("\n[2/4] 공연행사 데이터...")
    events = pd.DataFrame()
    if fetch_api and api_key:
        try:
            events = fetch_performance_api(api_key, year)
            print(f"  API 수집: {len(events):,}건")
        except Exception as e:
            print(f"  [warn] 공연 API 실패: {e}")
    if events.empty:
        events = merge_performance_files(incoming / "performance", year)
    if events.empty:
        perf_dir = incoming / "performance"
        raise FileNotFoundError(
            "공연행사 데이터 없음.\n"
            f"  → {perf_dir}/ 에 CSV 넣기\n"
            "  → https://www.data.go.kr/data/15013106/standard.do 에서 다운로드\n"
            "  → 또는 .env 에 DATA_GO_KR_KEY 설정 후 --fetch-api"
        )
    if master.empty:
        # 주소 기반 임시 마스터 (코드는 비움 — R에서 재매칭)
        uniq = events.copy()
        parsed = uniq["소재지도로명주소"].fillna("").map(parse_sido_sigungu)
        uniq["sido"] = [p[0] for p in parsed]
        uniq["sigungu"] = [p[1] for p in parsed]
        master = uniq[["sido", "sigungu"]].drop_duplicates()
        master["sigungu_code"] = ""
        master["sido_norm"] = master["sido"].map(normalize_name)
        master["sigungu_norm"] = master["sigungu"].map(normalize_name)

    events = attach_sigungu_codes(events, master)
    matched = (events["sigungu_code"] != "").mean() * 100
    print(f"  병합 {len(events):,}건 | 시군구코드 매칭 {matched:.1f}%")

    out_events = raw / "performance_events.csv"
    events.to_csv(out_events, index=False, encoding="utf-8-sig")

    # 3) 문화시설
    print("\n[3/4] 문화기반시설...")
    facilities = merge_facility_files(incoming / "facilities", year)
    if facilities.empty:
        print("  [warn] 시설 파일 없음 — 샘플/빈 집계로 진행")
        facilities = pd.DataFrame(columns=[
            "year", "sigungu_code", "sido", "sigungu", "facility_name",
            "visitors", "performances", "exhibitions",
        ])
    else:
        facilities["sido_norm"] = facilities["sido"].map(normalize_name)
        facilities["sigungu_norm"] = facilities["sigungu"].map(normalize_name)
        if not master.empty and "sigungu_code" in master.columns:
            facilities = facilities.merge(
                master[["sigungu_code", "sido_norm", "sigungu_norm"]],
                on=["sido_norm", "sigungu_norm"],
                how="left",
            )
        if "sigungu_code" not in facilities.columns:
            facilities["sigungu_code"] = ""
        facilities["sigungu_code"] = facilities["sigungu_code"].fillna("").astype(str)
        facilities.drop(columns=[c for c in ["sido_norm", "sigungu_norm"] if c in facilities.columns], inplace=True)

    out_fac = raw / "cultural_facilities.csv"
    facilities.to_csv(out_fac, index=False, encoding="utf-8-sig")
    print(f"  → {len(facilities):,}건")

    # 4) 인구·고령화 (미리 로드한 population_preview 재사용)
    print("\n[4/4] 인구·고령화...")
    population = population_preview
    if population.empty and fetch_api and api_key:
        try:
            population = fetch_population_sgis(api_key, year)
        except Exception as e:
            print(f"  [warn] 인구 API 실패: {e}")
    if population.empty:
        pop_dir = incoming / "population"
        raise FileNotFoundError(
            "인구 데이터 없음.\n"
            f"  → {pop_dir}/ 에 KOSIS CSV 넣기 (헤더 예: kosis_template.csv)\n"
            "  → KOSIS DT_1B040A3(인구), DT_1B040A7(고령화)\n"
            "  → 또는 .env 에 DATA_GO_KR_KEY 설정 후 --fetch-api"
        )
    population = enrich_population_defaults(population, capital)
    out_pop = raw / "population.csv"
    population.to_csv(out_pop, index=False, encoding="utf-8-sig")
    print(f"  → {len(population):,}개 시군구")

    meta = {
        "mode": "real",
        "built_at": pd.Timestamp.now().isoformat(),
        "analysis_year": year,
        "n_events": len(events),
        "n_facilities": len(facilities),
        "n_population": len(population),
        "sigungu_match_pct": matched,
        "data_sources": cfg.get("data_sources", {}),
    }
    with open(raw / "download_metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print("\n✓ 실데이터 빌드 완료")
    return {"events": out_events, "facilities": out_fac, "population": out_pop}
