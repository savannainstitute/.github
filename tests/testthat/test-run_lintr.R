# Write each file's lines under the folder.
plant <- function(folder, given) {
  for (name in names(given)) {
    path <- file.path(folder, name)
    dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
    writeLines(given[[name]], path)
  }
}

run_lintr_on <- function(files, untracked = list()) {
  repo <- withr::local_tempdir(.local_envir = parent.frame())
  plant(repo, files)
  system2("git", c("-C", shQuote(repo), "init", "--quiet"))
  # Git's word on line endings is no part of a test's output.
  add <- c("-c", "core.safecrlf=false", "add", "--all")
  system2("git", c("-C", shQuote(repo), add))
  plant(repo, untracked)
  script <- testthat::test_path(
    "..",
    "..",
    "src",
    "standards",
    "r",
    "run_lintr.R"
  )
  output <- suppressWarnings(system2(
    file.path(R.home("bin"), "Rscript"),
    c(shQuote(normalizePath(script)), shQuote(repo)),
    stdout = TRUE,
    stderr = TRUE
  ))
  status <- attr(output, "status")
  list(status = if (is.null(status)) 0L else status, output = output)
}

# A line as renv writes it: trailing whitespace and over 80 columns.
renv_line <- paste0("  x <- '", strrep("a", 80), "'   ")
clean_function <- "add <- function(a, b) {\n  a + b\n}"

test_that("renv's activation script is skipped at any depth", {
  files <- list(clean_function, renv_line, renv_line)
  names(files) <- c(
    file.path("R", "clean.R"),
    file.path("renv", "activate.R"),
    file.path("projects", "analysis", "renv", "activate.R")
  )
  result <- run_lintr_on(files)
  expect_identical(result$status, 0L)
  expect_true(any(grepl("0 lint(s)", result$output, fixed = TRUE)))
})

test_that("a lint in an ordinary file still fails the run", {
  files <- list(renv_line)
  names(files) <- file.path("R", "messy.R")
  result <- run_lintr_on(files)
  expect_identical(result$status, 1L)
  expect_true(any(grepl(
    "line_length_linter",
    result$output,
    fixed = TRUE
  )))
})

# The path of a file in the R folder of a fixture repository.
in_r <- function(name) file.path("R", name)

# The source of a function of one argument, `values`.
define <- function(name, body) {
  paste0(name, " <- function(values) {\n  ", body, "\n}")
}

# The quoted name of each lint line; as.vector() drops system2()'s status.
reported <- function(output) {
  as.vector(sub("^.* (for|variable) '([^']+)'.*$", "\\2", output))
}

# A run that reports no lint, prints nothing else and ends with status 0.
expect_no_lint <- function(result) {
  testthat::expect_identical(result$output, "0 lint(s)")
  testthat::expect_identical(result$status, 0L)
}

test_that("a function of the R folder may call functions of its other files", {
  files <- list(
    define("tallest", "widest(shortest(values))"),
    paste0(
      "widest <- \\(\n  values\n) {\n  max(values)\n}\n\n",
      define("shortest", "min(values)")
    )
  )
  names(files) <- c(in_r("tallest.R"), in_r("helpers.r"))
  expect_no_lint(run_lintr_on(files))
})

test_that("a function of the R folder may be passed as a value across files", {
  files <- list(
    define("plot_mean", "mean(values)"),
    define("all_means", "lapply(values, plot_mean)")
  )
  names(files) <- c(in_r("plot_mean.R"), in_r("all_means.R"))
  expect_no_lint(run_lintr_on(files))
})

test_that("a function that no file defines is still reported by its name", {
  files <- list(
    define("plot_mean", "mean(values)"),
    define("summarize_plots", "plot_mean(no_such_function(values))")
  )
  names(files) <- c(in_r("plot_mean.R"), in_r("summarize_plots.R"))
  result <- run_lintr_on(files)
  expect_identical(result$status, 1L)
  expect_identical(
    reported(result$output),
    c("no_such_function", "1 lint(s)")
  )
})

