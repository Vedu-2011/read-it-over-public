# Side test: can a small model trained with Adaption read what the app can't?

When Read It Over says "Can't tell", it shows its own guess if it has one, and the teacher takes it or types the words. Could a
small model read the same stored marks and suggest better words, for the teacher to check? This page is the test. The plan, `bench/adaption/PLAN.md`, was committed
(6ad774b) before any model answered.

**Read this first**

- These are practice pages. This is not the final test, and no final-test file was opened.
- The labels (the right words for each piece) were made by AI, not by people.
- The model is not in the live app. The app still says "Can't tell".
- Every reader below except the app itself is told where the math is. The app has to find it. So these numbers are easier than the app's job.
- The app's rules were tuned on these same practice pages. None of them is in the training rows. So the pages favor the app. The main number leans the other way: it holds only
  pieces the app failed. On all 643 pieces the app's own guess, given the box, reads 356 and the trained model 324.
- The training rows are made-up math. How they were made hard was picked knowing what trips the app on practice pages.

## The result

- **Main number.** Of the 272 pieces the app does not get right, the trained model reads **51 (19%)**. The app's own guess, given the same box, reads
  50 (18%). The app's rules, only when sure, read 26. The model as it comes reads 0.
  52 of the 272 differ from the label only in wording. With the wider wording list it is 52 of 220 for the trained model and 50 of 220 for the app's guess.
- **Training worked.** Trained minus untrained is +51 pieces, +19 points (95% range +9 to +30). On held-out made-up rows it went from 4 to 365 of 500.
  But 0 is a weak start. The untrained model got one short instruction and no worked example, and many of its replies list where the marks are
  instead of saying the math. A prompt with examples might do better. I did not measure that.
- **It does not beat what the app already has.** On the 57 "Can't tell" pieces it is right on 24. "My guess", which teachers see today, is right on 28.
- **Wrong suggestions.** It gives wrong words on 33 of those 57, and it never stays silent. "My guess" is wrong on 25 and silent on 4.
- **What it would break.** It gets 98 of the 371 pieces the app reads right wrong (26%). So it can't replace the app's rules.
- 14 of its 24 right answers on "Can't tell" pieces come from one worksheet, `kpu-fractions`. That is one reason the ranges are wide.

**Does it earn a place in the app? No, not as a reader or as a second suggestion:** it ties the app's guess for a drawn box (51 and 50 of 272),
and on "Can't tell" pieces it does no better than "My guess" (24 and 28 of 57) and is wrong more often than right.
One use may be worth testing on new pages: a quiet second opinion. On "Can't tell" pieces where the model and "My guess" say the same thing, the guess
was right on 21 of 22. When they differed, it was right on 7 of 31. But 12 of those 22 come from `kpu-fractions`, and I saw that after the results, on practice pages, so it is an idea and not a finding.

## The numbers

"Main number" = the pieces the app got wrong, missed or called "Can't tell". In brackets: the 95% range, from redrawing whole
documents. "The app's own guess" is what the app already suggests when a teacher draws a box around math it missed, so the
model has to beat that row to be worth adding. A reply is right only if the whole reply matches the label, so a right answer with extra words around it counts as wrong.
The rule treats some words as the same, such as "times" and "multiplied by". It also drops "begin fraction" and "end fraction", for the app and
the models alike. So this test does not check that a reader says where a fraction starts and ends.
A range of 0% to 0% only means none were right here. It does not prove the true share is zero.

One more thing about wording: the training answers say "minus" and never "negative", while many labels say "negative". Some labels
also say "times" before a parenthesis, and the app does not. The strict rule counts these as wrong, for the app and for the model. That is why the same tables come again with the wider wording list.

<!-- numbers from bench/adaption/report.py: start -->

### By the rule of `bench/score.py` (this one leads)

52 of the pieces counted "not right in the app" here differ from the label only in wording ("minus" for "negative", a "positive" or "times" left out, "over" for a named fraction). The wider tables below count those as right, for every reader.

