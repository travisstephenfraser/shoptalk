import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import claude

KEY = "fake-anthropic-key-0123456789"
CHUNKS = [
    {
        "id": "oil-change#3",
        "title": "Engine oil and filter change",
        "section": "2. Drain",
        "body": "Tighten the drain plug to 30 ft-lb.",
    },
    {
        "id": "oil-change#8",
        "title": "Engine oil and filter change",
        "section": "Why the crush washer is replaced",
        "body": "It seals once.",
    },
]


class WholeCorpusBody(unittest.TestCase):
    def setUp(self):
        self.body = claude.whole_corpus_body(
            "what is the drain plug torque", CHUNKS, "Answer from the documents only."
        )

    def test_every_chunk_is_its_own_citable_plain_text_document_in_order(self):
        docs = [
            b for b in self.body["messages"][0]["content"] if b["type"] == "document"
        ]
        self.assertEqual([d["title"] for d in docs], ["oil-change#3", "oil-change#8"])
        for d, chunk in zip(docs, CHUNKS):
            self.assertEqual(d["citations"], {"enabled": True})
            self.assertEqual(
                (d["source"]["type"], d["source"]["media_type"]), ("text", "text/plain")
            )
            self.assertIn(chunk["body"], d["source"]["data"])
            self.assertIn(chunk["section"], d["source"]["data"])

    def test_the_question_comes_after_the_documents(self):
        last = self.body["messages"][0]["content"][-1]
        self.assertEqual(
            last, {"type": "text", "text": "what is the drain plug torque"}
        )

    def test_the_call_names_haiku_with_thinking_off_and_no_sampling_knobs(self):
        self.assertEqual(self.body["model"], "claude-haiku-5-5")
        self.assertEqual(self.body["thinking"], {"type": "disabled"})
        self.assertEqual(self.body["system"], "Answer from the documents only.")
        self.assertFalse({"temperature", "top_p", "top_k"} & set(self.body))


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        server = self.server
        length = int(self.headers.get("Content-Length", 0))
        server.seen.append(
            {
                "key": self.headers.get("x-api-key"),
                "version": self.headers.get("anthropic-version"),
                "body": json.loads(self.rfile.read(length)),
            }
        )
        data = json.dumps(server.body).encode("utf-8")
        self.send_response(server.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class ClientCalls(unittest.TestCase):
    def serve(self, status, body):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.seen, server.status, server.body = [], status, body
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server, claude.Client(
            KEY, url=f"http://127.0.0.1:{server.server_port}/v1/messages", timeout=2
        )

    def test_a_call_returns_the_content_blocks_and_sends_the_key_and_version(self):
        content = [
            {
                "type": "text",
                "text": "30 ft-lb.",
                "citations": [{"type": "char_location", "document_index": 0}],
            }
        ]
        server, client = self.serve(
            200,
            {
                "model": "claude-haiku-5-5",
                "stop_reason": "end_turn",
                "content": content,
                "usage": {"input_tokens": 50, "output_tokens": 9},
            },
        )
        self.assertEqual(client.messages({"model": "claude-haiku-5-5"}), content)
        self.assertEqual(
            (server.seen[0]["key"], server.seen[0]["version"]), (KEY, "2023-06-01")
        )

    def test_an_http_error_is_raised_without_the_key_in_it(self):
        _, client = self.serve(401, {"error": {"message": f"invalid x-api-key {KEY}"}})
        with self.assertRaises(claude.Failed) as caught:
            client.messages({"model": "claude-haiku-5-5"})
        self.assertNotIn(KEY, str(caught.exception))

    def test_a_refusal_or_a_cut_off_answer_is_a_failure_not_an_answer(self):
        for stop in ("refusal", "max_tokens"):
            _, client = self.serve(
                200,
                {
                    "model": "claude-haiku-5-5",
                    "stop_reason": stop,
                    "content": [{"type": "text", "text": "partial"}],
                },
            )
            with self.assertRaises(claude.Failed, msg=stop):
                client.messages({"model": "claude-haiku-5-5"})

    def test_a_client_without_a_key_cannot_be_made(self):
        with self.assertRaises(ValueError):
            claude.Client("")


if __name__ == "__main__":
    unittest.main()
