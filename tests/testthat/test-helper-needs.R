source(
  test_path(
    "..",
    "fixtures",
    "r-analysis",
    "tests",
    "testthat",
    "helper-needs.R"
  ),
  local = TRUE
)

test_that("needs() refuses a missing or blank reason", {
  expect_error(needs(), "requires a reason")
  expect_error(needs("  "), "requires a reason")
})

test_that("a marked test runs when the check's variable is not true", {
  withr::local_envvar(STANDARDS_NO_NEEDS = "false")
  # A skip let through would leave this test out and fail nothing.
  ran <- tryCatch(
    {
      needs("a GPU")
      TRUE
    },
    skip = function(condition) FALSE
  )
  expect_true(ran)
})
