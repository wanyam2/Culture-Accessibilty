#!/usr/bin/env python3
"""
01_download.py — 공공데이터 수집 및 샘플 데이터 생성

데이터 출처:
  - 전국공연행사정보표준데이터 (data.go.kr)
  - 문화기반시설 통계정보 (culture.go.kr OpenAPI)
  - 시군구 인구·고령화율 (KOSIS / 행정안전부)

API 키가 없으면 재현용 샘플 데이터를 생성합니다.
"""

from __future__ import annotations

import csv
import json
import os
import random
import sys
from datetime import datetime
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore

try:
    import requests
except ImportError:
    requests = None  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "config.yml"

DEFAULT_CONFIG = {
    "project": {"analysis_year": 2024},
    "paths": {"raw": "data/raw", "processed": "data/processed"},
    "api": {"data_go_kr_key": "", "culture_api_key": ""},
    "data_sources": {
        "performance_events": "https://www.data.go.kr/data/15013106/standard.do",
        "cultural_facilities": "https://www.culture.go.kr/data/openapi/openapiView.do?id=416",
    },
}


def load_config() -> dict:
    if yaml is None or not CONFIG_PATH.exists():
        return DEFAULT_CONFIG
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def ensure_dirs(cfg: dict) -> dict[str, Path]:
    paths = {}
    for key in ("raw", "processed"):
        p = ROOT / cfg["paths"][key]
        p.mkdir(parents=True, exist_ok=True)
        paths[key] = p
    return paths


# ---------------------------------------------------------------------------
# 시군구 메타 (분석용 50개 지역 — 전국 대표 샘플)
# ---------------------------------------------------------------------------
SIGUNGU_META = [
    # (sigungu_code, sido, sigungu, population, aging_rate, is_capital)
    ("11110", "서울특별시", "종로구", 149_000, 22.1, True),
    ("11140", "서울특별시", "중구", 126_000, 20.5, True),
    ("11170", "서울특별시", "용산구", 218_000, 16.8, True),
    ("11200", "서울특별시", "성동구", 286_000, 15.2, True),
    ("11215", "서울특별시", "광진구", 352_000, 13.9, True),
    ("11230", "서울특별시", "동대문구", 352_000, 17.4, True),
    ("11260", "서울특별시", "중랑구", 389_000, 18.6, True),
    ("11290", "서울특별시", "성북구", 438_000, 16.1, True),
    ("11305", "서울특별시", "강북구", 295_000, 21.3, True),
    ("11320", "서울특별시", "도봉구", 316_000, 19.8, True),
    ("11350", "서울특별시", "노원구", 522_000, 15.7, True),
    ("11380", "서울특별시", "은평구", 469_000, 17.2, True),
    ("11410", "서울특별시", "서대문구", 313_000, 16.5, True),
    ("11440", "서울특별시", "마포구", 375_000, 14.1, True),
    ("11470", "서울특별시", "양천구", 446_000, 15.8, True),
    ("11500", "서울특별시", "강서구", 566_000, 14.6, True),
    ("11530", "서울특별시", "구로구", 409_000, 16.9, True),
    ("11545", "서울특별시", "금천구", 239_000, 17.5, True),
    ("11560", "서울특별시", "영등포구", 386_000, 15.3, True),
    ("11590", "서울특별시", "동작구", 389_000, 16.7, True),
    ("11620", "서울특별시", "관악구", 502_000, 13.4, True),
    ("11650", "서울특별시", "서초구", 415_000, 13.1, True),
    ("11680", "서울특별시", "강남구", 558_000, 12.8, True),
    ("11710", "서울특별시", "송파구", 658_000, 13.6, True),
    ("11740", "서울특별시", "강동구", 481_000, 14.9, True),
    ("28110", "인천광역시", "중구", 142_000, 19.2, True),
    ("28140", "인천광역시", "동구", 62_000, 22.4, True),
    ("28177", "인천광역시", "미추홀구", 404_000, 16.3, True),
    ("28185", "인천광역시", "연수구", 428_000, 12.5, True),
    ("28200", "인천광역시", "남동구", 525_000, 13.8, True),
    ("41110", "경기도", "수원시", 1_193_000, 12.1, True),
    ("41130", "경기도", "성남시", 922_000, 12.9, True),
    ("41170", "경기도", "안양시", 558_000, 14.2, True),
    ("41210", "경기도", "광명시", 301_000, 15.6, True),
    ("41220", "경기도", "평택시", 580_000, 11.8, True),
    ("26110", "부산광역시", "중구", 42_000, 28.5, False),
    ("26140", "부산광역시", "서구", 108_000, 24.1, False),
    ("26260", "부산광역시", "동래구", 268_000, 18.7, False),
    ("27110", "대구광역시", "중구", 72_000, 26.3, False),
    ("27140", "대구광역시", "동구", 342_000, 19.4, False),
    ("29110", "광주광역시", "동구", 213_000, 17.8, False),
    ("30110", "대전광역시", "동구", 285_000, 16.2, False),
    ("31110", "울산광역시", "중구", 213_000, 17.1, False),
    ("36110", "세종특별자치시", "세종시", 385_000, 10.5, False),
    ("42110", "강원특별자치도", "춘천시", 283_000, 16.8, False),
    ("43110", "충청북도", "청주시", 845_000, 14.3, False),
    ("44130", "충청남도", "천안시", 668_000, 13.5, False),
    ("45110", "전북특별자치도", "전주시", 652_000, 15.9, False),
    ("46110", "전라남도", "목포시", 226_000, 24.6, False),
    ("47110", "경상북도", "포항시", 509_000, 17.3, False),
    ("48120", "경상남도", "창원시", 1_036_000, 15.1, False),
    ("50110", "제주특별자치도", "제주시", 502_000, 14.8, False),
]

