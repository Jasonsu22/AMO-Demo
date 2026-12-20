"""Who is talking, and have they finished? Two small CPU models, so they keep working while the
GPU is busy generating speech:

  VoiceDetector  Silero VAD (MIT, 2 MB): is there a voice in this 32 ms?
  end_of_turn()  Smart Turn v3.2 (BSD-2, 8 MB): does the sentence so far sound finished?"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

RATE = 16000
BLOCK = 512  # Silero's 32 ms window
_CONTEXT = 64


@lru_cache(maxsize=None)
def _session(repo: str, filename: str):
    import onnxruntime as ort
    from huggingface_hub import hf_hub_download

    opts = ort.SessionOptions()
    opts.inter_op_num_threads = 1
    opts.intra_op_num_threads = 1 if "silero" in repo else 2
    opts.log_severity_level = 3
    return ort.InferenceSession(hf_hub_download(repo, filename), opts, providers=["CPUExecutionProvider"])


class VoiceDetector:
    """Feed consecutive 512-sample float32 blocks; returns the probability of speech."""

    def __init__(self):
        self._s = _session("onnx-community/silero-vad", "onnx/model.onnx")
        self.reset()

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), np.float32)
        self._tail = np.zeros(_CONTEXT, np.float32)

    def __call__(self, block: np.ndarray) -> float:
        x = np.concatenate([self._tail, block]).astype(np.float32)
        self._tail = x[-_CONTEXT:]
        p, self._state = self._s.run(None, {"input": x[None], "state": self._state, "sr": np.array(RATE, np.int64)})
        return float(p[0, 0])


class EchoGuard:
    """Recognises our own voice coming back through the microphone. Keeps what was sent to the
    speaker (with its expected time) and correlates it with the microphone over the plausible
    delays. A safety net behind the browser's echo cancellation, not a replacement."""

    EARLY, LATE = 0.15, 0.9  # seconds around the expected time in which an echo may arrive
    THRESHOLD = 0.28  # measured on 195 cases: users alone stay below 0.21, 98% of echoes above 0.39

    def __init__(self):
        self._out = np.zeros(0, np.float32)
        self._start = 0.0  # time of the first sample kept

    def played(self, audio: np.ndarray, rate: int, at: float) -> None:
        x = np.interp(np.arange(int(len(audio) * RATE / rate)) * rate / RATE, np.arange(len(audio)), audio).astype(np.float32)
        if not len(self._out) or at < self._start:
            # the silence before counts too: the very first sounds are compared with it
            self._out, self._start = np.concatenate([np.zeros(2 * RATE, np.float32), x]), at - 2
            return
        i = int((at - self._start) * RATE)
        out = np.zeros(max(len(self._out), i + len(x)), np.float32)
        out[: len(self._out)] = self._out
        out[i : i + len(x)] = x
        self._out = out

    def stopped(self, now: float) -> None:
        """Playback was cut: what was queued after `now` will never be heard."""
        self._out = self._out[: max(0, int((now + 0.1 - self._start) * RATE))]

    @staticmethod
    def _voice_band(x: np.ndarray) -> np.ndarray:
        """200-4000 Hz, rising with frequency: low notes make any two voices look alike, and
        higher ones do not survive speakers, resampling and clock drift."""
        f = np.fft.rfftfreq(len(x), 1 / RATE)
        return np.fft.irfft(np.fft.rfft(x) * np.where((f >= 200) & (f <= 4000), f / 1000, 0.0), len(x))

    def is_echo(self, mic: np.ndarray, end: float) -> bool:
        mic = self._voice_band(mic)
        n = len(mic)
        lo = int((end - self._start - self.LATE) * RATE) - n
        hi = int((end - self._start + self.EARLY) * RATE)
        if lo > 0 and lo > RATE * 30:  # forget what can no longer echo
            self._out, self._start, lo, hi = self._out[lo:], self._start + lo / RATE, 0, hi - lo
        ref = self._out[max(lo, 0) : max(hi, 0)]
        if len(ref) < n or not (power := float(mic @ mic)):
            return False
        ref = self._voice_band(ref)
        size = 1 << (len(ref) + n - 1).bit_length()
        corr = np.fft.irfft(np.fft.rfft(ref, size) * np.conj(np.fft.rfft(mic, size)), size)[: len(ref) - n + 1]
        energy = np.cumsum(np.r_[0.0, ref.astype(np.float64) ** 2])
        energy = energy[n:] - energy[:-n]
        loud = energy > max(0.02 * energy.max(), 1e-9)
        return bool(loud.any()) and float(np.max(np.abs(corr[loud]) / np.sqrt(energy[loud] * power))) > self.THRESHOLD


@lru_cache(maxsize=None)
def _features():
    from transformers import WhisperFeatureExtractor

    return WhisperFeatureExtractor(chunk_length=8)


def end_of_turn(audio16k: np.ndarray) -> float:
    """Probability that the speaker has finished, from the last 8 s of their turn."""
    n = 8 * RATE
    x = audio16k[-n:].astype(np.float32)
    x = np.pad(x, (n - len(x), 0))
    f = _features()(x, sampling_rate=RATE, return_tensors="np", padding="max_length", max_length=n,
                    truncation=True, do_normalize=True).input_features.astype(np.float32)
    s = _session("pipecat-ai/smart-turn-v3", "smart-turn-v3.2-cpu.onnx")
    return float(s.run(None, {s.get_inputs()[0].name: f})[0].reshape(-1)[0])
