# Shiny app

An interactive page written in R. The packages and their versions are held by renv.

## Contents

- What the computer needs
- Layout
- renv
- `app.R`
- The tests
- Code the check accepts
- Run it
- Publishing

## What the computer needs

R, installed with rig, as [R on the computer](../r-on-the-computer.md) says, and Google Chrome for
the test that starts the app. Ask the person before you install either. This installs Chrome on
Windows:

```text
winget install --id Google.Chrome --exact --accept-source-agreements --accept-package-agreements
```

On macOS and Linux it comes from <https://www.google.com/chrome/>.

## Layout

- `app.R`: one line that starts the app.
- `R/`: everything else. Shiny loads every file in this folder when the app starts.
  - `R/ui.R`: a function `app_ui()` that returns the page.
  - `R/server.R`: a function `app_server(input, output, session)` that says what happens when
    someone uses it. A calculation is a function of its own, so a test can call it without a
    browser.
- `tests/testthat/`: one test file per file in `R/`, so `R/server.R` has
  `tests/testthat/test-server.R`, and `tests/testthat/test-app.R`, which starts the whole app once.
- `tests/testthat.R`: starts the tests.
- `renv.lock`, `.Rprofile` and `renv/`: written by renv.

Images and style files the page shows go in a folder named www. Data the app reads goes in a data
folder with its `README.md`.

Add `.Rapp.history` to `.gitignore`.

## renv

Set it up once from the project's folder, before the first commit. The first line installs renv, the
second makes `.Rprofile` and `renv/`, the third installs the packages the code uses, and the fourth
writes `renv.lock`:

```text
Rscript -e "install.packages('renv', repos = 'https://packagemanager.posit.co/cran/latest')"
Rscript -e "renv::init(bare = TRUE)"
Rscript -e "renv::install(c('shiny', 'shinytest2', 'testthat'), prompt = FALSE)"
Rscript -e "renv::snapshot(prompt = FALSE)"
```

Run the fourth line again once the code and the tests are written, since it records every package
they use in `renv.lock`, and after a package is added or updated. Commit `renv.lock` with the code
that needs it. On another computer `Rscript -e "renv::restore(prompt = FALSE)"` installs what the
file lists.

A package address in `renv.lock` ends in `latest` or is `https://cloud.r-project.org`. After each
snapshot, look for one that holds a date, which serves old builds: put `latest` in place of the date
in `renv.lock` before you commit it.

## `app.R`

```r
shiny::shinyApp(ui = app_ui(), server = app_server)
```

Call every package's function as `package::function()`, so no file needs `library()`.

## The tests

`tests/testthat.R`:

```r
library(testthat)

test_dir(file.path("tests", "testthat"))
```

`tests/testthat/helper-app.R`, which loads the functions:

```r
# Loads the functions in R/, two folders up, where every test can call them.
# The check's coverage run loads them first and says so in this variable.
if (!nzchar(Sys.getenv("STANDARDS_CODE_LOADED"))) {
  shiny::loadSupport(test_path("..", ".."), renv = environment())
}

# With no DESCRIPTION file, the testthat edition is set here for every test.
local_edition(3, .env = teardown_env())
```

`tests/testthat/test-server.R` tests the calculation as a plain function, and the server without a
browser:

```r
test_that("the server shows the density for the spacings typed in", {
  shiny::testServer(app_server, {
    session$setInputs(row_spacing_m = 5, tree_spacing_m = 2)
    # a tree every 5 m by 2 m takes 10 square meters, and 10000 over 10 is 1000
    expect_identical(output$density, "1,000 trees per hectare")
  })
})
```

`tests/testthat/test-ui.R` looks for each input and output in `as.character(app_ui())`.

`tests/testthat/test-app.R` starts the app in a browser with no window, so an app that does not
start cannot pass on the other tests alone. It needs Google Chrome:

```r
test_that("the app starts in a browser and shows the density", {
  app <- shinytest2::AppDriver$new(name = "start")
  app$set_inputs(row_spacing_m = 5, tree_spacing_m = 2)
  shown <- app$get_value(output = "density")
  app$stop()

  # a tree every 5 m by 2 m takes 10 square meters, and 10000 over 10 is 1000
  expect_identical(shown, "1,000 trees per hectare")
})
```

## Code the check accepts

- Lines are at most 80 characters. The check asks for its own formatting of the code, which the
  patch of a failed run gives.
- Names are `snake_case`, and `<-` assigns.
- A path is built with `file.path()` and is never absolute.
- A test uses `expect_identical()`, or `expect_equal()` with a `tolerance` for a computed decimal.
  It writes the actual value first.
- An input that is not filled in yet is waited for with `shiny::req()`. A value that cannot be right
  stops with a message.
- A password or token comes from the environment.

## Run it

```text
Rscript tests/testthat.R
Rscript -e "shiny::runApp()"
```

The second prints an address to open in a browser, and runs until it is stopped. The check runs the
tests on the version of R that `renv.lock` names.

## Publishing

The hosting service belongs to an account of the organization, never to one person. Ask the person
which service it is, and read in its documentation what it needs from the repository.