| Pieces | The app's rules, given the box, only when sure | The app's own guess, given the box | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|---:|---:|
| Not right in the app (main number), 272 pieces | 26 of 272 = 10% (4% to 16%) | 50 of 272 = 18% (10% to 29%) | 0 of 272 = 0% (0% to 0%) | 51 of 272 = 19% (9% to 30%) |
| app said "Can't tell", 57 pieces | 4 of 57 = 7% (0% to 20%) | 28 of 57 = 49% (32% to 58%) | 0 of 57 = 0% (0% to 0%) | 24 of 57 = 42% (20% to 54%) |
| app missed it, 156 pieces | 22 of 156 = 14% (6% to 25%) | 22 of 156 = 14% (6% to 26%) | 0 of 156 = 0% (0% to 0%) | 26 of 156 = 17% (7% to 30%) |
| app got it wrong, 59 pieces | 0 of 59 = 0% (0% to 0%) | 0 of 59 = 0% (0% to 0%) | 0 of 59 = 0% (0% to 0%) | 1 of 59 = 2% (0% to 9%) |
| Right in the app, 371 pieces | 287 of 371 = 77% (66% to 86%) | 306 of 371 = 82% (71% to 91%) | 5 of 371 = 1% (0% to 3%) | 273 of 371 = 74% (60% to 83%) |
| All pieces, 643 pieces | 313 of 643 = 49% (38% to 59%) | 356 of 643 = 55% (43% to 66%) | 5 of 643 = 1% (0% to 2%) | 324 of 643 = 50% (38% to 60%) |

What a teacher would see on the "Can't tell" pieces:

| Reader | Right words | Wrong words | Nothing |
|---|---:|---:|---:|
| The app's "My guess", as teachers see it today (finds the math itself) | 28 | 25 | 4 |
| The app's rules, given the box, only when sure | 4 | 0 | 53 |
| The app's own guess, given the box | 28 | 18 | 11 |
| Qwen 3.5 4B as it comes | 0 | 49 | 8 |
| Qwen 3.5 4B trained with Adaption | 24 | 33 | 0 |

Right in the app, but wrong or unread by the model:

| Reader | Would break |
|---|---:|
| Qwen 3.5 4B as it comes | 366 of 371 = 99% (97% to 100%) |
| Qwen 3.5 4B trained with Adaption | 98 of 371 = 26% (17% to 40%) |

Every reader, by set:

| Pieces | The app, as it ships (finds the math itself) | The app's rules, given the box, only when sure | The app's own guess, given the box | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|---:|---:|---:|
| DEV-3 | 116 of 201 = 58% (43% to 73%) | 78 of 201 = 39% (23% to 55%) | 80 of 201 = 40% (26% to 54%) | 5 of 201 = 2% (0% to 5%) | 61 of 201 = 30% (19% to 44%) |
| DEV-4 | 194 of 293 = 66% (54% to 75%) | 186 of 293 = 63% (48% to 77%) | 221 of 293 = 75% (63% to 83%) | 0 of 293 = 0% (0% to 0%) | 203 of 293 = 69% (57% to 77%) |
| DEV-5 | 61 of 149 = 41% (19% to 60%) | 49 of 149 = 33% (15% to 52%) | 55 of 149 = 37% (17% to 57%) | 0 of 149 = 0% (0% to 0%) | 60 of 149 = 40% (18% to 60%) |
| All three | 371 of 643 = 58% (48% to 66%) | 313 of 643 = 49% (38% to 59%) | 356 of 643 = 55% (43% to 66%) | 5 of 643 = 1% (0% to 2%) | 324 of 643 = 50% (38% to 60%) |

Held-out made-up rows (made like the training rows, not real pages):

| Rows | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|
| All rows | 4 of 500 = 1% (0% to 2%) | 365 of 500 = 73% (69% to 77%) |
| Set normally | 3 of 247 = 1% (0% to 3%) | 198 of 247 = 80% (75% to 85%) |
| Made hard | 1 of 253 = 0% (0% to 1%) | 167 of 253 = 66% (60% to 72%) |

### The same tables with the project's wider wording list

