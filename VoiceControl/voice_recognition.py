"""
Voice command recognition with Vosk (offline speech-to-text).
 
Listens on the microphone and calls on_command(name) with the SAME names
gesture_recognition.py uses ("One", "Wreck 'Em", ...), so voice_actions.py
handles spoken commands and gestures the same way.
 
Vosk is limited to the command phrases below (a "grammar"), which makes it
far more accurate and faster than open dictation, especially on the Jetson.
Anything else you say is ignored.
 
Wake word: say the wake word, then a command within WAKE_WINDOW_SECONDS,
e.g. "jarvis ... preset one", or in one breath: "computer preset one".
 
This module does not depend on any particular main.py. Any program can use it:
    from voice_recognition import run
    run(on_command=my_function)              # my_function("One"), etc.
 
Test on its own (no camera):
    py -3.12 voice_recognition.py          (Windows)
    python3 voice_recognition.py           (Jetson)
List microphones:
    py -3.12 voice_recognition.py --list
"""
 
import json
import os
import platform
import queue
import sys
import time
 
import sounddevice as sd
from vosk import Model, KaldiRecognizer, SetLogLevel
 
IS_WINDOWS = platform.system() == "Windows"
 
# ---------------- Paths (edit these) ----------------
# The Vosk model folder lives outside the repo.
if IS_WINDOWS:
    MODEL_PATH = r"C:\Users\Student\OneDrive\Desktop\TTU\F26\Micro_Lab\Vosk\vosk-model-small-en-us-0.15"
else:
    MODEL_PATH = os.path.expanduser("~/vosk/vosk-model-small-en-us-0.15")
# ----------------------------------------------------
 
MIC_DEVICE = None        # None = system default mic; or an index from --list
BLOCK_SECONDS = 0.25     # audio chunk size sent to Vosk
DEBUG_PRINT = True       # print phrases that were heard but ignored
 
# Wake word (must be a real English word the Vosk model knows)
REQUIRE_WAKE_WORD = True # False = commands work without the wake word
WAKE_WORD = "jarvis"
WAKE_WINDOW_SECONDS = 5.0  # how long to wait for a command after the wake word
 
# Spoken phrase -> command name (names must match GESTURES / ACTIONS)
NUMBER_WORDS = {
    "one": "One", "two": "Two", "three": "Three", "four": "Four",
    "five": "Five", "six": "Six", "seven": "Seven", "eight": "Eight",
    "nine": "Nine", "ten": "Ten",
}
COMMANDS = {}
for word, name in NUMBER_WORDS.items():
    COMMANDS[f"preset {word}"] = name
    COMMANDS[f"platform {word}"] = name
COMMANDS["wreck em"] = "Wreck 'Em"
COMMANDS["wreck them"] = "Wreck 'Em"
COMMANDS["fist bump"] = "Fist Bump"
 
 
def _clean(text):
    """Drop Vosk's [unk] (unknown word) markers from a result."""
    return " ".join(w for w in text.split() if w != "[unk]")
 
 
def _drain(q):
    """Throw away audio that was recorded while we weren't listening."""
    try:
        while True:
            q.get_nowait()
    except queue.Empty:
        pass
 
 
def run(on_command, is_paused=lambda: False, on_wake=None):
    """
    Listen forever. Calls on_command(name) when a command phrase is heard.
    is_paused() should return True while the speaker is talking, so the mic
    doesn't hear our own voice lines and react to them.
    on_wake() (optional) is called when the wake word is heard by itself,
    e.g. to play a short "Yes?" so the user knows it's listening.
    """
    if not os.path.isdir(MODEL_PATH):
        print(f"Vosk model not found at {MODEL_PATH}")
        return
 
    SetLogLevel(-1)                       # silence Vosk's internal logging
    model = Model(MODEL_PATH)
 
    rate = int(sd.query_devices(MIC_DEVICE, "input")["default_samplerate"])
    phrases = list(COMMANDS)
    if REQUIRE_WAKE_WORD:
        phrases += [WAKE_WORD] + [f"{WAKE_WORD} {p}" for p in COMMANDS]
    grammar = json.dumps(phrases + ["[unk]"])
    rec = KaldiRecognizer(model, rate, grammar)
 
    audio = queue.Queue()
 
    def callback(indata, frames, time_info, status):
        audio.put(bytes(indata))
 
    with sd.RawInputStream(samplerate=rate, blocksize=int(rate * BLOCK_SECONDS),
                           device=MIC_DEVICE, dtype="int16", channels=1,
                           callback=callback):
        if REQUIRE_WAKE_WORD:
            print(f'Listening ({rate} Hz). Say "{WAKE_WORD}" then a command.')
        else:
            print(f"Listening for voice commands ({rate} Hz)...")
        was_paused = False
        awake_until = 0.0        # commands accepted until this time
        while True:
            data = audio.get()
 
            # Ignore the mic while a voice line is playing
            if is_paused():
                was_paused = True
                continue
            if was_paused:
                was_paused = False
                _drain(audio)
                rec.Reset()
                continue
 
            if not rec.AcceptWaveform(data):
                continue
            text = _clean(json.loads(rec.Result()).get("text", ""))
            if not text:
                continue
 
            name = None
            if not REQUIRE_WAKE_WORD:
                name = COMMANDS.get(text)
            elif text == WAKE_WORD:
                # Wake word alone: open the listening window
                print("Wake word heard, listening for a command...")
                if on_wake:
                    on_wake()
                _drain(audio)
                rec.Reset()
                awake_until = time.monotonic() + WAKE_WINDOW_SECONDS
                continue
            elif text.startswith(WAKE_WORD + " "):
                # Wake word + command in one breath
                name = COMMANDS.get(text[len(WAKE_WORD) + 1:])
            elif time.monotonic() < awake_until:
                # Command shortly after the wake word
                name = COMMANDS.get(text)
 
            if name:
                awake_until = 0.0
                print(f'Heard: "{text}" -> {name}')
                on_command(name)
                # Drop anything recorded while the action ran
                _drain(audio)
                rec.Reset()
            elif DEBUG_PRINT:
                hint = f' (say "{WAKE_WORD}" first)' if text in COMMANDS else ""
                print(f'Heard (ignored): "{text}"{hint}')
 
 
if __name__ == "__main__":
    if "--list" in sys.argv:
        print(sd.query_devices())
    else:
        # Run voice recognition alone (no speech output): just print commands.
        try:
            run(on_command=lambda name: print(f"[no voice] {name}"))
        except KeyboardInterrupt:
            print("Stopped with Ctrl+C")