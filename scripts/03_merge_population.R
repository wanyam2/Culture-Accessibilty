# 03_merge_population.R — 인구·시설 데이터 병합
# 사용법: Rscript scripts/03_merge_population.R

suppressPackageStartupMessages({
  library(tidyverse)
  library(readr)
  library(stringr)
  library(yaml)
})

args <- commandArgs(trailingOnly = FALSE)
f <- sub("--file=", "", args[grep("--file=", args)])
script_dir <- if (length(f)) dirname(normalizePath(f[1])) else "scripts"
source(file.path(script_dir, "_paths.R"), local = TRUE)
ROOT <- get_project_root()

cfg <- yaml::read_yaml(file.path(ROOT, "config", "config.yml"))
RAW <- file.path(ROOT, cfg$paths$raw)
PROC <- file.path(ROOT, cfg$paths$processed)

cat("=== 03_merge_population.R ===\n")

events_agg <- read_csv(file.path(PROC, "events_by_sigungu.csv"), show_col_types = FALSE) %>%
  mutate(sigungu_code = as.character(sigungu_code))

facilities_raw <- read_csv(file.path(RAW, "cultural_facilities.csv"), show_col_types = FALSE) %>%
  mutate(
    sigungu_code = as.character(sigungu_code),
    visitors = as.numeric(visitors),
    performances = as.numeric(performances),
    exhibitions = as.numeric(exhibitions)
  )

facilities_agg <- if (nrow(facilities_raw) == 0) {
  tibble(
    sigungu_code = character(),
    sido = character(),
    sigungu = character(),
    n_facilities = integer(),
    total_visitors = numeric(),
    total_performances = numeric(),
    total_exhibitions = numeric()
  )
} else {
  facilities_raw %>%
    group_by(sigungu_code, sido, sigungu) %>%
    summarise(
      n_facilities = n(),
      total_visitors = sum(visitors, na.rm = TRUE),
      total_performances = sum(performances, na.rm = TRUE),
      total_exhibitions = sum(exhibitions, na.rm = TRUE),
      .groups = "drop"
    )
}

capital_sido <- cfg$capital_region$sido_codes

population <- read_csv(file.path(RAW, "population.csv"), show_col_types = FALSE) %>%
  mutate(
    sigungu_code = as.character(sigungu_code),
    # CSV의 True/False 문자열도 처리 (R as.logical은 "TRUE"만 인식)
    is_capital_region = substr(sigungu_code, 1, 2) %in% capital_sido
  )

norm_name <- function(x) stringr::str_remove_all(coalesce(x, ""), "\\s+")

merged <- population %>%
  mutate(
    join_key = norm_name(paste0(sido, sigungu))
  ) %>%
  left_join(
    events_agg %>% mutate(join_key = norm_name(paste0(sido, sigungu))),
    by = "join_key",
    suffix = c("", "_ev")
  ) %>%
  left_join(
    facilities_agg %>% mutate(join_key = norm_name(paste0(sido, sigungu))),
    by = "join_key",
    suffix = c("", "_fc")
  ) %>%
  mutate(
    sigungu_code = coalesce(sigungu_code, sigungu_code_ev, sigungu_code_fc, ""),
    sido = coalesce(sido, sido_ev, sido_fc, sido),
    sigungu = coalesce(sigungu, sigungu_ev, sigungu_fc, sigungu)
  ) %>%
  select(-join_key, -any_of(c(
    "sigungu_code_ev", "sigungu_code_fc", "sido_ev", "sido_fc", "sigungu_ev", "sigungu_fc"
  ))) %>%
  mutate(
    n_events = replace_na(n_events, 0L),
    n_free = replace_na(n_free, 0L),
    free_ratio = ifelse(n_events > 0, n_free / n_events, 0),
    total_visitors = replace_na(total_visitors, 0),
    n_facilities = replace_na(n_facilities, 0L),
    # 기초 지표
    event_density = (n_events / population) * 10000,          # 1만 명당 행사 건수
    # 방문객 없을 때 시설 수 밀도로 대체 (도서관·박물관 표준데이터 등)
    facility_utilization = if_else(
      total_visitors > 0,
      (total_visitors / population) * 10000,
      if_else(n_facilities > 0, (n_facilities / population) * 10000, 0)
    ),
    area_event_density = if_else(!is.na(area_km2) & area_km2 > 0, n_events / area_km2, NA_real_),
    aging_adjusted_density = if_else(
      !is.na(aging_rate_65plus),
      event_density / (aging_rate_65plus / 100 + 1),
      NA_real_
    )
  )

write_csv(merged, file.path(PROC, "merged_sigungu.csv"))
write_rds(merged, file.path(PROC, "merged_sigungu.rds"))

cat(sprintf("  병합 완료: %d개 시군구\n", nrow(merged)))
cat("  저장: data/processed/merged_sigungu.csv\n")