| Pieces | The app's rules, given the box, only when sure | The app's own guess, given the box | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|---:|---:|
| Not right in the app (main number), 220 pieces | 26 of 220 = 12% (6% to 20%) | 50 of 220 = 23% (13% to 35%) | 0 of 220 = 0% (0% to 0%) | 52 of 220 = 24% (12% to 37%) |
| app said "Can't tell", 57 pieces | 4 of 57 = 7% (0% to 20%) | 28 of 57 = 49% (32% to 58%) | 0 of 57 = 0% (0% to 0%) | 25 of 57 = 44% (20% to 57%) |
| app missed it, 156 pieces | 22 of 156 = 14% (6% to 25%) | 22 of 156 = 14% (6% to 26%) | 0 of 156 = 0% (0% to 0%) | 26 of 156 = 17% (7% to 30%) |
| app got it wrong, 7 pieces | 0 of 7 = 0% (0% to 0%) | 0 of 7 = 0% (0% to 0%) | 0 of 7 = 0% (0% to 0%) | 1 of 7 = 14% (0% to 100%) |
| Right in the app, 423 pieces | 330 of 423 = 78% (67% to 87%) | 349 of 423 = 83% (71% to 91%) | 5 of 423 = 1% (0% to 3%) | 319 of 423 = 75% (64% to 84%) |
| All pieces, 643 pieces | 356 of 643 = 55% (45% to 66%) | 399 of 643 = 62% (51% to 72%) | 5 of 643 = 1% (0% to 2%) | 371 of 643 = 58% (46% to 67%) |

What a teacher would see on the "Can't tell" pieces:

| Reader | Right words | Wrong words | Nothing |
|---|---:|---:|---:|
| The app's "My guess", as teachers see it today (finds the math itself) | 28 | 25 | 4 |
| The app's rules, given the box, only when sure | 4 | 0 | 53 |
| The app's own guess, given the box | 28 | 18 | 11 |
| Qwen 3.5 4B as it comes | 0 | 49 | 8 |
| Qwen 3.5 4B trained with Adaption | 25 | 32 | 0 |

Right in the app, but wrong or unread by the model:

| Reader | Would break |
|---|---:|
| Qwen 3.5 4B as it comes | 418 of 423 = 99% (97% to 100%) |
| Qwen 3.5 4B trained with Adaption | 104 of 423 = 25% (16% to 36%) |

Every reader, by set:

| Pieces | The app, as it ships (finds the math itself) | The app's rules, given the box, only when sure | The app's own guess, given the box | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|---:|---:|---:|
| DEV-3 | 168 of 201 = 84% (77% to 89%) | 121 of 201 = 60% (44% to 75%) | 123 of 201 = 61% (46% to 74%) | 5 of 201 = 2% (0% to 5%) | 106 of 201 = 53% (34% to 69%) |
| DEV-4 | 194 of 293 = 66% (54% to 75%) | 186 of 293 = 63% (48% to 77%) | 221 of 293 = 75% (63% to 83%) | 0 of 293 = 0% (0% to 0%) | 205 of 293 = 70% (58% to 78%) |
| DEV-5 | 61 of 149 = 41% (19% to 60%) | 49 of 149 = 33% (15% to 52%) | 55 of 149 = 37% (17% to 57%) | 0 of 149 = 0% (0% to 0%) | 60 of 149 = 40% (18% to 60%) |
| All three | 423 of 643 = 66% (57% to 74%) | 356 of 643 = 55% (45% to 66%) | 399 of 643 = 62% (51% to 72%) | 5 of 643 = 1% (0% to 2%) | 371 of 643 = 58% (46% to 67%) |

Held-out made-up rows (made like the training rows, not real pages):

| Rows | Qwen 3.5 4B as it comes | Qwen 3.5 4B trained with Adaption |
|---|---:|---:|
| All rows | 4 of 500 = 1% (0% to 2%) | 366 of 500 = 73% (69% to 77%) |
| Set normally | 3 of 247 = 1% (0% to 3%) | 198 of 247 = 80% (75% to 85%) |
| Made hard | 1 of 253 = 0% (0% to 1%) | 168 of 253 = 66% (60% to 72%) |

### What the training did

Trained minus untrained, on the pieces of the main number:

- By the rule of `bench/score.py`, which decides: +51 of 272 pieces, +19 points (95% range +9 to +30).
  The range stays above zero, so training helped here.
- By the wider wording list, groups included: +52 of 220 pieces, +24 points (95% range +12 to +37).
- The two models gave the very same reply on 2 of the 589 real pieces they were asked.

### The trained model beside the app's guess (not in the plan, looked at after the results)

