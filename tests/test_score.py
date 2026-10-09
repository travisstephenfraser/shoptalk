import unittest

from evals import score


class Wilson(unittest.TestCase):
    def test_sixteen_of_twenty_is_58_to_92_percent(self):
        low, high = score.wilson(16, 20)
        self.assertAlmostEqual(low, 0.584, places=3)
        self.assertAlmostEqual(high, 0.919, places=3)

    def test_eight_of_ten_is_49_to_94_percent(self):
        low, high = score.wilson(8, 10)
        self.assertAlmostEqual(low, 0.490, places=3)
        self.assertAlmostEqual(high, 0.943, places=3)

    def test_the_interval_stays_inside_zero_to_one_at_the_edges(self):
        self.assertEqual(score.wilson(0, 10)[0], 0.0)
        self.assertEqual(score.wilson(10, 10)[1], 1.0)

    def test_no_rows_is_an_error_not_a_rate(self):
        with self.assertRaises(ValueError):
            score.wilson(0, 0)

    def test_more_hits_than_rows_is_an_error(self):
        with self.assertRaises(ValueError):
            score.wilson(3, 2)


class Rate(unittest.TestCase):
    def test_a_rate_line_shows_the_count_the_percent_and_the_interval(self):
        self.assertEqual(score.rate(16, 20), "16/20 = 80% (58 to 92)")

    def test_a_rate_over_no_rows_says_so(self):
        self.assertEqual(score.rate(0, 0), "0/0 (no rows)")


class Pick(unittest.TestCase):
    TAGS = {"p_aa": "oil-change#3", "p_ab": "oil-change#8"}

    def test_the_chosen_tag_maps_back_to_its_chunk(self):
        self.assertEqual(score.picked({"choice": "p_ab"}, self.TAGS), "oil-change#8")

    def test_none_means_no_chunk(self):
        self.assertIsNone(score.picked({"choice": "none"}, self.TAGS))


class FirstCited(unittest.TestCase):
    IDS = ["oil-change#3", "oil-change#8"]

    def test_the_first_citation_names_the_chunk(self):
        content = [
            {"type": "text", "text": "Tighten it to "},
            {
                "type": "text",
                "text": "30 ft-lb.",
                "citations": [
                    {
                        "type": "char_location",
                        "document_index": 0,
                        "cited_text": "30 ft-lb",
                    }
                ],
            },
            {
                "type": "text",
                "text": " A new washer each time.",
                "citations": [
                    {
                        "type": "char_location",
                        "document_index": 1,
                        "cited_text": "seals once",
                    }
                ],
            },
        ]
        self.assertEqual(score.first_cited(content, self.IDS), "oil-change#3")

    def test_an_answer_with_no_citation_names_no_chunk(self):
        self.assertIsNone(
            score.first_cited([{"type": "text", "text": "NONE"}], self.IDS)
        )
        self.assertIsNone(score.first_cited([], self.IDS))

    def test_a_citation_pointing_past_the_documents_names_no_chunk(self):
        content = [
            {
                "type": "text",
                "text": "x",
                "citations": [{"type": "char_location", "document_index": 7}],
            }
        ]
        self.assertIsNone(score.first_cited(content, self.IDS))


if __name__ == "__main__":
    unittest.main()
