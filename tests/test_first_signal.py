import unittest

from evals import first_signal


def row(id, gold, shortlist, options, state, claude, kind="direct", type="step"):
    return {
        "id": id,
        "kind": kind,
        "type": type,
        "gold": gold,
        "shortlist": shortlist,
        "jev": {"options": options, "state": state},
        "claude": claude,
    }


def jev(pick, type="step", **extra):
    return {"pick": pick, "type": type, **extra}


RESULTS = [
    # found everywhere
    row(
        "a",
        ["x#1"],
        ["x#1", "x#2"],
        jev("x#1"),
        jev("x#1", answerable=0.9),
        {"pick": "x#1"},
    ),
    # in the shortlist but not first; one Jev shape picks wrong, the other says none; Claude right
    row(
        "b",
        ["x#3", "x#4"],
        ["x#2", "x#4"],
        jev("x#2", type="task"),
        jev(None, answerable=0.2),
        {"pick": "x#3"},
    ),
    # the shortlist is empty, so Jev is never asked; Claude errors
    row(
        "c",
        ["x#5"],
        [],
        {"pick": None, "type": None, "skipped": True},
        {"pick": None, "type": None, "skipped": True},
        {"pick": None, "error": "HTTP 529"},
    ),
    # unanswerable: one shape answers anyway, Claude stays silent
    row(
        "u",
        [],
        ["x#2"],
        jev("x#2", type="other"),
        jev(None, type="other", answerable=0.1),
        {"pick": None},
        kind="unanswerable",
        type="other",
    ),
    # unanswerable with a Jev error in one shape
    row(
        "v",
        [],
        ["x#9"],
        {"pick": None, "type": None, "error": "Invalid: no answers"},
        jev(None, type="step", answerable=0.3),
        {"pick": "x#9"},
        kind="unanswerable",
        type="other",
    ),
]


class Summarise(unittest.TestCase):
    def setUp(self):
        self.s = first_signal.summarise(RESULTS)

    def test_rows_are_split_by_whether_an_answer_exists(self):
        self.assertEqual(
            (self.s["rows"], self.s["answerable"], self.s["unanswerable"]), (5, 3, 2)
        )

    def test_shortlist_recall_counts_any_gold_chunk_anywhere_in_the_shortlist(self):
        self.assertEqual(self.s["shortlist_recall"], (2, 3))

    def test_keyword_top_one_counts_only_the_first_shortlist_entry(self):
        self.assertEqual(self.s["keyword_top1"], (1, 3))

    def test_a_jev_pick_is_right_when_it_is_any_gold_chunk_and_a_skipped_row_is_a_miss(
        self,
    ):
        self.assertEqual(self.s["jev_pick"], {"options": (1, 3), "state": (1, 3)})

    def test_claude_errors_leave_the_rate_and_are_counted_apart(self):
        self.assertEqual(self.s["claude_pick"], (2, 2))
        self.assertEqual(self.s["errors"]["claude"], 1)

    def test_jev_errors_leave_the_rate_and_are_counted_apart(self):
        self.assertEqual(self.s["errors"], {"options": 1, "state": 0, "claude": 1})
        self.assertEqual(self.s["answered_unanswerable"]["options"], (1, 1))

    def test_unanswerable_rows_that_got_an_answer_anyway_are_counted_per_arm(self):
        self.assertEqual(
            self.s["answered_unanswerable"],
            {"options": (1, 1), "state": (0, 2), "claude": (1, 2)},
        )

    def test_type_is_scored_only_where_jev_was_asked_and_answered(self):
        self.assertEqual(self.s["type_right"], {"options": (2, 3), "state": (3, 4)})

    def test_misses_are_named_so_they_can_be_read(self):
        self.assertEqual(
            self.s["misses"],
            {
                "shortlist": ["c"],
                "options": ["b", "c"],
                "state": ["b", "c"],
                "claude": [],
            },
        )

    def test_the_answerable_signal_is_listed_for_both_kinds_of_row(self):
        self.assertEqual(
            self.s["answerable_signal"],
            {"answerable": [0.2, 0.9], "unanswerable": [0.1, 0.3]},
        )

    def test_a_run_with_no_answerable_row_is_refused(self):
        with self.assertRaises(ValueError):
            first_signal.summarise([r for r in RESULTS if not r["gold"]])


def six_rows(pick=lambda i: f"x#{i}", type=lambda i: ("step", "task")[i % 2]):
    """Six answerable rows whose expected type alternates, answered by `pick` and `type`."""
    return [
        row(
            str(i),
            [f"x#{i}"],
            [f"x#{i}"],
            jev(pick(i), type=type(i)),
            jev(pick(i), type=type(i), answerable=0.5),
            {"pick": pick(i)},
            type=("step", "task")[i % 2],
        )
        for i in range(6)
    ]


class Degenerate(unittest.TestCase):
    def test_a_varied_run_passes(self):
        first_signal.check_degenerate(six_rows())

    def test_one_pick_for_every_row_is_refused(self):
        with self.assertRaises(RuntimeError):
            first_signal.check_degenerate(six_rows(pick=lambda i: "x#0"))

    def test_none_for_every_row_is_refused(self):
        with self.assertRaises(RuntimeError):
            first_signal.check_degenerate(six_rows(pick=lambda i: None))

    def test_one_type_label_for_every_row_is_refused(self):
        with self.assertRaises(RuntimeError):
            first_signal.check_degenerate(six_rows(type=lambda i: "step"))

    def test_a_handful_of_rows_is_too_few_to_call_degenerate(self):
        first_signal.check_degenerate(six_rows(pick=lambda i: "x#0")[:3])


class Report(unittest.TestCase):
    def test_the_report_names_each_of_the_three_numbers_with_its_interval(self):
        text = first_signal.report(first_signal.summarise(RESULTS))
        for part in (
            "Shortlist recall at 12",
            "2/3 = 67%",
            "Jev top pick",
            "Whole corpus in one Claude prompt",
            "2/2 = 100%",
        ):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
