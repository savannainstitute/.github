# R analysis

Scripts that answer one question, from input tables to figures and result tables. The packages and
their versions are held by renv.

## Contents

- What the computer needs
- Layout
- renv
- `run.R`
- The tests
- Code the check accepts
- Run it

## What the computer needs

R, installed with rig, as [R on the computer](../r-on-the-computer.md) says. Ask the person before
you install it.

## Layout

- `run.R`: runs the scripts in order. It is the one way the analysis is run.
- `scripts/`: one numbered file per step, such as `scripts/01_plot_means.R`. A script reads files,
  calls the functions and writes files.
- `R/`: functions alone, one file per topic. Loading a file there does no work.
- `tests/testthat/`: one test file per file in `R/`, so `R/plot_means.R` has
  `tests/testthat/test-plot_means.R`.
- `tests/testthat.R`: starts the tests.
- `data/README.md`: where each input comes from and how to fetch it.
- `renv.lock`, `.Rprofile` and `renv/`: written by renv.

The first commit holds the README, the license, `.gitignore`, `.gitattributes`, `data/README.md`,
`.Rprofile`, `renv/` and `renv.lock`. `run.R`, `scripts/`, `R/` and `tests/` come with the first
step, in the first change.

Under `data`, the inputs go in a folder named `raw`, and no script changes one. What the scripts
compute goes in a folder named `derived`, and figures in an output folder. Both can be made again,
so add them to `.gitignore`, with the line `.Rapp.history`.

## renv

Set it up once from the project's folder, before the first commit. The first line installs renv, the
second makes `.Rprofile` and `renv/`, the third installs the packages the code uses, and the fourth
writes `renv.lock`:

```text
Rscript -e "install.packages('renv', repos = 'https://packagemanager.posit.co/cran/latest')"
Rscript -e "renv::init(bare = TRUE)"
Rscript -e "renv::install('testthat', prompt = FALSE)"
Rscript -e "renv::snapshot(prompt = FALSE)"
```

Run the fourth line again once the code and the tests are written, since it records every package
they use in `renv.lock`, and after a package is added or updated. Commit `renv.lock` with the code
that needs it. On another computer `Rscript -e "renv::restore(prompt = FALSE)"` installs what the
file lists.

A package address in `renv.lock` ends in `latest` or is `https://cloud.r-project.org`. After each
snapshot, look for one that holds a date, which serves old builds: put `latest` in place of the date
in `renv.lock` before you commit it.

## `run.R`

```r
#' Runs the whole analysis, one script after another in the order listed.
#' Run it from the repository folder: Rscript run.R

source(file.path("scripts", "01_plot_means.R"))
```

A script loads the functions it uses with `source(file.path("R", "plot_means.R"))`, builds each path
with `file.path()`, and stops with a message when an input is missing.

## The tests

`tests/testthat.R`:

```r
library(testthat)

test_dir(file.path("tests", "testthat"))
```

`tests/testthat/setup.R`, since an analysis has no `DESCRIPTION` file to say which edition of
testthat it uses:

```r
# With no DESCRIPTION file, the testthat edition is set here for every test.
local_edition(3, .env = teardown_env())
```

`tests/testthat/helper-functions.R`, which loads the functions:

```r
# Tests run from this folder, so the functions are two folders up, in R/. The
# check's coverage run loads them first and says so in this variable.
if (!nzchar(Sys.getenv("STANDARDS_CODE_LOADED"))) {
  for (path in list.files(test_path("..", "..", "R"), full.names = TRUE)) {
    source(path, local = TRUE)
  }
}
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

```text
Rscript tests/testthat.R
Rscript run.R
```

The check runs the tests of the functions, on the version of R that `renv.lock` names, and does not
run the analysis.
