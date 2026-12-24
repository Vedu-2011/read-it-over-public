# Missing blocks on the home page (Dec 23 2026, branch `paintfix`)

What Vedhanth saw on his MacBook (Chromium, 1512 wide, 2x screen): after a while, in the Question 16 scene at
"This is what it should say", big rectangles of the white page were missing, the peach glow at the edges stopped in
hard straight lines, and D had no words beside it.

## Cause, in one line

`.qs-sheet` (the exam page in Question 16) had `will-change: transform`. With it, Chrome kept the scale it drew the
sheet at (what I saw in every run here; I did not find it written down as a rule). In the close-up on one choice the
sheet is shown at about 17x and Chrome draws it at **8.54x**. When the camera pulls back to the whole question, Chrome
keeps drawing at 8.54x the part of the 2115x2675 sheet that is on screen and around it: **one layer held 465 to
494 MB of tiles**. On this Mac Chrome tops out at about 513 MB of tiles, so it runs out and leaves blocks of the screen
undrawn.
It only happens scrolling DOWN through the pull-back (zooming in first and then out). Scrolling up, the sheet stays at
1x to 1.3x and holds 8 to 34 MB.

Fix: remove that one line (`web/app/home.css`, with a comment). Chrome then draws the sheet at the scale it is shown at.
Nothing else changed. The look is the same (stills below).

## How I measured

- Playwright's own Chromium, headless, on the Mac's real graphics chip:
  `--use-angle=metal --enable-gpu --ignore-gpu-blocklist --enable-gpu-rasterization`.
  Renderer reported by WebGL: `ANGLE (Apple, ANGLE Metal Renderer: Apple M4 Pro, Unspecified Version)`. 1512x860 at 2x.
  Every browser starts through `web/tests/silent-browser.mjs` (no sound).
- Per layer: a cc trace (`disabled-by-default-devtools.timeline.layers` + `disabled-by-default-cc.debug`) gives each
  layer's tile memory and drawing scale; CDP LayerTree + DOM name the element. Total tile memory: a memory-infra dump
  (`cc/tile_memory`). Code: `web/tests/paint-layers.mjs`, `web/scripts/paint-lib.mjs`.
- What was really on screen: the CDP screen stream (`Page.startScreencast`). A page screenshot draws every tile fresh,
  so it never shows this bug, and it even repairs the screen. At each rest the probe saves the stream frame, THEN a
  screenshot, and `web/scripts/paint-diff.py` flags a rest as broken when 12 or more 16 px blocks touching each other
  differ strongly between the two (live 3D canvases are skipped, they keep turning).
- Long runs: `node web/scripts/paint-probe.mjs <url> <outdir> <minutes> [--gpu-mb=N] [--hide] [--path=/how/]`.
  It scrolls the whole page down and up with the wheel at 60, 220, 30 and 400 px per 16 ms, resting 1.6 s at every
  scene (hero, 7 points of the Question 16 film, top and middle of every later section, end).
  `--gpu-mb=256` gives Chrome a smaller memory budget (like a Mac with less free memory or many tabs).
  `--hide` freezes the page and wakes it again (CDP `Page.setWebLifecycleState`, what Chrome does to a background tab)
  at the Question 16 stops on every upward pass. Headless Chromium cannot really hide a page: with another tab in
  front, or the window minimized, `document.visibilityState` stayed `visible` (I checked). My first 10-minute run used
  "another tab in front", so it did NOT hide anything; it counts only as a 10-minute scroll run.

## Which suspect it was (one pass down and up, old build, peak tile memory)

| Change tried (CSS override on the old build) | Peak tile MB |
|---|---|
| none | 513.2 (second run 513.9) |
| `.qs-sheet { will-change: auto }` | **68.7** |
| no will-change on the wide layers (`.rl-track`, `.qs-title-file`, `.q16-mark`, `.snap span`) | 513.8 |
| edge glow without blending, no cursor light | 513.8 |
| no canvases, no 3D, no Depth images | 513.8 |

Only the sheet's will-change matters.

## Per scene, old build, scrolling down (default budget, cc trace)

