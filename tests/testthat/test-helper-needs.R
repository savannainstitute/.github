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
