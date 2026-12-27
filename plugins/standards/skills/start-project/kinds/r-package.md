# R package

R functions that other people install and call. The examples use the name `plotmeans`: put the
package's own name, which holds letters, digits and periods alone, in its place.

## Contents

- What the computer needs
- Layout
- `DESCRIPTION`
- `LICENSE`
- `.Rbuildignore`
- `NEWS.md`
- A function and its help page
- The tests
- Code the check accepts
- Run it
- What the README adds

## What the computer needs

R, installed with rig, as [R on the computer](../r-on-the-computer.md) says. Ask the person before
you install it.

## Layout

- `DESCRIPTION`: the name, the version, the authors and the packages it needs.
- `R/`: the code, one file per topic. The lines that start with `#'` above a function are its help
  page.
- `man/` and `NAMESPACE`: written by roxygen2 from those lines, and never edited by hand.
- `tests/testthat/`: one test file per file in `R/`, so `R/plot_means.R` has
  `tests/testthat/test-plot_means.R`.
- `tests/testthat.R`: starts the tests.
- `NEWS.md`: one entry per released version, newest first.
- `LICENSE`: two lines, as R asks for.
- `LICENSE.md`: the full MIT text, which is what the other kinds hold in `LICENSE`.
- `.Rbuildignore`: what stays out of the built package.

Longer guides go in a vignettes folder as R Markdown or Quarto sources, without the rendered files.
Data the package gives its users goes in a data folder, and the script that makes it in a folder
named data-raw.

Add `.Rapp.history` and `*.Rcheck/` to `.gitignore`.

## `DESCRIPTION`

```text
Package: plotmeans
Title: One Line Saying What the Package Does
Version: 0.1.0
Authors@R: c(
    person("First", "Last", email = "first.last@example.org",
           role = c("aut", "cre")),
    person("Savanna Institute", role = c("cph", "fnd"))
  )
Description: One paragraph saying what the package does and for whom.
License: MIT + file LICENSE
Encoding: UTF-8
Suggests:
    testthat
Config/testthat/edition: 3
```

- Ask the person whose name and address the author line carries.
- A package the code calls goes under `Imports`, and is called as `package::function()`. One that
  only the tests use goes under `Suggests`.
- roxygen2 adds a line with its own version when it first runs. Commit it: the check writes the help
  pages with that version and compares.

## `LICENSE`

```text
YEAR: 2026
COPYRIGHT HOLDER: Savanna Institute
```

Write this year.

## `.Rbuildignore`

```text
^LICENSE\.md$
^\.github$
^data-raw$
^docs$
```

## `NEWS.md`

```md
# plotmeans 0.1.0

- First version, with one function: `plot_means()`.
```

## A function and its help page

```r
#' Mean of a measurement for each plot
#'
#' @param measurements A data frame with one row per measurement.
#' @param value Name of the numeric column to average.
#' @param plot Name of the column that says which plot each row belongs to.
#' @return A data frame with one row per plot: `plot`, `n` and `mean`.
#' @export
```

`@export` makes it a function that users call. Leave it out for one the package keeps to itself.

## The tests

`tests/testthat.R`:

```r
library(testthat)

test_check("plotmeans")
```

A small table that several tests use is built by a function in a file whose name starts with
`helper-`, with the reason for each value beside it.

## Code the check accepts

- Lines are at most 80 characters. The check asks for its own formatting of the code, which the
  patch of a failed run gives.
- Names are `snake_case`, and `<-` assigns.
- A path is built with `file.path()` and is never absolute.
- A test uses `expect_identical()`, or `expect_equal()` with a `tolerance` for a computed decimal.
  It writes the actual value first.
- A function stops on a missing value it cannot accept: `anyNA()` says whether there is one.
- A line that leaves rows out, such as one with `na.omit()`, has a comment on it with the count or
  the reason. The rule `silent-row-drop` warns where it has none. By the organization's convention,
  `na.rm = TRUE` has the same comment.
- `tryCatch()` does not return nothing for an error: the rule `swallowed-error` warns where it does.

## Run it

Install roxygen2 and testthat once:

```text
Rscript -e "install.packages(c('roxygen2', 'testthat'), repos = 'https://packagemanager.posit.co/cran/latest')"
```

The first line writes the help pages, and the second runs the tests:

```text
Rscript -e "roxygen2::roxygenise()"
Rscript -e "testthat::test_local()"
```

Run the first again after a change to a function's arguments or its `#'` lines. The check runs on
the current release of R.

## What the README adds

How to install the package, with the repository's name:

```text
install.packages("pak")
pak::pak("savannainstitute/REPOSITORY")
library(plotmeans)
```
