import io
import tempfile
import threading
import time
import unittest
import wave
from pathlib import Path

from app.operations import Stopped
from app.transcribe import LocalTranscriber, VoiceError, decode_wav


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
