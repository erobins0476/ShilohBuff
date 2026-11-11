"""
Voice input for the LLM assistant, using Vosk (offline speech-to-text).

Say the wake word, wait for "Yes?", then ask a question:
    "computer"  ...  "what is the capital of France"
The question is passed to on_text(text) as a plain string, e.g. to send
to the LLM and speak the answer.

Two Vosk recognizers share one model:
  - wake_rec only knows the wake word, so it ignores everything else
  - open_rec transcribes anything, and is only used after the wake word
Pause briefly after the wake word: words said in the same breath as
the wake word are heard by wake_rec and dropped.

This module does not depend on any particular main.py:
    from voice_recognition import run
    run(on_text=my_function)              # my_function("what is ...")

Setup (once per computer, from the repo's top folder):
    pip install -r requirements.txt
    (Linux / Jetson only:  sudo apt install libportaudio2)

Test on its own (no camera):
    python VoiceAssistant/voice_recognition.py            # ask the LLM, hear the answer
Print what was heard only, no LLM or speech:
    python VoiceAssistant/voice_recognition.py --silent
List microphones:
    python VoiceAssistant/voice_recognition.py --list
"""

import json
import os
import queue
import sys
import time
from pathlib import Path

import sounddevice as sd
from vosk import Model, KaldiRecognizer, SetLogLevel

# ---------------- Paths (no editing needed) ----------------
# The Vosk model lives inside the repo, next to this file, so the project
# works wherever it is cloned. Set VOSK_MODEL to use a different model.
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(
    os.environ.get("VOSK_MODEL", BASE_DIR / "vosk" / "vosk-model-en-us-0.22-lgraph")
)
# ------------------------------------------------------------

MIC_DEVICE = None        # None = system default mic; or an index from --list
BLOCK_SECONDS = 0.25     # audio chunk size sent to Vosk
DEBUG_PRINT = True       # print things that were heard but ignored

# Wake word (must be a real English word the Vosk model knows)
WAKE_WORD = "computer"
LISTEN_SECONDS = 5.0         # time to START asking after "Yes?" finishes
MAX_QUESTION_SECONDS = 15.0  # hard limit for one question
MIN_WORDS = 2                # shorter results are treated as noise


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


def _result_text(rec):
    """Finished sentence from a recognizer, cleaned."""
    return _clean(json.loads(rec.Result()).get("text", ""))


def _partial_text(rec):
    """What the recognizer has heard so far in an unfinished sentence."""
    return _clean(json.loads(rec.PartialResult()).get("partial", ""))


def run(on_text, is_paused=lambda: False, on_wake=None):
    """
    Listen forever. After the wake word, calls on_text(text) with the
    question that was asked.
    is_paused() should return True while the speaker is talking, so the mic
    doesn't hear our own voice and react to it.
    on_wake() (optional) is called when the wake word is heard,
    e.g. to say "Yes?" so the user knows it's listening.
    """
    if not MODEL_PATH.is_dir():
        print(f"Vosk model not found at {MODEL_PATH}")
        return

    SetLogLevel(-1)                       # silence Vosk's internal logging
    model = Model(str(MODEL_PATH))

    rate = int(sd.query_devices(MIC_DEVICE, "input")["default_samplerate"])
    wake_rec = KaldiRecognizer(model, rate, json.dumps([WAKE_WORD, "[unk]"]))
    open_rec = KaldiRecognizer(model, rate)   # no grammar = open speech

    audio = queue.Queue()

    def callback(indata, frames, time_info, status):
        audio.put(bytes(indata))

    def reset():
        """Forget old audio and start both recognizers fresh."""
        _drain(audio)
        wake_rec.Reset()
        open_rec.Reset()

    with sd.RawInputStream(samplerate=rate, blocksize=int(rate * BLOCK_SECONDS),
                           device=MIC_DEVICE, dtype="int16", channels=1,
                           callback=callback):
        print(f'Listening ({rate} Hz). Say "{WAKE_WORD}", then ask a question.')
        asking = False      # False = waiting for wake word, True = listening for a question
        started = 0.0       # when the question window opened
        deadline = 0.0      # give up if nothing has been said by then
        was_paused = False

        while True:
            data = audio.get()

            # Ignore the mic while a voice line is playing
            if is_paused():
                was_paused = True
                continue
            if was_paused:
                was_paused = False
                reset()
                if asking:
                    # Start the question window only after "Yes?" has finished
                    started = time.monotonic()
                    deadline = started + LISTEN_SECONDS
                continue

            # ---------- Waiting for the wake word ----------
            if not asking:
                if wake_rec.AcceptWaveform(data):
                    if WAKE_WORD in _result_text(wake_rec).split():
                        print("Wake word heard, listening for a question...")
                        asking = True
                        if on_wake:
                            on_wake()
                        reset()
                        started = time.monotonic()
                        deadline = started + LISTEN_SECONDS
                continue

            # ---------- Listening for a question ----------
            if open_rec.AcceptWaveform(data):
                text = _result_text(open_rec)
                words = text.split()
                if words and words[0] == WAKE_WORD:   # said the wake word again
                    words = words[1:]
                    text = " ".join(words)

                if len(words) >= MIN_WORDS:
                    print(f'You: "{text}"')
                    on_text(text)
                    # Back to waiting; drop anything recorded during the answer
                    asking = False
                    reset()
                elif text and DEBUG_PRINT:
                    print(f'Heard (ignored, too short): "{text}"')
                continue

            # Time's up, unless the user is still in the middle of a sentence
            now = time.monotonic()
            if now > started + MAX_QUESTION_SECONDS or (
                now > deadline and not _partial_text(open_rec)
            ):
                print("No question heard, going back to sleep.")
                asking = False
                reset()


if __name__ == "__main__":
    if "--list" in sys.argv:
        print(sd.query_devices())
        sys.exit()

    if "--silent" in sys.argv:
        # Only print what Vosk heard: no LLM, no speech
        def on_text(text):
            print(f"[no LLM] {text}")
        on_wake, is_paused = None, (lambda: False)
    else:
        # Full loop: voice in -> LLM -> command and/or Piper voice out
        from llm import ask
        from tts import speak, is_speaking as is_paused
        from voice_actions import handle_gesture

        def on_wake():
            speak("Yes?")

        def on_text(text):
            reply, action = ask(text)
            if action:
                # Same handler gestures use. It plays its own voice line,
                # so the LLM's confirmation is only printed, not spoken.
                print(f"Action: {action}  ({reply})")
                handle_gesture(action)
            else:
                print(f"Assistant: {reply}")
                speak(reply)

    try:
        run(on_text=on_text, is_paused=is_paused, on_wake=on_wake)
    except KeyboardInterrupt:
        print("Stopped with Ctrl+C")