EVENT_NAMES = [
    "봄맞이 클래식 콘서트", "지역 예술인 축제", "어린이 난타 공연",
    "전통 국악 한마당", "재즈 나이트", "무용 페스티벌", "연극 축제",
    "오픈에어 락 페스티벌", "문화의 거리 행사", "시민 합창제",
    "거리 버스킹", "실내악 페스티벌", "창작 뮤지컬", "발레 갈라",
    "힙합 페스티벌", "인디밴드 쇼케이스", "마을 축제", "힐링 콘서트",
]

FREE_KEYWORDS = ["무료", "0원", "없음", "free", "무관람료"]


def generate_sample_events(raw_dir: Path, year: int = 2024) -> Path:
    """전국공연행사정보표준데이터 형식의 샘플 CSV 생성"""
    out = raw_dir / "sample_performance_events.csv"
    random.seed(42)

    rows = []
    for code, sido, sigungu, pop, aging, is_cap in SIGUNGU_META:
        # 인구·수도권 여부에 따라 행사 건수 차등
        base = 80 if is_cap else 25
        density_factor = pop / 300_000
        n_events = max(5, int(random.gauss(base * density_factor * 0.3, 15)))

        for i in range(n_events):
            is_free = random.random() < (0.35 if not is_cap else 0.22)
            fee = "무료" if is_free else f"{random.choice([5000, 10000, 15000, 20000, 30000])}원"
            addr = f"{sido} {sigungu} 문화로 {random.randint(1, 200)}"
            rows.append({
                "행사명": f"{sigungu} {random.choice(EVENT_NAMES)} {i+1}",
                "장소": f"{sigungu} 문화회관",
                "행사내용": "지역 주민 대상 공연행사",
                "행사시작일자": f"{year}{random.randint(3,11):02d}{random.randint(1,28):02d}",
                "행사종료일자": f"{year}{random.randint(3,11):02d}{random.randint(1,28):02d}",
                "관람요금": fee,
                "요금정보": fee,
                "소재지도로명주소": addr,
                "소재지지번주소": addr,
                "위도": round(33.0 + random.random() * 5.5, 6),
                "경도": round(126.0 + random.random() * 4.5, 6),
                "sigungu_code": code,
                "sido": sido,
                "sigungu": sigungu,
                "데이터기준일자": f"{year}-12-31",
            })

    fieldnames = [
        "행사명", "장소", "행사내용", "행사시작일자", "행사종료일자",
        "관람요금", "요금정보", "소재지도로명주소", "소재지지번주소",
        "위도", "경도", "sigungu_code", "sido", "sigungu", "데이터기준일자",
    ]
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"[sample] 공연행사 {len(rows)}건 → {out}")
    return out


