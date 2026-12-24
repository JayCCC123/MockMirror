"""Decode browser recordings to the mono float32 samples expected by Whisper."""

from io import BytesIO
from itertools import chain

import av
import numpy as np

SAMPLE_RATE = 16000


class AudioTooLong(ValueError):
    pass


def decode_recording(contents: bytes, suffix: str, max_seconds: float) -> np.ndarray:
    # MediaRecorder may omit duration metadata. Count actual samples, stopping
    # at the limit even when a small compressed file expands to hours of audio.
    pcm = BytesIO()
    resampler = av.AudioResampler(format="flt", layout="mono", rate=SAMPLE_RATE)
    options = {"format_whitelist": "matroska,webm,wav,ogg,mp3,mov,mp4,m4a", "protocol_whitelist": "pipe"}
    with av.open(BytesIO(contents), container_options=options, metadata_errors="ignore") as source:
        if suffix.lstrip(".") not in source.format.name.split(",") or not source.streams.audio:
            raise ValueError("Missing audio stream or incorrect container")

        samples = 0
        # A final None flushes samples buffered by the resampler.
        for frame in chain(source.decode(audio=0), [None]):
            for mono in resampler.resample(frame):
                samples += mono.samples
                if samples > max_seconds * SAMPLE_RATE:
                    raise AudioTooLong
                pcm.write(mono.to_ndarray())

    if not samples:
        raise ValueError("Empty audio stream")
    return np.frombuffer(pcm.getbuffer(), dtype=np.float32)