| Pieces and which guess, strict rule | Both right | Only the model | Only the guess | Neither | Model minus guess (95% range) |
|---|---:|---:|---:|---:|---:|
| Main number, 'guess, given the box', 272 pieces | 38 | 13 | 12 | 209 | +1 (-5 to +6 points) |
| "Can't tell", 'guess, given the box', 57 pieces | 22 | 2 | 6 | 27 | -4 (-24 to +2 points) |
| "Can't tell", 'My guess' as shown today, 57 pieces | 20 | 4 | 8 | 25 | -4 (-26 to +2 points) |

When the trained model says the same as "My guess" on a "Can't tell" piece (wider wording), the guess is right on 21 of 22. 12 of those 22 pieces come from one document, dev4/kpu-fractions. When it says something else, the guess is right on 7 of 31.

### Six examples

The first 3 "Can't tell" pieces the trained model read right and the first 3 it read wrong, by the strict rule: DEV-3 first, then DEV-4 and DEV-5, documents by name, pieces in the order of the label file.

| File and piece | Label | Trained model | The app's guess, given the box | Right? |
|---|---:|---:|---:|---:|
| dev3/amsi-lineq/p12-e8 | eleven x over two plus x equals two thousand two hundred three point five zero | eleven x over two plus x equals two thousand two hundred three point five zero | begin fraction eleven x over two end fraction plus x equals two thousand two hundred three point five zero | yes |
| dev3/umsmp-8ch1/p35-e1 | three plus eight plus seven plus x over four equals seven | begin fraction three plus eight plus seven plus x over four end fraction equals seven | begin fraction three plus eight plus seven plus x over four end fraction equals seven | yes |
| dev4/kpu-fractions/p2-e14 | seven twelfths | seven twelfths | seven over twelve | yes |
| dev3/amsi-decimals/p8-e3 | seven hundred forty three divided by eight | seven thousand four hundred thirty three divided by eight | seven hundred forty three divided by eight | no |
| dev3/amsi-decimals/p8-e4 | seven hundred forty three point zero zero zero divided by eight equals ninety two point eight seven five | begin fraction eight and ninety two point eight seven five over seventy four and two thirds point seven zero six zero four zero end fraction | eight begin fraction ninety two point eight hundred seventy five over seventy four squared three open parenthesis point close parenthesis to the power of seven end power zero to the power of six end power zero to the power of four end power zero end fraction | no |
| dev3/amsi-lineq/p12-e7 | open parenthesis five and one half times x close parenthesis dollars equals eleven x over two dollars | five and one half dollars multiplied by x equals eleven x over two dollars | five and one over two dollars multiplied by x equals dollars begin fraction eleven x over two end fraction point | no |

### The untrained model on two machines

The same untrained model gave the same reply, word for word, on the Mac and on Colab for 386 of 589 real pieces and 319 of 500 made-up rows (a reply cut off at the token limit counts as no reply on both).

| Pieces | Qwen 3.5 4B as it comes, on the Mac | Qwen 3.5 4B as it comes, on Colab |
|---|---:|---:|
| Strict rule: Not right in the app (main number) | 0 of 272 = 0% (0% to 0%) | 0 of 272 = 0% (0% to 0%) |
| Strict rule: app said "Can't tell" | 0 of 57 = 0% (0% to 0%) | 0 of 57 = 0% (0% to 0%) |
| Strict rule: app missed it | 0 of 156 = 0% (0% to 0%) | 0 of 156 = 0% (0% to 0%) |
| Strict rule: app got it wrong | 0 of 59 = 0% (0% to 0%) | 0 of 59 = 0% (0% to 0%) |
| Strict rule: Right in the app | 5 of 371 = 1% (0% to 3%) | 5 of 371 = 1% (0% to 3%) |
| Strict rule: All pieces | 5 of 643 = 1% (0% to 2%) | 5 of 643 = 1% (0% to 2%) |
| Wider wording: Not right in the app (main number) | 0 of 220 = 0% (0% to 0%) | 0 of 220 = 0% (0% to 0%) |
| Wider wording: app said "Can't tell" | 0 of 57 = 0% (0% to 0%) | 0 of 57 = 0% (0% to 0%) |
| Wider wording: app missed it | 0 of 156 = 0% (0% to 0%) | 0 of 156 = 0% (0% to 0%) |
| Wider wording: app got it wrong | 0 of 7 = 0% (0% to 0%) | 0 of 7 = 0% (0% to 0%) |
| Wider wording: Right in the app | 5 of 423 = 1% (0% to 3%) | 5 of 423 = 1% (0% to 3%) |
| Wider wording: All pieces | 5 of 643 = 1% (0% to 2%) | 5 of 643 = 1% (0% to 2%) |

