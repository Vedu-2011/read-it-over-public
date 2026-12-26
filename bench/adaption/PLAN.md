# Plan: can a small model trained with Adaption read what the app can't?

Written on December 25, 2026 and committed before any model answered anything. The numbers go in `docs/evidence/ADAPTION.md`.

**What this is not.** These are practice pages, the labels were made by AI, this is not the final test, and the model is not in
the live app. No final-test file is opened: the code only loads the three practice sets below and stops on any other.

## The question

When the app says "Can't tell", could a small model read the same stored marks and suggest the words, for a teacher to check?

## The sets

| Set | What | Pieces | Documents |
|---|---|---:|---:|
| DEV-3 | real worksheets, `bench/worksheets-dev3.jsonl` | 201 | 15 |
| DEV-4 | real worksheets, `bench/dev4.jsonl` | 293 | 11 |
| DEV-5 | real worksheets, `bench/dev5.jsonl` | 149 | 9 |
| All real pieces | the three together | 643 | 35 |
| Held-out made-up rows | `heldout.jsonl`, 500 rows made like the training rows, no answer in common with them | 500 | none |

- The main number uses real pieces only. The held-out rows only show whether the training worked on math like its own.
- Counted before any model ran: 54 of the 643 real pieces (24 in DEV-4, 30 in DEV-5) have no stored letters inside their label box.
  There is nothing to send, so they count as not read for every reader. They stay in every total.
- Training rows are made-up math. No real worksheet was in them. The ways they were made hard (marks out of order, missing bars,
  slashes, gaps, a stray mark) were chosen knowing what trips the app on practice pages, so this is not a blind test of the idea.

## The readers

| Reader | What it gets |
|---|---|
| The app, as it ships | the whole page; it has to find the math itself. Used to sort pieces into groups |
| The app's rules, given the box | the same marks the models get, then the app's own check, which may say "Can't tell" |
| Qwen 3.5 4B as it comes | the prompt from `bench/adaption/marks.py` |
| Qwen 3.5 4B trained with Adaption | the same prompt |

- Every reader but the first is given the label's box, so none of them has to find the math. That is easier than the app's real job.
- Both models: the same 4-bit file, the same server and settings, temperature 0, seed 20261225, thinking off, at most 256 tokens, one try.
  The only difference is the trained adapter. Thinking is off because the training rows hold only the answer. The untrained model
  might do better with thinking on; that is not measured here.
- The prompt keeps at most 60 marks and 12 bars. A longer piece is cut there for both models.

## What counts as right

- The rule of `bench/score.py`: `normalize_speech(answer) == normalize_speech(label)`, on the whole reply. Extra words count as wrong.
  An empty reply, or one cut off at the token limit, counts as wrong.
- The same rule is used on the app. Beside each number I also print the project's wider wording rule (`loose` in
  `bench/worksheets_report.py`: "negative two" = "minus two"), put on every reader alike, groups included. It never replaces the first.
- The app's readings are paired with labels by the same-height rule (`bench/same_height.py`), which leads everywhere else in the project.

## The numbers

1. **Main number.** Of the pieces the app got wrong, missed or called "Can't tell", how many does the trained model read right?
   The untrained model and the app's rules, given the box, are printed beside it. The three parts are also shown apart,
   because the question above is about "Can't tell".
2. **What it would break.** Of the pieces the app reads right, how many does the trained model get wrong?
3. **All pieces together**, and each set by itself.
4. **What the training did**: trained minus untrained on the main number, on the same pieces. I only say training helped if the
   95% range of that difference stays above zero.
5. **Wrong suggestions.** Of the "Can't tell" pieces, how many would get wrong words? A model always answers, so this is the cost.

Ranges are 95%, from redrawing whole documents 2,000 times (seed 20261222), because pieces from one document are alike. Held-out
rows have no document, so rows are redrawn there.

## Rules for the run

- Nothing here changes after the first model answer. A fix to the code that changes a number is written in `docs/evidence/ADAPTION.md`.
- One run per model. The trained model gets the first adapter that arrives. It is not trained again after looking at these pieces.
- Every reply is saved outside git, with the checksum of the model file and of the adapter.
- If the trained model does no better, the table says so.
