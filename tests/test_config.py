import tempfile
import unittest
from pathlib import Path

from app.config import load_settings


class LoadSettingsTests(unittest.TestCase):
    def test_missing_explicit_dotenv_is_allowed_and_no_implicit_cwd_search(self):
        with tempfile.TemporaryDirectory() as d:
            settings = load_settings(environ={}, dotenv_path=Path(d) / "missing")
        self.assertEqual(settings.jev_provider, "typesafe")
        self.assertFalse(settings.typesafe_api_key)
        self.assertEqual(settings.defaults["retrieval"]["top_k"], 12)
        self.assertEqual(len(settings.config_hash), 64)

    def test_precedence_and_secret_representations(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / ".env"
            path.write_text(
                "TYPESAFE_API_KEY=file-secret\nANTHROPIC_API_KEY=file-claude\n"
            )
            settings = load_settings(
                environ={"TYPESAFE_API_KEY": "env-secret"},
                dotenv_path=path,
                overrides={"TYPESAFE_API_KEY": "session-secret"},
            )
        self.assertEqual(settings.typesafe_api_key.get_secret_value(), "session-secret")
        self.assertEqual(settings.anthropic_api_key.get_secret_value(), "file-claude")
        for text in (repr(settings), str(settings), settings.model_dump_json()):
            for secret in ("session-secret", "file-claude"):
                self.assertNotIn(secret, text)

    def test_empty_session_override_clears_inherited_key(self):
        settings = load_settings(
            environ={"TYPESAFE_API_KEY": "inherited"},
            overrides={"TYPESAFE_API_KEY": ""},
        )
        self.assertFalse(settings.typesafe_api_key)

    def test_provider_choices_are_explicit_no_fake_or_automatic_fallback(self):
        for name in ("JEV_PROVIDER", "CLAUDE_PROVIDER"):
            with self.assertRaises(ValueError):
                load_settings(environ={name: "fake"})
        settings = load_settings(
            environ={},
            overrides={
                "JEV_PROVIDER": "openrouter",
                "OPENROUTER_API_KEY": "fake-test-key",
            },
        )
        self.assertEqual(settings.jev_provider, "openrouter")
        self.assertTrue(
            settings.defaults["profiles"]["jev"]["openrouter"]["supported"]
        )
        self.assertEqual(
            settings.defaults["profiles"]["jev"]["typesafe"]["expected_model"],
            "jev-1.13.0",
        )

    def test_unknown_session_settings_and_invalid_provider_do_not_echo_values(self):
        for overrides in ({"UNSAFE": "secret"}, {"JEV_PROVIDER": "secret"}):
            with self.assertRaises(ValueError) as caught:
                load_settings(environ={}, overrides=overrides)
            self.assertNotIn("secret", str(caught.exception))
