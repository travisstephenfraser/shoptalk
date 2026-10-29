"""Standalone feasibility evidence, not a transcriber or human speech test.

Requires the one approved, already provisioned base.en. Never downloads a model.
This script can also be frozen separately to exercise native bundle loading.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path
from unittest.mock import patch

MODEL_REVISION = "5359861c739e955e79d9a303bcbc70fb988958b1"
MODEL_SHA256 = "a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    args = parser.parse_args()
    path = args.model.resolve(strict=True)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != MODEL_SHA256:
        parser.error("model does not match the approved base.en checksum")
    import numpy as np
    from pywhispercpp.model import Model

    started = time.monotonic()
    with patch(
        "pywhispercpp.utils.download_model",
        side_effect=AssertionError("implicit download forbidden"),
    ):
        model = Model(
            str(path),
            context_params={"use_gpu": False},
            n_threads=2,
            language="en",
            no_context=True,
            print_progress=False,
            print_realtime=False,
            print_timestamps=False,
            redirect_whispercpp_logs_to=None,
        )
    loaded_ms = (time.monotonic() - started) * 1000
    # Deliberately synthetic silence, not speech. No audio file is persisted.
    pcm = np.zeros(16000, dtype=np.float32)
    started = time.monotonic()
    segments = model.transcribe(pcm)
    decoded_ms = (time.monotonic() - started) * 1000
    abort_checks = 0

    def abort() -> bool:
        nonlocal abort_checks
        abort_checks += 1
        return True

    started = time.monotonic()
    aborted = model.transcribe(
        np.zeros(16000 * 30, dtype=np.float32), abort_callback=abort
    )
    aborted_ms = (time.monotonic() - started) * 1000
    if abort_checks == 0:
        raise AssertionError("native abort callback was not invoked")
    print(
        json.dumps(
            {
                "binding": "pywhispercpp==1.5.1",
                "model_revision": MODEL_REVISION,
                "model_sha256": digest,
                "cpu": True,
                "input": "synthetic float32 silence, 16 kHz",
                "load_ms": round(loaded_ms, 1),
                "decode_ms": round(decoded_ms, 1),
                "segments": len(segments),
                "abort_checks": abort_checks,
                "abort_ms": round(aborted_ms, 1),
                "abort_segments": len(aborted),
                "human_speech_verified": False,
            }
        )
    )


if __name__ == "__main__":
    main()
