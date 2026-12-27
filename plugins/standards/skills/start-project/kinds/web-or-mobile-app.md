# Web or mobile app

A page or an app written in TypeScript, built with Vite and tested with Vitest. An app for phones is
laid out the same way, and its framework's own files come on top.

## Contents

- What the computer needs
- Layout
- `package.json`
- `tsconfig.json`
- `index.html`
- Code the check accepts
- Run it
- Publishing

## What the computer needs

Node 24 or later. Look with `node --version`, and on Windows in `C:/Program Files/nodejs` too. Ask
the person before you install it. This installs it on Windows:

```text
winget install --id OpenJS.NodeJS.24 --exact --accept-source-agreements --accept-package-agreements
```

On macOS and Linux it comes from <https://nodejs.org>.

## Layout

- `package.json`: the packages the app needs and its commands. It is at the top of the repository,
  where the check looks for it.
- `package-lock.json`: the exact version of each package. npm writes it, and it is committed.
- `tsconfig.json`: TypeScript's settings.
- `index.html`: the page the browser opens. It loads `src/main.ts`.
- `src/`: the code. A calculation goes in a file that touches neither the page nor the network, such
  as `src/summary.ts`, so a test can call it alone. `src/main.ts` connects it to the page and
  defines no function.
- `public/`: files the page serves as they are.
- `tests/`: one test file per file in `src/`, so `src/summary.ts` has `tests/summary.test.ts`. Files
  the tests read go in a fixtures folder there, whose README says where each comes from.
- `docs/HOSTING.md`: written when the app is first published. It says which service hosts the app,
  which account of the organization owns it, its address, who can change it, and how to put the last
  version back.

Add `coverage/` and `*.tsbuildinfo` to `.gitignore`.

## `package.json`

```json
{
  "name": "tree-heights",
  "version": "0.1.0",
  "private": true,
  "description": "One sentence on what the app does",
  "license": "MIT",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "typecheck": "tsc --noEmit",
    "test": "vitest run"
  }
}
```

Then install the tools, which adds each one with its version and writes the lock file:

```text
npm install --save-dev --save-exact typescript vite vitest @types/node@24
```

A package the running app uses is installed with `npm install --save-exact NAME`, and comes under
`dependencies`.

## `tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "es2023",
    "module": "esnext",
    "lib": ["ES2023", "DOM"],
    "types": ["vite/client", "node"],
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "verbatimModuleSyntax": true,
    "noEmit": true,
    "strict": true
  },
  "include": ["src", "tests"]
}
```

## `index.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Tree heights</title>
  </head>
  <body>
    <h1>Tree heights</h1>
    <p id="summary">Reading the heights file.</p>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
```

## Code the check accepts

- The check asks for its own formatting of TypeScript, CSS and HTML, which the patch of a failed run
  gives, and nothing else in the project needs a formatter or a linter.
- No value has the type `any`, no variable is left unused, and `tsc` finds no error.
- A function that reads a file or an address throws an error when the answer failed, and one that
  reads a table throws when a value is blank.
- A test gives the code its input, such as a function that returns a fixture's text in place of
  `fetch`.
- What is in `src` or `public` is readable by everyone who opens the page.
- The check runs its own versions of TypeScript and vitest, which can differ from the ones
  `npm install` brought, so a run can report what this computer did not.

## Run it

```text
npm test
npm run typecheck
npm run dev
```

The last prints an address to open in a browser, and runs until it is stopped. On another computer
`npm ci` first installs what the lock file lists. `npm run build` writes the finished site to a
folder named dist, which is never committed.

## Publishing

The hosting service belongs to an account of the organization, never to one person. No workflow in
the repository deploys the app, and no password of the service is stored there.
