# 02_clean_events.R — 공연행사 데이터 전처리 및 시군구 집계
# 사용법: Rscript scripts/02_clean_events.R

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
dir.create(PROC, recursive = TRUE, showWarnings = FALSE)

FREE_PATTERN <- "무료|0원|없음|무관람료|free|FREE"

is_free_event <- function(fee_col) {
  fee_col <- ifelse(is.na(fee_col), "", fee_col)
  str_detect(fee_col, FREE_PATTERN) | fee_col == ""
}

# 주소에서 시군구 추출 (실데이터용)
extract_sigungu_from_addr <- function(addr) {
  # "서울특별시 종로구 ..." 형태
  m <- str_match(addr, "^(.+?(?:시|도))\\s+(.+?(?:구|군|시))")
  tibble(sido = m[, 2], sigungu = m[, 3])
}

cat("=== 02_clean_events.R ===\n")

events_raw <- read_csv(
  file.path(RAW, "performance_events.csv"),
  locale = locale(encoding = "UTF-8"),
  show_col_types = FALSE
)

events <- events_raw %>%
  mutate(
    관람요금 = coalesce(관람요금, 요금정보, ""),
    is_free = is_free_event(관람요금),
    sigungu_code = as.character(sigungu_code),
    sido = coalesce(sido, NA_character_),
    sigungu = coalesce(sigungu, NA_character_)
  )

# 주소에서 시도·시군구 보강
extracted <- extract_sigungu_from_addr(events$소재지도로명주소)
events <- events %>%
  mutate(
    sido = coalesce(sido, extracted$sido),
    sigungu = coalesce(sigungu, extracted$sigungu)
  )

# 시군구 마스터로 코드 매칭 (실데이터)
master_path <- file.path(ROOT, "data", "reference", "sigungu_master.csv")
if (file.exists(master_path)) {
  master <- read_csv(master_path, show_col_types = FALSE) %>%
    mutate(
      sigungu_code_master = as.character(sigungu_code),
      sido_norm = str_remove_all(sido, "\\s+"),
      sigungu_norm = str_remove_all(sigungu, "\\s+")
    ) %>%
    select(sigungu_code_master, sido_norm, sigungu_norm)
  events <- events %>%
    mutate(
      sido_norm = str_remove_all(coalesce(sido, ""), "\\s+"),
      sigungu_norm = str_remove_all(coalesce(sigungu, ""), "\\s+")
    ) %>%
    left_join(master, by = c("sido_norm", "sigungu_norm")) %>%
    mutate(
      sigungu_code = if_else(
        is.na(sigungu_code) | sigungu_code == "",
        sigungu_code_master,
        as.character(sigungu_code)
      )
    ) %>%
    select(-sigungu_code_master, -sido_norm, -sigungu_norm)
}

# 결측·중복 제거 (시군구명 또는 코드 중 하나는 있어야 함)
events_clean <- events %>%
  filter(
    (!is.na(sigungu_code) & sigungu_code != "") |
      (!is.na(sigungu) & sigungu != "")
  ) %>%
  distinct(행사명, 행사시작일자, 소재지도로명주소, .keep_all = TRUE)

# 코드 없으면 sido+sigungu 임시 키
events_clean <- events_clean %>%
  mutate(
    sigungu_code = if_else(
      is.na(sigungu_code) | sigungu_code == "",
      paste0("TMP_", str_remove_all(sido, "\\s+"), "_", str_remove_all(sigungu, "\\s+")),
      sigungu_code
    )
  )

# 시군구별 집계
events_by_sigungu <- events_clean %>%
  group_by(sigungu_code, sido, sigungu) %>%
  summarise(
    n_events = n(),
    n_free = sum(is_free),
    free_ratio = n_free / n_events,
    .groups = "drop"
  )

write_rds(events_clean, file.path(PROC, "clean_events.rds"))
write_csv(events_clean, file.path(PROC, "clean_events.csv"))
write_csv(events_by_sigungu, file.path(PROC, "events_by_sigungu.csv"))

cat(sprintf("  정제 행사: %d건 → %d개 시군구\n",
            nrow(events_clean), nrow(events_by_sigungu)))
cat("  저장: data/processed/clean_events.rds\n")
