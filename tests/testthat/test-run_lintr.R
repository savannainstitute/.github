run_lintr_on <- function(files) {
  repo <- withr::local_tempdir(.local_envir = parent.frame())
  for (name in names(files)) {
    path <- file.path(repo, name)
    dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
    writeLines(files[[name]], path)
  }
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
    file.path("templates", "analysis", "renv", "activate.R")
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

in_r <- function(name) file.path("R", name)

# The source of a function of one argument, `values`.
define <- function(name, body) {
  paste0(name, " <- function(values) {\n  ", body, "\n}")
}

# The quoted name of each lint line; as.vector() drops system2()'s status.
reported <- function(output) {
  as.vector(sub("^.* (for|variable) '([^']+)'.*$", "\\2", output))
}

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

test_that("an operator that another file of the R folder defines is known", {
  files <- list(
    "`%+%` <- function(left, right) {\n  paste0(left, right)\n}",
    define("greet", 'values %+% "!"')
  )
  names(files) <- c(in_r("operators.R"), in_r("greet.R"))
  expect_no_lint(run_lintr_on(files))
})

test_that("a name assigned with a right arrow is not declared", {
  files <- list("5 -> plot_radius", define("plot_area", "plot_radius^2"))
  names(files) <- c(in_r("settings.R"), in_r("plot_area.R"))
  result <- run_lintr_on(files)
  expect_identical(result$status, 1L)
  expect_identical(
    reported(result$output),
    c(
      "plot_radius",
      "R/settings.R:1: Use <- for assignment, not ->. [assignment_linter]",
      "2 lint(s)"
    )
  )
})
