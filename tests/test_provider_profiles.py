import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, cast
from unittest.mock import patch

from app import claude, jev
from app.config import ConfigurationRequired, load_settings, make_clients
from app.operations import Budget, Stopped
from tests.test_jev import CHUNKS, PROMPT, good_reply


class StubServer(ThreadingHTTPServer):
    seen: list[tuple[dict, dict]]
    responses: list[tuple[int, Any]]


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        cast(StubServer, self.server).seen.append(
            (
                dict(self.headers),
                json.loads(self.rfile.read(int(self.headers["Content-Length"]))),
            )
        )
        code, body = cast(StubServer, self.server).responses.pop(0)
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        if code in (301, 302, 307, 308):
            self.send_header("Location", body["location"])
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        cast(StubServer, self.server).seen.append((dict(self.headers), {}))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, format: str, *args: object):
        pass


class ProviderProfilesTests(unittest.TestCase):
    def serve(self, responses):
        server = StubServer(("127.0.0.1", 0), Handler)
        server.seen, server.responses = [], list(responses)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server, f"http://127.0.0.1:{server.server_port}"

    def test_independent_explicit_profiles_and_selected_credentials(self):
        for j in ("typesafe", "openrouter"):
            for c in ("anthropic", "openrouter"):
                settings = load_settings(
                    environ={
                        "JEV_PROVIDER": j,
                        "CLAUDE_PROVIDER": c,
                        "TYPESAFE_API_KEY": "direct-j",
                        "ANTHROPIC_API_KEY": "direct-c",
                        "OPENROUTER_API_KEY": "router",
                    }
                )
                jc, cc = make_clients(settings)
                self.assertEqual((jc.provider, cc.provider), (j, c))
                self.assertEqual(
                    jc.model, settings.defaults["profiles"]["jev"][j]["requested_model"]
                )
                self.assertEqual(
                    cc.expected_model,
                    settings.defaults["profiles"]["claude"][c]["expected_model"],
                )
        with self.assertRaises(ConfigurationRequired):
            make_clients(
                load_settings(
                    environ={
                        "JEV_PROVIDER": "openrouter",
                        "TYPESAFE_API_KEY": "wrong-key",
                    }
                )
            )

    def test_namespaced_dated_identity_is_never_normalized(self):
        request, _ = jev.build_ask(
            "question", CHUNKS, PROMPT, shape="state", model="typesafe/jev-1.13"
        )
        answers = good_reply(request)
        expected = "typesafe/jev-1.13-20260917"
        jev.validate(request, answers, expected, expected_model=expected)
        for model in ("jev-1.13.0", "typesafe/jev-1.14", "typesafe/jev-1.13"):
            with self.assertRaises(jev.Invalid):
                jev.validate(request, answers, model, expected_model=expected)
        with self.assertRaises(jev.Invalid):
            jev.validate(request, answers, expected)

    def test_openrouter_messages_preserve_documents_citations_usage_and_headers(self):
        content = [
            {
                "type": "text",
                "text": "30 ft-lb.",
                "citations": [
                    {
                        "type": "char_location",
                        "document_index": 0,
                        "start_char_index": 0,
                        "end_char_index": 8,
                        "cited_text": "30 ft-lb.",
                    }
                ],
            }
        ]
        model = "anthropic/claude-haiku-5.5-20261007"
        server, url = self.serve(
            [
                (
                    200,
                    {
                        "model": model,
                        "content": content,
                        "stop_reason": "end_turn",
                        "usage": {
                            "input_tokens": 20,
                            "output_tokens": 8,
                            "cost": 0.0001,
                        },
                    },
                )
            ]
        )
        client = claude.Client(
            "fake-key",
            url=url + "/messages",
            provider="openrouter",
            model=model,
            expected_model=model,
        )
        body = claude.whole_corpus_body("question", CHUNKS, "source only")
        completion = client.complete(body)
        self.assertEqual(completion.content, content)
        self.assertEqual(completion.cost_usd, 0.0001)
        headers, sent = server.seen[0]
        self.assertEqual(headers["Authorization"], "Bearer fake-key")
        self.assertNotIn("X-Api-Key", headers)
        self.assertEqual(sent["model"], model)
        self.assertEqual(sent["messages"], body["messages"])
        self.assertFalse(sent["provider"]["allow_fallbacks"])

    def test_wrong_model_refusal_truncation_and_credential_scrubbing(self):
        for change in (
            {"model": "wrong"},
            {"stop_reason": "refusal"},
            {"stop_reason": "max_tokens"},
            {"content": [{"type": "refusal", "refusal": "no"}]},
        ):
            _, url = self.serve(
                [
                    (
                        200,
                        {
                            "model": claude.MODEL,
                            "stop_reason": "end_turn",
                            "content": [],
                            **change,
                        },
                    )
                ]
            )
            with self.assertRaises(claude.Failed):
                claude.Client("fake-secret", url=url).complete({})
        for client_type, error_type in (
            (claude.Client, claude.Failed),
            (jev.Client, jev.Fatal),
        ):
            _, url = self.serve([(401, {"error": "fake-secret Bearer other-secret"})])
            client = client_type("fake-secret", url=url)
            with self.assertRaises(error_type) as caught:
                (
                    client.complete({})
                    if isinstance(client, claude.Client)
                    else client.call({})
                )
            self.assertNotIn("fake-secret", str(caught.exception))
            self.assertNotIn("other-secret", str(caught.exception))
            self.assertNotIn("fake-secret", repr(client))

    def test_retry_checks_cancel_and_remaining_budget_before_second_attempt(self):
        event = threading.Event()
        budget = Budget(event, 1)
        client = jev.Client("fake-key")

        def fail(*args, **kwargs):
            event.set()
            raise jev.Temporary("temporary")

        with patch.object(client, "_once", side_effect=fail) as call:
            with self.assertRaises(Stopped):
                client.call({}, budget=budget)
            self.assertEqual(call.call_count, 1)

    def test_invalid_distributions_and_nonmaximal_choice_fail_closed(self):
        request, _ = jev.build_ask("question", CHUNKS, PROMPT, shape="state")
        for mode in ("sum", "choice", "extra"):
            answers = good_reply(request)
            if mode == "sum":
                answers["type"]["probabilities"] = {
                    k: 0.9 for k in request["questions"]["type"]["criteria"]
                }
            elif mode == "choice":
                keys = list(request["questions"]["type"]["criteria"])
                answers["type"]["choice"] = keys[-1]
            else:
                answers["unrequested"] = {"noul": 0.9}
            with self.assertRaises(jev.Invalid):
                jev.validate(request, answers, jev.MODEL)

    def test_redirect_never_forwards_provider_credentials(self):
        for kind, error in ((jev.Client, jev.Rejected), (claude.Client, claude.Failed)):
            target, target_url = self.serve([])
            _, url = self.serve([(302, {"location": target_url})])
            client = kind("fake-secret", url=url)
            with self.assertRaises(error):
                client.call({}) if isinstance(client, jev.Client) else client.complete(
                    {}
                )
            self.assertEqual(target.seen, [])

    def test_selected_alias_is_exact_and_not_the_dated_snapshot(self):
        expected = "anthropic/claude-haiku-5.5"
        for served in (expected, "anthropic/claude-haiku-5.5-20261007", "other", None):
            _, url = self.serve(
                [
                    (
                        200,
                        {
                            "model": served,
                            "stop_reason": "end_turn",
                            "content": [{"type": "text", "text": "cited"}],
                            "usage": {
                                "input_tokens": 2,
                                "output_tokens": 1,
                                "cost": 0.001,
                            },
                        },
                    )
                ]
            )
            client = claude.Client(
                "fake",
                provider="openrouter",
                model=expected,
                expected_model=expected,
                url=url,
            )
            if served == expected:
                self.assertEqual(client.complete({}).model, expected)
            else:
                with self.assertRaises(claude.Failed) as error:
                    client.complete({})
                assert error.exception.completion is not None
                self.assertEqual(error.exception.completion.cost_usd, 0.001)
        selected = load_settings(environ={}).defaults["profiles"]["claude"][
            "openrouter"
        ]
        self.assertEqual(selected["requested_model"], expected)
        self.assertEqual(selected["expected_model"], expected)
        self.assertEqual(selected["identity_kind"], "mutable_alias")

    def test_malformed_required_reply_is_not_retried_into_success(self):
        server, url = self.serve(
            [(200, []), (200, {"model": jev.MODEL, "answers": {}})]
        )
        with self.assertRaises(jev.Invalid):
            jev.Client("fake", url=url).call({})
        self.assertEqual(len(server.seen), 1)

    def test_generation_and_verification_source_keeps_vehicle_context(self):
        text = claude.document(CHUNKS[0])["source"]["data"]
        self.assertIn("Tarn sedan", text)
        self.assertEqual(text, jev.passage_text(CHUNKS[0]))

    def test_unknown_cost_stays_unknown(self):
        _, url = self.serve(
            [
                (
                    200,
                    {
                        "model": claude.MODEL,
                        "content": [{"type": "text", "text": "x"}],
                        "stop_reason": "end_turn",
                    },
                )
            ]
        )
        self.assertIsNone(claude.Client("fake-key", url=url).complete({}).cost_usd)
