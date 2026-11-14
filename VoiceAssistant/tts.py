"""
Piper text-to-speech helper (works on Windows, macOS, Linux and Jetson).

Usage from other scripts:
    from tts import speak, speak_async, stop_speaking, is_speaking
    speak("Hello")          # blocks until the audio finishes playing
    speak_async("Hello")    # starts playing and returns right away
    stop_speaking()         # cuts off whatever is playing (for interrupts)

Choosing the voice (for the UI):
    from tts import list_voices, set_voice, get_voice
    list_voices()                   # ["en_US-amy-medium", "en_US-lessac-medium", ...]
    set_voice("en_US-amy-medium")   # used from the next spoken line on
    get_voice()                     # "en_US-amy-medium"
The choice is kept in memory only (nothing is written to disk), so the
program starts with DEFAULT_VOICE each time unless the UI calls set_voice().

Voices live in VoiceAssistant/piper/ as PAIRS of files:
    en_US-lessac-medium.onnx
    en_US-lessac-medium.onnx.json   <- required too
Drop a new pair in that folder and it shows up in list_voices().

Test on its own:
    python tts.py                     # speak with the current voice
    python tts.py --list              # show available voices
    python tts.py en_US-amy-medium    # try a specific voice
"""

import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

# ---------------- Paths (no editing needed) ----------------
BASE_DIR = Path(__file__).resolve().parent
VOICES_DIR = BASE_DIR / "piper"
DEFAULT_VOICE = "en_US-lessac-medium"   # voice used until set_voice() is called
# Setting PIPER_MODEL to a .onnx path forces that voice and ignores set_voice()
FORCED_MODEL = os.environ.get("PIPER_MODEL")
# ------------------------------------------------------------

SYSTEM = platform.system()  # "Windows", "Darwin" (macOS) or "Linux"

_voice = None          # the loaded Piper voice
_voice_name = None     # which voice is loaded
_chosen = DEFAULT_VOICE  # voice picked with set_voice()
_warned = set()
_speaking = False      # True while a voice line is being generated
_play_until = 0.0      # time when the current audio will finish
_player = None         # audio player process (macOS / Linux)
_file_index = 0        # alternate between two temp files


# ---------------- Voice selection ----------------

def _voice_path(name):
    return VOICES_DIR / f"{name}.onnx"


def list_voices():
    """Names of all usable voices: .onnx files in piper/ that have their .onnx.json."""
    if not VOICES_DIR.is_dir():
        return []
    return sorted(p.stem for p in VOICES_DIR.glob("*.onnx")
                  if Path(str(p) + ".json").exists())


def set_voice(name):
    """Switch to another voice (by name, as list_voices() shows it).
    It is loaded on the next spoken line. Returns False and keeps the
    current voice if that name isn't installed in the piper folder."""
    global _chosen
    if name not in list_voices():
        print(f'Voice "{name}" not found in {VOICES_DIR}')
        return False
    _chosen = name
    return True


def get_voice():
    """The voice that is chosen (and used from the next spoken line)."""
    return _chosen


def current_voice():
    """The voice that is actually loaded right now (None before first use)."""
    return _voice_name


def _load(path):
    from piper import PiperVoice  # pip install piper-tts
    config = Path(str(path) + ".json")
    if not path.exists():
        raise FileNotFoundError(f"Piper model not found: {path}")
    if not config.exists():
        raise FileNotFoundError(f"Piper model config not found: {config}")
    return PiperVoice.load(str(path), config_path=str(config))


def _get_voice():
    """The Piper voice to speak with, switching if set_voice() picked another."""
    global _voice, _voice_name
    if FORCED_MODEL:
        if _voice is None:
            _voice, _voice_name = _load(Path(FORCED_MODEL)), Path(FORCED_MODEL).stem
        return _voice

    wanted = _chosen
    if wanted == _voice_name and _voice is not None:
        return _voice
    if wanted in list_voices():
        print(f"Loading voice: {wanted}")
        _voice, _voice_name = _load(_voice_path(wanted)), wanted
        return _voice

    # Chosen voice isn't installed: keep talking with what we have
    if wanted not in _warned:
        _warned.add(wanted)
        print(f'Voice "{wanted}" not found in {VOICES_DIR}; '
              f"using {_voice_name or DEFAULT_VOICE} instead.")
    if _voice is None:
        _voice, _voice_name = _load(_voice_path(DEFAULT_VOICE)), DEFAULT_VOICE
    return _voice


# ---------------- Playback ----------------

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
    voices = list_voices()
    if "--list" in sys.argv:
        print(f"Voices in {VOICES_DIR}:")
        for v in voices:
            print(f"  {v}{'   <- default' if v == DEFAULT_VOICE else ''}")
        sys.exit()

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args and not set_voice(args[0]):
        sys.exit()
    print(f"Available voices: {', '.join(voices) or 'none found'}")
    speak("Hello. This is how I sound.")
    print(f"Spoke with: {current_voice()}")