#' Install packages into a library of the check's own.

arguments <- commandArgs(trailingOnly = TRUE)
if (length(arguments) < 3L || !dir.exists(arguments[[1L]])) {
  stop(
    "usage: Rscript install_tools.R <library> <repository> <package>...",
    call. = FALSE
  )
}
library_dir <- arguments[[1L]]
packages <- arguments[-(1:2)]
options(repos = c(CRAN = arguments[[2L]]))
install.packages(packages, lib = library_dir)

# install.packages() only warns when a package did not install.
absent <- setdiff(packages, rownames(installed.packages(library_dir)))
if (length(absent) > 0L) {
  stop("not installed: ", toString(absent), call. = FALSE)
}
