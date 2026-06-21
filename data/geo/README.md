# 시군구 경계 (선택)

choropleth 지도를 만들려면 행정구역 경계 파일을 이 폴더에 넣으세요.

## 자동 다운로드 (권장)

```bash
python3 scripts/download_geo.py
Rscript scripts/05_visualize.R
```

→ `sigungu_simplified.geojson` 생성 후 `output/figures/06_cabi_map.png` choropleth 지도

## 수동 배치

**출처:** [행정구역(시군구) 경계](https://www.data.go.kr/data/15063424/fileData.do)

다음 파일명 중 하나로 저장:

| 파일명 | 형식 |
|--------|------|
| `sigungu_simplified.geojson` | GeoJSON (권장) |
| `sigungu.shp` | Shapefile (+ `.dbf`, `.shx`, `.prj`) |

조인 키: 5자리 `sigungu_code` (예: `11200`)

파일이 없으면 분석은 정상 실행되며, 행사 좌표 기반 **버블 지도**가 생성됩니다.
