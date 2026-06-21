# 04_calc_cabi.R — CABI(문화접근성 사각지대 지수) 산출, Gini, 수도권 비교
# 사용법: Rscript scripts/04_calc_cabi.R

suppressPackageStartupMessages({
  library(tidyverse)
  library(readr)
  library(yaml)
  library(broom)
})

args <- commandArgs(trailingOnly = FALSE)
f <- sub("--file=", "", args[grep("--file=", args)])
script_dir <- if (length(f)) dirname(normalizePath(f[1])) else "scripts"
source(file.path(script_dir, "_paths.R"), local = TRUE)
ROOT <- get_project_root()

cfg <- yaml::read_yaml(file.path(ROOT, "config", "config.yml"))
PROC <- file.path(ROOT, cfg$paths$processed)
OUT <- file.path(ROOT, cfg$paths$tables)
dir.create(OUT, recursive = TRUE, showWarnings = FALSE)

w1 <- cfg$cabi_weights$event_density
w2 <- cfg$cabi_weights$facility_utilization
w3 <- cfg$cabi_weights$free_performance_ratio

zscore <- function(x) {
  s <- sd(x, na.rm = TRUE)
  if (is.na(s) || s == 0) return(rep(0, length(x)))
  (x - mean(x, na.rm = TRUE)) / s
}

gini_coef <- function(x) {
  x <- x[!is.na(x) & x >= 0]
  if (length(x) < 2) return(NA_real_)
  if (requireNamespace("ineq", quietly = TRUE)) {
    return(ineq::Gini(x))
  }
  # 수동 계산 (Lorenz 기반)
  x <- sort(x)
  n <- length(x)
  cumx <- cumsum(x)
  if (cumx[n] == 0) return(0)
  1 - 2 * sum(cumx) / (n * cumx[n]) + 1 / n
}

assign_grade <- function(cabi, good_pct = 75, caution_pct = 25) {
  q_good <- quantile(cabi, good_pct / 100, na.rm = TRUE)
  q_caution <- quantile(cabi, caution_pct / 100, na.rm = TRUE)
  case_when(
    cabi >= q_good ~ "양호",
    cabi >= q_caution ~ "주의",
    TRUE ~ "사각"
  )
}

cat("=== 04_calc_cabi.R ===\n")

merged <- read_csv(file.path(PROC, "merged_sigungu.csv"), show_col_types = FALSE)

cabi_df <- merged %>%
  mutate(
    z_event_density = zscore(event_density),
    z_facility_util = zscore(facility_utilization),
    z_free_ratio = zscore(free_ratio),
    CABI = w1 * z_event_density + w2 * z_facility_util + w3 * z_free_ratio,
    grade = assign_grade(CABI,
                         cfg$grade_thresholds$good,
                         cfg$grade_thresholds$caution),
    cabi_rank = rank(-CABI, ties.method = "min")
  ) %>%
  arrange(cabi_rank)

write_csv(cabi_df, file.path(PROC, "cabi_results.csv"))
write_csv(cabi_df, file.path(OUT, "cabi_results.csv"))
write_rds(cabi_df, file.path(PROC, "cabi_results.rds"))

# Gini 계수
gini_metrics <- tibble(
  metric = c("행사밀도(1만명당)", "시설활용도(1만명당)", "무료공연비율"),
  gini = c(
    gini_coef(cabi_df$event_density),
    gini_coef(cabi_df$facility_utilization),
    gini_coef(cabi_df$free_ratio)
  )
)
write_csv(gini_metrics, file.path(OUT, "gini_coefficients.csv"))

# 수도권 vs 비수도권 비교
capital_compare <- cabi_df %>%
  group_by(is_capital_region) %>%
  summarise(
    n = n(),
    mean_CABI = mean(CABI, na.rm = TRUE),
    mean_event_density = mean(event_density, na.rm = TRUE),
    mean_facility_util = mean(facility_utilization, na.rm = TRUE),
    mean_free_ratio = mean(free_ratio, na.rm = TRUE),
    .groups = "drop"
  ) %>%
  mutate(region = ifelse(is_capital_region, "수도권", "비수도권"))

write_csv(capital_compare, file.path(OUT, "capital_region_comparison.csv"))

# 통계 검정 (Wilcoxon) — 표본 부족 시 NA 반환
safe_wilcox <- function(x, y, alternative = "greater") {
  x <- x[!is.na(x)]
  y <- y[!is.na(y)]
  if (length(x) < 1 || length(y) < 1) {
    return(list(statistic = NA_real_, p.value = NA_real_))
  }
  wilcox.test(x, y, alternative = alternative)
}

cap_cabi <- cabi_df$CABI[cabi_df$is_capital_region]
noncap_cabi <- cabi_df$CABI[!cabi_df$is_capital_region]
wt_cabi <- safe_wilcox(cap_cabi, noncap_cabi)

cap_ed <- cabi_df$event_density[cabi_df$is_capital_region]
noncap_ed <- cabi_df$event_density[!cabi_df$is_capital_region]
wt_ed <- safe_wilcox(cap_ed, noncap_ed)

# 고령화율 vs CABI 상관
safe_cor <- function(x, y, method = "spearman") {
  ok <- is.finite(x) & is.finite(y)
  if (sum(ok) < 3) return(list(estimate = NA_real_, p.value = NA_real_))
  cor.test(x[ok], y[ok], method = method)
}

cor_aging <- safe_cor(cabi_df$aging_rate_65plus, cabi_df$CABI)

stat_tests <- tibble(
  test = c("Wilcoxon: CABI 수도권>비수도권", "Wilcoxon: 행사밀도 수도권>비수도권",
           "Spearman: 고령화율 vs CABI"),
  statistic = c(wt_cabi$statistic, wt_ed$statistic, cor_aging$estimate),
  p_value = c(wt_cabi$p.value, wt_ed$p.value, cor_aging$p.value)
)
write_csv(stat_tests, file.path(OUT, "statistical_tests.csv"))

# 사각지대 상위 15개 지역
blind_spot_top <- cabi_df %>%
  filter(grade == "사각") %>%
  arrange(CABI) %>%
  select(sigungu_code, sido, sigungu, CABI, event_density,
         facility_utilization, free_ratio, aging_rate_65plus, cabi_rank)

write_csv(blind_spot_top, file.path(OUT, "blind_spot_priority.csv"))

# 민감도 분석 (가중치 변경)
sensitivity <- map_dfr(
  list(
    c(0.5, 0.3, 0.2),
    c(0.3, 0.5, 0.2),
    c(0.33, 0.33, 0.34)
  ),
  function(w) {
    cabi_alt <- w[1] * cabi_df$z_event_density +
      w[2] * cabi_df$z_facility_util +
      w[3] * cabi_df$z_free_ratio
    bottom5 <- cabi_df$sigungu[order(cabi_alt)][1:5]
    tibble(
      w1 = w[1], w2 = w[2], w3 = w[3],
      bottom5_regions = paste(bottom5, collapse = "; ")
    )
  }
)
write_csv(sensitivity, file.path(OUT, "sensitivity_analysis.csv"))

cat(sprintf("  CABI 산출: %d개 시군구\n", nrow(cabi_df)))
cat(sprintf("  Gini(행사밀도): %.3f\n", gini_metrics$gini[1]))
cat(sprintf("  수도권 CABI 평균: %.3f / 비수도권: %.3f\n",
            capital_compare$mean_CABI[capital_compare$is_capital_region],
            capital_compare$mean_CABI[!capital_compare$is_capital_region]))
cat("  저장: output/tables/\n")
