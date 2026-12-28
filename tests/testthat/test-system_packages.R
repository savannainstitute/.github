# A renv that prints what it is asked, and names two system packages twice.
planted_renv <- function(folder) {
  source <- file.path(folder, "renv")
  dir.create(file.path(source, "R"), recursive = TRUE)
  writeLines(
    c("Package: renv", "Version: 9999.0.0"),
    file.path(source, "DESCRIPTION")
  )
  writeLines("export(lockfile_read, sysreqs)", file.path(source, "NAMESPACE"))
  writeLines(
    c(
      "lockfile_read <- function(file) {",
      "  list(Packages = if (!any(grepl(\"curl\", readLines(file)))) {",
      "    list()",
      "  } else {",
      "    list(curl = list(), ragg = list())",
      "  })",
      "}",
      "sysreqs <- function(packages = NULL, ..., check, report, project) {",
      "  cat(\"packages\", deparse(packages), \"\\n\")",
      "  cat(\"project\", basename(project), check, report, \"\\n\")",
      "  lapply(packages, function(package) {",
      "    list(packages = list(\"make\", paste0(\"lib\", package)))",
      "  })",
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

asked <- function(lock_line) {
  folder <- withr::local_tempdir()
  library <- planted_renv(folder)
  checkout <- file.path(folder, "checked-out")
  dir.create(checkout)
  writeLines(lock_line, file.path(checkout, "renv.lock"))
  script <- testthat::test_path(
    "..",
    "..",
    "src",
    "standards",
    "r",
    "system_packages.R"
  )
  found <- file.path(folder, "names.txt")
  given <- c(normalizePath(script), library, checkout, found)
  withr::local_dir(folder)
  output <- system2(
    file.path(R.home("bin"), "Rscript"),
    shQuote(given),
    stdout = TRUE,
    stderr = TRUE
  )
  said <- grep("^(packages|project) ", trimws(output), value = TRUE)
  list(output = said, names = readLines(found))
}

test_that("renv is asked for the lock file's packages, and each name is kept", {
  answer <- asked("curl")
  expect_identical(
    answer$output,
    c("packages c(\"curl\", \"ragg\")", "project checked-out FALSE FALSE")
  )
  expect_identical(answer$names, c("make", "libcurl", "libragg"))
})

# Given NULL, renv would read the project's source files.
test_that("a lock file with no package asks for no package, not for NULL", {
  answer <- asked("none")
  expect_identical(answer$output[[1L]], "packages character(0)")
  expect_identical(answer$names, character(0))
})