test_that("a constant and a function made by a call count across files", {
  files <- list(
    paste0(
      "plot_radius <- 5\n\n",
      "rounded <- Vectorize(function(values, digits) {\n",
      "  round(values, digits)\n})"
    ),
    "plot_area <- function() {\n  rounded(pi * plot_radius^2, 1L)\n}"
  )
  names(files) <- c(in_r("settings.R"), in_r("plot_area.R"))
  expect_no_lint(run_lintr_on(files))
})

test_that("a package that is not installed is reported across files", {
  files <- list(
    "Package: standardsfixture\nVersion: 0.1.0",
    define("plot_mean", "mean(values)"),
    define("all_means", "plot_mean(values)")
  )
  names(files) <- c("DESCRIPTION", in_r("plot_mean.R"), in_r("all_means.R"))
  result <- run_lintr_on(files)
  expect_identical(result$status, 1L)
  expect_identical(reported(result$output), c("plot_mean", "1 lint(s)"))
})

test_that("a subfolder, an if and a file at the top declare no name", {
  files <- list(
    define("nested_mean", "mean(values)"),
    paste0(
      "if (interactive()) {\n",
      "  guarded_mean <- function(values) {\n    mean(values)\n  }\n}"
    ),
    define("top_mean", "mean(values)"),
    define(
      "all_means",
      "c(nested_mean(values), guarded_mean(values), top_mean(values))"
    )
  )
  names(files) <- c(
    file.path("R", "sub", "nested_mean.R"),
    in_r("guarded_mean.R"),
    "top_mean.R",
    in_r("all_means.R")
  )
  result <- run_lintr_on(files)
  expect_identical(result$status, 1L)
  expect_identical(
    reported(result$output),
    c("nested_mean", "guarded_mean", "top_mean", "3 lint(s)")
  )
})

test_that("no file of the R folder is run", {
  files <- list('stop("the lint runs no file")')
  names(files) <- in_r("stops.R")
  expect_no_lint(run_lintr_on(files))
})

test_that("a file that does not parse leaves the other files' names", {
  files <- list(
    "broken <- function(values) {",
    define("is_even", "values == 0L || is_odd(values - 1L)"),
    define("is_odd", "values != 0L && is_even(values - 1L)")
  )
  names(files) <- c(in_r("broken.R"), in_r("is_even.R"), in_r("is_odd.R"))
  result <- run_lintr_on(files)
  expect_identical(result$status, 1L)
  expect_identical(
    as.vector(sub(":.*$", "", result$output)),
    c(in_r("broken.R"), "1 lint(s)")
  )
})

test_that("a file git does not track is not linted and declares no name", {
  files <- list(define("all_means", "plot_mean(values)"))
  names(files) <- in_r("all_means.R")
  untracked <- list(
    paste0(define("plot_mean", "mean(values)"), "\n", renv_line),
    renv_line
  )
  names(untracked) <- c(in_r("mine.R"), file.path("scratch", "mine.R"))
  result <- run_lintr_on(files, untracked)
  expect_identical(result$status, 1L)
  expect_identical(reported(result$output), c("plot_mean", "1 lint(s)"))
})

test_that("a repository with no R folder is linted as it is", {
  files <- list("values <- c(1, 2, 3)\nprint(mean(values))")
  names(files) <- "analysis.R"
  expect_no_lint(run_lintr_on(files))
})

test_that("a file that starts with a byte order mark declares its names", {
  files <- list(
    paste0("\ufeff", define("plot_mean", "mean(values)")),
    define("all_means", "plot_mean(values)")
  )
  names(files) <- c(in_r("plot_mean.R"), in_r("all_means.R"))
  expect_no_lint(run_lintr_on(files))
})

test_that("every form of a top-level assignment is known in another file", {
  files <- list(
    paste0(
      "equals_sign = 1\n",
      "2 -> right_arrow\n",
      "super_left <<- 3\n",
      "4 ->> super_right\n",
      '"quoted_name" <- 5\n',
      "`%+%` <- function(left, right) {\n  paste0(left, right)\n}\n",
      "outer_name <- inner_name <- 6"
    ),
    paste0(
      "use_forms <- function() {\n",
      "  c(equals_sign, right_arrow, super_left, super_right) %+%\n",
      "    c(quoted_name, outer_name, inner_name)\n}"
    )
  )
  names(files) <- c(in_r("forms.R"), in_r("uses.R"))
  result <- run_lintr_on(files)
  expect_identical(result$status, 1L)
  expect_identical(
    as.vector(sub(": .* \\[", ": [", result$output)),
    c(paste0(in_r("forms.R"), ":", 1:4, ": [assignment_linter]"), "4 lint(s)")
  )
})

