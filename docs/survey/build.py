"""Rebuild RESULTS.md from survey.csv.

  python3 build.py           write RESULTS.md
  python3 build.py --check   say whether RESULTS.md matches survey.csv, change nothing
"""
import csv, os, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "survey.csv"), newline="")))
picked = [r for r in rows if r["status"] == "picked"]
files = list({r["sha256"]: r for r in picked}.values())
n = len(files)
count = lambda test, group=files: sum(1 for r in group if test(r))
is_yes = lambda r: r["spoken_math"] == "YES"
is_no = lambda r: r["spoken_math"] == "NO"
is_unknown = lambda r: r["spoken_math"] == "CAN'T TELL"
tagged = lambda r: r["tagged"] == "yes"

def join(names):
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


places = sorted({r["state_name"] for r in rows})
reached = sorted({r["state_name"] for r in picked})
missing = [p for p in places if p not in reached]
by = defaultdict(list)
for r in rows:
    by[r["state_name"]].append(r)
distinct = lambda p: list({r["sha256"]: r for r in by[p] if r["status"] == "picked"}.values())

yes, no, unknown = count(is_yes), count(is_no), count(is_unknown)
close = count(lambda r: is_yes(r) and r["close_call"] == "yes")
ntag, npic = count(tagged), count(lambda r: r["plain_picture_file"] == "yes")
with_formula = [r for r in files if int(r["formula_tags"])]
formula_tags = sum(int(r["formula_tags"]) for r in files)
formula_words = sum(int(r["formula_with_words"]) for r in files)
yes_places = [p for p in reached if any(is_yes(r) for r in distinct(p))]
all_yes = [p for p in reached if all(is_yes(r) for r in distinct(p))]
dc = "District of Columbia"
where = f"{len(reached) - (dc in reached)} states" + (" and DC" if dc in reached else "")
recent = [r for r in files if r["year"] in ("2025", "2026")]
status = Counter(r["status"] for r in rows)
closed = [p for p in missing if any(r["status"] == "not_reachable" for r in by[p])]
nofile = [p for p in missing if p not in closed]
sc = count(lambda r: r["state"] == "SC", recent)
no_ri = [r for r in files if r["state"] != "RI"]
search_only = [r for r in files if not r["linked_from"].startswith("http")]
search_places = join(sorted({r["state_name"] for r in search_only}))
beside = sorted({r["state_name"] for r in picked if any(w in r["other_versions_seen"].lower() for w in ("braille", "large print", "large type", "text-to-speech", "human reader"))})
assert yes + no + unknown == n and all(r["second_route_check"] == "match" for r in files)


def get(state, grade):
    return next(r for r in picked if r["state"] == state and r["grade"] == grade)


def link(r):
    return f"[{r['title']}]({r['pdf_url']})"


table = ["| Place | PDFs measured | Tagged | With any spoken math | Can't tell | Formula tags with words | Slots with no PDF |",
         "| --- | --- | --- | --- | --- | --- | --- |"]
for p in reached:
    d = distinct(p)
    f, w = sum(int(r["formula_tags"]) for r in d), sum(int(r["formula_with_words"]) for r in d)
    gaps = [f"{r['grade']} ({r['status'].replace('_', ' ').replace('pdf', 'PDF')})" for r in by[p] if r["status"] != "picked"]
    table.append(f"| {p} | {len(d)} | {count(tagged, d)} | {count(is_yes, d)} | {count(is_unknown, d)} | {f'{w} of {f}' if f else 'no Formula tags'} | {', '.join(gaps) or 'none'} |")
table.append(f"| **All {len(reached)} places** | **{n}** | **{ntag}** | **{yes}** | **{unknown}** | **{formula_words} of {formula_tags}** | **{len(rows) - len(picked) - 4 * len(missing)}** |")

