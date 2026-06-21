# 05_visualize.R — 지도, Gini, 수도권 비교 시각화
# 사용법: Rscript scripts/05_visualize.R

suppressPackageStartupMessages({
  library(tidyverse)
  library(readr)
  library(ggplot2)
  library(scales)
  library(yaml)
})

args <- commandArgs(trailingOnly = FALSE)
f <- sub("--file=", "", args[grep("--file=", args)])
script_dir <- if (length(f)) dirname(normalizePath(f[1])) else "scripts"
source(file.path(script_dir, "_paths.R"), local = TRUE)
ROOT <- get_project_root()

cfg <- yaml::read_yaml(file.path(ROOT, "config", "config.yml"))
PROC <- file.path(ROOT, cfg$paths$processed)
FIG <- file.path(ROOT, cfg$paths$figures)
TBL <- file.path(ROOT, cfg$paths$tables)
GEO <- file.path(ROOT, cfg$paths$geo)
dir.create(FIG, recursive = TRUE, showWarnings = FALSE)

theme_cabi <- function() {
  theme_minimal(base_family = "") +
    theme(
      plot.title = element_text(face = "bold", size = 14),
      plot.subtitle = element_text(size = 10, color = "gray40"),
      legend.position = "right"
    )
}

cat("=== 05_visualize.R ===\n")

cabi_df <- read_csv(file.path(PROC, "cabi_results.csv"), show_col_types = FALSE) %>%
  filter(is.finite(CABI))
gini_df <- read_csv(file.path(TBL, "gini_coefficients.csv"), show_col_types = FALSE)
capital_df <- read_csv(file.path(TBL, "capital_region_comparison.csv"), show_col_types = FALSE)

# 1) CABI 등급별 막대 (시군구)
p1 <- cabi_df %>%
  mutate(label = paste0(sigungu, "(", str_trunc(sido, 4), ")")) %>%
  arrange(CABI) %>%
  mutate(label = fct_inorder(label)) %>%
  ggplot(aes(x = CABI, y = label, fill = grade)) +
  geom_col() +
  scale_fill_manual(
    values = c("양호" = "#2E7D32", "주의" = "#F9A825", "사각" = "#C62828"),
    name = "등급"
  ) +
  labs(
    title = "시·군·구별 문화접근성 사각지대 지수 (CABI)",
    subtitle = "CABI가 낮을수록 문화접근성 사각지대",
    x = "CABI (표준화 복합지수)", y = NULL
  ) +
  theme_cabi()

ggsave(file.path(FIG, "01_cabi_ranking.png"), p1, width = 10, height = max(8, nrow(cabi_df) * 0.12), dpi = 150, limitsize = FALSE)

# 2) 수도권 vs 비수도권 박스플롯
p2 <- cabi_df %>%
  mutate(region = ifelse(is_capital_region, "수도권", "비수도권")) %>%
  ggplot(aes(x = region, y = CABI, fill = region)) +
  geom_boxplot(alpha = 0.7, outlier.shape = 21) +
  geom_jitter(width = 0.15, alpha = 0.5, size = 1.5) +
  scale_fill_manual(values = c("수도권" = "#1565C0", "비수도권" = "#E65100")) +
  labs(
    title = "수도권 vs 비수도권 CABI 비교",
    subtitle = "Wilcoxon 검정 결과는 output/tables/statistical_tests.csv 참조",
    x = NULL, y = "CABI"
  ) +
  theme_cabi() +
  theme(legend.position = "none")

ggsave(file.path(FIG, "02_capital_comparison.png"), p2, width = 7, height = 5, dpi = 150)

# 3) Gini 계수 막대
p3 <- gini_df %>%
  ggplot(aes(x = reorder(metric, gini), y = gini, fill = metric)) +
  geom_col(width = 0.6) +
  geom_text(aes(label = sprintf("%.3f", gini)), hjust = -0.1, size = 4) +
  coord_flip() +
  ylim(0, max(gini_df$gini) * 1.15) +
  scale_fill_brewer(palette = "Set2") +
  labs(
    title = "문화접근성 지표별 Gini 계수",
    subtitle = "값이 클수록 지역 간 불평등이 큼",
    x = NULL, y = "Gini 계수"
  ) +
  theme_cabi() +
  theme(legend.position = "none")

ggsave(file.path(FIG, "03_gini_coefficients.png"), p3, width = 8, height = 4, dpi = 150)

# 4) Lorenz 곡선 (행사밀도)
lorenz_data <- function(x) {
  x <- sort(x[!is.na(x) & x >= 0])
  n <- length(x)
  cum_pop <- seq_len(n) / n
  cum_share <- cumsum(x) / sum(x)
  tibble(pop_cum = c(0, cum_pop), share_cum = c(0, cum_share))
}

lorenz_df <- lorenz_data(cabi_df$event_density) %>%
  mutate(curve = "행사밀도")

p4 <- ggplot(lorenz_df, aes(x = pop_cum, y = share_cum)) +
  geom_line(linewidth = 1, color = "#1565C0") +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", color = "gray50") +
  labs(
    title = "행사밀도 Lorenz 곡선",
    subtitle = sprintf("Gini = %.3f", gini_df$gini[gini_df$metric == "행사밀도(1만명당)"]),
    x = "누적 인구 비율 (지역 순)", y = "누적 행사밀도 비율"
  ) +
  theme_cabi()

ggsave(file.path(FIG, "04_lorenz_curve.png"), p4, width = 6, height = 5, dpi = 150)

