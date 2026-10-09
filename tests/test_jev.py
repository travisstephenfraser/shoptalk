import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import jev

KEY = "fake-key-for-tests-0123456789"
PROMPT = {
    "version": "ask-test",
    "type": {
        "instructions": "What kind of question is it?",
        "criteria": {
            "train": "a",
            "task": "b",
            "step": "c",
            "hazard": "d",
            "other": "e",
        },
    },
    "passage": {
        "instructions": "Which passage answers it?",
        "none": "None of the passages answers it.",
    },
    "answerable": {"instructions": "Does at least one passage answer it?"},
}
CHUNKS = [
    {
        "id": "oil-change#3",
        "doc": "oil-change",
        "title": "Engine oil and filter change",
        "vehicle": "Tarn sedan",
        "section": "2. Drain",
        "type": "step",
        "body": "Tighten the drain plug to 30 ft-lb.",
    },
    {
        "id": "oil-change#8",
        "doc": "oil-change",
        "title": "Engine oil and filter change",
        "vehicle": "Tarn sedan",
        "section": "Why the crush washer is replaced",
        "type": "train",
        "body": "It seals once.",
    },
]
QUESTION = "what is the drain plug torque"


class BuildAsk(unittest.TestCase):
    def test_options_shape_sends_the_question_as_state_and_passages_as_option_text(
        self,
    ):
        request, tags = jev.build_ask(QUESTION, CHUNKS, PROMPT, shape="options")
        self.assertEqual(request["state"], QUESTION)
        self.assertEqual(request["model"], jev.MODEL)
        criteria = request["questions"]["passage"]["criteria"]
        self.assertEqual(set(criteria), set(tags) | {"none"})
        by_id = {chunk_id: criteria[tag] for tag, chunk_id in tags.items()}
        for part in ("Engine oil and filter change", "2. Drain", "30 ft-lb"):
            self.assertIn(part, by_id["oil-change#3"])
        self.assertEqual(criteria["none"], PROMPT["passage"]["none"])

    def test_options_shape_leaves_out_the_question_that_could_not_see_the_passages(
        self,
    ):
        request, _ = jev.build_ask(QUESTION, CHUNKS, PROMPT, shape="options")
        self.assertEqual(set(request["questions"]), {"type", "passage"})

    def test_state_shape_puts_the_passages_in_the_state_and_bare_tags_in_the_options(
        self,
    ):
        request, tags = jev.build_ask(QUESTION, CHUNKS, PROMPT, shape="state")
        self.assertEqual(request["state"]["question"], QUESTION)
        self.assertEqual(set(request["state"]["passages"]), set(tags))
        criteria = request["questions"]["passage"]["criteria"]
        self.assertTrue(all(criteria[tag] is None for tag in tags))
        self.assertEqual(criteria["none"], PROMPT["passage"]["none"])
        self.assertEqual(
            request["questions"]["answerable"],
            {"type": "noul", "instructions": PROMPT["answerable"]["instructions"]},
        )

    def test_tags_map_back_to_every_chunk_and_never_use_the_word_none(self):
        _, tags = jev.build_ask(QUESTION, CHUNKS, PROMPT, shape="options")
        self.assertEqual(sorted(tags.values()), ["oil-change#3", "oil-change#8"])
        self.assertNotIn("none", tags)

    def test_the_type_question_offers_the_five_labels(self):
        request, _ = jev.build_ask(QUESTION, CHUNKS, PROMPT, shape="options")
        self.assertEqual(request["questions"]["type"]["type"], "choice")
        self.assertEqual(
            set(request["questions"]["type"]["criteria"]),
            {"train", "task", "step", "hazard", "other"},
        )

    def test_option_order_is_fixed_for_a_question_and_salt_and_moves_with_the_salt(
        self,
    ):
        many = [dict(CHUNKS[0], id=f"oil-change#{i}") for i in range(1, 13)]
        order = lambda salt: list(
            jev.build_ask(QUESTION, many, PROMPT, shape="options", salt=salt)[0][
                "questions"
            ]["passage"]["criteria"]
        )
        self.assertEqual(order("a"), order("a"))
        self.assertNotEqual(order("a"), order("b"))

    def test_tags_do_not_give_away_the_search_rank(self):
        many = [dict(CHUNKS[0], id=f"oil-change#{i}") for i in range(1, 13)]
        _, tags = jev.build_ask(QUESTION, many, PROMPT, shape="state")
        self.assertNotEqual([tags[t] for t in sorted(tags)], [c["id"] for c in many])

    def test_an_unknown_shape_is_refused(self):
        with self.assertRaises(ValueError):
            jev.build_ask(QUESTION, CHUNKS, PROMPT, shape="both")


def good_reply(request):
    answers = {}
    for name, q in request["questions"].items():
        if q["type"] == "choice":
            options = list(q["criteria"])
            answers[name] = {
                "type": "choice",
                "choice": options[0],
                "probabilities": {
                    o: (0.9 if o == options[0] else 0.1 / (len(options) - 1))
                    for o in options
                },
                "confidence": 0.8,
            }
        else:
            answers[name] = {"type": "noul", "noul": 0.7}
    return answers


