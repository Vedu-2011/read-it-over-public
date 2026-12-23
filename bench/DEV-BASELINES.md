# DEV baselines

Run `python -m bench.baselines` with the packages in [data/requirements.txt](../data/requirements.txt). Both baselines receive the same labeled expression boxes. The stored-order baseline uses the PDF's Alt or ActualText when available and falls back to drawing order. The layout baseline uses pdfminer layout lines clipped to those boxes. I removed Alt and ActualText from the in-memory Massachusetts PDF for both baselines because the publisher's Alt supplies the answer key. A check found all 36,307 stored glyph records preserved by that removal.

The DEV material is 103 publisher labels extracted from [Massachusetts Grade 10, 2024](https://www.doe.mass.edu/mcas/2024/release/g10-math.pdf) and five fractions I transcribed from the page image of Question 16, PDF page 9, in [New York Grade 3, 2023](https://www.nysedregents.org/ei/math/2023/2023-released-items-math-g3.pdf). The Massachusetts 2024 grades 3–8 PDFs contain release information only.

An answer is any nonempty output. Both deterministic baselines assert each emitted answer at confidence 1.0, so every wrong answer is counted as wrong-but-confident at the scorer's 0.90 threshold. Confidence intervals use 2,000 bootstrap resamples of whole documents and seed 20261222. With two DEV documents, the intervals are descriptive and a one-document row repeats its observed result in every resample. The baselines tied overall and in every reported kind.

## Overall and by document

| Material | Baseline | Labeled | Answered | Exact | Accuracy on answered [95% CI] | Coverage [95% CI] | Wrong-but-confident [95% CI] |
|---|---|---:|---:|---:|---:|---:|---:|
| ma2024g10 | stored order | 103 | 103 | 32 | 31.1% [31.1%, 31.1%] | 100.0% [100.0%, 100.0%] | 71 [71, 71] |
| ma2024g10 | layout text | 103 | 103 | 32 | 31.1% [31.1%, 31.1%] | 100.0% [100.0%, 100.0%] | 71 [71, 71] |
| ny2023g3 | stored order | 5 | 5 | 0 | 0.0% [0.0%, 0.0%] | 100.0% [100.0%, 100.0%] | 5 [5, 5] |
| ny2023g3 | layout text | 5 | 5 | 0 | 0.0% [0.0%, 0.0%] | 100.0% [100.0%, 100.0%] | 5 [5, 5] |
| Combined DEV | stored order | 108 | 108 | 32 | 29.6% [0.0%, 31.1%] | 100.0% [100.0%, 100.0%] | 76 [10, 142] |
| Combined DEV | layout text | 108 | 108 | 32 | 29.6% [0.0%, 31.1%] | 100.0% [100.0%, 100.0%] | 76 [10, 142] |

## Combined DEV by kind

| Kind | Baseline | Labeled | Answered | Exact | Accuracy on answered [95% CI] | Coverage [95% CI] | Wrong-but-confident [95% CI] |
|---|---|---:|---:|---:|---:|---:|---:|
| fraction | stored order | 25 | 25 | 0 | 0.0% [0.0%, 0.0%] | 100.0% [100.0%, 100.0%] | 25 [10, 40] |
| fraction | layout text | 25 | 25 | 0 | 0.0% [0.0%, 0.0%] | 100.0% [100.0%, 100.0%] | 25 [10, 40] |
| mixed number | stored order | 1 | 1 | 0 | 0.0% [0.0%, 0.0%] | 100.0% [100.0%, 100.0%] | 1 [0, 2] |
| mixed number | layout text | 1 | 1 | 0 | 0.0% [0.0%, 0.0%] | 100.0% [100.0%, 100.0%] | 1 [0, 2] |
| exponent | stored order | 11 | 11 | 0 | 0.0% [0.0%, 0.0%] | 100.0% [100.0%, 100.0%] | 11 [0, 22] |
| exponent | layout text | 11 | 11 | 0 | 0.0% [0.0%, 0.0%] | 100.0% [100.0%, 100.0%] | 11 [0, 22] |
| root | stored order | 0 | 0 | 0 | — | — | 0 [—] |
| root | layout text | 0 | 0 | 0 | — | — | 0 [—] |
| equation | stored order | 66 | 66 | 27 | 40.9% [40.9%, 40.9%] | 100.0% [100.0%, 100.0%] | 39 [0, 78] |
| equation | layout text | 66 | 66 | 27 | 40.9% [40.9%, 40.9%] | 100.0% [100.0%, 100.0%] | 39 [0, 78] |

Five other mathematics labels are included in the overall counts. The root row has no eligible labels.
