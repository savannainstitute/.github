# A renv that only prints what the script asks of it.
planted_renv <- function(folder) {
  source <- file.path(folder, "renv")
  dir.create(file.path(source, "R"), recursive = TRUE)
  writeLines(
    c("Package: renv", "Version: 9999.0.0"),
    file.path(source, "DESCRIPTION")
  )
  writeLines("export(activate, restore)", file.path(source, "NAMESPACE"))
  writeLines(
    c(
      "activate <- function() invisible()",
      "restore <- function(repos = NULL, ...) {",
      "  given <- paste(names(repos), repos)",
      "  if (is.null(repos)) given <- \"no repos\"",
      "  cat(paste(\"given\", given), sep = \"\\n\")",
      "}"
    ),
    file.path(source, "R", "renv.R")
  )
  library <- file.path(folder, "library")
  dir.create(library)
  utils::install.packages(
    source,
    lib = library,
    repos = NULL,
    type = "source",
    quiet = TRUE
  )
  library
}

restored <- function(...) {
  folder <- withr::local_tempdir()
  library <- planted_renv(folder)
  script <- testthat::test_path(
    "..",
    "..",
    "src",
    "standards",
    "r",
    "restore_lock.R"
  )
  given <- c(normalizePath(script), library, ...)
  withr::local_dir(folder)
  output <- system2(
    file.path(R.home("bin"), "Rscript"),
    shQuote(given),
    stdout = TRUE,
    stderr = TRUE
  )
  grep("^given ", output, value = TRUE)
}

test_that("two named addresses reach the restore, each under its name", {
  expect_identical(
    restored(
      "CRAN",
      "https://packagemanager.posit.co/cran/__linux__/noble/latest",
      "own",
      "https://r.example.org/cran"
    ),
    c(
      "given CRAN https://packagemanager.posit.co/cran/__linux__/noble/latest",
      "given own https://r.example.org/cran"
    )
  )
})

test_that("with no address the restore is given no repos", {
  expect_identical(restored(), "given no repos")
})
