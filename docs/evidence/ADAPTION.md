# Side test: can a small model trained with Adaption read what the app can't?

When Read It Over says "Can't tell", it shows its own guess if it has one, and the teacher takes it or types the words. Could a
small model read the same stored marks and suggest better words, for the teacher to check? This page is the test. The plan, `bench/adaption/PLAN.md`, was committed
(6ad774b) before any model answered.

**Read this first**

- These are practice pages. This is not the final test, and no final-test file was opened.
- The labels (the right words for each piece) were made by AI, not by people.
- The model is not in the live app. The app still says "Can't tell".
- Every reader below except the app itself is told where the math is. The app has to find it. So these numbers are easier than the app's job.
- The app's rules were tuned on these same practice pages. None of them is in the training rows. So the pages favor the app a little.
- The training rows are made-up math. How they were made hard was picked knowing what trips the app on practice pages.

## So far (the trained model has not run)

- On the 272 pieces the app does not get right, the model as it comes reads **0**. The app's own guess, given the same box, reads 50.
- On the 57 "Can't tell" pieces, the model as it comes reads 0 and gives wrong words on 49. The guess the app already shows there
  is right on 28 and wrong on 25. Given the box, the app's guess is right on 28 and wrong on 18.
- So the untrained model is no use for this job, and "better than untrained" would be a low bar. For a teacher, the trained model has to beat the app's own guesses.

## The numbers

"Main number" = the pieces the app got wrong, missed or called "Can't tell". In brackets: the 95% range, from redrawing whole
documents. "The app's own guess" is what the app already suggests when a teacher draws a box around math it missed, so the
model has to beat that row to be worth adding. A reply is right only if the whole reply matches the label, so a right answer with extra words around it counts as wrong.
An empty cell has not been run. A range of 0% to 0% only means none were right here. It does not prove the true share is zero.

One more thing about wording: the training answers say "minus" and never "negative", while many labels say "negative". Some labels
also say "times" before a parenthesis, and the app does not. The strict rule counts these as wrong, for the app and for the model. That is why the same tables come again with the wider wording list.

<!-- numbers from bench/adaption/report.py: start -->

### By the rule of `bench/score.py` (this one leads)

52 of the pieces counted "not right in the app" here differ from the label only in wording ("minus" for "negative", a "times" left out, "over" for a named fraction). The wider tables below count those as right, for every reader.

| Pieces | The app's rules, given the box, only when sure | The app's own guess, given the box | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|---:|---:|
| Not right in the app (main number), 272 pieces | 26 of 272 = 10% (4% to 16%) | 50 of 272 = 18% (10% to 29%) | 0 of 272 = 0% (0% to 0%) |  |
| app said "Can't tell", 57 pieces | 4 of 57 = 7% (0% to 20%) | 28 of 57 = 49% (32% to 58%) | 0 of 57 = 0% (0% to 0%) |  |
| app missed it, 156 pieces | 22 of 156 = 14% (6% to 25%) | 22 of 156 = 14% (6% to 26%) | 0 of 156 = 0% (0% to 0%) |  |
| app got it wrong, 59 pieces | 0 of 59 = 0% (0% to 0%) | 0 of 59 = 0% (0% to 0%) | 0 of 59 = 0% (0% to 0%) |  |
| Right in the app, 371 pieces | 287 of 371 = 77% (66% to 86%) | 306 of 371 = 82% (71% to 91%) | 5 of 371 = 1% (0% to 3%) |  |
| All pieces, 643 pieces | 313 of 643 = 49% (38% to 59%) | 356 of 643 = 55% (43% to 66%) | 5 of 643 = 1% (0% to 2%) |  |

What a teacher would see on the "Can't tell" pieces:

| Reader | Right words | Wrong words | Nothing |
|---|---:|---:|---:|
| The app's "My guess", as teachers see it today (finds the math itself) | 28 | 25 | 4 |
| The app's rules, given the box, only when sure | 4 | 0 | 53 |
| The app's own guess, given the box | 28 | 18 | 11 |
| Qwen 3.5 4B as it comes | 0 | 49 | 8 |
| Qwen 3.5 4B trained with Adaption |  |  |  |

Right in the app, but wrong or unread by the model:

