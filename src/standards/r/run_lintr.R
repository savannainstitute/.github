#' Lint by the central list alone; with no DESCRIPTION, R/'s names span files.

arguments <- commandArgs(trailingOnly = TRUE)
if (length(arguments) != 1L || !dir.exists(arguments[[1L]])) {
  stop("usage: Rscript run_lintr.R <repo_dir>", call. = FALSE)
}
repo_dir <- normalizePath(arguments[[1L]])

# Packages installed for the check alone are found after the repository's own.
tools_library <- Sys.getenv("STANDARDS_R_LIB")
if (nzchar(tools_library)) {
  .libPaths(c(.libPaths(), tools_library))
}

file_argument <- grep("^--file=", commandArgs(), value = TRUE)
script_dir <- dirname(sub("^--file=", "", file_argument))
source(file.path(script_dir, "lintr_settings.R"))

is_package <- file.exists(file.path(repo_dir, "DESCRIPTION"))
lint_repo <- if (is_package) lintr::lint_package else lintr::lint_dir
default_exclusions <- if (is_package) {
  list(file.path("R", "RcppExports.R"))
} else {
  list("renv", "packrat")
}

# renv writes activate.R and rewrites it on update; skipped wherever it sits.
renv_scripts <- list.files(
  repo_dir,
  pattern = "^activate[.]R$",
  recursive = TRUE
)
renv_scripts <- renv_scripts[basename(dirname(renv_scripts)) == "renv"]

# With no package, lintr accepts the names declared for the global environment.
if (!is_package) {
  local({
    # The names a file assigns at its top level with `<-`, without running it.
    assigned_names <- function(path) {
      lines <- readLines(path, encoding = "UTF-8", warn = FALSE)
      # A file not in UTF-8, or one that does not parse, declares nothing here.
      if (!all(validUTF8(lines))) {
        return(character())
      }
      parsed <- tryCatch(
        # The pattern is a byte order mark, which parse() refuses.
        parse(text = sub("^\ufeff", "", lines), keep.source = TRUE),
        error = function(condition) expression()
      )
      tokens <- utils::getParseData(parsed, includeText = TRUE)
      # parse() writes `value -> name` with `<-`, so the tokens tell them apart.
      arrows <- tokens$token == "LEFT_ASSIGN" & tokens$text == "<-"
      top <- tokens$id[tokens$parent == 0L]
      assignments <- tokens$text[
        tokens$id %in% intersect(top, tokens$parent[arrows])
      ]
      targets <- lapply(assignments, function(text) str2lang(text)[[2L]])
      # One name at a time: of a list, as.character() keeps the backticks.
      vapply(Filter(is.name, targets), as.character, character(1L))
    }
    files <- list.files(
      file.path(repo_dir, "R"),
      pattern = "[.][Rr]$",
      full.names = TRUE
    )
    declared <- unlist(lapply(files[!dir.exists(files)], assigned_names))
    # unlist() of nothing is NULL, which globalVariables() refuses.
    invisible(utils::globalVariables(
      as.character(declared),
      package = globalenv()
    ))
  })
}

lints <- lint_repo(
  repo_dir,
  linters = central_linters,
  parse_settings = FALSE,
  exclusions = c(default_exclusions, as.list(renv_scripts))
)

for (lint in lints) {
  cat(lint$filename, ":", lint$line_number, ": ", sep = "")
  cat(lint$message, " [", lint$linter, "]\n", sep = "")
}
cat(length(lints), "lint(s)\n")
if (length(lints) > 0L) {
  quit(status = 1L)
}
