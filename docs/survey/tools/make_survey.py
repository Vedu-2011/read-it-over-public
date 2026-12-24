"""Join picks/ (what was chosen), counts.json (what the script counted) and hand.json (what I decided by looking) into survey.csv."""
import csv, glob, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rd = lambda n: json.load(open(os.path.join(ROOT, n)))
counts, hand, second = rd("counts.json"), rd("hand.json"), rd("second_route.json")
NAMES = dict(zip("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(),
    "Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,District of Columbia,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming".split(",")))
COLS = """state state_name grade status reason title kind course year linked_from pdf_url date_checked sha256 bytes pages tagged marked_flag structure_tags
formula_tags formula_with_alt formula_with_actualtext formula_with_words figure_tags figures_with_alt other_tags_with_words marked_text_with_words mathml_attached
pages_no_text pages_blank plain_picture_file producer creator pdf_made sealed figure_alt_is_math_by_hand other_words_are_math_by_hand spoken_math close_call
second_route_check other_versions_seen note""".split()
yn = lambda b: "yes" if b else "no"
rows = []
for f in sorted(glob.glob(os.path.join(ROOT, "picks", "*.json"))):
    p = json.load(open(f))
    for g in ("3", "5", "8", "HS"):
        s = p["slots"][g]
        r = dict.fromkeys(COLS, "")
        r.update(state=p["state"], state_name=NAMES[p["state"]], grade=g, status=s["status"], reason=s.get("reason", ""),
                 other_versions_seen=s.get("other_versions", ""), date_checked=p["checked"])
        if s["status"] == "picked":
            d = counts[s["pdf_url"]]; h = d["sha256"][:8]; e = hand.get(h, {})
            words = d["figures_with_alt"] or d["other_tags_with_words"] or d["marked_text_with_words"]
            if d["sealed"]:
                fig, oth, note = "not looked at" if d["figures_with_alt"] else "none", "not looked at" if d["other_tags_with_words"] or d["marked_text_with_words"] else "none", "Sealed for another part of this project: tags counted, no page opened."
            else:
                assert not words or e, (p["state"], g, h, "has words but no hand decision")
                fig, oth, note = e.get("figure_alt_is_math", "none"), e.get("other_words_are_math", "none"), e.get("note", "")
                assert (fig == "none") == (d["figures_with_alt"] == 0), (h, fig)
                if oth == "none" and d["other_tags_with_words"] + d["marked_text_with_words"]: oth = "no"
            if d["formula_with_words"] or d["mathml_tags"] or d["mathml_files"] or "yes" in (fig, oth): spoken = "YES"
            elif "not looked at" in (fig, oth) or d["encrypted"] or d["pages_unreadable"]: spoken = "CAN'T TELL"
            else: spoken = "NO"
            r.update(title=s["title"], kind=s["kind"], course=s.get("course", ""), year=s["year"], linked_from=s["linked_from"], pdf_url=s["pdf_url"], date_checked=d["checked"],
                sha256=d["sha256"], bytes=d["bytes"], pages=d["pages"], tagged=yn(d["tagged"]), marked_flag=yn(d["marked"]), structure_tags=d["structure_tags"],
                **{k: d[k] for k in ("formula_tags", "formula_with_alt", "formula_with_actualtext", "formula_with_words", "figure_tags", "figures_with_alt", "other_tags_with_words", "marked_text_with_words", "pages_no_text", "pages_blank", "producer", "creator")},
                mathml_attached=yn(d["mathml_tags"] or d["mathml_files"]), plain_picture_file=yn(d["pages_no_text"] >= 0.9 * d["pages"]), pdf_made=d["pdf_created"], sealed=yn(d["sealed"]),
                figure_alt_is_math_by_hand=fig, other_words_are_math_by_hand=oth, spoken_math=spoken, close_call=e.get("close_call") or "no",
                second_route_check=second.get(d["sha256"], ""), note=" ".join(x for x in (note, s.get("note", "")) if x))
        assert None not in r.values(), (p["state"], g)
        rows.append(r)
assert len(rows) == 204
with open(os.path.join(ROOT, "survey.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
