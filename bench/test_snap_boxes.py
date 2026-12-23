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


if __name__ == "__main__":
    unittest.main()
