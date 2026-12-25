# Side test: can a small model trained with Adaption read what the app can't?

When Read It Over says "Can't tell", a teacher has to type the words. Could a small model read the same stored marks and
suggest the words, for the teacher to check? This page is the test. The plan, `bench/adaption/PLAN.md`, was committed
(6ad774b) before any model answered.

**Read this first**

- These are practice pages. This is not the final test, and no final-test file was opened.
- The labels (the right words for each piece) were made by AI, not by people.
- The model is not in the live app. The app still says "Can't tell".
- Every reader below except the app itself is told where the math is. The app has to find it. So these numbers are easier than the app's job.
- The app's rules were tuned on these same practice pages. The model never saw them. So the pages favor the app a little.
- The training rows are made-up math. How they were made hard was picked knowing what trips the app on practice pages.

## The numbers

"Main number" = the pieces the app got wrong, missed or called "Can't tell". In brackets: the 95% range, from redrawing whole
documents. "The app's own guess" is what the app already suggests when a teacher draws a box around math it missed, so the
model has to beat that row to be worth adding. A reply is right only if the whole reply matches the label, so a right answer with extra words around it counts as wrong.
An empty cell has not been run.

One more thing about wording: the training answers say "minus" and never "negative", while many labels say "negative". The strict
rule counts that as wrong, for the app and for the model. That is why the same tables come again with the wider wording list.

<!-- numbers from bench/adaption/report.py: start -->
<!-- numbers from bench/adaption/report.py: end -->

## How it was run

- The model is Qwen 3.5 4B (Apache 2.0), a 4-bit file from huggingface.co/ggml-org/Qwen3.5-4B-GGUF, run on my Mac with llama.cpp build 12359.
  File: `Qwen3.5-4B-Q4_K_M.gguf`, sha256 `217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14`.
- Both models get the same prompt, file, server and settings: temperature 0, thinking off, 256 tokens at most, one try. Only the trained adapter differs.
  The untrained model might do better with thinking on. I did not measure that.
- 643 real pieces from 35 documents, and 500 held-out made-up rows that share no answer with the training rows.
  Checksums of the training and held-out files: `bench/adaption/DATA.sha256`.
- 54 real pieces have no stored letters in their box, so there is nothing to send. They count as not read for every model.
- The app's own counts on these three sets match `docs/evidence/ENGINE-FREEZE-080.md` (same-height rule) exactly.
- The replies stay outside git, in `~/Hackathons/_data/forge/adaption/run/`, with the checksums of the model and adapter.

## Filling the trained row

Put the adapter at `~/Hackathons/_data/forge/adaption/best-checkpoint.tgz`. Then, from the repo folder on branch `adaption`:

```
~/Hackathons/ForgeHacks/.venv/bin/python -m bench.adaption.trained_row
```

It unpacks the file, turns the adapter into llama.cpp's format, asks the same questions, and rewrites the numbers above. If it stops,
run the same line again and it goes on where it was. It starts and stops its own server on port 8127. To check only that the
adapter unpacks and converts (seconds), add `--only-convert`. It stops with a reason if the adapter was trained on another model, if
the server or model file is not the one the untrained row used, or if the questions changed since. So `brew upgrade llama.cpp`
between the two runs means running both again.

To print the table again without asking anything:

```
~/Hackathons/ForgeHacks/.venv/bin/python -m bench.adaption.report
```

To run the untrained row again (it goes on from the saved replies; to start fresh, move `run/untrained` away first):

```
~/Hackathons/ForgeHacks/.venv/bin/python -m bench.adaption.run_model untrained --model ~/Hackathons/_data/forge/adaption/models/Qwen3.5-4B-Q4_K_M.gguf
```

## Changes after the first answer

A fresh reviewer (another Claude session that did not write the code) read it while the untrained model was still running. I had looked at the
first few replies to see that the run worked, and no table of a model's results had been made. No planned number changed. Added:

- The row "The app's own guess, given the box". It is not in the plan. Without it, "only when sure" was the app's only row beside
  the models, and that made the app look worse than it is, because a model always answers.
- The wider wording rule beside every table, and beside "trained minus untrained". The strict rule still decides.
- Checks that both models got the same questions and setup.
