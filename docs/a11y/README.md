# Accessibility checks for the site (fh2, Dec 22 2026)

Run them: `cd web && npm run build && npx playwright test` (static export served by `scripts/serve-out.mjs`), and `npm test` for unit tests.

## What I tested, and how

| Check | How | Result |
|---|---|---|
| axe | `@axe-core/playwright`, tags wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa, best-practice. `/`, `/fix/`, `/how/` at 375 and 1440 px, page as first loaded | 0 violations on all 6 runs. Also 0 on the /fix results list and on the Can't tell state with a typed answer |
| Keyboard only, home | Playwright presses Tab and Enter only. The skip link is the first stop. Then "Hear it today", "Hear it fixed" and "Fix my worksheet" | pass |
| Keyboard only, /fix | Tab to "Use the New York page", Enter. The results heading gets focus. Tab to both download buttons and press Enter | pass |
| Both voices say the right words | `speechSynthesis` swapped for a recorder. The spoken text must equal the file's stored text (today) and the fixed reading, word for word. The highlight moves on word boundary events. The snap stacks on "fourths" | pass |
| No autoplay | Nothing is spoken for 1.5 s after load with no key pressed | pass |
| Can't tell | A SAMPLE fixture: the test marks the first engine reading as Can't tell, because the New York page has none. It must appear first with three radio choices ("Leave it out" is checked by default). A typed answer must reach the web copy | pass |
| Headings and landmarks | One h1 per page, no skipped heading levels, one main, one nav, one footer | pass |
| Rotor order | Chromium's accessibility tree, read over CDP. The list of headings, landmarks, links, buttons and math, in order, is saved in `rotor-home.txt`, `rotor-fix.txt` and `rotor-how.txt` (made by `web/tests/e2e/rotor.spec.ts`). Skip link first, every control has a name, at least 5 math items on home | pass. It caught the h1's name reading "four”to a" with no space. Fixed |
| MathML | The question and the four choices are `<math><mfrac>`. Chromium exposes each one as MathMLMath | pass |
| 200% zoom | A 640 px wide viewport (what 200% zoom of a 1280 px window gives). No sideways scroll on any page | pass |
| 375 px | No sideways scroll on any page | pass |
| Reduced motion | With `prefers-reduced-motion: reduce`, every part of the fraction snap has a 0 s transition | pass |
| Contrast | Covered by axe's color-contrast rule on every page | pass |
| File stays on this computer | During the full /fix run, every request is a GET or HEAD with no body. They go only to this site or cdn.jsdelivr.net (the Python runtime) | pass |

## What I did NOT test

- **VoiceOver, JAWS and NVDA were not run.** I'm a headless runner, so no screen reader was turned on. The rotor check reads the same accessibility tree VoiceOver uses in Chromium. It does not show what VoiceOver says out loud, or how Safari's tree differs.
- **No real speech audio was heard.** Headless Chromium has no voices. The tests check the words handed to the speech engine, not the sound.
- **axe did not check the loading and error states.**
- **Browser zoom itself was not used.** 200% zoom was approximated with a 640 px viewport.
- **Only Chromium was used.** Safari and Firefox were not tested.
