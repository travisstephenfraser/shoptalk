import io
import tempfile
import threading
import time
import unittest
import wave
from pathlib import Path

from app.operations import Stopped
from app.transcribe import LocalTranscriber, NoSpeech, VoiceError, decode_wav


def wav(samples=b"\x00\x40" * 16000, rate=16000, channels=1, width=2):
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(channels)
        audio.setsampwidth(width)
        audio.setframerate(rate)
        audio.writeframes(samples)
    return output.getvalue()


class VoiceAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "base.en.bin"
        self.path.write_bytes(b"test-model-boundary")
        self.loads = []
        self.calls = []
        outer = self

        class FakeModel:
            def transcribe(self, pcm, *, abort_callback):
                outer.calls.append((pcm, abort_callback()))
                return [type("Segment", (), {"text": " heard text "})()]

        self.factory = lambda p: self.loads.append(p) or FakeModel()
        self.voice = LocalTranscriber(self.path, model_factory=self.factory)
        self.cancel = threading.Event()

    def test_exact_pcm_bounds_malformed_truncated_silent_wrong_formats(self):
        for data in (
            b"",
            b"RIFFjunk",
            wav()[:-1],
            wav(rate=8000),
            wav(channels=2),
            wav(width=1),
            wav(samples=b"\0\0" * 16000),
            wav(samples=b""),
            wav(samples=b"\0\x40" * 480001),
            b"x" * 2097153,
        ):
            with self.assertRaises(VoiceError):
                decode_wav(data)
        self.assertEqual(decode_wav(wav()).dtype.name, "float32")
        self.assertEqual(len(decode_wav(wav(samples=b"\0\x40" * 480000))), 480000)

    def test_lazy_warm_model_exact_path_float_pcm_no_audio_files(self):
        self.assertEqual(self.loads, [])
        before = list(Path(self.temp.name).iterdir())
        for _ in range(2):
            result = self.voice.transcribe(
                wav(),
                request_id="650b795e-e657-42e7-9b35-2b24422a7ed9",
                cancel=self.cancel,
            )
            self.assertEqual(result.heard, "heard text")
        self.assertEqual(self.loads, [self.path])
        self.assertAlmostEqual(float(self.calls[0][0][0]), 0.5)
        self.assertEqual(list(Path(self.temp.name).iterdir()), before)

    def test_missing_model_no_constructor_no_download_and_failed_setup_keeps_status(
        self,
    ):
        voice = LocalTranscriber(
            Path(self.temp.name) / "absent", model_factory=self.factory
        )
        self.assertFalse(voice.status().available)
        with self.assertRaises(VoiceError):
            voice.transcribe(
                wav(),
                request_id="650b795e-e657-42e7-9b35-2b24422a7ed9",
                cancel=self.cancel,
            )
        self.assertEqual(self.loads, [])

        def fail(_path):
            raise RuntimeError("private-native-detail")

        voice = LocalTranscriber(self.path, model_factory=fail)
        with self.assertRaises(VoiceError) as error:
            voice.transcribe(
                wav(),
                request_id="650b795e-e657-42e7-9b35-2b24422a7ed9",
                cancel=self.cancel,
            )
        self.assertNotIn("private", str(error.exception))
        self.assertFalse(voice.status().available)

    def test_native_non_speech_markers_are_not_editable_questions(self):
        class Model:
            def transcribe(self, pcm, *, abort_callback):
                return [type("Segment", (), {"text": "[BLANK_AUDIO]"})()]

        voice = LocalTranscriber(self.path, model_factory=lambda p: Model())
        with self.assertRaises(VoiceError):
            voice.transcribe(
                wav(),
                request_id="650b795e-e657-42e7-9b35-2b24422a7ed9",
                cancel=self.cancel,
            )
        self.assertTrue(voice.status().available)

    def test_pre_cancel_deadline_and_native_abort_callback(self):
        self.cancel.set()
        with self.assertRaises(Stopped):
            self.voice.transcribe(
                wav(),
                request_id="650b795e-e657-42e7-9b35-2b24422a7ed9",
                cancel=self.cancel,
            )
        self.assertEqual(self.loads, [])
        self.cancel.clear()
        outer = self

        class SlowModel:
            def transcribe(self, pcm, *, abort_callback):
                while not abort_callback():
                    time.sleep(0.002)
                outer.calls.append(("abort", True))
                return []

        voice = LocalTranscriber(
            self.path, model_factory=lambda p: SlowModel(), seconds=0.02
        )
        with self.assertRaises(Stopped):
            voice.transcribe(
                wav(),
                request_id="650b795e-e657-42e7-9b35-2b24422a7ed9",
                cancel=self.cancel,
            )
        time.sleep(0.03)
        self.assertIn(("abort", True), self.calls)


RID = "650b795e-e657-42e7-9b35-2b24422a7ed9"


