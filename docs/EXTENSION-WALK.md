# The Chrome extension, walked as a stranger (Dec 23, 2026)

Job fh11/010, step 1. I loaded the extension from `extension/dist` (branch `extpolish`, cut from `site` at 000b4bb)
into a fresh Playwright Chromium profile, with the silent voice stand-in, and did what a judge would do: open the
popup, open a math PDF from a link, read the results, listen, save. Then every bad case. The walk is a script, so it
can be run again after the changes: `node extension/scripts/walk.mjs <out folder> [extension folder]`.
Screenshots from before the changes: `docs/extension/before/`.

## First start, before (one-page sample `ny2023-grade3-page9.pdf`, fresh page each run, so Python starts cold)

`node extension/scripts/measure-start.mjs 3` while the computer was busy (load average about 16):

| run | results showed | "Starting Python" showed | "Loading the PDF library" | "Loading the math reader" |
| --- | --- | --- | --- | --- |
| 1 | 5,331 ms | 281 ms | 2,608 ms | 3,010 ms |
| 2 | 3,487 ms | 159 ms | 1,602 ms | 1,878 ms |
| 3 | 4,520 ms | 128 ms | 2,133 ms | 2,472 ms |

Median: **4.5 s** until the results show. Nothing true about the file is on screen before that: only a bar and
"Step 1 of 3: Starting Python". The math reader only starts loading after the PDF is downloaded and pdf.js has read
every page's text, so those steps wait on each other instead of running side by side. A second walk later in the
day, with the computer busier, took 7.1 s and 7.5 s.

## What I found, in the order a stranger meets it

**Loading it (no zip, no install doc)**
1. There is no file a judge can download. They would have to clone the repo, `npm ci`, `npm run build`, and know to
   pick `extension/dist` in Load unpacked. That is minutes, not one.
2. `dist` is 22 MB on disk, and it carries `py/session.py`, a file the extension never loads.

**The popup**
3. Bug: on a tab that is not a PDF, the blue "Fix and hear this PDF" button still shows (the `.btn` style beats
   the `hidden` attribute). Clicking it does nothing. See `before/popup.png`.
4. The popup does nothing to get ready, so the first fix always starts Python from cold.

**The fix page, compared with the site's player (`web/components/player` on `fixpolish`)**
5. Different look: a plain list of cards. The site has the cobalt finish band with one honest line ("Every piece of
   math I found reads out loud now."), the counts (pieces found, read out loud, left for you), the side-by-side
   "The file said" / "It says now" line, the page map, and the persimmon "Can't tell" card with "My guess:" in big
   words and a box to type the right words.
6. The extension never shows the file's own words next to what it should say, so a person can't compare them. The
   home page uses "This is what the file says." and "This is what it should say."; the extension has neither.
7. "Hear the first math" only says one piece. There is no way to hear one line the old way and the new way.
8. "Can't tell" rows use three radio buttons ("Say …", "Type what it says", "Leave it out") instead of the site's
   "Hear my guess / Use my guess / Use your words". Different words for the same choice.
9. The style choice ("How should fractions be said?") sits above everything, before there is a file. The site puts
   "Say fractions like" next to the download, where its effect is seen.
10. After saving, the only sign is a hidden status line ("Check your downloads"). The site keeps the download and
    the web copy side by side; the extension has no web copy at all.
11. The results heading gets a big blue focus ring on load (it is focused for screen readers; the ring shows for
    mouse users too).

**Bad cases (what the page says now)**

| case | what it says now | problem |
| --- | --- | --- |
| PDF link that is really a web page | "That file isn't a PDF. Save the worksheet as a PDF first." | wrong next step: the person has a link, not a file |
| site blocks the download (403) | "I couldn't download this PDF. The website answered 403. …" | "403" means nothing to a teacher |
| 40 MB file | "That file is bigger than 25 MB. Try a smaller worksheet, or split the PDF." | fine, but it downloads all 40 MB first |
| offline | "One click to read this file" (asks for a permission) | wrong: no permission will help; it should say I'm offline |
| site without CORS | asks for one-time permission for that site | right |
| scanned page | "This PDF is a picture. I can't read it yet. …" | fine |
| password | "This PDF is locked with a password. …" | fine |
| no math | "I didn't find any fractions, powers or roots." | no next step, and the download button still waits |
| already tagged | "I found 5 math expressions." then the download writes a copy with 0 pieces in it | the worst one: it looks done and isn't |

**Saving**
12. On an already-tagged file the download still happens and the copy has none of the math in it; the only sign is
    a line in "What I didn't fix" after the download. The site says up front that the math goes in the web copy.

## Fixes, by step of the job
- Step 2: a zip and three plain install steps (items 1, 2).
- Step 3: the site's look and words (5–11).
- Step 4: one switch for already-tagged files, web copy like the site (12, last table row).
- Step 5: start Python as the page opens, and show the file's own words (its first lines, page count and a picture of
  page 1) while the math is read (4). I dropped warming from the popup: it would need a new permission (an offscreen
  page), and the popup opens the fix page anyway, which starts Python at once.
- Step 6: every bad case gets one plain sentence and a next step (table).

## First start, after (same sample, same script, Dec 23, 2026, 12:20 PM PT)

I ran the old build (kept in a temp folder) and the new build in turns, so both saw the same busy computer (load
average 14 to 18). Each line is the median of 3 runs; every run is a new page, so Python starts cold.

| how the file comes in | old build: results showed | new build: results showed | new build: first words from the file |
| --- | --- | --- | --- |
| PDF link (page opens and starts at once), round 1 | 2,943 ms | 2,624 ms | 76 ms |
| PDF link, round 2 | 2,559 ms | 2,459 ms | 70 ms |
| Choose a file 3 s after the page opens, round 1 | 3,063 ms after choosing | 267 ms after choosing | 83 ms after choosing |
| Choose a file 3 s after the page opens, round 2 | 3,109 ms after choosing | 221 ms after choosing | 58 ms after choosing |

The old build shows nothing from the file until the results. The new one shows the file's own first lines within
about a tenth of a second, and when someone takes a few seconds to pick a file, Python is already up, so the results
come about 0.2 s after they choose it. The new times include writing the fixed PDF, which the old build did later,
on the download click. Commands: `node extension/scripts/measure-start.mjs 3 - link` and `... 3 - file:3000`, with
`EXT_DIR=<old build>` for the old one.

## Walked again on Dec 24, 2026 (engine 2b29e7a, branch final at 075ef9f)

The same walk on the extension built from that commit, in a silent Playwright Chromium. Three other jobs were running
on the computer, so the times are slow ones.

| case | what it says now |
| --- | --- |
| popup on a tab that is not a PDF | "This tab isn't a PDF. Right-click a PDF link and pick "Fix and hear this PDF", or choose a file." The dead button is gone |
| the New York sample, from a link | "Every piece of math I found is in words now." 26.6 s, then 17.2 s, each from a cold start |
| link that is really a web page | "That link opens a web page, not a PDF." and how to find the PDF itself |
| site blocks the download | "That website wouldn't let me download the PDF." Save it, then choose it here |
| 40 MB file | "That file is bigger than 25 MB." |
| offline | "You're offline, so I can't download this PDF." |
| site without CORS | "One click to read this file" (asks for that one site) |
| scanned page | "I can't find any text in this file, so I can't read it." |
| password | "This PDF is locked with a password." |
| no math | "I found no math to read on this page." |
| already tagged | "Every piece of math I found is in words in the web copy." and it says the math is not in this PDF |

No case crashed. The sample fix was timed twice, not measured as a median.
