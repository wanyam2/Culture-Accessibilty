#!/usr/bin/env python3
"""
공공데이터 자동 수집 → data/raw/incoming/

- performance/: data.go.kr 전국공연행사정보표준데이터 CSV
- population/: 행정안전부 주민등록인구 + KOSIS e-지방지표 고령화율
- facilities/: MCST 문화기반시설 총람(시도) + 도서관/박물관 표준데이터 CSV

사용법:
  python3 scripts/fetch_incoming_data.py
  python3 scripts/fetch_incoming_data.py --performance-only
  python3 scripts/fetch_incoming_data.py --population-only
  python3 scripts/fetch_incoming_data.py --facilities-only
  python3 scripts/fetch_incoming_data.py --aging-only
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
PERF_DIR = ROOT / "data/raw/incoming/performance"
POP_DIR = ROOT / "data/raw/incoming/population"
FAC_DIR = ROOT / "data/raw/incoming/facilities"

PERF_PUBLIC_DATA_PK = "15013106"
PERF_REFERER = "https://www.data.go.kr/data/15013106/standard.do"

FACILITY_STD_DATASETS = [
    ("15013109", "전국도서관표준데이터", ("도서관명", "시도명")),
    ("15017323", "전국박물관미술관정보표준데이터", ("시설명", "소재지")),
]

MCST_FACILITY = {
    "page_url": "https://www.mcst.go.kr/site/s_policy/dept/deptView.jsp?pDataCD=0417000000&pSeq=2078&pType=02",
    "p_file_name": "2025+%EC%A0%84%EA%B5%AD+%EB%AC%B8%ED%99%94%EA%B8%B0%EB%B0%98%EC%8B%9C%EC%84%A4+%EC%B4%9D%EB%9E%8C.xlsx",
    "p_real_name": "DEPTDATA_20251217021949027003.xlsx",
    "p_path": "0417000000",
    "out_name": "mcst_2025_문화기반시설_총람.xlsx",
}

KOSIS_EREGION_BASE = "https://kosis.kr/visual/eRegionIndex"
KOSIS_AGING = {
    "unitySrvcId": "742",
    "stdIdctId": "197",
    "clsfGroupCd": "",
    "clsfCd": "",
    "cyclSe": "M",
}

KOSIS_SIDO_MAP = {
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


def safe_filename(title: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "_", title.strip())
    return f"{name}.csv"


def download_std_csv_files(
    public_data_pk: str,
    referer: str,
    out_dir: Path,
    header_markers: tuple[str, ...],
    max_pages: int = 80,
    sleep: float = 0.12,
) -> int:
    """data.go.kr 표준데이터 파일 목록에서 CSV 일괄 다운로드."""
    out_dir.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"Referer": referer, "User-Agent": "culture-accessibility/1.0"})

    downloaded = 0
    skipped = 0
    seen_pks: set[str] = set()
    markers = tuple(m.encode("utf-8") for m in header_markers)

    for page in range(1, max_pages + 1):
        r = session.post(
            "https://www.data.go.kr/tcs/dss/stdFileList.do",
            data={"publicDataPk": public_data_pk, "searchKeyword2": "", "pageIndex": page},
            timeout=60,
        )
        r.raise_for_status()
        html = r.text
        items = re.findall(
            r"fn_fileDataDetail\('([^']+)'\)[^>]*title=\"상세보기 : ([^\"]+)\"",
            html,
        )
        if not items:
            break

        for dpk, title in items:
            if dpk in seen_pks:
                continue
            seen_pks.add(dpk)

            detail = session.get(
                "https://www.data.go.kr/tcs/dss/selectDpkDetailInfo.do",
                params={"publicDataDetailPk": dpk},
                timeout=60,
            )
            detail.raise_for_status()
            m = re.search(
                rf"fn_fileDataDown\('{public_data_pk}',\s*'([^']+)',\s*'([^']+)',\s*'(\d+)',\s*'csv'\)",
                detail.text,
            )
            if not m:
                skipped += 1
                continue

            _, atch_file_id, file_sn = m.groups()
            out = out_dir / safe_filename(title)
            if out.exists() and out.stat().st_size > 100:
                skipped += 1
                continue

            url = (
                "https://www.data.go.kr/cmm/cmm/fileDownload.do"
                f"?atchFileId={atch_file_id}&fileDetailSn={file_sn}"
            )
            fr = session.get(url, timeout=120)
            fr.raise_for_status()
            if len(fr.content) < 50 or not any(m in fr.content[:1200] for m in markers):
                print(f"  [warn] 비정상 파일: {title} ({len(fr.content)} bytes)")
                skipped += 1
                continue

            out.write_bytes(fr.content)
            downloaded += 1
            if downloaded % 25 == 0:
                print(f"  ... {downloaded}개 다운로드")
            time.sleep(sleep)

        last_page = max(int(x) for x in re.findall(r"fn_pageClick\((\d+)\)", html) or [page])
        if page >= last_page:
            break

    print(f"  신규 {downloaded}개, 스킵 {skipped}개 → {out_dir}")
    return downloaded


def fetch_performance_files(max_pages: int = 50, sleep: float = 0.12) -> int:
    print("[performance] 전국공연행사 CSV (data.go.kr)...")
    n = download_std_csv_files(
        PERF_PUBLIC_DATA_PK,
        PERF_REFERER,
        PERF_DIR,
        header_markers=("행사명",),
        max_pages=max_pages,
        sleep=sleep,
    )
    print(f"[performance] → {PERF_DIR}")
    return n


def fetch_facilities_mcst() -> bool:
    """MCST 2025 문화기반시설 총람 XLSX (서버 장애 시 실패 가능)."""
    FAC_DIR.mkdir(parents=True, exist_ok=True)
    out = FAC_DIR / MCST_FACILITY["out_name"]
    if out.exists() and out.stat().st_size > 100_000:
        print(f"  [facilities] MCST XLSX 이미 존재: {out.name}")
        return True

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) culture-accessibility/1.0",
        "Referer": MCST_FACILITY["page_url"],
    })
    session.get(MCST_FACILITY["page_url"], timeout=30)
    # MCST common_function.js: pFlag는 bMenuCD 미전달 시 빈 문자열
    url = "https://www.mcst.go.kr/servlets/eduport/front/upload/UplDownloadFile"
    params = {
        "pFileName": MCST_FACILITY["p_file_name"],
        "pRealName": MCST_FACILITY["p_real_name"],
        "pPath": MCST_FACILITY["p_path"],
        "pFlag": "",
    }
    r = session.get(url, params=params, timeout=120)
    if r.status_code != 200 or len(r.content) < 100_000:
        print("  [warn] MCST XLSX 자동 다운로드 실패 — 도서관/박물관 표준데이터로 대체")
        return False
    if b"PK" not in r.content[:4]:
        print("  [warn] MCST 응답이 XLSX가 아님 — 표준데이터로 대체")
        return False

    out.write_bytes(r.content)
    print(f"  [facilities] MCST XLSX → {out.name} ({len(r.content):,} bytes)")
    return True


def fetch_facilities_std(max_pages: int = 80) -> int:
    """도서관·박물관 표준데이터 CSV (시군구별 시설 수 proxy)."""
    total = 0
    for pk, label, markers in FACILITY_STD_DATASETS:
        print(f"[facilities] {label} (pk={pk})...")
        referer = f"https://www.data.go.kr/data/{pk}/standard.do"
        total += download_std_csv_files(
            pk, referer, FAC_DIR, header_markers=markers, max_pages=max_pages
        )
    return total


def fetch_facilities(max_pages: int = 80) -> int:
    print("[facilities] 문화기반시설 데이터...")
    mcst_ok = fetch_facilities_mcst()
    n_std = fetch_facilities_std(max_pages=max_pages)
    n_files = len(list(FAC_DIR.glob("*.*")))
    print(f"[facilities] 총 {n_files}개 파일 (MCST={'OK' if mcst_ok else 'skip'})")
    return n_files if n_files > 0 else 0


def parse_admin_row(label: str) -> tuple[str, str, str] | None:
    """'서울특별시 종로구 (1111000000)' → (sido, sigungu, code5)"""
    m = re.match(r"^(.+?)\s*\((\d{10})\)\s*$", label.strip())
    if not m:
        return None
    name, code10 = m.group(1).strip(), m.group(2)
    if code10[5:] != "00000" or code10[2:5] == "000":
        return None
    code5 = code10[:5]
    parts = name.split()
    if len(parts) >= 2:
        sido, sigungu = parts[0], " ".join(parts[1:])
    else:
        sido, sigungu = name, name
    return sido, sigungu, code5


def kosis_sido_full(short_name: str) -> str:
    return KOSIS_SIDO_MAP.get(short_name.strip(), short_name)


def fetch_aging_kosis(year: int = 2025, month: int = 12) -> int:
    """KOSIS e-지방지표 API — 시군구 고령인구비율."""
    POP_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({
        "User-Agent": "culture-accessibility/1.0",
        "Referer": f"{KOSIS_EREGION_BASE}/eRegionWhole.do",
    })
    ym = f"{year}{month:02d}"
    common = {**KOSIS_AGING}

    r = session.post(
        f"{KOSIS_EREGION_BASE}/selectYearToRegionData.do",
        data={**common, "year": ym, "clsfLevel": 2, "regionCd": ""},
        timeout=60,
    )
    r.raise_for_status()
    result_list = r.json().get("resultList") or []
    if not result_list:
        raise RuntimeError("KOSIS 고령화율 API 응답 비어 있음")

    rows: list[dict[str, str | float]] = []
    for item in result_list:
        sido = kosis_sido_full(str(item.get("regionUpNm", "")))
        sigungu = str(item.get("regionNm", "")).strip()
        rate = item.get("vl")
        if not sigungu or rate is None:
            continue
        rows.append({
            "시도": sido,
            "시군구": sigungu,
            "65세이상인구비율": float(rate),
        })

    out = POP_DIR / f"kosis_aging_{year}.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["시도", "시군구", "65세이상인구비율"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"[aging] {len(rows)}개 시군구 ({ym}) → {out}")
    return len(rows)


def fetch_population_jumin(year: int = 2025, month: int = 12) -> int:
    """행정안전부 주민등록인구 — 전체 시군구 CSV + KOSIS 고령화율 병합."""
    POP_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.get("https://jumin.mois.go.kr/statMonth.do", timeout=60)

    data = {
        "sltOrgType": "1",
        "sltOrgLvl1": "A",
        "sltOrgLvl2": "",
        "gender": "gender",
        "genderPer": "genderPer",
        "generation": "generation",
        "sltUndefType": "",
        "searchYearStart": str(year),
        "searchMonthStart": f"{month:02d}",
        "searchYearEnd": str(year),
        "searchMonthEnd": f"{month:02d}",
        "sltOrderType": "1",
        "sltOrderValue": "ASC",
        "category": "month",
        "state": "2",
    }
    url = "https://jumin.mois.go.kr/downloadCsv.do?searchYearMonth=month&xlsStats=2"
    r = session.post(url, data=data, timeout=120)
    r.raise_for_status()
    text = r.content.decode("cp949", errors="replace")

    aging_by_key: dict[str, float] = {}
    try:
        aging_rows = fetch_aging_kosis(year=year, month=month)
        aging_path = POP_DIR / f"kosis_aging_{year}.csv"
        if aging_path.exists():
            with open(aging_path, encoding="utf-8-sig") as af:
                for row in csv.DictReader(af):
                    key = re.sub(r"\s+", "", f"{row['시도']}{row['시군구']}")
                    try:
                        aging_by_key[key] = float(row["65세이상인구비율"])
                    except (TypeError, ValueError):
                        pass
            print(f"  고령화율 매핑: {len(aging_by_key)}개 (KOSIS)")
    except Exception as e:
        print(f"  [warn] 고령화율 수집 실패: {e}")

    rows_out: list[dict[str, str | int | float]] = []
    reader = csv.reader(text.splitlines())
    next(reader, None)

    matched_aging = 0
    for row in reader:
        if not row or not row[0].strip():
            continue
        parsed = parse_admin_row(row[0])
        if not parsed:
            continue
        sido, sigungu, code5 = parsed
        pop_str = row[1].replace(",", "").strip() if len(row) > 1 else ""
        if not pop_str.isdigit():
            continue
        key = re.sub(r"\s+", "", f"{sido}{sigungu}")
        aging = aging_by_key.get(key, "")
        if aging != "":
            matched_aging += 1
        rows_out.append({
            "시도": sido,
            "시군구": sigungu,
            "행정구역코드": code5,
            "총인구수": int(pop_str),
            "65세이상인구비율": aging,
        })

    out = POP_DIR / f"kosis_population_{year}.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["시도", "시군구", "행정구역코드", "총인구수", "65세이상인구비율"],
        )
        writer.writeheader()
        writer.writerows(rows_out)

    print(f"[population] {len(rows_out)}개 시군구, 고령화 매칭 {matched_aging}개 → {out}")
    return len(rows_out)


def main() -> int:
    parser = argparse.ArgumentParser(description="incoming 실데이터 자동 수집")
    parser.add_argument("--performance-only", action="store_true")
    parser.add_argument("--population-only", action="store_true")
    parser.add_argument("--facilities-only", action="store_true")
    parser.add_argument("--aging-only", action="store_true")
    parser.add_argument("--max-pages", type=int, default=80)
    args = parser.parse_args()

    only_flags = sum([
        args.performance_only,
        args.population_only,
        args.facilities_only,
        args.aging_only,
    ])
    do_all = only_flags == 0
    do_perf = do_all or args.performance_only
    do_pop = do_all or args.population_only or args.aging_only
    do_fac = do_all or args.facilities_only

    print("=== incoming 실데이터 자동 수집 ===\n")

    if do_perf:
        print("[1] 전국공연행사 CSV...")
        n_perf = fetch_performance_files(max_pages=args.max_pages)
        if n_perf == 0 and not any(PERF_DIR.glob("*.csv")):
            print("[오류] 공연 CSV 수집 실패")
            return 1

    if args.aging_only:
        print("\n[2] 고령화율 (KOSIS)...")
        n_aging = fetch_aging_kosis(year=2025, month=12)
        if n_aging < 100:
            print("[오류] 고령화 데이터 부족")
            return 1
    elif do_pop:
        print("\n[2] 시군구 인구 + 고령화...")
        n_pop = fetch_population_jumin(year=2025, month=12)
        if n_pop < 100:
            print("[오류] 인구 데이터 부족")
            return 1

    if do_fac:
        print("\n[3] 문화기반시설...")
        n_fac = fetch_facilities(max_pages=args.max_pages)
        if n_fac == 0:
            print("[warn] 시설 파일 없음 — 분석 시 시설활용도=0")

    print("\n✓ 수집 완료. 다음:")
    print("  python3 scripts/01_download.py --build")
    print("  Rscript scripts/00_run_all.R")
    return 0


if __name__ == "__main__":
    sys.exit(main())
