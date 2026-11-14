"""
Voice input for the LLM assistant, using Vosk (offline speech-to-text).

Two ways to talk to it:
  1. Wake word, for anything (questions and commands):
         "computer"  ...  "what is the capital of France"
     Saying the name anywhere in a sentence also works:
         "clear the desk, computer"
  2. No wake word, for desk presets only (ALWAYS_LISTEN = True):
         "can you clear the desk"      -> runs it
         "maybe the gaming setup?"     -> asks "Did you want Gaming Setup?"
         "I should clear my desk later" -> ignored (not meant for the desk)
     on_overheard(text) decides; see llm.check_command().

Two Vosk recognizers share one model:
  - wake_rec only knows the wake word, so it ignores everything else
  - open_rec transcribes anything
Silero VAD (vad.py) sits in front of them, so silence is skipped.

This module does not depend on any particular main.py:
    from voice_recognition import run
    run(on_text=my_function)              # my_function("what is ...")

Setup (once per computer, from the repo's top folder):
    pip install vosk sounddevice piper-tts
    (Linux / Jetson only:  sudo apt install libportaudio2 alsa-utils)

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
import random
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

# Wake word / its name (must be a real English word the Vosk model knows)
WAKE_WORD = "computer"
LISTEN_SECONDS = 5.0         # time to START asking after "Yes?" finishes
MAX_QUESTION_SECONDS = 15.0  # hard limit for one question
MIN_WORDS = 2                # shorter results are treated as noise...
SHORT_ANSWERS = {            # ...except these, so "yes" / "no" work
    "yes", "yeah", "yep", "yup", "sure", "okay", "ok", "correct",
    "no", "nope", "nah", "cancel",
}
FOLLOW_UP_SECONDS = 4.0      # keep listening this long after a reply, so a
                             # follow-up needs no wake word (0 = off)
ALWAYS_LISTEN = True         # True = preset commands work without the wake word

# Silero voice activity detection (vad.py): Vosk only processes audio around
# speech, which saves a lot of CPU. Turns itself off if the model is missing.
USE_VAD = True
VAD_THRESHOLD = 0.5          # 0..1: higher = needs clearer speech to count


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


def run(on_text, is_paused=lambda: False, on_wake=None, on_interrupt=None,
        on_new_conversation=None, on_overheard=None):
    """
    Listen forever. After the wake word, calls on_text(text) with the
    question that was asked.
    is_paused() should return True while the speaker is talking, so the mic
    doesn't hear our own voice and react to it.
    on_wake() (optional) is called whenever the wake word is heard,
    e.g. to say "Yes?" so the user knows it's listening.
    on_interrupt() (optional) is called if the wake word is said WHILE the
    speaker is talking, e.g. to stop the audio. Without it, the mic is
    ignored completely while talking.
    on_new_conversation() (optional) is called when the wake word wakes it
    from sleep, e.g. to make the LLM forget the previous conversation.
    Follow-ups and interrupts keep the conversation going.
    on_overheard(text) (optional, used when ALWAYS_LISTEN is True) gets every
    sentence heard while asleep. Return True if it was handled (a command
    was run or a question asked); a follow-up window then opens.
    """
    if not MODEL_PATH.is_dir():
        print(f"Vosk model not found at {MODEL_PATH}")
        return

    SetLogLevel(-1)                       # silence Vosk's internal logging
    model = Model(str(MODEL_PATH))

    rate = int(sd.query_devices(MIC_DEVICE, "input")["default_samplerate"])
    wake_rec = KaldiRecognizer(model, rate, json.dumps([WAKE_WORD, "[unk]"]))
    open_rec = KaldiRecognizer(model, rate)   # no grammar = open speech
    overhear = ALWAYS_LISTEN and on_overheard is not None

    # Voice activity detection: skip Vosk on silence (saves CPU)
    gate = None
    if USE_VAD:
        try:
            from vad import SpeechGate
            gate = SpeechGate(rate, BLOCK_SECONDS, threshold=VAD_THRESHOLD)
            if not gate.active:
                gate = None
        except ImportError as e:
            print(f"VAD off ({e}). Every chunk will go to Vosk.")

    audio = queue.Queue()
    state = {"stale": False}

    def callback(indata, frames, time_info, status):
        audio.put(bytes(indata))

    def feed(rec, data):
        """Give audio to a recognizer. True when it finished a sentence."""
        return data is not None and rec.AcceptWaveform(data)

    def reset():
        """Forget old audio and start both recognizers fresh."""
        _drain(audio)
        wake_rec.Reset()
        open_rec.Reset()
        if gate:
            gate.reset()
        state["stale"] = True

    # Listening state
    asking = False      # False = asleep, True = listening for a question
    started = 0.0       # when the question window opened
    window = LISTEN_SECONDS   # length of the current listening window
    deadline = 0.0      # give up if nothing has been said by then

    def open_window(seconds):
        """Start listening for a question for this many seconds."""
        nonlocal asking, started, window, deadline
        asking = True
        started = time.monotonic()
        window = seconds
        deadline = started + seconds

    def wake(fresh):
        """The wake word was heard: reply and listen for a question.
        fresh=True starts a new conversation (waking from sleep)."""
        print("Wake word heard, listening for a question...")
        if fresh and on_new_conversation:
            on_new_conversation()
        if on_wake:
            on_wake()
        reset()
        open_window(LISTEN_SECONDS)

    def handle(text, fresh=False):
        """Pass a request to on_text, then wait for a follow-up."""
        nonlocal asking
        if fresh and on_new_conversation:
            on_new_conversation()
        print(f'You: "{text}"')
        on_text(text)
        reset()                         # drop anything recorded during the answer
        if FOLLOW_UP_SECONDS > 0:
            print("(Listening for a follow-up...)")
            open_window(FOLLOW_UP_SECONDS)
        else:
            asking = False

    with sd.RawInputStream(samplerate=rate, blocksize=int(rate * BLOCK_SECONDS),
                           device=MIC_DEVICE, dtype="int16", channels=1,
                           callback=callback):
        how = " Preset commands work without it." if overhear else ""
        vad_note = " (Silero VAD on)" if gate else ""
        print(f'Listening ({rate} Hz){vad_note}. Say "{WAKE_WORD}", then ask a question.{how}')
        was_paused = False

        while True:
            raw = audio.get()
            # The VAD passes on only audio around speech (silence -> nothing).
            # Silence still goes round the loop once, as None, so the
            # listening windows keep timing out normally.
            chunks = gate.process(raw) if gate else [raw]
            state["stale"] = False
            for data in (chunks or [None]):
                if state["stale"]:          # reset() just ran: drop the rest
                    break

                # While a voice line is playing, only listen for the wake word
                # (to interrupt), and ignore everything else
                if is_paused():
                    if not was_paused:
                        wake_rec.Reset()
                    was_paused = True
                    if on_interrupt and feed(wake_rec, data):
                        if WAKE_WORD in _result_text(wake_rec).split():
                            print("Interrupted.")
                            on_interrupt()
                            was_paused = False
                            wake(fresh=False)
                    continue
                if was_paused:
                    was_paused = False
                    reset()
                    if asking:
                        # Start the question window only after the reply has finished
                        started = time.monotonic()
                        deadline = started + window
                    continue

                # ---------- Asleep: wake word, or (optionally) overheard commands ----------
                if not asking:
                    woke = (feed(wake_rec, data)
                            and WAKE_WORD in _result_text(wake_rec).split())
                    if not overhear:
                        if woke:
                            wake(fresh=True)
                        continue

                    # Both recognizers hear the same audio. If the wake word was
                    # heard, check what else was said in the same breath
                    # ("computer, clear the desk") before treating it as a bare wake.
                    open_done = feed(open_rec, data)
                    if woke:
                        if open_done:
                            text = _result_text(open_rec)
                        else:
                            text = _clean(json.loads(open_rec.FinalResult()).get("text", ""))
                    elif open_done:
                        text = _result_text(open_rec)
                    else:
                        continue
                    words = text.split()
                    if not words and not woke:
                        continue
                    if woke or WAKE_WORD in words:
                        # Its name, alone or in a sentence: "clear the desk, computer"
                        rest = [w for w in words if w != WAKE_WORD]
                        if len(rest) >= MIN_WORDS:
                            handle(" ".join(rest), fresh=True)
                        else:
                            wake(fresh=True)
                        continue
                    if on_overheard(text):
                        reset()
                        if FOLLOW_UP_SECONDS > 0:
                            open_window(FOLLOW_UP_SECONDS)
                    elif DEBUG_PRINT:
                        print(f'(overheard, ignored) "{text}"')
                    continue

                # ---------- Listening for a question ----------
                if feed(open_rec, data):
                    text = _result_text(open_rec)
                    words = text.split()
                    said_wake = bool(words) and words[0] == WAKE_WORD
                    if said_wake:                         # said the wake word again
                        words = words[1:]
                        text = " ".join(words)

                    if said_wake and not words:
                        # Wake word alone while already listening (e.g. during a
                        # follow-up): answer it, but keep the conversation going
                        wake(fresh=False)
                        continue

                    if len(words) >= MIN_WORDS or text in SHORT_ANSWERS:
                        handle(text)
                    elif text and DEBUG_PRINT:
                        print(f'Heard (ignored, too short): "{text}"')
                    continue

                # Time's up, unless the user is still in the middle of a sentence
                now = time.monotonic()
                if now > started + MAX_QUESTION_SECONDS or (
                    now > deadline and not _partial_text(open_rec)
                ):
                    print(f'Going back to sleep. Say "{WAKE_WORD}" to wake me.')
                    asking = False
                    reset()


# Answers to "Did you want ...?"
YES_WORDS = {"yes", "yeah", "yep", "yup", "sure", "okay", "ok", "correct", "please"}
NO_WORDS = {"no", "nope", "nah", "cancel", "don't", "dont", "never"}
CONFIRM_SECONDS = 10.0   # a "yes" later than this no longer counts


def _yes_or_no(text):
    """'yes', 'no', or None for anything else."""
    words = set(text.lower().split())
    if words & NO_WORDS:
        return "no"
    if words & YES_WORDS or text.lower() in {"do it", "go ahead", "go for it"}:
        return "yes"
    return None


if __name__ == "__main__":
    if "--list" in sys.argv:
        print(sd.query_devices())
        sys.exit()

    if "--silent" in sys.argv:
        # Only print what Vosk heard: no LLM, no speech
        def on_text(text):
            print(f"[no LLM] {text}")

        def on_overheard(text):
            print(f"[overheard] {text}")
            return False

        on_wake, is_paused, on_interrupt = None, (lambda: False), None
        new_conversation = None
    else:
        # Full loop: voice in -> LLM -> command and/or Piper voice out.
        # speak_async plays in the background, so the loop keeps listening
        # and saying the wake word mid-answer cuts it off.
        from llm import ask, new_conversation, check_command
        from tts import speak_async, stop_speaking, is_speaking as is_paused

        on_interrupt = stop_speaking
        pending = {"action": None, "reply": "", "time": 0.0}   # awaiting "yes"

        def run_action(name):
            """Carry out a command (a gesture name like "Six").
            TODO: call whatever moves the desk when this gesture is made."""
            pass

        def do_command(action, reply):
            ack = random.choice(["Understood", "As you wish", "Roger that"])
            print(f"Action: {action}  ({reply})")
            speak_async(f"{ack}. {reply}")    # e.g. "Understood. Switching to Clear Desk."
            run_action(action)

        def on_wake():
            speak_async(random.choice(["At your service", "I'm listening", "Yes?"]))

        def on_overheard(text):
            """Speech without the wake word: only acts on desk presets."""
            result = check_command(text)
            if result is None:
                return False
            if result["confirm"]:
                print(f'Overheard: "{text}" -> asking first')
                pending.update(action=result["action"], reply=result["reply"],
                               time=time.monotonic())
                speak_async(result["question"])
            else:
                print(f'Overheard: "{text}"')
                do_command(result["action"], result["reply"])
            return True

        def on_text(text):
            # Answer to "Did you want ...?"
            if pending["action"] and time.monotonic() - pending["time"] < CONFIRM_SECONDS:
                answer = _yes_or_no(text)
                action, reply = pending["action"], pending["reply"]
                pending["action"] = None
                if answer == "yes":
                    do_command(action, reply)
                    return
                if answer == "no":
                    print("Assistant: Okay, never mind.")
                    speak_async("Okay, never mind.")
                    return
                # Anything else: forget the question and treat it normally
            pending["action"] = None

            reply, action = ask(text)
            if action:
                do_command(action, reply)
            else:
                print(f"Assistant: {reply}")
                speak_async(reply)

    try:
        run(on_text=on_text, is_paused=is_paused, on_wake=on_wake,
            on_interrupt=on_interrupt, on_new_conversation=new_conversation,
            on_overheard=on_overheard)
    except KeyboardInterrupt:
        print("Stopped with Ctrl+C")