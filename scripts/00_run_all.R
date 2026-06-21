# 00_run_all.R — 전체 분석 파이프라인 실행
# 사용법: Rscript scripts/00_run_all.R

cat("========================================\n")
cat(" 지역 문화접근성 사각지대 지수 (CABI)\n")
cat(" 전체 파이프라인 실행\n")
cat("========================================\n\n")

args <- commandArgs(trailingOnly = FALSE)
f <- sub("--file=", "", args[grep("--file=", args)])
SCRIPT_DIR <- if (length(f)) dirname(normalizePath(f[1])) else "scripts"

scripts <- c(
  "02_clean_events.R",
  "03_merge_population.R",
  "04_calc_cabi.R",
  "05_visualize.R"
)

for (s in scripts) {
  cat("\n--- Running", s, "---\n")
  source(file.path(SCRIPT_DIR, s), local = new.env())
}

cat("\n========================================\n")
cat(" ✓ 분석 완료\n")
cat("   - data/processed/cabi_results.csv\n")
cat("   - output/tables/\n")
cat("   - output/figures/\n")
cat("========================================\n")