test_that("with no name to declare, the script makes no list of its own", {
  # lintr would know `.__global__` if the script had made it.
  files <- list("read_list <- function() {\n  .__global__\n}")
  names(files) <- "reader.R"
  without_folder <- run_lintr_on(files)
  files[[in_r("prints.R")]] <- "print(pi)"
  without_name <- run_lintr_on(files)
  expected <- c(".__global__", "1 lint(s)")
  expect_identical(reported(without_folder$output), expected)
  expect_identical(reported(without_name$output), expected)
})

# Names run_lintr.R works with, none of which a linted repository may borrow.
script_names <- c(
  "arguments",
  "repo_dir",
  "tools_library",
  "file_argument",
  "script_dir",
  "central_linters",
  "is_package",
  "lint_repo",
  "default_exclusions",
  "renv_scripts",
  "git_arguments",
  "untracked"
)

# `lints` is the control: the script assigns it only after it has linted.
reads <- function(name) paste0("c(", name, ", lints)")

for (name in script_names) {
  test_that(paste("with no package, an undefined", name, "is reported"), {
    files <- list(define("read_names", reads(name)))
    names(files) <- in_r("read_names.R")
    result <- run_lintr_on(files)
    expect_identical(result$status, 1L)
    expect_identical(reported(result$output), c(name, "lints", "2 lint(s)"))
  })
}

# The files of a package whose R folder holds the given files.
as_package <- function(r_files) {
  description <- "Package: standardsinstalled\nVersion: 0.1.0"
  c(list(DESCRIPTION = description, NAMESPACE = ""), r_files)
}

# Install the package until envir ends; return an R_LIBS that holds it.
local_installed <- function(files, envir = parent.frame()) {
  source <- withr::local_tempdir(.local_envir = envir)
  library <- withr::local_tempdir(.local_envir = envir)
  plant(source, files)
  utils::install.packages(
    source,
    lib = library,
    repos = NULL,
    type = "source",
    quiet = TRUE
  )
  stopifnot(dir.exists(file.path(library, "standardsinstalled")))
  paste(c(library, Sys.getenv("R_LIBS")), collapse = .Platform$path.sep)
}

provides <- list(define("provided", "values"))
names(provides) <- in_r("provides.R")
provider <- as_package(provides)
with_provider <- local_installed(provider, testthat::teardown_env())

for (name in script_names) {
  test_that(paste("in an installed package,", name, "is reported"), {
    withr::local_envvar(R_LIBS = with_provider)
    # A lintr that did not find the package would report provided() too.
    body <- paste0("provided(", reads(name), ")")
    files <- provider
    files[[in_r("read_names.R")]] <- define("read_names", body)
    result <- run_lintr_on(files)
    expect_identical(result$status, 1L)
    expect_identical(reported(result$output), c(name, "lints", "2 lint(s)"))
  })
}

assigns <- list(
  "repo_dir <- \"plots\"",
  define("read_name", "c(repo_dir, values)")
)
names(assigns) <- c(in_r("settings.R"), in_r("read_name.R"))

test_that("with no package, a name another file of R assigns passes", {
  expect_no_lint(run_lintr_on(assigns))
})

test_that("in an installed package, a name another file assigns passes", {
  files <- as_package(assigns)
  withr::local_envvar(R_LIBS = local_installed(files))
  expect_no_lint(run_lintr_on(files))
})

test_that("the check's R scripts, planted where they sit, give no lint", {
  folder <- testthat::test_path("..", "..", "src", "standards", "r")
  paths <- list.files(folder, pattern = "[.]R$", full.names = TRUE)
  files <- lapply(paths, readLines, encoding = "UTF-8")
  names(files) <- file.path("src", "standards", "r", basename(paths))
  expect_no_lint(run_lintr_on(files))
})