def generate_sample_facilities(raw_dir: Path, year: int = 2024) -> Path:
    """문화기반시설 통계 샘플 CSV"""
    out = raw_dir / "sample_cultural_facilities.csv"
    random.seed(43)

    rows = []
    for code, sido, sigungu, pop, aging, is_cap in SIGUNGU_META:
        n_facilities = random.randint(3, 12) if is_cap else random.randint(1, 5)
        for i in range(n_facilities):
            visitors = int(pop * random.uniform(0.5, 3.0) * (1.5 if is_cap else 0.6))
            performances = random.randint(20, 150) if is_cap else random.randint(5, 40)
            exhibitions = random.randint(10, 80) if is_cap else random.randint(3, 25)
            rows.append({
                "year": year,
                "sigungu_code": code,
                "sido": sido,
                "sigungu": sigungu,
                "facility_name": f"{sigungu} 문화센터 {i+1}",
                "visitors": visitors,
                "performances": performances,
                "exhibitions": exhibitions,
            })

    fieldnames = ["year", "sigungu_code", "sido", "sigungu",
                  "facility_name", "visitors", "performances", "exhibitions"]
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"[sample] 문화기반시설 {len(rows)}건 → {out}")
    return out


def generate_sample_population(raw_dir: Path, year: int = 2024) -> Path:
    """시군구 인구·고령화율 샘플 CSV"""
    out = raw_dir / "sample_population.csv"
    rows = []
    for code, sido, sigungu, pop, aging, is_cap in SIGUNGU_META:
        rows.append({
            "year": year,
            "sigungu_code": code,
            "sido": sido,
            "sigungu": sigungu,
            "population": pop,
            "aging_rate_65plus": aging,
            "is_capital_region": is_cap,
            "area_km2": round(random.uniform(15, 350), 1),
        })

    fieldnames = ["year", "sigungu_code", "sido", "sigungu",
                  "population", "aging_rate_65plus", "is_capital_region", "area_km2"]
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"[sample] 인구통계 {len(rows)}개 시군구 → {out}")
    return out


def download_performance_events_api(raw_dir: Path, api_key: str) -> bool:
    """
    data.go.kr 전국공연행사정보표준데이터 API 다운로드 시도.
    실제 엔드포인트는 기관별로 다르므로 수동 다운로드 안내.
    """
    if not api_key or requests is None:
        return False

    # 표준데이터는 기관별 개별 파일이므로 통합 API가 제한적
    print("[info] 전국공연행사정보는 data.go.kr에서 CSV 일괄 다운로드 권장")
    print("       https://www.data.go.kr/data/15013106/standard.do")
    return False


def download_culture_facilities_api(raw_dir: Path, api_key: str) -> bool:
    """문화기반시설 통계 OpenAPI (culture.go.kr)"""
    if not api_key or requests is None:
        return False

    base_url = "https://www.culture.go.kr/openapi/rest/publicperformancedisplays"
    print("[info] 문화기반시설 API 키 설정됨 — culture.go.kr OpenAPI 문서 참조")
    print("       https://www.culture.go.kr/data/openapi/openapiView.do?id=416")
    return False