| Scene | Tile MB | Biggest layer |
|---|---|---|
| hero | 40.3 | body glow 1512x860 @1x, 6 MB |
| q16 page | 43.6 | `.qs-sheet` 2115x2675 @1x, 21.8 MB |
| q16 one (close-up) | 55.0 | `.qs-sheet` @**8.54x**, 20.3 MB (only the part on screen) |
| q16 fixed (pulled back) | **491.3** | `.qs-sheet` @**8.54x**, **465 MB** |
| count band top | 513.4 | `.qs-sheet` @8.54x, 493.5 MB (off screen, still held) |
| count band middle | 513.8 | `.qs-sheet` @8.54x, 489.8 MB |
| how-steps top | 513.9 | `.qs-sheet` @8.54x, 485.3 MB |
| reel top | 49.5 | `.rl-track` 8590x860 @1x, 8.3 MB (sheet freed) |

The other layers are small: body glow 6 MB, page 4.5 MB, `.rl-track` 8 to 9 MB, cursor light 2.2 MB.

## Long runs, before and after (M4 Pro, 1512x860 at 2x)

| Run | Rests | Broken rests | Peak tile MB | Biggest layer seen |
|---|---|---|---|---|
| old, 5 min, default budget | 37 | 0 | 479.9 | `.qs-sheet` @8.54x, 462.8 MB |
| old, 5 min, 256 MB budget | 38 | **1** (q16 fixed) | 257.9 (at the cap) | `.qs-sheet` @8.54x |
| new, 5 min, default budget | 32 | 0 | 104.1 | under 11 MB |
| new, 5 min, 256 MB budget | 31 | 0 | 105.3 | under 11 MB |
| new, 10 min, default budget | 57 | 0 | 109.0 | `.rl-track` 8590x860 @1x, 10.5 MB |
| new, 5 min, default budget, freeze and wake at Question 16 | 37 | 0 | 110.1 | `.rl-track` 8590x860 @1x, 10.5 MB |
| live preview (paintfix--read-it-over-previews.netlify.app), 4 min, 256 MB budget | 25 | 0 | 122.1 | body glow 1512x860 @1x, 10.5 MB |
| new, /how, 3 min | 24 | 0 | 121.5 | page 1512x16181 @1x, 16.4 MB |
| new, /fix, 3 min | 55 | 0 | 79.1 | page 1512x988 @1x, 6 MB |

- Old build: memory sits at the cap from Question 16 down to the how-steps (480 to 514 MB of 512).
- New build (home page, local): 15 to 110 MB, about a fifth of the budget, and no single layer over 16.4 MB. The 10-minute run's four
  passes peak at 109, 95.5, 73.6 and 104.8 MB: no growth over time.
- Why the old build shows only 1 broken rest: each screenshot repairs the screen, and the bug needs the pull-back to
  happen again before it can show. On my M4 Pro at the normal budget the tiles were held at the cap but I could not
  see a missing block at rest. With the 256 MB budget it showed, exactly as Vedhanth described:
  `paint/before-q16-fixed-shot-vs-stream.jpg` (left: screenshot, right: what was on screen; "four fourths" gone, the
  glow cut by straight lines, a stray block lower right). On his MacBook the budget is shared with every other tab
  and window, so running out there is likely; I did not test on his Mac.
- After: `paint/after-q16-fixed-shot-vs-stream-256mb.jpg`, same scene and budget, screen matches the screenshot.

## Smoothness (old build, through Question 16 down and back, thumbnail stream)

| | Frames | Median frame | Frames over 33 ms |
|---|---|---|---|
| with will-change | 1060 | 16.8 ms | 510 |
| without (the fix) | 1041 | 16.7 ms | 251 |

Headless timing is noisy, so read this only as "not worse".

## The test that keeps it fixed

`web/tests/e2e/paint.spec.ts` scrolls down through the close-up and the pull-back at 1512x860 at 2x, reads every
layer's tile memory from a cc trace and fails if any layer holds more than 4 screens of tiles (79 MB).
On the old build it fails: `layer 76 2115x2675 drawn at 8.54x holds 305 MB`. On the new build it passes.
A second test scrolls fast up and down, freezes and wakes the page, and checks that all five sets of words
("four fourths" and A to D) are revealed at rest: on screen, not clipped, slid into view. It reads the page, not the
screen, so it cannot see a dropped tile itself; the first test and the probe runs are the tile check.

## The look

`paint/look-old-vs-new-1440.jpg` and `paint/look-old-vs-new-375.jpg`: old on the left, new on the right, at three
points of the Question 16 film. Same look. Where they differ it is only where the scroll-driven film stopped a moment
earlier or later (the header shows or hides).