| Reader | Would break |
|---|---:|
| Qwen 3.5 4B as it comes | 366 of 371 = 99% (97% to 100%) |
| Qwen 3.5 4B trained with Adaption |  |

Every reader, by set:

| Pieces | The app, as it ships (finds the math itself) | The app's rules, given the box, only when sure | The app's own guess, given the box | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|---:|---:|---:|
| DEV-3 | 116 of 201 = 58% (43% to 73%) | 78 of 201 = 39% (23% to 55%) | 80 of 201 = 40% (26% to 54%) | 5 of 201 = 2% (0% to 5%) |  |
| DEV-4 | 194 of 293 = 66% (54% to 75%) | 186 of 293 = 63% (48% to 77%) | 221 of 293 = 75% (63% to 83%) | 0 of 293 = 0% (0% to 0%) |  |
| DEV-5 | 61 of 149 = 41% (19% to 60%) | 49 of 149 = 33% (15% to 52%) | 55 of 149 = 37% (17% to 57%) | 0 of 149 = 0% (0% to 0%) |  |
| All three | 371 of 643 = 58% (48% to 66%) | 313 of 643 = 49% (38% to 59%) | 356 of 643 = 55% (43% to 66%) | 5 of 643 = 1% (0% to 2%) |  |

Held-out made-up rows (made like the training rows, not real pages):

| Rows | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|
| All rows | 4 of 500 = 1% (0% to 2%) |  |
| Set normally | 3 of 247 = 1% (0% to 3%) |  |
| Made hard | 1 of 253 = 0% (0% to 1%) |  |

### The same tables with the project's wider wording list

| Pieces | The app's rules, given the box, only when sure | The app's own guess, given the box | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|---:|---:|
| Not right in the app (main number), 220 pieces | 26 of 220 = 12% (6% to 20%) | 50 of 220 = 23% (13% to 35%) | 0 of 220 = 0% (0% to 0%) |  |
| app said "Can't tell", 57 pieces | 4 of 57 = 7% (0% to 20%) | 28 of 57 = 49% (32% to 58%) | 0 of 57 = 0% (0% to 0%) |  |
| app missed it, 156 pieces | 22 of 156 = 14% (6% to 25%) | 22 of 156 = 14% (6% to 26%) | 0 of 156 = 0% (0% to 0%) |  |
| app got it wrong, 7 pieces | 0 of 7 = 0% (0% to 0%) | 0 of 7 = 0% (0% to 0%) | 0 of 7 = 0% (0% to 0%) |  |
| Right in the app, 423 pieces | 330 of 423 = 78% (67% to 87%) | 349 of 423 = 83% (71% to 91%) | 5 of 423 = 1% (0% to 3%) |  |
| All pieces, 643 pieces | 356 of 643 = 55% (45% to 66%) | 399 of 643 = 62% (51% to 72%) | 5 of 643 = 1% (0% to 2%) |  |

What a teacher would see on the "Can't tell" pieces:

| Reader | Right words | Wrong words | Nothing |
|---|---:|---:|---:|
| The app's "My guess", as teachers see it today (finds the math itself) | 28 | 25 | 4 |
| The app's rules, given the box, only when sure | 4 | 0 | 53 |
| The app's own guess, given the box | 28 | 18 | 11 |
| Qwen 3.5 4B as it comes | 0 | 49 | 8 |
| Qwen 3.5 4B trained with Adaption |  |  |  |

Right in the app, but wrong or unread by the model:

| Reader | Would break |
|---|---:|
| Qwen 3.5 4B as it comes | 418 of 423 = 99% (97% to 100%) |
| Qwen 3.5 4B trained with Adaption |  |

Every reader, by set:

| Pieces | The app, as it ships (finds the math itself) | The app's rules, given the box, only when sure | The app's own guess, given the box | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|---:|---:|---:|
| DEV-3 | 168 of 201 = 84% (77% to 89%) | 121 of 201 = 60% (44% to 75%) | 123 of 201 = 61% (46% to 74%) | 5 of 201 = 2% (0% to 5%) |  |
| DEV-4 | 194 of 293 = 66% (54% to 75%) | 186 of 293 = 63% (48% to 77%) | 221 of 293 = 75% (63% to 83%) | 0 of 293 = 0% (0% to 0%) |  |
| DEV-5 | 61 of 149 = 41% (19% to 60%) | 49 of 149 = 33% (15% to 52%) | 55 of 149 = 37% (17% to 57%) | 0 of 149 = 0% (0% to 0%) |  |
| All three | 423 of 643 = 66% (57% to 74%) | 356 of 643 = 55% (45% to 66%) | 399 of 643 = 62% (51% to 72%) | 5 of 643 = 1% (0% to 2%) |  |

