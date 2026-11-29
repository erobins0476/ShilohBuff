"""
Voice activity detection (VAD) with Silero, run through ONNX Runtime.

Answers "is someone speaking in this audio?" so Vosk only has to process
audio that contains speech. That saves a lot of CPU, which matters on the
Jetson now that the assistant listens all the time.

No PyTorch needed: ONNX Runtime is already installed with piper-tts.
The model (MIT license, about 2 MB) lives next to this file:
    VoiceAssistant/silero/silero_vad.onnx
Source: https://github.com/snakers4/silero-vad (src/silero_vad/data/silero_vad.onnx)

Usage:
    gate = SpeechGate(mic_rate=44100, block_seconds=0.25)
    for chunk in gate.process(raw_audio_bytes):
        ...   # only chunks around speech come out; silence comes out empty
"""

import os
from collections import deque
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(
    os.environ.get("SILERO_MODEL", BASE_DIR / "silero" / "silero_vad.onnx")
)

VAD_RATE = 16000        # Silero works at 16 kHz...
WINDOW = 512            # ...on 512-sample windows (32 ms)
CONTEXT = 64            # samples carried over between windows (as Silero expects)


class SileroVAD:
    """Speech probability (0..1) for audio from a mic at any sample rate."""

    def __init__(self, mic_rate, model_path=MODEL_PATH):
        import onnxruntime as ort   # installed with piper-tts

        options = ort.SessionOptions()
        options.inter_op_num_threads = 1    # tiny model: one thread is plenty
        options.intra_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(model_path), sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self.mic_rate = mic_rate
        self.step = mic_rate / VAD_RATE     # mic samples per 16 kHz sample
        self.reset()

    def reset(self):
        """Forget everything heard so far."""
        self.state = np.zeros((2, 1, 128), dtype=np.float32)
        self.context = np.zeros((1, CONTEXT), dtype=np.float32)
        self.pending = np.zeros(0, dtype=np.float32)   # 16 kHz samples not yet used
        self.prev = 0.0      # last mic sample, for smooth resampling across chunks
        self.pos = 1.0       # where the next 16 kHz sample falls (resampling)

    def _resample(self, x):
        """Mic-rate samples -> 16 kHz samples (linear interpolation)."""
        if self.mic_rate == VAD_RATE:
            return x
        x = np.concatenate(([self.prev], x))
        if len(x) < 2:
            return np.zeros(0, dtype=np.float32)
        positions = np.arange(self.pos, len(x) - 1, self.step)
        out = np.interp(positions, np.arange(len(x)), x).astype(np.float32)
        last = positions[-1] if len(positions) else self.pos - self.step
        self.pos = last + self.step - (len(x) - 1)
        self.prev = x[-1]
        return out

    def probability(self, raw):
        """Highest speech probability found in this chunk of 16-bit mono audio."""
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        self.pending = np.concatenate((self.pending, self._resample(samples)))
        best = 0.0
        sr = np.array(VAD_RATE, dtype=np.int64)
        while len(self.pending) >= WINDOW:
            window = self.pending[:WINDOW].reshape(1, WINDOW)
            self.pending = self.pending[WINDOW:]
            x = np.concatenate((self.context, window), axis=1)
            out, self.state = self.session.run(
                None, {"input": x, "state": self.state, "sr": sr})
            self.context = x[:, -CONTEXT:]
            best = max(best, float(out[0][0]))
        return best


class SpeechGate:
    """
    Passes audio on only around speech:
      - silence is dropped (Vosk doesn't have to process it)
      - when speech starts, the last PREROLL seconds are passed on first,
        so the start of the first word isn't cut off
      - after speech stops, audio keeps flowing for HANGOVER seconds, then a
        short burst of digital silence, so Vosk can tell the sentence ended
    If the model or ONNX Runtime is missing, it passes everything through.
    """

    def __init__(self, mic_rate, block_seconds, threshold=0.5,
                 preroll_seconds=0.5, hangover_seconds=0.75, enabled=True):
        self.threshold = threshold
        self.preroll_blocks = max(1, round(preroll_seconds / block_seconds))
        self.hangover_blocks = max(1, round(hangover_seconds / block_seconds))
        self.silence = bytes(2 * int(mic_rate * 0.6))   # 0.6 s of 16-bit zeros
        self.vad = None
        if enabled:
            try:
                self.vad = SileroVAD(mic_rate)
            except Exception as e:
                print(f"VAD off ({e}). Every chunk will go to Vosk.")
        self.reset()

    @property
    def active(self):
        return self.vad is not None

    def reset(self):
        """Forget buffered audio, e.g. after the assistant has spoken."""
        self.preroll = deque(maxlen=self.preroll_blocks)
        self.quiet = 0          # silent blocks since speech was last heard
        self.open = False
        self.ended = False
        if self.vad:
            self.vad.reset()

    def process(self, raw):
        """
        Chunks to pass on to Vosk for this mic chunk (empty list = skip).
        Sets self.ended when this chunk is where the speech finished.
        """
        self.ended = False
        if self.vad is None:
            return [raw]
        speech = self.vad.probability(raw) >= self.threshold
        if speech:
            self.quiet = 0
            if not self.open:
                self.open = True
                chunks = list(self.preroll) + [raw]
                self.preroll.clear()
                return chunks
            return [raw]
        if self.open:
            self.quiet += 1
            if self.quiet <= self.hangover_blocks:
                return [raw]
            self.open = False          # speech is over: let Vosk finish the sentence
            self.ended = True
            self.preroll.clear()
            return [raw, self.silence]
        self.preroll.append(raw)
        return []


if __name__ == "__main__":
    # Live test: shows the speech probability while you talk.
    import sounddevice as sd

    rate = int(sd.query_devices(None, "input")["default_samplerate"])
    vad = SileroVAD(rate)
    print(f"Model: {MODEL_PATH}\nMic: {rate} Hz. Talk; Ctrl+C to stop.")
    try:
        with sd.RawInputStream(samplerate=rate, blocksize=int(rate * 0.25),
                               dtype="int16", channels=1) as stream:
            while True:
                data, _ = stream.read(int(rate * 0.25))
                p = vad.probability(bytes(data))
                print(f"{p:4.2f} {'#' * int(p * 40):40} {'SPEECH' if p >= 0.5 else ''}")
    except KeyboardInterrupt:
        print()