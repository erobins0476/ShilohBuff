"""
Microphone input, using Vosk (offline speech-to-text) and Silero VAD (vad.py).

This module only decides WHAT was heard and HOW it was addressed:
    "direct"     the assistant's name was used (or the sentence is just after it)
    "follow_up"  said shortly after the desk spoke, so no name is needed
    "overheard"  anything else
and it spots "emergency stop" straight away, without waiting for the sentence
to end. voice_assistant.py decides what to do about it.

One Vosk recognizer transcribes everything, so the name can be changed while
running. It is matched loosely, to forgive small recognition mistakes.

Setup (once per computer):
    pip install vosk sounddevice piper-tts PySide6
    (Linux / Jetson only:  sudo apt install libportaudio2 alsa-utils)

Test on its own (prints what is heard, no LLM or speech):
    python VoiceAssistant/voice_recognition.py
List microphones:
    python VoiceAssistant/voice_recognition.py --list
"""

import json
import os
import queue
import re
import sys
import threading
import time
from difflib import SequenceMatcher
from pathlib import Path

from commands import is_emergency

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(
    os.environ.get("VOSK_MODEL", BASE_DIR / "vosk" / "vosk-model-en-us-0.22-lgraph")
)

MIC_DEVICE = None        # None = system default mic; or an index from --list
BLOCK_SECONDS = 0.25     # audio chunk size sent to Vosk
DEBUG_PRINT = True       # print what was heard
WINDOW_SECONDS = 5.0     # time to start talking after the name or a reply
MAX_WINDOW_SECONDS = 15.0
NAME_SIMILARITY = 0.82   # 0..1: how close a word must be to the name
ECHO_SECONDS = 1.0       # speech starting this soon after a reply may be its echo
ECHO_SIMILARITY = 0.62   # 0..1: how close to the end of the reply counts as echo
MIN_WORDS = 2            # shorter overheard sentences are treated as noise
USE_VAD = True
VAD_THRESHOLD = 0.5      # 0..1: higher = needs clearer speech to count

# A sentence starting with one of these is likely a real request, not our echo
REQUEST_WORDS = {"turn", "set", "move", "raise", "lower", "switch", "change", "make", "stop",
                 "open", "close", "delete", "save", "create", "activate", "go", "send", "put",
                 "monitor", "shelf", "workbench", "yes", "no", "cancel", "higher", "actually"}

# right after the name, these mean it is being told to do something
ORDERS = {"set", "sent", "semi", "turn", "change", "raise", "lower", "activate", "switch",
          "create", "rename", "move", "open", "reveal", "delete", "save"}

# "my computer", "a computer": talking ABOUT it, not to it
NOT_ADDRESSING = {"a", "an", "the", "my", "your", "this", "that", "new", "his", "her",
                  "their", "our"}


def find_name(text, name):
    """
    Look for the assistant's name. Returns (found, the request without it).
    Short names must match exactly; longer ones may be slightly off. If a real
    sentence follows the name, anything before it is dropped.
    """
    words = text.split()
    target = re.sub(r"[^a-z0-9 ]", "", name.lower()).split()
    if not target:
        return False, text
    size, joined = len(target), " ".join(target)
    spots = []
    for i in range(len(words) - size + 1):
        heard = " ".join(words[i:i + size])
        close = heard == joined or (
            len(joined) > 4 and SequenceMatcher(None, heard, joined).ratio() >= NAME_SIMILARITY)
        if not close:
            continue
        after = words[i + size:i + size + 2]
        asking = len(after) == 2 and after[0] in {"can", "could", "will", "would"} \
            and after[1] == "you"
        # "the computer set my..." (a stray "the") or "could you ... on the computer"
        asking = asking or (i and words[i - 1] == "the" and after[:1] and after[0] in ORDERS)
        asking = asking or (i + size == len(words) and re.search(
            r"\b(can|could|will|would) you\b", " ".join(words[:i])) is not None)
        if asking or not (i and words[i - 1] in NOT_ADDRESSING):
            spots.append(i)
    if not spots:
        return False, text

    after = words[spots[-1] + size:]
    if len([w for w in after if w not in {"please", "thanks", "thank", "you"}]) >= 2:
        return True, " ".join(after)
    used = {i + k for i in spots for k in range(size)}
    rest = [w for i, w in enumerate(words) if i not in used]
    if spots[0] == 1 and rest and rest[0] in {"hey", "okay", "ok"}:
        rest = rest[1:]
    return True, " ".join(rest)


