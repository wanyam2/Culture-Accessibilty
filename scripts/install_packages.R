# CABI 프로젝트 필수 R 패키지 설치
# 사용법: Rscript scripts/install_packages.R

required <- c(
  "tidyverse", "readr", "dplyr", "tidyr", "stringr",
  "ggplot2", "sf", "ggrepel", "scales",
  "ineq",      # Gini 계수
  "broom",     # 통계 결과 정리
  "yaml", "here"
)

install_if_missing <- function(pkg) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
  message("Installing: ", pkg)
  install.packages(pkg, repos = "https://cran.rstudio.com/")
  }
}

invisible(lapply(required, install_if_missing))
message("All packages installed.")