def model_saying(text=None, error=None):
    class Model:
        def transcribe(self, pcm, *, abort_callback):
            if error is not None:
                raise error
            return [type("Segment", (), {"text": text})()]

    return Model()


class NoSpeechTests(unittest.TestCase):
    """No speech is its own outcome at the source; every other failure keeps its own kind."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "base.en.bin"
        self.path.write_bytes(b"test-model-boundary")
        self.cancel = threading.Event()

    def voice(self, model=None, factory=None, path=None):
        return LocalTranscriber(
            path or self.path, model_factory=factory or (lambda p: model)
        )

    def test_no_speech_silent_pcm(self):
        silent = wav(samples=b"\0\0" * 16000)
        with self.assertRaises(NoSpeech):
            decode_wav(silent)
        # Silence is known before any model is needed, so no model is loaded or required.
        loads = []
        voice = self.voice(factory=lambda p: loads.append(p))
        with self.assertRaises(NoSpeech):
            voice.transcribe(silent, request_id=RID, cancel=self.cancel)
        self.assertEqual(loads, [])
        absent = self.voice(path=Path(self.temp.name) / "absent")
        with self.assertRaises(NoSpeech):
            absent.transcribe(silent, request_id=RID, cancel=self.cancel)

    def test_no_speech_marker(self):
        for heard in (
            "[BLANK_AUDIO]",
            "",
            "   ",
            "(silence)",
            "[Music]",
            "[ Silence ]",
            "(wind blowing)",
            "[BLANK_AUDIO] [BLANK_AUDIO]",
        ):
            with self.subTest(heard=heard):
                with self.assertRaises(NoSpeech):
                    self.voice(model_saying(heard)).transcribe(
                        wav(), request_id=RID, cancel=self.cancel
                    )
        result = self.voice(model_saying(" what is the lug nut torque ")).transcribe(
            wav(), request_id=RID, cancel=self.cancel
        )
        self.assertEqual(result.heard, "what is the lug nut torque")

    def test_corrupt_pcm_is_invalid_input(self):
        for data in (
            b"",
            b"RIFFjunk",
            wav()[:-1],
            wav(rate=8000),
            wav(channels=2),
            wav(samples=b""),
            b"x" * 2097153,
        ):
            with self.subTest(size=len(data)):
                with self.assertRaises(VoiceError) as caught:
                    self.voice(model_saying("heard")).transcribe(
                        data, request_id=RID, cancel=self.cancel
                    )
                self.assertNotIsInstance(caught.exception, NoSpeech)
                self.assertEqual(caught.exception.code, "invalid_input")

    def test_overlong_transcript_distinct(self):
        with self.assertRaises(VoiceError) as caught:
            self.voice(model_saying("torque " * 700)).transcribe(
                wav(), request_id=RID, cancel=self.cancel
            )
        self.assertNotIsInstance(caught.exception, NoSpeech)
        self.assertEqual(caught.exception.code, "invalid_input")

    def test_model_failure_distinct(self):
        def broken(_path):
            raise RuntimeError("native")

        cases = (
            (self.voice(factory=broken), "configuration_required"),
            (self.voice(model_saying(error=RuntimeError("native"))), "internal_error"),
            (self.voice(path=Path(self.temp.name) / "absent"), "configuration_required"),
        )
        for voice, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(VoiceError) as caught:
                    voice.transcribe(wav(), request_id=RID, cancel=self.cancel)
                self.assertNotIsInstance(caught.exception, NoSpeech)
                self.assertEqual(caught.exception.code, code)
        self.cancel.set()
        with self.assertRaises(Stopped):
            self.voice(model_saying("")).transcribe(
                wav(), request_id=RID, cancel=self.cancel
            )

    def test_sidecar_transcribe_unchanged(self):
        from uuid import uuid4

        from fastapi.testclient import TestClient
        from pydantic import SecretStr

        from app.config import load_settings
        from app.server import create_app
        from app.services import RealServices

        token = "c" * 64
        settings = load_settings(environ={}).model_copy(
            update={"session_token": SecretStr(token)}
        )
        cases = (
            (wav(samples=b"\0\0" * 16000), "[unused]", "Audio is silent; enter or upload a question."),
            (wav(), "[BLANK_AUDIO]", "No usable local transcript; enter the question as text."),
            (wav(), "", "No usable local transcript; enter the question as text."),
        )
        for audio, heard, message in cases:
            with self.subTest(heard=heard):
                services = RealServices(
                    settings,
                    Path(self.temp.name) / "data",
                    None,
                    transcriber=self.voice(model_saying(heard)),
                )
                with TestClient(create_app(settings, services)) as client:
                    response = client.post(
                        "/transcribe",
                        headers={"Authorization": f"Bearer {token}"},
                        data={"request_id": str(uuid4())},
                        files={"file": ("q.wav", audio, "audio/wav")},
                    )
                self.assertEqual(response.status_code, 422)
                self.assertEqual(
                    response.json(),
                    {"error": {"code": "invalid_input", "message": message}},
                )