il, pa, nv, ore, me, wa, ma = get("IL", "8"), get("PA", "HS"), get("NV", "8"), get("OR", "HS"), get("ME", "HS"), get("WA", "8"), get("MA", "5")
assert not any(r["sealed"] == "yes" for r in (il, pa, nv, ore, me, wa, ma))

text = f"""# Results: do posted state math tests carry spoken math?

Checked {min(r['date_checked'] for r in picked)}. Every count here is rebuilt from survey.csv by build.py. The rules are in METHOD.md.

## The headline
**I measured {n} math test PDFs posted for {where}. {yes} of the {n} carry spoken math for even one piece of math.**

- {no} of {n} carry none that I could count under the rules. For {unknown} of {n} I can't tell, because they are sealed test files for another part of this project and I may not look at their pictures.
- {ntag} of {n} are tagged. {n - ntag} of {n} have no tags at all.
- {npic} of {n} are plain pictures from start to finish. Every file has some real text in it. But in some, such as Nevada's and Oregon's, each question is a picture.
- {len(with_formula)} of {n} use the Formula tag, the PDF tag made for math. Those {len(with_formula)} files are from {join(sorted({r['state_name'] for r in with_formula}))}, and all {formula_words} of their {formula_tags} Formula tags have words.
- {count(lambda r: r['mathml_attached'] == 'yes')} of {n} have MathML.
- By place: {len(yes_places)} of the {len(reached)} places have at least one PDF with spoken math, and in {len(all_yes)} ({join(all_yes)}) every PDF I measured has some.

**How firm is {yes}?** {close} of the {yes} are close calls that rest on one or two pictures or symbols. Without them it is {yes - close} of {n}. If all {unknown} files I could not judge turned out to be yes, it would be {yes + unknown} of {n}.

"Spoken math" means the file stores words for a piece of math, so reading software has something to say. One fraction with words is enough for a yes. A yes does not mean all the math in the file has words.

## What was measured
- One PDF for each of four slots (grade 3, grade 5, grade 8 and high school) in 50 states and DC. That is {len(rows)} slots. Grades 4, 6 and 7 were not measured.
- {len(picked)} slots were filled, by {n} different PDFs. (Washington has one booklet for grades 3 to 5.)
- {status['not_reachable']} slots were not reachable by my rules: the state's site, or the testing site it sends people to, answered with a block or a bot check, could not be read, or asks crawlers to stay out. I did not work around any of these.
- {status['no_pdf_found']} slots had no PDF that I could find. Some of those states use a national college entrance test in high school, which I did not count.
- The PDFs are sample questions ({count(lambda r: r['kind'] == 'sample_items')}), released questions ({count(lambda r: r['kind'] == 'released_items')}), practice tests ({count(lambda r: r['kind'] == 'practice_test')}), scoring guides that print the questions ({count(lambda r: r['kind'] == 'scoring_guide')}) and full released tests ({count(lambda r: r['kind'] == 'released_test')}).
- They were not all made recently. {len(recent)} of {n} have 2025 or 2026 as their latest printed year, and {count(is_yes, recent)} of those {len(recent)} carry spoken math. The {len(recent)} include {sc} South Carolina files whose questions are from 2015 and were matched to newer standards.

## By state
{chr(10).join(table)}

The tagged and spoken math columns count different PDFs once each. The reason for every empty slot is in survey.csv.

**No PDF measured in {len(missing)} places.**
- Not reachable by my rules ({len(closed)}): {join([p + (" (high school: no PDF found)" if any(r["status"] == "no_pdf_found" for r in by[p]) else "") for p in closed])}.
- Reached, but no PDF found ({len(nofile)}): {join(nofile)}.

These lists are about my search. They do not say what those states post.

## Five real examples
1. **Every Formula tag has words.** Illinois, {link(il)}. {il['formula_with_words']} of {il['formula_tags']} Formula tags have words.
2. **Math saved as pictures, with words on the pictures.** Pennsylvania, {link(pa)}. No Formula tags, but {pa['figures_with_alt']} of {pa['figure_tags']} figures have words, and expressions and fractions are among them.
3. **The whole question is one picture, and its words read the question out.** Nevada sends people to Smarter Balanced, which posts {link(nv)}. {nv['figures_with_alt']} of {nv['figure_tags']} figures have words.
4. **The words send you to another version.** Oregon, {link(ore)}. {ore['figures_with_alt']} of {ore['figure_tags']} figures have words, but the ones on the question pictures name the question and say the full content is best viewed on the online portal with text-to-speech or a screen reader. They do not read the math, so this file is a no. (It prints questions in English and again in Spanish, so most pictures are counted twice.) The math may well be spoken on that portal. I did not test it.
5. **No tags at all.** Maine, {link(me)}. {me['pages']} pages with text and {me['structure_tags']} tags. The page it is linked from has an online sampler and mentions a text-to-speech resource.

Two more things worth knowing:
- **Having words is not the same as having the right words.** In Washington's {link(wa)}, a picture on page 2 shows two fifths plus four fifths. Its words say two fourths plus five fourths. I counted it as a yes, because this survey counts words and does not grade them.
- **A yes can be thin.** In Massachusetts' {link(ma)}, the only spoken math is the reference sheet on page 5. Most other pictures say only "A graphic is shown." That is one of the {close} close calls.

## Limits
- **This is a tag count, not a screen reader test.** I did not listen to any file. Plain typed math such as 3 + 4 may read fine with no tag, and a tag with words may still be skipped by some software.
- **States offer other versions.** Beside the PDFs in {len(beside)} places ({join(beside)}) I noticed at least one of these: braille, large print, text-to-speech or human reader versions. Others may have them where I did not look (column `other_versions_seen`). A no here is about one PDF. It never means that a state gives blind students nothing.
- **These are practice and released files, not the live test.** What students get on test day may be different.
- **It is one PDF per slot, picked by a written rule.** It is not a random sample or a full list of what states post, so {yes} of {n} should not be stretched to all state tests. {len(missing)} of {len(places)} places have no PDF in it.
- **Some files are near copies of each other.** Rhode Island's test uses Massachusetts questions, and in grades 3, 5 and 8 all but three or four pages have the same text. Without Rhode Island it is {count(is_yes, no_ri)} of {len(no_ri)}.
- **{len(search_only)} PDFs came from a web search only** ({search_places}). They sit on the state's site or its testing vendor's site, but I saw no page linking to them, so they may be files the state no longer points people to.
- **Some files are old.** The newest PDF I could reach is sometimes from years ago, while the state's current practice test is online.
- **The three Nevada files are Smarter Balanced guides**, made by a group of states. Other member states may use the same guides. I counted them only where a state page I could read led me to them.
- **A written rule decides what is math.** Graphs, shapes and tables with good descriptions are not counted as spoken math here. The "by hand" decisions were made by an AI model (Claude) looking at the pages and the stored words, not by a teacher or a blind reader. They are in their own columns so anyone can disagree.
- **It says nothing about whether any state follows any law.**

## How it was checked
- Every PDF was counted by two programs, one built on pypdf and one on pikepdf. I compared pages, tagged or not, all tags, Formula tags, Formula tags with words, figures with words and pages with no text. All {count(lambda r: r['second_route_check'] == 'match')} files matched, including 10 picked by a random seed that was fixed before the first download.
- A fresh AI reviewer, which had not seen the counting, downloaded 12 random rows again from the live links and counted them with its own program. All 12 matched. It also read every sentence here, and the wording and one status (Georgia) were fixed after that. No person has checked the table yet.
"""

if __name__ == "__main__":
    path = os.path.join(HERE, "RESULTS.md")
    if "--check" in sys.argv:
        same = open(path).read() == text
        print("RESULTS.md matches survey.csv" if same else "RESULTS.md does NOT match survey.csv")
        sys.exit(not same)
    open(path, "w").write(text)
    print(f"wrote RESULTS.md: {yes} of {n}")
