"""
Piper text-to-speech helper.

Usage from other scripts:
    from tts import speak
    speak("Hello")          # blocks until the audio finishes playing

Test on its own:
    py -3.12 tts.py
"""

import os
import platform
import subprocess
import tempfile
import threading

IS_WINDOWS = platform.system() == "Windows"

# ---------------- Paths (edit these) ----------------
if IS_WINDOWS:
    BASE_PATH = r"C:\Users\Student\OneDrive\Desktop\TTU\F26\Micro_Lab\voiceAssistant"
    PIPER_PATH = os.path.join(BASE_PATH, "piper", "piper_windows_amd64", "piper", "piper.exe")
else:
    # Jetson / Linux: put the Linux aarch64 Piper build here
    BASE_PATH = os.path.expanduser("~/voiceAssistant")
    PIPER_PATH = os.path.join(BASE_PATH, "piper", "piper")

MODEL_PATH = os.path.join(BASE_PATH, "piper", "en_US-lessac-medium.onnx")
# ----------------------------------------------------

# Only one voice line at a time, so two gestures can't talk over each other
_speak_lock = threading.Lock()


def _play_wav(path):
    if IS_WINDOWS:
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME)   # blocks until done
    else:
        subprocess.run(["aplay", "-q", path], check=False)


def speak(text):
    """Generate speech with Piper and play it. Safe to call from threads."""
    with _speak_lock:
        out_path = os.path.join(tempfile.gettempdir(), "gesture_tts.wav")
        try:
            result = subprocess.run(
                [PIPER_PATH, "--model", MODEL_PATH, "--output_file", out_path],
                input=text.encode("utf-8"),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
        except FileNotFoundError:
            print(f"Piper not found at {PIPER_PATH}")
            return
        if result.returncode != 0:
            print("Piper error:", result.stderr.decode(errors="ignore"))
            return
        _play_wav(out_path)


if __name__ == "__main__":
    for p in (PIPER_PATH, MODEL_PATH):
        print(("OK      " if os.path.exists(p) else "MISSING ") + p)
    speak("Hello")