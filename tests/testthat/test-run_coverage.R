test_that("with no package, a test cannot see the script's names", {
  repo <- withr::local_tempdir()
  root <- normalizePath(repo, winslash = "/")
  seen <- file.path(root, "seen.txt")
  out <- file.path(root, "coverage", "r.xml")
  dir.create(file.path(repo, "R"))
  writeLines(
    "add <- function(a, b) {\n  a + b\n}",
    file.path(repo, "R", "add.R")
  )
  tests <- file.path(repo, "tests", "testthat")
  dir.create(tests, recursive = TRUE)
  writeLines(
    c(
      "test_that('add() adds', {",
      "  found <- c(",
      "    repo_dir = exists('repo_dir'),",
      "    runner = exists('runner'),",
      "    out = exists('out'),",
      "    arguments = exists('arguments')",
      "  )",
      paste0("  writeLines(paste(names(found), found), '", seen, "')"),
      "  expect_identical(add(1, 2), 3)",
      "})"
    ),
    file.path(tests, "test-add.R")
  )
  script <- testthat::test_path(
    "..",
    "..",
    "src",
    "standards",
    "r",
    "run_coverage.R"
  )
  output <- suppressWarnings(system2(
    file.path(R.home("bin"), "Rscript"),
    c(shQuote(normalizePath(script)), shQuote(repo), shQuote(out)),
    stdout = TRUE,
    stderr = TRUE
  ))
  expect_null(attr(output, "status"), info = paste(output, collapse = "\n"))
  expect_identical(
    readLines(seen),
    c("repo_dir FALSE", "runner FALSE", "out FALSE", "arguments FALSE")
  )
  expect_true(any(grepl("add.R", readLines(out), fixed = TRUE)))
})