# 5) 고령화율 vs CABI 산점도
p5 <- cabi_df %>%
  ggplot(aes(x = aging_rate_65plus, y = CABI, color = grade)) +
  geom_point(size = 2.5, alpha = 0.8) +
  geom_smooth(method = "lm", se = TRUE, color = "gray30", linetype = "dashed") +
  scale_color_manual(values = c("양호" = "#2E7D32", "주의" = "#F9A825", "사각" = "#C62828")) +
  labs(
    title = "고령화율과 문화접근성(CABI) 관계",
    x = "65세 이상 인구 비율 (%)", y = "CABI", color = "등급"
  ) +
  theme_cabi()

ggsave(file.path(FIG, "05_aging_vs_cabi.png"), p5, width = 8, height = 5, dpi = 150)

# 6) 시군구 지도 (sf shapefile 있을 때)
shape_candidates <- c(
  file.path(GEO, "sigungu_simplified.geojson"),
  file.path(GEO, "sigungu.shp"),
  file.path(GEO, "hangjeongdong_법정구.geojson")
)
shape_path <- shape_candidates[file.exists(shape_candidates)][1]

if (!is.na(shape_path) && requireNamespace("sf", quietly = TRUE)) {
  library(sf)
  map_sf <- st_read(shape_path, quiet = TRUE)

  # 코드 컬럼 자동 탐색 (5자리 행정구역코드)
  code_col <- names(map_sf)[str_detect(names(map_sf), "SIG_CD|sigungu_code|sigungu|sgg|^code$|CODE")][1]
  if (!is.na(code_col)) {
    map_sf <- map_sf %>%
      mutate(sigungu_code = str_sub(as.character(.data[[code_col]]), 1, 5))

    cabi_map <- cabi_df %>%
      mutate(sigungu_code = str_sub(as.character(sigungu_code), 1, 5))

    map_data <- map_sf %>%
      left_join(cabi_map, by = "sigungu_code")

    p6 <- ggplot(map_data) +
      geom_sf(aes(fill = CABI), color = "white", linewidth = 0.1) +
      scale_fill_gradient2(
        low = "#C62828", mid = "#FFF9C4", high = "#2E7D32",
        midpoint = median(cabi_df$CABI, na.rm = TRUE),
        name = "CABI"
      ) +
      labs(
        title = "시·군·구별 CABI 공간 분포",
        subtitle = "빨간색일수록 문화접근성 사각지대"
      ) +
      theme_void() +
      theme(plot.title = element_text(face = "bold", hjust = 0.5))

    ggsave(file.path(FIG, "06_cabi_map.png"), p6, width = 9, height = 10, dpi = 150)
    cat("  지도 생성: output/figures/06_cabi_map.png\n")
  }
} else {
  # shapefile 없을 때: 좌표 기반 버블 차트 (위도·경도 평균)
  events <- read_csv(file.path(PROC, "clean_events.csv"), show_col_types = FALSE)
  coords <- events %>%
    group_by(sigungu_code) %>%
    summarise(lat = mean(as.numeric(위도), na.rm = TRUE),
              lon = mean(as.numeric(경도), na.rm = TRUE), .groups = "drop")

  map_proxy <- cabi_df %>%
    left_join(coords, by = "sigungu_code") %>%
    filter(!is.na(lat), !is.na(lon))

  p6 <- ggplot(map_proxy, aes(x = lon, y = lat, size = population, color = CABI)) +
    geom_point(alpha = 0.75) +
    scale_color_gradient2(
      low = "#C62828", mid = "#FFF9C4", high = "#2E7D32",
      midpoint = median(cabi_df$CABI, na.rm = TRUE),
      name = "CABI"
    ) +
    scale_size_continuous(labels = comma, name = "인구") +
    labs(
      title = "시·군·구별 CABI 공간 분포 (버블 지도)",
      subtitle = "data/geo/ 에 행정구역 shapefile 추가 시 choropleth 지도 생성",
      x = "경도", y = "위도"
    ) +
    theme_cabi()

  ggsave(file.path(FIG, "06_cabi_map.png"), p6, width = 9, height = 8, dpi = 150)
  cat("  버블 지도 생성 (shapefile 미포함): output/figures/06_cabi_map.png\n")
}

# 7) 3대 지표 히트맵 (사각 등급 지역)
blind <- cabi_df %>% filter(grade == "사각") %>% arrange(CABI) %>% head(15)
if (nrow(blind) > 0) {
  heat_data <- blind %>%
    select(sigungu, event_density, facility_utilization, free_ratio) %>%
    pivot_longer(-sigungu, names_to = "indicator", values_to = "value") %>%
    group_by(indicator) %>%
    mutate(value_z = scale(value)[, 1]) %>%
    ungroup()

  blind_order <- blind %>% arrange(CABI) %>% pull(sigungu)
  p7 <- heat_data %>%
    mutate(sigungu = factor(sigungu, levels = blind_order)) %>%
    ggplot(aes(x = indicator, y = sigungu, fill = value_z)) +
    geom_tile(color = "white") +
    scale_fill_gradient2(low = "#C62828", mid = "white", high = "#2E7D32", name = "Z-score") +
    labs(
      title = "사각지대 등급 지역 — 기초 지표 히트맵",
      x = NULL, y = NULL
    ) +
    theme_cabi() +
    theme(axis.text.x = element_text(angle = 30, hjust = 1))

  ggsave(file.path(FIG, "07_blind_spot_heatmap.png"), p7, width = 8, height = 6, dpi = 150)
}

cat("  시각화 완료: output/figures/\n")
