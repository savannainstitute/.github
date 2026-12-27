run_planted <- function(test_lines, files = list()) {
  repo <- withr::local_tempdir(.local_envir = parent.frame())
  tests <- file.path(repo, "tests", "testthat")
  dir.create(tests, recursive = TRUE)
  for (name in names(files)) {
    path <- file.path(repo, name)
    dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
    writeLines(files[[name]], path)
  }
  scripts <- testthat::test_path("..", "..", "src", "standards", "r")
  helpers <- testthat::test_path(
    "..",
    "fixtures",
    "r-analysis",
    "tests",
    "testthat"
  )
  file.copy(
    file.path(helpers, "helper-needs.R"),
    file.path(tests, "helper-needs.R")
  )
  writeLines(test_lines, file.path(tests, "test-planted.R"))
  script <- file.path(scripts, "run_tests.R")
  # The env argument of system2() does not reach the child on Windows.
  withr::local_envvar(STANDARDS_NO_NEEDS = "true")
  output <- suppressWarnings(system2(
    file.path(R.home("bin"), "Rscript"),
    c(shQuote(normalizePath(script)), shQuote(repo)),
    stdout = TRUE,
    stderr = TRUE
  ))
  status <- attr(output, "status")
  list(status = if (is.null(status)) 0L else status, output = output)
}

test_that("a passing test and a needs() test pass and print the reason", {
  result <- run_planted(c(
    "test_that('adds', expect_identical(1 + 1, 2))",
    "test_that('gpu', {",
    "  needs('a GPU')",
    "  expect_identical(2 * 2, 4)",
    "})"
  ))
  expect_identical(result$status, 0L)
  expect_true(any(grepl(
    "1 test(s) left out because they need: a GPU",
    result$output,
    fixed = TRUE
  )))
})

test_that("a skip without needs() fails the run", {
  result <- run_planted("test_that('later', skip('not yet'))")
  expect_identical(result$status, 1L)
  expect_true(any(grepl(
    "Skipped without needs()",
    result$output,
    fixed = TRUE
  )))
})

test_that("a failing test fails the run", {
  result <- run_planted("test_that('wrong', expect_identical(1, 2))")
  expect_identical(result$status, 1L)
  expect_true(any(grepl("Failed:", result$output, fixed = TRUE)))
})

# Names run_tests.R works with, none of which a project's test may borrow.
script_names <- c(
  "arguments",
  "repo_dir",
  "tools_library",
  "tests_dir",
  "description_file",
  "package"
)

# Plant one test a name, and expect each to fail but the project's own name.
expect_only_own_name_read <- function(files) {
  read <- c(script_names, "plot_count")
  lines <- sprintf("test_that('%s', expect_false(is.null(%s)))", read, read)
  result <- run_planted(lines, files)
  testthat::expect_identical(result$status, 1L)
  for (name in script_names) {
    absent <- paste0("object '", name, "' not found")
    found <- grepl(absent, result$output, fixed = TRUE)
    testthat::expect_true(any(found), info = name)
  }
  failed <- grep("^  test-planted", result$output, value = TRUE)
  testthat::expect_identical(
    as.vector(failed),
    paste0("  test-planted.R: ", script_names)
  )
}

test_that("with no package, a test cannot read the script's names", {
  files <- list("plot_count <- 3")
  names(files) <- file.path("tests", "testthat", "helper-plots.R")
  expect_only_own_name_read(files)
})

test_that("in a package, a test cannot read the script's names", {
  files <- list(
    "Package: standardsplots\nVersion: 0.1.0",
    "",
    "plot_count <- 3"
  )
  names(files) <- c("DESCRIPTION", "NAMESPACE", file.path("R", "plots.R"))
  expect_only_own_name_read(files)
})