Held-out made-up rows (made like the training rows, not real pages):

| Rows | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|
| All rows | 4 of 500 = 1% (0% to 2%) |  |
| Set normally | 3 of 247 = 1% (0% to 3%) |  |
| Made hard | 1 of 253 = 0% (0% to 1%) |  |

### What the training did

Empty until the trained model has run.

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
- The untrained run asked 1,089 questions and took 36 minutes. 77 replies (on real pieces and made-up rows together) hit the 256-token limit and count as wrong.
- I checked the adapter step with made-up adapters: one full of zeros gave the same replies as no adapter (6 of 6, seen on screen, replies not saved), and one with random
  numbers changed them. I also ran the whole command below in a scratch folder with a made-up adapter. There, all but the last 5
  replies were copied from the untrained run, so it asked only 5 questions itself.
- The real adapter arrived on December 25 at 3:50 PM PT (sha256 `ef225e77bd1bad19a37e7d173a525696860ee0f56422c06bd4eb9b581d7deff0`).
  It names `togethercomputer/Qwen3.5-4B` as its base. It converts, and all 256 of its parts match the model file by name and shape.
  It has not answered a question yet. Matching shapes do not prove that base has the same weights as the untrained file. I have not checked that.
- 31 of the 643 real labels have the same words as some training answer (short math repeats). None has the same prompt.
- The replies stay outside git, in `~/Hackathons/_data/forge/adaption/run/`, with the checksums of the model and adapter.

## Filling the trained row

The adapter is at `~/Hackathons/_data/forge/adaption/best-checkpoint.tgz`. The next run is planned on Google Colab, with both models run
there. The plan says one run per model, so a second untrained run has to be written down here as a change. This is the one command for a Mac, from the repo folder on branch `adaption`:

```
~/Hackathons/ForgeHacks/.venv/bin/python -m bench.adaption.trained_row
```

It takes about 40 minutes. It unpacks the file, turns the adapter into llama.cpp's format, asks the same questions, and rewrites the numbers above. If it stops,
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

## The machine changed (written December 25, 2026, 4:50 PM PT, before the trained model answered anything)

- The first untrained run was on my Mac. The trained run is on a free Google Colab machine with a T4 graphics card, because the run
  keeps the Mac's fan going for over half an hour.
- The plan says only the adapter may differ between the two models. So I run both again there, untrained first, with the same llama.cpp
  build (12359, its official CUDA version), the same model file, settings and server options. **The main tables use the two Colab runs.**
- The plan also says one run per model. The untrained model now has two. The Mac one is kept, and both are shown side by side. The trained model gets one.
- Colab gets the prompts and their names, the adapter and the run scripts. No labels. The counting happens on my Mac.
- Six examples are shown, picked by a rule fixed now: the first 3 "Can't tell" pieces the trained model reads right by the strict rule and
  the first 3 it reads wrong. The order is DEV-3, DEV-4, DEV-5, documents by name, pieces as in the label file. An empty reply is not an example.
- I could not check that `togethercomputer/Qwen3.5-4B`, the base the adapter names, has the same weights as Qwen/Qwen3.5-4B: its page is not public.

## Changes after the first answer

A fresh reviewer (another Claude session that did not write the code) read it while the untrained model was still running. I had looked at the
first few replies to see that the run worked, and no table of a model's results had been made. No planned number changed. Added:

- The row "The app's own guess, given the box". It is not in the plan. Without it, "only when sure" was the app's only row beside
  the models, and that made the app look worse than it is, because a model always answers.
- The row 'The app's "My guess", as teachers see it today', in the "Can't tell" table only. It came from the second review, after the
  untrained results were known. It makes the bar for the trained model clearer, not lower.
- The wider wording rule beside every table, and beside "trained minus untrained". The strict rule still decides.
- Checks that both models got the same questions and setup.
