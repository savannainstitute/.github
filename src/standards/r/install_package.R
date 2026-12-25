#' Install what a package's DESCRIPTION declares, pkgload and one roxygen2.

arguments <- commandArgs(trailingOnly = TRUE)
if (length(arguments) != 4L || !dir.exists(arguments[[1L]])) {
  stop(
    "usage: Rscript install_package.R <repo_dir> <library> <repository> ",
    "<roxygen2 version>",
    call. = FALSE
  )
}
library_dir <- arguments[[2L]]
options(repos = c(CRAN = arguments[[3L]]))

# TRUE adds the packages under Suggests, which the tests use.
pak::pkg_install(
  paste0("deps::", arguments[[1L]]),
  lib = library_dir,
  ask = FALSE,
  dependencies = TRUE
)
pak::pkg_install(
  c("any::pkgload", paste0("roxygen2@", arguments[[4L]])),
  lib = library_dir,
  ask = FALSE
)
