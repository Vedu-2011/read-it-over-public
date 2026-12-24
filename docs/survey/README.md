# State math test survey

I measured 74 math test PDFs posted for 22 states and DC. 24 of the 74 carry spoken words for even one piece of math.
This is a tag count, not a screen reader test. Read RESULTS.md for the counts and their limits, METHOD.md for the rules
(written before the first download) and CODEBOOK.md for the columns.

    python3 build.py --check          # does RESULTS.md still match survey.csv?
    python3 tools/make_survey.py      # rebuild survey.csv from picks/, counts.json, hand.json and second_route.json

The PDFs themselves are not here. survey.csv has every link and sha256.
