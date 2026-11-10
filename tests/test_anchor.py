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


CHUNKS = [
    {
        "id": "osha-brake-clutch-asbestos#5",
        "doc": "osha-brake-clutch-asbestos",
        "body": "8. Dry brushing is prohibited.",
    }
]
PAGE = "8. Dry brushing is pro-\nhibited.\n"


def row(**changes):
    base = {
        "id": "a03",
        "text": "can i dry brush the brake parts",
        "gold": ["osha-brake-clutch-asbestos#5"],
        "answer": "prohibited",
        "quote": "Dry brushing is prohibited.",
        "page": 3,
    }
    return {**base, **changes}


class Problems(unittest.TestCase):
    def test_a_sound_row_has_none(self):
        self.assertEqual(anchor.problems([row()], CHUNKS, PAGE, omitted=()), [])

    def test_each_error_is_named(self):
        cases = [
            ({"quote": "Dry brushing is allowed."}, "not in the source"),
            ({"answer": "allowed"}, "not in the quote"),
            ({"gold": ["shop-safety#1"]}, "gold"),
            ({"gold": []}, "gold"),
            ({"page": 9}, "page"),
            ({"checked_by": "Travis"}, "go together"),
        ]
        for changes, expected in cases:
            with self.subTest(changes=changes):
                found = anchor.problems([row(**changes)], CHUNKS, PAGE, omitted=())
                self.assertTrue(any(expected in line for line in found), found)

    def test_a_missing_field_is_named(self):
        broken = row()
        del broken["quote"]
        self.assertIn("quote", anchor.problems([broken], CHUNKS, PAGE, omitted=())[0])


if __name__ == "__main__":
    unittest.main()
