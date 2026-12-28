#' Write the names of the system packages that renv.lock's packages need.

arguments <- commandArgs(trailingOnly = TRUE)
if (length(arguments) != 3L || !all(dir.exists(arguments[1:2]))) {
  stop(
    "usage: Rscript system_packages.R <library with renv> <repo_dir> <file>",
    call. = FALSE
  )
}
invisible(loadNamespace("renv", lib.loc = arguments[[1L]]))
repo_dir <- arguments[[2L]]
lock <- renv::lockfile_read(file.path(repo_dir, "renv.lock"))
# Given NULL in place of no name, renv would read the project's source files.
found <- renv::sysreqs(
  as.character(names(lock$Packages)),
  check = FALSE,
  report = FALSE,
  # renv reads each package's version from this folder's renv.lock.
  project = repo_dir
)
needed <- unlist(lapply(found, `[[`, "packages"), use.names = FALSE)
writeLines(as.character(unique(needed)), arguments[[3L]])
