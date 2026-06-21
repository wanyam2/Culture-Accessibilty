# 프로젝트 루트 경로 (Rscript / source() 모두 호환)
get_project_root <- function() {
  if (requireNamespace("here", quietly = TRUE)) {
    root <- here::here()
    if (file.exists(file.path(root, "config", "config.yml"))) {
      return(root)
    }
  }
  args <- commandArgs(trailingOnly = FALSE)
  f <- sub("--file=", "", args[grep("--file=", args)])
  if (length(f)) {
    return(dirname(dirname(normalizePath(f[1]))))
  }
  normalizePath(".")
}
