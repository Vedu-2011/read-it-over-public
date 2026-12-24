# Read It Over: the website

The site for [Read It Over](../README.md). Drop in a math worksheet PDF and get the same PDF back with its math written in
as words. The PDF is read inside the browser and never uploaded: the Python engine runs there through
[Pyodide](https://pyodide.org).

| Page | What it is |
|---|---|
| `/` | New York's question 16, what the file says out loud, and what it says after the fix |
| `/fix` | Pick a PDF, hear each reading, change any words, download the fixed file |
| `/how` | How it works, the main measured numbers and what it can't do yet |

## Run it

```
npm ci
npm run dev        # http://localhost:3000
```

`npm run build` writes a plain static site to `out/`. There is no server and no key to set.

## Check it

```
npm test                              # unit tests
npm run lint
npx playwright install chromium       # once
npm run build && npm run e2e          # tests the built site in Chromium, with an accessibility scan (axe)
```

Every test opens its browser through `tests/silent-browser.mjs`, which swaps in a silent voice, so tests never talk out loud.
`BASE_URL=https://... npm run e2e` runs the same tests against a deployed copy.

## When the engine changes

`public/engine/` is a copy of `../engine` as last committed, and the New York page on `/fix` opens with readings baked from it.
To renew both:

```
npm run sync-engine -- HEAD
(cd public && python ../scripts/bake-sample.py)   # needs numpy and pypdf (../requirements.txt)
```

The numbers on `/how` live in `data/evidence-numbers.json`. A unit test compares them with the reports in `../docs/evidence`.
