# The marker of a test the check cannot run

The check runs on GitHub's machine. It leaves a marked test out and prints how many it left out,
with each reason. Run by hand, every test runs. Mark only a test that needs something that machine
lacks: a GPU, a licensed program, another operating system or an outside service. Test the rest of
the code without it.

Tell the person each test you mark, since GitHub's run does not test it. Where the program the
project's kind needs is missing and you ran nothing, tell them too that the test has not run on this
computer.

## Python

pytest has the marker already when the check runs it. Nothing is added but the mark:

```python
@pytest.mark.needs("a Metashape license")
def test_the_reconstruction_keeps_every_photo(): ...
```

So that `pytest` run by hand knows the name too, add this to `pyproject.toml`:

```toml
[tool.pytest.ini_options]
markers = ["needs(reason): a test the check leaves out"]
```

## R package, R analysis and Shiny app

Add this file as `tests/testthat/helper-needs.R` when the first test needs it. testthat loads each
file there whose name starts with `helper`:

```r
#' Mark a test the check cannot run: call needs("what it needs") on the first
#' line of a test_that() block.
needs <- function(reason) {
  one_string <- !missing(reason) && is.character(reason) && length(reason) == 1L
  if (!one_string || is.na(reason) || !nzchar(trimws(reason))) {
    stop("needs() requires a reason, such as needs(\"a GPU\")", call. = FALSE)
  }
  # The check sets this variable; the skip message is what it counts.
  if (identical(Sys.getenv("STANDARDS_NO_NEEDS"), "true")) {
    testthat::skip(paste0("needs: ", reason))
  }
  invisible(NULL)
}
```

A test then starts with it:

```r
test_that("the download matches the published table", {
  needs("access to the data server")
  expect_identical(nrow(download_table()), 12L)
})
```

In an R test, a `skip()` whose message does not begin `needs:` fails the R tests step, even with the
reason that the rule `silenced-check` asks for.

## Web or mobile app

Add this file as `tests/needs.ts` when the first test needs it:

```ts
/** The needs marker: a test the check cannot run says what it needs. */
import { it } from "vitest";

type TestBody = () => void | Promise<void>;

/**
 * Return a function that registers a test under the name and the reason.
 * The test is left out when STANDARDS_NO_NEEDS is true.
 */
export function needs(reason: string) {
  if (reason.trim() === "") {
    throw new Error("needs() requires a reason");
  }
  const leftOut = process.env.STANDARDS_NO_NEEDS === "true";
  return (name: string, body: TestBody) =>
    it.skipIf(leftOut)(`${name} [needs ${reason}]`, body); // the needs() reason, printed by the reporter
}
```

A test then names what it needs:

```ts
needs("the weather service")("reads today's forecast", async () => {
  expect(await forecastFor("plot 4")).toHaveProperty("rain_mm");
});
```