def strip_echo(text, spoken, name):
    """Remove the tail of the desk's own reply from the front of what was heard."""
    words = text.split()
    said = re.sub(r"[^a-z0-9' ]", " ", spoken.lower()).split()
    if not words or (words[0] in REQUEST_WORDS and f" {text} " not in f" {' '.join(said)} "):
        return text
    first = name.lower().split()[0] if name.split() else ""
    limit = words.index(first) if first in words else len(words)
    if first in said[-6:]:
        limit = len(words)
    for k in range(min(limit, 8, len(words)), 1, -1):
        heard = " ".join(words[:k])
        if any(SequenceMatcher(None, heard, " ".join(said[-n:])).ratio() >= ECHO_SIMILARITY
               for n in (k - 1, k, k + 1) if 0 < n <= len(said)):
            return " ".join(words[k:])
    return text


class Listener:
    """
    Listens on its own thread between start() and stop().

    Callbacks (all called from the listening thread, so they must be quick):
        on_utterance(text, mode, heard)  mode is "direct", "follow_up" or "overheard";
                                    heard is the sentence with nothing removed
        on_wake()                  the name was said on its own
        on_emergency(heard)        "emergency stop" was heard
        on_interrupt()             the name was said while the desk was talking
    Functions it asks:
        get_name(), speaking_text() ("" when quiet), awaiting_answer()
    """

    def __init__(self, on_utterance, on_wake, on_emergency, on_interrupt,
                 get_name, speaking_text, awaiting_answer, device=MIC_DEVICE):
        self.on_utterance = on_utterance
        self.on_wake = on_wake
        self.on_emergency = on_emergency
        self.on_interrupt = on_interrupt
        self.get_name = get_name
        self.speaking_text = speaking_text
        self.awaiting_answer = awaiting_answer
        self.device = device
        self._thread = None
        self._stop = threading.Event()
        self._model = None
        self._window_wanted = None    # seconds, set by open_window()
        self._opened = 0.0
        self._deadline = 0.0          # 0 = no window open
        self._window_mode = "follow_up"
        self._last_reply = ""
        self._reply_ended = 0.0
        self._began = 0.0             # when the current sentence started

    # ---- control (safe to call from any thread) ----

    def start(self):
        if self.running():
            return
        self._stop = threading.Event()
        self._deadline, self._window_wanted = 0.0, None
        self._thread = threading.Thread(target=self._run, args=(self._stop,),
                                        name="voice-listener", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        thread = self._thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        self._thread = None
        self._deadline, self._window_wanted = 0.0, None

    def running(self):
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def open_window(self, seconds=WINDOW_SECONDS, mode="follow_up"):
        """Expect a reply. The time starts once the desk has finished talking."""
        self._window_mode = mode
        self._window_wanted = seconds

    # ---- what to do with recognized text ----

    def _tick(self, speaking, partial=""):
        """Open and close the listening window."""
        now = time.monotonic()
        if speaking:
            return
        if self._window_wanted:
            self._opened, self._deadline = now, now + self._window_wanted
            self._window_wanted = None
        elif self._deadline and (now > self._opened + MAX_WINDOW_SECONDS
                                 or (now > self._deadline and not partial)):
            self._deadline = 0.0

    def _sentence(self, text):
        """A finished sentence heard while the desk is quiet."""
        if DEBUG_PRINT:
            print(f'Heard: "{text}"')
        began, self._began = self._began or time.monotonic(), 0.0
        if self._reply_ended and began - self._reply_ended < ECHO_SECONDS:
            kept = strip_echo(text, self._last_reply, self.get_name())
            if kept != text:
                if DEBUG_PRINT:
                    print(f'  (own voice removed, left: "{kept}")')
                text = kept
                if not text:
                    return
        named, rest = find_name(text, self.get_name())
        if named and len(rest.split()) == 0:
            self.open_window(WINDOW_SECONDS, "direct")
            self.on_wake()
            return
        if named:
            mode = "direct"
        elif self._deadline:
            mode = self._window_mode
        else:
            mode = "overheard"
        if (mode == "overheard" and len(text.split()) < MIN_WORDS
                and not self.awaiting_answer()):
            return
        self._deadline = 0.0
        self.on_utterance(rest if named else text, mode, text)

    def _while_speaking(self, text, spoken):
        """The desk is talking: only react to its name (to cut it off)."""
        name = self.get_name()
        if find_name(text, name)[0] and not find_name(spoken.lower(), name)[0]:
            self.on_interrupt()
            self.open_window(WINDOW_SECONDS, "direct")
            return True
        return False

    def _emergency(self, text, spoken):
        # don't let the desk's own voice trigger it
        if is_emergency(text) and "emergency" not in spoken.lower():
            self._deadline, self._window_wanted = 0.0, None
            self.on_emergency(text)
            return True
        return False

    # ---- the audio loop ----

    def _run(self, stop):
        try:
            self._listen(stop)
        except Exception as e:
            print(f"Microphone stopped: {e}")

    def _listen(self, stop):
        import sounddevice as sd
        from vosk import KaldiRecognizer, Model, SetLogLevel

        if self._model is None:
            if not MODEL_PATH.is_dir():
                print(f"Vosk model not found at {MODEL_PATH}")
                return
            SetLogLevel(-1)
            self._model = Model(str(MODEL_PATH))

        rate = int(sd.query_devices(self.device, "input")["default_samplerate"])
        recognizer = KaldiRecognizer(self._model, rate)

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

        def callback(indata, frames, time_info, status):
            audio.put(bytes(indata))

        def restart():
            """Forget buffered audio and the sentence in progress."""
            while not audio.empty():
                audio.get_nowait()
            recognizer.Reset()
            if gate:
                gate.reset()

        with sd.RawInputStream(samplerate=rate, blocksize=int(rate * BLOCK_SECONDS),
                               device=self.device, dtype="int16", channels=1,
                               callback=callback):
            print(f'Listening ({rate} Hz). Name: "{self.get_name()}".')
            was_speaking = False
            while not stop.is_set():
                try:
                    raw = audio.get(timeout=0.2)
                except queue.Empty:
                    continue
                spoken = self.speaking_text()
                if spoken:
                    self._last_reply, self._began = spoken, 0.0
                if was_speaking and not spoken:
                    self._reply_ended = time.monotonic()
                    was_speaking = False
                    restart()                     # keep our own voice out of sentences
                    continue
                # (not on the way in: that could cut "emergency stop" in half)
                was_speaking = bool(spoken)

                chunks = gate.process(raw) if gate else [raw]
                ended = bool(gate) and gate.ended
                for i, data in enumerate(chunks):
                    done = recognizer.AcceptWaveform(data)
                    if ended and i == len(chunks) - 1 and not done:
                        # Don't wait for Vosk to decide: it may not until you speak again
                        result, done = json.loads(recognizer.FinalResult()), True
                    else:
                        result = json.loads(recognizer.Result() if done
                                            else recognizer.PartialResult())
                    text = result.get("text" if done else "partial", "")
                    text = " ".join(w for w in text.split() if w != "[unk]")
                    if not text or stop.is_set():
                        continue
                    if not spoken and not self._began:
                        self._began = time.monotonic()
                    if self._emergency(text, spoken):
                        restart()
                        break
                    if spoken:
                        if self._while_speaking(text, spoken):
                            restart()
                            was_speaking = False
                            break
                    elif done:
                        self._sentence(text)

                partial = json.loads(recognizer.PartialResult()).get("partial", "")
                self._tick(bool(self.speaking_text()), partial)


if __name__ == "__main__":
    if "--list" in sys.argv:
        import sounddevice as sd
        print(sd.query_devices())
        sys.exit()

    listener = Listener(
        on_utterance=lambda text, mode, heard: print(f"  [{mode}] {text}"),
        on_wake=lambda: print("  [wake]"),
        on_emergency=lambda heard: print("  [EMERGENCY STOP]"),
        on_interrupt=lambda: None,
        get_name=lambda: os.environ.get("ASSISTANT_NAME", "Computer"),
        speaking_text=lambda: "",
        awaiting_answer=lambda: False,
    )
    listener.start()
    try:
        while listener.running():
            time.sleep(0.2)
    except KeyboardInterrupt:
        listener.stop()