def write_metadata(raw_dir: Path, cfg: dict) -> None:
    meta = {
        "generated_at": datetime.now().isoformat(),
        "mode": "sample",
        "data_sources": cfg["data_sources"],
        "note": "API 키 미설정 시 샘플 데이터 사용. 실제 분석 시 원본 데이터로 교체하세요.",
    }
    with open(raw_dir / "download_metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def load_dotenv() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="CABI 프로젝트 데이터 수집")
    parser.add_argument(
        "--build", action="store_true",
        help="data/raw/incoming/ 실데이터 병합 → data/raw/*.csv 생성",
    )
    parser.add_argument(
        "--fetch-api", action="store_true",
        help="공공데이터 API로 수집 시도 (DATA_GO_KR_KEY 필요)",
    )
    parser.add_argument(
        "--sample", action="store_true",
        help="샘플 데이터 강제 생성",
    )
    parser.add_argument(
        "--check", action="store_true",
        help="incoming 폴더 준비 상태 점검",
    )
    args = parser.parse_args()

    load_dotenv()
    cfg = load_config()
    paths = ensure_dirs(cfg)
    raw_dir = paths["raw"]
    api_key = os.environ.get("DATA_GO_KR_KEY", cfg["api"].get("data_go_kr_key", ""))

    if args.check:
        sys.path.insert(0, str(ROOT / "scripts"))
        from lib.real_data import iter_incoming_files

        incoming = raw_dir / "incoming"
        perf = iter_incoming_files(incoming / "performance")
        fac = iter_incoming_files(incoming / "facilities")
        pop = iter_incoming_files(incoming / "population")
        print("=== 실데이터 준비 상태 ===\n")
        print(f"API 키 (.env): {'설정됨' if api_key else '없음'}")
        print(f"공연행사 CSV: {len(perf)}개 {'✓' if perf else '✗ 필요'}")
        for f in perf:
            print(f"  - {f.name}")
        print(f"문화시설 파일: {len(fac)}개 {'(선택)' if not fac else '✓'}")
        for f in fac:
            print(f"  - {f.name}")
        print(f"인구 CSV: {len(pop)}개 {'✓' if pop else '✗ 필요'}")
        for f in pop:
            print(f"  - {f.name}")
        ref = ROOT / "data" / "reference" / "sigungu_master.csv"
        print(f"시군구 마스터: {'✓' if ref.exists() else '✗'} {ref}")
        if perf and pop:
            print("\n→ 빌드 가능: python3 scripts/01_download.py --build")
        else:
            print("\n→ 가이드: report/실데이터_가이드.md")
        return 0 if (perf and pop) else 1

    # 실데이터 빌드
    if args.build or args.fetch_api:
        sys.path.insert(0, str(ROOT / "scripts"))
        from lib.real_data import build_from_incoming

        try:
            build_from_incoming(ROOT, cfg, api_key=api_key, fetch_api=args.fetch_api)
            return 0
        except FileNotFoundError as e:
            print(f"\n[오류] {e}")
            print("\n도움말: report/실데이터_가이드.md 참고")
            return 1

    if args.sample:
        year = cfg["project"]["analysis_year"]
        import shutil
        shutil.copy(generate_sample_events(raw_dir, year), raw_dir / "performance_events.csv")
        shutil.copy(generate_sample_facilities(raw_dir, year), raw_dir / "cultural_facilities.csv")
        shutil.copy(generate_sample_population(raw_dir, year), raw_dir / "population.csv")
        write_metadata(raw_dir, cfg)
        print("\n✓ 샘플 데이터 생성 완료")
        return 0

    # 기본: incoming에 실데이터 있으면 빌드
    sys.path.insert(0, str(ROOT / "scripts"))
    from lib.real_data import iter_incoming_files, build_from_incoming

    incoming = raw_dir / "incoming"
    has_incoming = bool(
        iter_incoming_files(incoming / "performance")
        and iter_incoming_files(incoming / "population")
    )
    if has_incoming:
        try:
            build_from_incoming(ROOT, cfg, api_key=api_key, fetch_api=bool(api_key))
            return 0
        except FileNotFoundError as e:
            print(f"\n[오류] {e}")
            return 1

    year = cfg["project"]["analysis_year"]
    if not (raw_dir / "performance_events.csv").exists():
        import shutil
        shutil.copy(generate_sample_events(raw_dir, year), raw_dir / "performance_events.csv")
        shutil.copy(generate_sample_facilities(raw_dir, year), raw_dir / "cultural_facilities.csv")
        shutil.copy(generate_sample_population(raw_dir, year), raw_dir / "population.csv")
        write_metadata(raw_dir, cfg)
        print("\n[안내] 샘플 데이터 생성됨. 실데이터는:")
        print("  python3 scripts/01_download.py --build")
        print("  (가이드: report/실데이터_가이드.md)")
    else:
        print("기존 data/raw/*.csv 유지. 실데이터 교체 시 --build 사용")

    print(f"\n  - {raw_dir / 'performance_events.csv'}")
    print(f"  - {raw_dir / 'cultural_facilities.csv'}")
    print(f"  - {raw_dir / 'population.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
