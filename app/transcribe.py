"""Local lazy CPU base.en adapter. Only normalized PCM WAV; never a downloader."""

import hashlib
import importlib.util
import io
import re
import struct
import threading
import time
import wave
from pathlib import Path

import numpy as np

from app.operations import Budget, Stopped
from app.schemas import ErrorCode, TranscriptionResponse, VoiceStatus

MODEL_SHA256 = "a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002"


class VoiceError(Exception):
    def __init__(
        self, message: str, *, configuration=False, code: ErrorCode = "invalid_input"
    ):
        super().__init__(message)
        self.configuration = configuration
        self.code: ErrorCode = "configuration_required" if configuration else code


class NoSpeech(VoiceError):
    """Valid audio with nothing to ask: silence, a blank transcript, or only non-speech markers.

    A VoiceError with the same code and message as before, so the sidecar's 422 is unchanged; the
    web route alone reads the subclass as its own outcome.
    """


# Whisper writes non-speech as bracketed or parenthesised tags ("[BLANK_AUDIO]", "(wind blowing)",
# "[ Silence ]"). A transcript that is nothing but such tags and punctuation carries no question.
MARKER = re.compile(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*")


def is_no_speech(heard: str) -> bool:
    return not re.search(r"[A-Za-z0-9]", MARKER.sub(" ", heard))


def decode_wav(data: bytes) -> np.ndarray:
    if (
        len(data) > 2097152
        or len(data) < 44
        or data[:4] != b"RIFF"
        or data[8:12] != b"WAVE"
    ):
        raise VoiceError("Expected normalized PCM WAV, at most 2 MiB.")
    if struct.unpack_from("<I", data, 4)[0] != len(data) - 8:
        raise VoiceError("Truncated or inconsistent WAV length.")
    pos = 12
    formats = []
    payloads = []
    while pos + 8 <= len(data):
        name, size = struct.unpack_from("<4sI", data, pos)
        pos += 8
        if pos + size > len(data):
            raise VoiceError("Truncated WAV chunk.")
        if name == b"fmt ":
            formats.append(data[pos : pos + size])
        if name == b"data":
            payloads.append(size)
        pos += size + (size % 2)
    if (
        pos != len(data)
        or len(formats) != 1
        or len(payloads) != 1
        or len(formats[0]) < 16
    ):
        raise VoiceError("Invalid PCM WAV chunks.")
    if struct.unpack_from("<HHIIHH", formats[0]) != (1, 1, 16000, 32000, 2, 16):
        raise VoiceError("WAV must be PCM16 mono at 16 kHz.")
    try:
        with wave.open(io.BytesIO(data), "rb") as audio:
            frames = audio.getnframes()
            if not 0 < frames <= 480000:
                raise VoiceError("Audio must be nonempty and at most 30 seconds.")
            pcm = audio.readframes(frames)
            if len(pcm) != frames * 2 or len(pcm) != payloads[0]:
                raise VoiceError("Truncated PCM samples.")
    except (wave.Error, EOFError, struct.error):
        raise VoiceError("Invalid PCM WAV.") from None
    values = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(values)) < 0.0001:
        raise NoSpeech("Audio is silent; enter or upload a question.")
    return values


def load_model(path: Path):
    # Check again immediately before binding construction: passing an alias or a
    # vanished path to this binding would otherwise trigger its download resolver.
    if not path.is_absolute() or not path.is_file():
        raise VoiceError("Provision the approved base.en file.", configuration=True)
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != MODEL_SHA256:
            raise VoiceError(
                "Model checksum does not match approved base.en.", configuration=True
            )
    from pywhispercpp.model import Model

    return Model(
        str(path),
        context_params={"use_gpu": False},
        language="en",
        n_threads=2,
        print_progress=False,
        print_realtime=False,
        print_timestamps=False,
        no_context=True,
        max_tokens=128,
        redirect_whispercpp_logs_to=None,
    )


class LocalTranscriber:
    def __init__(
        self, model_path: Path | None, *, model_factory=load_model, seconds: float = 30
    ):
        self.path = model_path
        self.factory = model_factory
        self.seconds = seconds
        self._model = None
        self._lock = threading.Lock()
        self.failed = False
        self.budget: Budget | None = None

    def status(self) -> VoiceStatus:
        present = (
            self.path is not None and self.path.is_absolute() and self.path.is_file()
        )
        binding = importlib.util.find_spec("_pywhispercpp") is not None
        available = present and binding and not self.failed
        return VoiceStatus(
            available=available,
            model_present=present,
            reason="ready"
            if available
            else "model_missing"
            if not present
            else "load_failed",
        )

    def transcribe(
        self, wav: bytes, *, request_id: str, cancel: threading.Event
    ) -> TranscriptionResponse:
        started = time.monotonic()
        budget = Budget(cancel, self.seconds)
        self.budget = budget
        budget.check()
        pcm = decode_wav(wav)
        if self.path is None or not self.path.is_absolute() or not self.path.is_file():
            raise VoiceError(
                "Provision the approved base.en file to enable voice.",
                configuration=True,
            )

        path = self.path
        assert path is not None

        def infer():
            with self._lock:
                budget.check()
                if self._model is None:
                    try:
                        self._model = self.factory(path)
                    except Exception:  # noqa: BLE001 - native setup must not leak paths/exception text
                        self.failed = True
                        raise VoiceError(
                            "Local voice model could not be loaded.", configuration=True
                        ) from None
                budget.check()
                return self._model.transcribe(
                    pcm,
                    abort_callback=lambda: (
                        cancel.is_set() or time.monotonic() >= budget.deadline
                    ),
                )

        try:
            segments = budget.call(infer, budget.remaining(self.seconds))
            budget.check()
            heard = " ".join(s.text.strip() for s in segments).strip()
            if is_no_speech(heard):
                raise NoSpeech("No usable local transcript; enter the question as text.")
            if len(heard) > 4000:
                # Overlong is not silence: a real input error, kept distinct from NoSpeech.
                raise VoiceError(
                    "No usable local transcript; enter the question as text."
                )
            return TranscriptionResponse(
                request_id=request_id,
                heard=heard,
                timings_ms={"transcribe": (time.monotonic() - started) * 1000},
            )
        except (VoiceError, Stopped):
            raise
        except Exception:  # noqa: BLE001 - native runtime failure is not a fake transcript
            self.failed = True
            raise VoiceError(
                "Local transcription failed; restart voice setup.",
                code="internal_error",
            ) from None
