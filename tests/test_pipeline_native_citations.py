"""Offline native Messages segmentation through real HTTP clients and pipeline."""

import copy
import json
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from app import claude, jev
from app.config import load_settings
from app.pipeline import Pipeline
from tests.test_pipeline import DOC

FIRST = "Tighten rear bracket bolts to 58 ft-lb."
SECOND = "Keep the mating faces clean."
QUESTION = "what is the rear bracket bolt torque on the Tarn sedan"


class NativeCitationPipelineTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        corpus = self.root / "corpus"
        corpus.mkdir()
        (corpus / "rear.md").write_text(DOC.replace(FIRST, FIRST + " " + SECOND))
        self.seen = []
        self.generated = []
        self.defect = None
        self.support = self.responsive = 0.99
        self.verify_model = None
        self.jev_served_model = None
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                request = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"]))
                )
                outer.seen.append((self.path, request))
                response = outer.reply(self.path, request)
                data = json.dumps(response).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, format, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        settings = load_settings(environ={})
        # These explicit local HTTP fixtures cannot contact a vendor.
        self.j = jev.Client("local-fixture-only", url=base + "/systemone")
        self.c = claude.Client("local-fixture-only", url=base + "/messages")
        self.pipeline = Pipeline(
            settings,
            self.root / "data",
            corpus_dir=corpus,
            clients=lambda: (self.j, self.c),
        )

    def reply(self, path, request):
        if path == "/systemone":
            answers = {}
            for name, spec in request["questions"].items():
                if spec["type"] == "noul":
                    answers[name] = {
                        "noul": self.responsive
                        if name == "responsive"
                        else self.support
                    }
                else:
                    choice = (
                        "step"
                        if name == "type"
                        else "medium"
                        if name == "severity"
                        else next(
                            tag
                            for tag, text in request["state"]["passages"].items()
                            if "2. Torque" in text
                        )
                    )
                    answers[name] = {
                        "choice": choice,
                        "probabilities": {
                            tag: float(tag == choice) for tag in spec["criteria"]
                        },
                    }
            model = (
                self.verify_model
                if "responsive" in answers and self.verify_model
                else self.jev_served_model or self.j.model
            )
            return {
                "model": model,
                "answers": answers,
                "usage": {"input_tokens": 10, "cost": 0.001},
            }
        document = request["messages"][0]["content"][0]
        source = document["source"]["data"]

        def cited(sentence):
            start = source.index(sentence)
            return {
                "type": "text",
                "text": sentence[:-1],
                "citations": [
                    {
                        "type": "char_location",
                        "document_index": 0,
                        "document_title": document["title"],
                        "start_char_index": start,
                        "end_char_index": start + len(sentence),
                        "cited_text": sentence,
                    }
                ],
            }

        content = [
            cited(FIRST),
            {"type": "text", "text": ".\n\n"},
            cited(SECOND),
            {"type": "text", "text": ".", "citations": []},
        ]
        if self.defect:
            self.defect(content)
        self.generated.append(copy.deepcopy(content))
        return {
            "model": self.c.model,
            "content": content,
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 20, "output_tokens": 10, "cost": 0.002},
        }

    def ask(self, question=QUESTION):
        request_id = str(uuid4())
        return self.pipeline.ask(
            question, request_id=request_id, cancel=threading.Event()
        )

    def metadata(self):
        with closing(sqlite3.connect(self.pipeline.paths.logs)) as connection:
            return [
                json.loads(row[0])
                for row in connection.execute("select metadata from requests")
            ]

    def verification_requests(self):
        return [
            body
            for path, body in self.seen
            if path == "/systemone" and "responsive" in body["questions"]
        ]

    def test_native_segmented_answer_reaches_real_verifier_and_passes_exact_ranges(
        self,
    ):
        result = self.ask()
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.answer, FIRST + "\n\n" + SECOND)
        self.assertEqual(
            [entry.stage for entry in result.usage], ["pick", "generate", "verify"]
        )
        self.assertEqual(len(self.generated), 1)
        claims = self.verification_requests()[0]["state"]["claims"]
        self.assertEqual(
            claims,
            [
                {"claim": FIRST, "evidence": [FIRST]},
                {"claim": SECOND, "evidence": [SECOND]},
            ],
        )
        self.assertEqual(
            set(self.verification_requests()[0]["questions"]),
            {"supported_0", "supported_1", "responsive"},
        )
        for citation in result.citations:
            source = result.sources[citation.document_index]
            self.assertEqual(citation.source_id, source.chunk_id)
            self.assertEqual(
                source.text[citation.start_char_index : citation.end_char_index],
                citation.cited_text,
            )
        self.assertEqual(self.generated[0][1], {"type": "text", "text": ".\n\n"})

    def test_openrouter_exact_profiles_preserve_native_segmentation(self):
        self.j.provider = self.c.provider = "openrouter"
        profiles = self.pipeline.settings.defaults["profiles"]
        self.j.model = profiles["jev"]["openrouter"]["requested_model"]
        self.j.expected_model = profiles["jev"]["openrouter"]["expected_model"]
        self.c.model = profiles["claude"]["openrouter"]["requested_model"]
        self.c.expected_model = profiles["claude"]["openrouter"]["expected_model"]
        self.jev_served_model = self.j.expected_model
        result = self.ask()
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.usage[0].served_model, self.j.expected_model)
        generated = next(body for path, body in self.seen if path == "/messages")
        self.assertEqual(generated["provider"]["only"], ["Anthropic"])
        self.assertFalse(generated["provider"]["allow_fallbacks"])
        self.assertEqual(len(self.verification_requests()[0]["state"]["claims"]), 2)

    def test_failed_first_draft_then_native_clean_rerun_keeps_safe_attempt_metadata(
        self,
    ):
        def first_wrong(content):
            if not self.generated:
                content[0]["text"] = "Tighten rear bracket bolts to 99 ft-lb"

        self.defect = first_wrong
        result = self.ask()
        self.assertEqual(result.verdict, "RERUN_PASS")
        self.assertEqual(len(self.generated), 2)
        self.assertEqual(len(self.verification_requests()), 1)
        self.assertEqual(
            self.metadata()[0]["draft_checks"],
            [
                {
                    "attempt": 1,
                    "text_blocks": 4,
                    "reasons": ["number_or_unit_mismatch"],
                },
                {"attempt": 2, "text_blocks": 4, "reasons": []},
            ],
        )

    def test_native_whitespace_separator_is_not_an_uncited_claim(self):
        def whitespace(content):
            content[0]["text"] += "."
            content[1]["text"] = "\n\n"
            content[2]["text"] += "."
            content.pop()

        self.defect = whitespace
        self.assertEqual(self.ask().verdict, "PASS")
        self.assertEqual(len(self.verification_requests()[0]["state"]["claims"]), 2)

    def test_planted_deterministic_defects_block_before_verifier_and_log_only_metadata(
        self,
    ):
        cases = {
            "number_or_unit_mismatch": lambda c: c[0].update(
                text="Tighten rear bracket bolts to 99 ft-lb"
            ),
            "spelled_number": lambda c: c[0].update(
                text="Tighten rear bracket bolts to fifty-eight ft-lb"
            ),
            "invalid_citation_range": lambda c: c[0]["citations"][0].update(
                document_index=1
            ),
            "citation_text_mismatch": lambda c: c[0]["citations"][0].update(
                cited_text="fabricated-private-draft"
            ),
            "citation_document_mismatch": lambda c: c[0]["citations"][0].update(
                document_title="wrong-document"
            ),
            "uncited_claim": lambda c: c[1].update(text=". Safe to drive.\n\n"),
            "too_many_sentences": lambda c: c.append(
                {**copy.deepcopy(c[2]), "text": "\n" + SECOND}
            ),
        }
        for reason, defect in cases.items():
            with self.subTest(reason=reason):
                self.seen.clear()
                self.defect = defect
                result = self.ask()
                self.assertEqual(result.verdict, "FAIL")
                self.assertEqual(result.answer, FIRST + " " + SECOND)
                self.assertEqual(self.verification_requests(), [])
                row = self.metadata()[-1]
                self.assertEqual(len(row["draft_checks"]), 2)
                for attempt, check in enumerate(row["draft_checks"], start=1):
                    self.assertEqual(check["attempt"], attempt)
                    self.assertIn(reason, check["reasons"])
                    self.assertGreater(check["text_blocks"], 0)
                persisted = json.dumps(row)
                for private in (
                    QUESTION,
                    FIRST,
                    SECOND,
                    "local-fixture-only",
                    "fabricated-private-draft",
                ):
                    self.assertNotIn(private, persisted)

    def test_support_responsiveness_and_invalid_exact_verifier_model_still_block(self):
        self.support = 0.8999
        self.assertEqual(self.ask().verdict, "FAIL")
        self.assertEqual(len(self.verification_requests()), 2)
        self.support = 0.9
        self.responsive = 0.8999
        self.assertEqual(self.ask().verdict, "NONE")
        self.responsive = 0.9
        self.assertEqual(self.ask().verdict, "PASS")
        self.verify_model = "wrong-model"
        self.assertEqual(self.ask().verdict, "ERROR")

    def test_context_mismatch_still_prevents_generation(self):
        self.assertEqual(
            self.ask(QUESTION.replace("Tarn sedan", "Larch pickup")).verdict, "NONE"
        )
        self.assertEqual(self.generated, [])

    def test_real_messages_additive_citation_metadata_is_projected(self):
        def extra(content):
            for block in content:
                for citation in block.get("citations", []):
                    citation["file_id"] = None

        self.defect = extra
        result = self.ask()
        self.assertEqual(result.verdict, "PASS")
        self.assertTrue(all("file_id" not in c.model_dump() for c in result.citations))
        self.assertEqual(len(self.verification_requests()), 1)

    def test_real_messages_decimal_fragment_is_blocked_before_verifier(self):
        first = FIRST.replace("58", "7.9")
        corpus = self.root / "corpus"
        path = corpus / "rear.md"
        path.write_text(path.read_text().replace(FIRST, first))
        self.pipeline = Pipeline(
            self.pipeline.settings,
            self.root / "data",
            corpus_dir=corpus,
            clients=lambda: (self.j, self.c),
        )
        self.defect = lambda content: content[0].update(
            text=first.replace("7.9", "9")[:-1]
        )
        with patch(__name__ + ".FIRST", first):
            result = self.ask()
        self.assertEqual(result.verdict, "FAIL")
        self.assertEqual(self.verification_requests(), [])
        self.assertEqual(len(self.generated), 2)
