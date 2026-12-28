#' Restore renv.lock in the working directory, from the repositories if given.

arguments <- commandArgs(trailingOnly = TRUE)
if (length(arguments) %% 2L != 1L || !dir.exists(arguments[[1L]])) {
  stop(
    "usage: Rscript restore_lock.R <library with renv> [<name> <address>]...",
    call. = FALSE
  )
}
given <- arguments[-1L]

# A repository whose .Rprofile starts renv has it loaded by now.
if (!"renv" %in% loadedNamespaces()) {
  loadNamespace("renv", lib.loc = arguments[[1L]])
  renv::activate()
}
if (length(given) == 0L) {
  renv::restore(prompt = FALSE)
} else {
  # The arguments come in turns: a name, then its address.
  repos <- stats::setNames(given[c(FALSE, TRUE)], given[c(TRUE, FALSE)])
  renv::restore(repos = repos, prompt = FALSE)
}
