import unittest

from bench.label_agree import compare, loose


def row(id_, box, speech, kind="other", page=1):
    return {"doc": "d", "page": page, "id": id_, "bbox": box, "speech": speech, "kind": kind}


class LabelAgree(unittest.TestCase):
    def test_grouping_words_do_not_count_as_a_speech_difference(self):
        self.assertEqual(loose("12 divided by open parenthesis negative 4 close parenthesis"),
                         loose("twelve divided by negative four"))

    def test_counts_matches_and_one_sided_labels(self):
        first = [row("a", [0, 0, 10, 10], "1 plus 2"), row("b", [50, 50, 60, 60], "x")]
        second = [row("z", [0, 0, 10, 11], "one plus two"), row("y", [0, 0, 10, 10], "q", page=2)]
        counts, disagreements = compare(first, second)
        self.assertEqual((counts["matched"], counts["full_agree"]), (1, 1))
        self.assertEqual((counts["only_pass1"], counts["only_pass2"]), (1, 1))
        self.assertEqual(sorted(d["type"] for d in disagreements), ["only_pass1", "only_pass2"])

    def test_kind_difference_is_a_disagreement(self):
        counts, disagreements = compare([row("a", [0, 0, 10, 10], "1 over 2", "fraction")],
                                        [row("a", [0, 0, 10, 10], "1 over 2", "other")])
        self.assertEqual((counts["kind_same"], counts["speech_exact"], len(disagreements)), (0, 1, 1))


if __name__ == "__main__":
    unittest.main()
