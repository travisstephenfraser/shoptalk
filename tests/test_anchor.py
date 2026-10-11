import unittest

from evals import anchor

SOURCE = "MASTHEAD\nDry brushing is pro-\nhibited.\n3\nUse a HEPA-filtered vacuum.\n"
OMIT = ((1, 1),)


class Squash(unittest.TestCase):
    def test_line_breaks_hyphens_and_page_numbers_do_not_matter(self):
        self.assertEqual(
            anchor.squash(anchor.body_text(SOURCE, OMIT)),
            "Drybrushingisprohibited.UseaHEPAfilteredvacuum.",
        )

    def test_omitted_lines_are_counted_from_one(self):
        self.assertNotIn("MASTHEAD", anchor.body_text(SOURCE, OMIT))
        self.assertIn("MASTHEAD", anchor.body_text(SOURCE, ()))


class Missing(unittest.TestCase):
    def test_a_line_that_is_in_the_source_is_not_reported(self):
        self.assertEqual(
            anchor.missing(["Dry brushing is prohibited."], SOURCE, OMIT), []
        )

    def test_a_changed_word_is_reported(self):
        changed = ["Dry brushing is allowed."]
        self.assertEqual(anchor.missing(changed, SOURCE, OMIT), changed)


if __name__ == "__main__":
    unittest.main()