<!-- numbers from bench/adaption/report.py: end -->

## The training

- Trained with Adaption AutoScientist: Qwen/Qwen3.5-4B, LoRA rank 16, alpha 32, 3 passes, learning rate 0.0001, 5,000 made-up rows, 1 round.
  It ran from 2:35 to 2:54 PM PT on December 25, 2026.
- Adaption reports a win rate of 0.8122 against the untrained model. That is their own score, on their own comparison. It is not from this test.
- No charge had shown on the credit page by 3:52 PM PT that day. A charge could still come later.
- The adapter names `togethercomputer/Qwen3.5-4B` as its base. That page is not public, so I could not check that its weights are the same as Qwen/Qwen3.5-4B.
  All 256 parts of the adapter match the model file by name and shape.
- It was trained once. It was not trained again after I saw these numbers.

## How it was run

- Qwen 3.5 4B (Apache 2.0), a 4-bit file from huggingface.co/ggml-org/Qwen3.5-4B-GGUF: `Qwen3.5-4B-Q4_K_M.gguf`,
  sha256 `217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14`.
- Both models ran on one Google Colab machine (Tesla T4) on December 25, 2026, untrained first, with llama.cpp build 12359 (official CUDA 12.8 version).
  Same prompts, file, server and settings: temperature 0, thinking off, 256 tokens at most, one try. Only the trained adapter differs.
  The untrained model might do better with thinking on. I did not measure that.
- 1,089 questions each: 23 minutes untrained, 9 minutes trained (its replies are short). 71 untrained replies hit the 256-token limit and count as wrong. No trained reply did.
- 643 real pieces from 35 documents, and 500 held-out made-up rows that share no answer with the training rows.
  Checksums of the training and held-out files: `bench/adaption/DATA.sha256`.
- 54 real pieces have no stored letters in their box, so there is nothing to send. They count as not read for every model.
  All 54 are among the 272 of the main number.
- The adapter was really used: 498 of 500 held-out replies differ from the untrained model's.
- The app's own counts on these three sets match `docs/evidence/ENGINE-FREEZE-080.md` (same-height rule) exactly.
- 31 of the 643 real labels have the same words as some training answer (short math repeats). None has the same prompt.
- The replies stay outside git, in `~/Hackathons/_data/forge/adaption/run/`: `colab-untrained`, `colab-trained`, and `untrained` (the Mac run).
  Adapter archive sha256 `ef225e77bd1bad19a37e7d173a525696860ee0f56422c06bd4eb9b581d7deff0`, converted adapter
  `2b54d9b5bfa65fb6b83a45cd56d4683066fbb39ec4c8df58d614aeeb70c310bb`.

To print the tables again without asking a model anything:

```
~/Hackathons/ForgeHacks/.venv/bin/python -m bench.adaption.report
```

To run the models again: `python -m bench.adaption.trained_row` makes the adapter and `questions.json`. Put them on a Colab machine beside `run_model.py` and
`colab_run.py`, in `/content/adaption`, and run `colab_run.py`. Save its `run/untrained` and `run/trained` folders as `run/colab-untrained` and `run/colab-trained`.

## The machine changed (written December 25, 2026, 4:50 PM PT, before the trained model answered anything)

- The first untrained run was on my Mac. The trained run is on a free Google Colab machine with a T4 graphics card, because the run
  keeps the Mac's fan going for over half an hour.
- The plan says only the adapter may differ between the two models. So I ran both again there, untrained first, with the same llama.cpp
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

After the trained model answered:

- The table "The trained model beside the app's guess" was added. It is not in the plan. It is there because the model tied the app's guess, and the next question was whether it gets different pieces right.
- A fresh reviewer (another Claude session that did not write the code) recounted the tables from the saved replies with its own script. Every table number matched.
  It found a wrong count in the text (20 of 22, now 21 of 22) and sentences that could mislead. They are fixed.
- "Trained minus untrained" by the wider wording list now uses the wider list's own group of 220 pieces, as the plan says. Before, it used the strict group of 272 and gave +97. The strict number did not change.
