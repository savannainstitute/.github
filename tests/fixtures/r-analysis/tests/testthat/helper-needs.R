#' Mark a test the check cannot run with needs("why") at its first line.
needs <- function(reason) {
  one_string <- !missing(reason) && is.character(reason) && length(reason) == 1L
  if (!one_string || is.na(reason) || !nzchar(trimws(reason))) {
    stop("needs() requires a reason, such as needs(\"a GPU\")", call. = FALSE)
  }
  # The check sets this variable; the skip message is what it counts.
  if (identical(Sys.getenv("STANDARDS_NO_NEEDS"), "true")) {
    testthat::skip(paste0("needs: ", reason))
  }
  invisible(NULL)
}
