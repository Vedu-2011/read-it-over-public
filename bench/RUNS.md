# Frozen benchmark runs

The scorer appends one start and one completion or failure line per run, with the Pacific time, git commit and invocation ID. A start without an outcome means the process was interrupted. The log never records frozen speech or page content.

- 2026-12-22T15:26:39-08:00 · `51552c2259cbe7f0290997f41ce581cdd3b291d5` · `c7ab346634f347dba33d15dafdd07633` · Frozen A label counts · started
- 2026-12-22T15:26:47-08:00 · `51552c2259cbe7f0290997f41ce581cdd3b291d5` · `c7ab346634f347dba33d15dafdd07633` · Frozen A label counts · completed
- 2026-12-24T10:08:00-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `a5d26f9b103540c8ad99847b5d5159cb` · Frozen set A · inputs checked, 328 labels
- 2026-12-24T10:08:00-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `dc22affad91a4433b04ede93c5baf518` · Frozen set B · inputs checked, 72 labels
- 2026-12-24T10:08:00-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `593378f09d7f465b912dd022bc15410b` · Frozen set C · inputs checked, 208 labels
- 2026-12-24T10:08:41-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `a99a8ad586fe4d56b2e31c5223916d23` · Frozen set A · inputs checked, 328 labels
- 2026-12-24T10:08:41-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `eb275d32a8a845a6b5cf02a5bf2892d1` · Frozen set B · inputs checked, 72 labels
- 2026-12-24T10:08:41-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `3b9bd778e5a243ceba29465e6c33475e` · Frozen set C · inputs checked, 208 labels
- 2026-12-24T10:08:41-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `782c79ede8454d28bca96cf4e7721e98` · Frozen engine rules@2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201 set A · started
- 2026-12-24T10:08:47-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `782c79ede8454d28bca96cf4e7721e98` · Frozen engine rules@2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201 set A · readings saved 362e648dd62c73b14e2a7a53e0a06fb74246be7adf8a7e1d8e52f9fd6bff6f80
- 2026-12-24T10:08:54-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `782c79ede8454d28bca96cf4e7721e98` · Frozen engine rules@2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201 set A · completed
- 2026-12-24T10:08:54-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `8f89d149a7044d87b23ccdc3c30859b1` · Frozen engine rules@2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201 set B · started
- 2026-12-24T10:08:55-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `8f89d149a7044d87b23ccdc3c30859b1` · Frozen engine rules@2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201 set B · readings saved bc8e8e1bb7fd7edf1bb1b4c03e27b3cdaa2a2abbcdc1aa58831ac34aba21b528
- 2026-12-24T10:08:56-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `8f89d149a7044d87b23ccdc3c30859b1` · Frozen engine rules@2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201 set B · completed
- 2026-12-24T10:08:56-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `fb087e8063be41e88c001ec23f27eb1e` · Frozen engine rules@2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201 set C · started
- 2026-12-24T10:08:58-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `fb087e8063be41e88c001ec23f27eb1e` · Frozen engine rules@2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201 set C · readings saved f5d32655ac155ee820dbf55151921387fe87fec7aedac185798073bbaf9cabea
- 2026-12-24T10:09:00-08:00 · `ce29f9dee4e098be1a4d1de8d61160410f618655` · `fb087e8063be41e88c001ec23f27eb1e` · Frozen engine rules@2b29e7a9d40e3f6399f4a4e591ad2eda5e9de201 set C · completed
- 2026-12-25T00:54:17-08:00 · `7e93ea007787f4193bcd400d54853775c4b4bd37` · Fair test (bench/fair_test.py), sets A, B, C · prompt file engine/dev/plain_ai.py at `000b4bbfd5418bfeef7543ceaa90d2993d0138c7` · model claude-opus-5-6, effort medium · cap $5 · one run, reported whatever it shows. The simple baselines are scored first; the two Claude rows come from one later `ask` run with this same scorer. Two word rules, both fixed here before any score: the practice rule, and the same rule after the final test's own wording list.
