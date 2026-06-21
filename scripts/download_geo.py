#!/usr/bin/env python3
"""시군구 경계 GeoJSON 다운로드 → data/geo/sigungu_simplified.geojson

출처: vuski/admdongkor (통계청 SGIS 기반, WGS84)
공공데이터포털 shapefile 대안 — choropleth 지도용.

사용법:
  python3 scripts/download_geo.py
"""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEO_DIR = ROOT / "data" / "geo"
OUT = GEO_DIR / "sigungu_simplified.geojson"

# admdongkor 시군구 단순화 GeoJSON (sgg = 5자리 행정구역코드)
SOURCE_URL = (
    "https://raw.githubusercontent.com/vuski/admdongkor/master/"
    "ver20220309/ver20220309_sgg_vote_simple.geojson"
)
SOURCE_NOTE = "vuski/admdongkor (SGIS 기반)"


def main() -> int:
    GEO_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[download] {SOURCE_URL}")
    with urllib.request.urlopen(SOURCE_URL, timeout=120) as resp:
        data = json.load(resp)

    features = data.get("features", [])
    for feat in features:
        props = feat.setdefault("properties", {})
        code = str(props.get("sgg", "")).strip()[:5]
        props["sigungu_code"] = code

    out = {
        "type": "FeatureCollection",
        "name": "sigungu_simplified",
        "crs": data.get("crs"),
        "features": features,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"[ok] {len(features)}개 시군구 → {OUT}")
    print(f"     출처: {SOURCE_NOTE}")
    print("\n다음: Rscript scripts/05_visualize.R")
    return 0


if __name__ == "__main__":
    sys.exit(main())