class Validate(unittest.TestCase):
    def setUp(self):
        self.request, _ = jev.build_ask(QUESTION, CHUNKS, PROMPT, shape="state")
        self.answers = good_reply(self.request)

    def check(self, answers=None, model=jev.MODEL):
        return jev.validate(
            self.request, self.answers if answers is None else answers, model
        )

    def test_a_complete_reply_from_the_pinned_model_passes(self):
        self.check()

    def test_a_reply_with_no_answers_is_invalid(self):
        for answers in (None, {}, [], "ok"):
            with self.assertRaises(jev.Invalid, msg=repr(answers)):
                jev.validate(self.request, answers, jev.MODEL)

    def test_a_reply_from_another_model_version_is_invalid(self):
        for model in ("jev-1.14.0", "jev-latest", None):
            with self.assertRaises(jev.Invalid, msg=repr(model)):
                self.check(model=model)

    def test_a_missing_question_is_invalid(self):
        for name in ("type", "passage", "answerable"):
            answers = {k: v for k, v in self.answers.items() if k != name}
            with self.assertRaises(jev.Invalid, msg=name):
                self.check(answers)

    def test_a_choice_that_is_not_one_of_the_options_is_invalid(self):
        self.answers["passage"]["choice"] = "p_zz"
        with self.assertRaises(jev.Invalid):
            self.check()

    def test_a_probability_outside_zero_to_one_or_not_a_number_is_invalid(self):
        option = self.answers["type"]["choice"]
        for bad in (1.2, -0.1, float("nan"), float("inf"), "0.5", None, True):
            self.answers["type"]["probabilities"][option] = bad
            with self.assertRaises(jev.Invalid, msg=repr(bad)):
                self.check()

    def test_probabilities_must_cover_exactly_the_options(self):
        self.answers["passage"]["probabilities"].pop("none")
        with self.assertRaises(jev.Invalid):
            self.check()

    def test_a_noul_outside_zero_to_one_or_missing_is_invalid(self):
        for bad in (
            {"type": "noul"},
            {"type": "noul", "noul": 1.5},
            {"type": "noul", "noul": float("nan")},
            {"type": "noul", "noul": "yes"},
        ):
            self.answers["answerable"] = bad
            with self.assertRaises(jev.Invalid, msg=repr(bad)):
                self.check()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        server = self.server
        length = int(self.headers.get("Content-Length", 0))
        server.seen.append(
            {
                "auth": self.headers.get("Authorization"),
                "body": json.loads(self.rfile.read(length)),
            }
        )
        status, body = server.replies[min(len(server.seen), len(server.replies)) - 1]
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class ClientCalls(unittest.TestCase):
    def serve(self, *replies):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.seen, server.replies = [], replies
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server, jev.Client(
            KEY, url=f"http://127.0.0.1:{server.server_port}/v1/systemone", timeout=2
        )

    def setUp(self):
        self.request, _ = jev.build_ask(QUESTION, CHUNKS, PROMPT, shape="options")
        self.ok = {
            "model": jev.MODEL,
            "answers": good_reply(self.request),
            "usage": {"input_tokens": 900, "output_tokens": 200},
        }

    def test_a_call_sends_the_request_with_the_key_and_returns_the_answers(self):
        server, client = self.serve((200, self.ok))
        reply = client.call(self.request)
        self.assertEqual(server.seen[0]["auth"], f"Bearer {KEY}")
        self.assertEqual(server.seen[0]["body"], self.request)
        self.assertEqual(
            (reply.answers, reply.model, reply.input_tokens),
            (self.ok["answers"], jev.MODEL, 900),
        )

    def test_one_temporary_failure_is_retried_once(self):
        server, client = self.serve((503, {"error": "busy"}), (200, self.ok))
        self.assertEqual(client.call(self.request).answers, self.ok["answers"])
        self.assertEqual(len(server.seen), 2)

    def test_a_second_temporary_failure_is_raised_not_retried_again(self):
        server, client = self.serve(
            (503, {"error": "busy"}), (503, {"error": "busy"}), (200, self.ok)
        )
        with self.assertRaises(jev.Temporary):
            client.call(self.request)
        self.assertEqual(len(server.seen), 2)

    def test_a_rejected_key_is_fatal_and_not_retried(self):
        server, client = self.serve((401, {"error": f"bad credentials: Bearer {KEY}"}))
        with self.assertRaises(jev.Fatal) as caught:
            client.call(self.request)
        self.assertEqual(len(server.seen), 1)
        self.assertNotIn(KEY, str(caught.exception))

    def test_a_client_without_a_key_cannot_be_made(self):
        with self.assertRaises(ValueError):
            jev.Client("")


if __name__ == "__main__":
    unittest.main()
