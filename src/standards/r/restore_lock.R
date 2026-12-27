#' Restore the packages that renv.lock records in the working directory.

arguments <- commandArgs(trailingOnly = TRUE)
if (length(arguments) != 1L || !dir.exists(arguments[[1L]])) {
  stop("usage: Rscript restore_lock.R <library with renv>", call. = FALSE)
}

# A repository whose .Rprofile starts renv has it loaded by now.
if (!"renv" %in% loadedNamespaces()) {
  loadNamespace("renv", lib.loc = arguments[[1L]])
  renv::activate()
}
renv::restore(prompt = FALSE)
