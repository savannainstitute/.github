#' Lint by one list; a lint exits 1; with no DESCRIPTION, R/'s names span files.

# local() keeps these names from lintr, which accepts a global one.
local({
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
  settings <- file.path(script_dir, "lintr_settings.R")
  central_linters <- source(settings, local = TRUE)$value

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

  # A file git does not track is no part of the repository.
  git_arguments <- c(
    "-C",
    shQuote(repo_dir),
    "-c",
    "core.quotePath=false",
    "ls-files",
    "--others",
    "--",
    shQuote("*.[Rr]*"),
    shQuote("*.[Qq]md")
  )
  untracked <- system2("git", git_arguments, stdout = TRUE)
  if (!is.null(attr(untracked, "status"))) {
    stop("git ls-files failed in ", repo_dir, call. = FALSE)
  }

  # With no package, lintr accepts names declared for the global environment.
  if (!is_package) {
    local({
      # The names one parsed expression assigns, each name of a chain included.
      assigned <- function(code) {
        # parse() writes `->` as `<-` and `->>` as `<<-`.
        assigns <- is.call(code) &&
          is.name(code[[1L]]) &&
          as.character(code[[1L]]) %in% c("<-", "=", "<<-")
        if (!assigns) {
          return(character())
        }
        target <- code[[2L]]
        name <- if (is.name(target) || is.character(target)) {
          as.character(target)
        }
        c(name, assigned(code[[3L]]))
      }
      # The names a file assigns at its top level, without running it.
      file_names <- function(path) {
        lines <- readLines(path, encoding = "UTF-8", warn = FALSE)
        # A file not in UTF-8, or that does not parse, declares nothing here.
        if (!all(validUTF8(lines))) {
          return(character())
        }
        parsed <- tryCatch(
          # The pattern is a byte order mark, which parse() refuses.
          parse(text = sub("^\ufeff", "", lines)),
          error = function(condition) expression()
        )
        unlist(lapply(parsed, assigned))
      }
      files <- list.files(
        file.path(repo_dir, "R"),
        pattern = "[.][Rr]$",
        full.names = TRUE
      )
      is_tracked <- !file.path("R", basename(files)) %in% untracked
      files <- files[is_tracked & !dir.exists(files)]
      declared <- unlist(lapply(files, file_names))
      if (length(declared) > 0L) {
        invisible(utils::globalVariables(declared, package = globalenv()))
      }
    })
  }

  lints <- lint_repo(
    repo_dir,
    linters = central_linters,
    parse_settings = FALSE,
    exclusions = c(default_exclusions, as.list(c(renv_scripts, untracked)))
  )

  for (lint in lints) {
    cat(lint$filename, ":", lint$line_number, ": ", sep = "")
    cat(lint$message, " [", lint$linter, "]\n", sep = "")
  }
  cat(length(lints), "lint(s)\n")
  if (length(lints) > 0L) {
    quit(status = 1L)
  }
})
