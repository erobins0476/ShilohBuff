"""
Piper text-to-speech helper (works on Windows, macOS, Linux and Jetson).

Usage from other scripts:
    from tts import speak, speak_async, stop_speaking, is_speaking
    speak("Hello")          # blocks until the audio finishes playing
    speak_async("Hello")    # starts playing and returns right away
    stop_speaking()         # cuts off whatever is playing (for interrupts)

Test on its own:
    python tts.py

The voice model lives inside the repo, next to this file:
    VoiceAssistant/piper/en_US-lessac-medium.onnx
    VoiceAssistant/piper/en_US-lessac-medium.onnx.json   <- required too
"""

import os
import platform
import shutil
import subprocess
import tempfile
import time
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

_voice = None
_speaking = False      # True while a voice line is being generated
_play_until = 0.0      # time when the current audio will finish
_player = None         # audio player process (macOS / Linux)
_file_index = 0        # alternate between two temp files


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


def _player_command(path):
    """The command-line audio player to use on macOS / Linux, or None."""
    if SYSTEM == "Darwin":
        players = [["afplay", path]]
    else:
        players = [["aplay", "-q", path], ["paplay", path],
                   ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path]]
    for cmd in players:
        if shutil.which(cmd[0]):
            return cmd
    return None


def _make_wav(text):
    """Generate speech into a temp .wav file. Returns (path, seconds) or None."""
    global _file_index
    try:
        voice = _get_voice()
    except (FileNotFoundError, ImportError) as e:
        print(f"TTS unavailable: {e}")
        return None
    # Two files in turn, so we never overwrite one that may still be open
    _file_index = 1 - _file_index
    out_path = os.path.join(tempfile.gettempdir(), f"gesture_tts_{_file_index}.wav")
    with wave.open(out_path, "wb") as wav_file:
        voice.synthesize_wav(text, wav_file)
    with wave.open(out_path, "rb") as wav_file:
        seconds = wav_file.getnframes() / float(wav_file.getframerate())
    return out_path, seconds


def stop_speaking():
    """Stop whatever is playing right now."""
    global _player, _play_until
    if SYSTEM == "Windows":
        import winsound
        winsound.PlaySound(None, winsound.SND_PURGE)
    elif _player is not None and _player.poll() is None:
        _player.terminate()
    _player = None
    _play_until = 0.0


def is_speaking():
    """True while a voice line is being generated or played.
    Pass to voice_recognition.run(is_paused=is_speaking) so the mic
    doesn't hear our own voice and react to it."""
    if _speaking:
        return True
    if _player is not None:
        return _player.poll() is None
    return time.monotonic() < _play_until


def speak_async(text):
    """Start speaking and return right away (audio plays in the background)."""
    global _speaking, _player, _play_until
    stop_speaking()                 # never talk over ourselves
    _speaking = True
    try:
        made = _make_wav(text)
        if made is None:
            return
        path, seconds = made
        if SYSTEM == "Windows":
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        else:
            cmd = _player_command(path)
            if cmd is None:
                print("No audio player found (install alsa-utils for 'aplay').")
                return
            _player = subprocess.Popen(cmd)
        _play_until = time.monotonic() + seconds + 0.2   # small safety margin
    finally:
        _speaking = False


def speak(text):
    """Generate speech with Piper, play it, and wait until it finishes."""
    speak_async(text)
    while is_speaking():
        time.sleep(0.05)


if __name__ == "__main__":
    config = Path(str(MODEL_PATH) + ".json")
    for p in (MODEL_PATH, config):
        print(("OK      " if p.exists() else "MISSING ") + str(p))
    speak("Hello")
    speak_async("This sentence gets cut off halfway through, as an interrupt test.")
    time.sleep(1.5)
    stop_speaking()
    print("Stopped early. Done.")