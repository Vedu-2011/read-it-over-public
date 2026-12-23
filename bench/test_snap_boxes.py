import unittest

from bench.snap_boxes import snap


class SnapBoxes(unittest.TestCase):
    def test_union_of_glyphs_whose_centres_are_inside(self):
        glyphs = [(100, 200, 106, 210), (107, 200, 113, 210), (300, 200, 306, 210)]
        self.assertEqual(snap([98, 195, 120, 215], glyphs), [100, 200, 113, 210])

    def test_keeps_drawn_box_when_no_glyph_is_inside(self):
        self.assertEqual(snap([10, 10, 20, 20], [(300, 200, 306, 210)]), [10, 10, 20, 20])

    def test_margin_catches_a_glyph_just_outside_the_drawn_edge(self):
        self.assertEqual(snap([100, 200, 110, 210], [(109, 201, 113, 209)]), [109, 201, 113, 209])

    def test_fraction_bar_inside_the_box_widens_it(self):
        glyphs = [(104, 190, 110, 198)]
        bar = (100, 199, 114, 200)
        self.assertEqual(snap([98, 185, 116, 215], glyphs, [bar]), [100, 190, 114, 200])

    def test_rule_wider_than_the_box_is_ignored(self):
        glyphs = [(104, 190, 110, 198)]
        table_line = (50, 199, 400, 200)
        self.assertEqual(snap([98, 185, 116, 215], glyphs, [table_line]), [104, 190, 110, 198])


if __name__ == "__main__":
    unittest.main()
