"""
Piper text-to-speech helper (works on Windows, macOS, Linux and Jetson).

Usage from other scripts:
    from tts import speak
    speak("Hello")          # blocks until the audio finishes playing

Test on its own:
    python tts.py

Setup (once per computer):
    pip install -r requirements.txt

The voice model lives inside the repo, next to this file:
    VoiceAssistant/piper/en_US-lessac-medium.onnx
    VoiceAssistant/piper/en_US-lessac-medium.onnx.json   <- required too
"""

import os
import platform
import shutil
import subprocess
import tempfile
import threading
import wave
from pathlib import Path

# ---------------- Paths (no editing needed) ----------------
# Everything is found relative to this file, so the repo works
# wherever it is cloned. Set PIPER_MODEL to override the model.
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(
    os.environ.get("PIPER_MODEL", BASE_DIR / "piper" / "en_US-lessac-medium.onnx")
)
# ------------------------------------------------------------

SYSTEM = platform.system()  # "Windows", "Darwin" (macOS) or "Linux"

# Only one voice line at a time, so two gestures can't talk over each other
_speak_lock = threading.Lock()
_voice = None


def _get_voice():
    """Load the Piper voice once and reuse it (loading is the slow part)."""
    global _voice
    if _voice is None:
        from piper import PiperVoice  # pip install piper-tts

        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Piper model not found: {MODEL_PATH}")
        config = Path(str(MODEL_PATH) + ".json")
        if not config.exists():
            raise FileNotFoundError(f"Piper model config not found: {config}")
        _voice = PiperVoice.load(str(MODEL_PATH), config_path=str(config))
    return _voice


def _play_wav(path):
    """Play a .wav file with whatever the operating system already has."""
    if SYSTEM == "Windows":
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME)  # blocks until done
        return
    if SYSTEM == "Darwin":
        players = [["afplay", path]]
    else:
        players = [["aplay", "-q", path], ["paplay", path],
                   ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path]]
    for cmd in players:
        if shutil.which(cmd[0]):
            subprocess.run(cmd, check=False)
            return
    print("No audio player found (install alsa-utils for 'aplay').")


def is_speaking():
    """True while a voice line is being generated or played.
    Pass to voice_recognition.run(is_paused=is_speaking) so the mic
    doesn't hear our own voice and react to it."""
    return _speak_lock.locked()


def speak(text):
    """Generate speech with Piper and play it. Safe to call from threads."""
    with _speak_lock:
        try:
            voice = _get_voice()
        except (FileNotFoundError, ImportError) as e:
            print(f"TTS unavailable: {e}")
            return
        out_path = os.path.join(tempfile.gettempdir(), "gesture_tts.wav")
        with wave.open(out_path, "wb") as wav_file:
            voice.synthesize_wav(text, wav_file)
        _play_wav(out_path)


if __name__ == "__main__":
    config = Path(str(MODEL_PATH) + ".json")
    for p in (MODEL_PATH, config):
        print(("OK      " if p.exists() else "MISSING ") + str(p))
    speak("Hello")