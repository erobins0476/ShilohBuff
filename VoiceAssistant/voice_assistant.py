"""
The voice assistant. This is the only module your program needs to import.

    from voice_assistant import VoiceAssistant      # with VoiceAssistant/ on sys.path

    assistant = VoiceAssistant(get_state=controller.voiceState, vocalize=True)
    assistant.commandRecognized.connect(controller.handleVoiceCommand)  # one dict
    assistant.start()               # Mic Toggle on   (stop() = off)
    assistant.set_vocalize(False)   # Assistant Toggle off: listen, but stay silent
    assistant.set_voice("en_GB-alan-medium")
    assistant.set_speed(1.2)        # 0.5 .. 2.0
    assistant.set_volume(70)        # 0 .. 100
    assistant.list_voices()
    assistant.announce({"command": "Gaming Setup"})   # gesture / touchscreen actions
    assistant.shutdown()            # when the program closes

Create it after your QApplication, on the main thread. commandRecognized is
emitted from a background thread; Qt delivers it on the main thread.

get_state() must return (it is called from a background thread, keep it quick):
    {"heights": {"Monitor": 0, "Shelf": 40, "Workbench": 100},  # percent
     "camera_on": True, "mic_on": True, "assistant_on": True}
While a platform is moving, report the height it is heading to, so that two
"a bit higher" in a row add up.

The command dicts are listed at the top of commands.py. Each also has "text":
the words that led to it (a follow-up answer is added after " | "). Commands
are sent straight away, with no "are you sure?". The
assistant never moves the desk or writes a file: your controller does that.

Assistant Name, Assistant Model, Assistant Speed, Volume and Desk Name are read
from settings.json, and re-read whenever the file changes.

Call announce() only for actions that did NOT come from voice (voice commands
already get a spoken reply).

Try it without a microphone (type what you would say, "~" first = said without
the name):
    python VoiceAssistant/voice_assistant.py --text
With the microphone:
    python VoiceAssistant/voice_assistant.py
"""
import json
import queue
import re
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, Qt, Signal

# lets Python find the files next to this one
sys.path.insert(0, str(Path(__file__).resolve().parent))

import answers
import commands
import llm
import tts
from voice_recognition import WINDOW_SECONDS, Listener

DEFAULT_NAME = "Computer"
ANSWER_SECONDS = 20.0     # how long a question can be answered, without the name
ANSWER_WINDOW = 8.0       # time to start answering before it counts as other talk
STALE_SECONDS = 15.0      # speech still waiting after this long is not acted on
SETTLE_SECONDS = 1.0      # announce sliders only once they stop changing
DUPLICATE_SECONDS = 3.0   # announce() ignores what voice just did itself
SLIDER = re.compile(r"^(Volume|Assistant Speed|.+ Platform (Set|Up|Down))$")
SETTING_KEYS = ("Assistant Name", "Assistant Model", "Assistant Speed", "Volume", "Desk Name")


@dataclass
class Pending:
    """A question the desk has asked and is waiting to have answered."""
    need: commands.Need
    heard: str = ""            # what started it
    expires: float = 0.0


class VoiceAssistant(QObject):
    # a command dict; "text" holds the words that led to it
    commandRecognized = Signal(object)

    def __init__(self, get_state=None, vocalize=False, voice=None, speed=None,
                 data_dir=None, device=None, parent=None):
        super().__init__(parent)
        self.desk = commands.Desk(data_dir, get_state)
        self.speaker = llm.Speaker()
        self._vocalize = bool(vocalize)
        self._values = {}          # settings in use
        self._file_values = {}     # settings as last seen in settings.json
        self._refresh_settings()
        if voice:
            self.set_voice(voice)
        if speed is not None:
            self.set_speed(speed)

        self._lock = threading.RLock()
        self._generation = 0       # goes up on emergency stop: older work is dropped
        self._pending = None
        self._heard = ""           # the words behind whatever is being handled
        self._recent = {}          # commands voice emitted -> when
        self._settling = {}        # slider announcements -> (due, command)
        self._jobs = queue.Queue()
        self._closing = threading.Event()

        self.listener = Listener(
            on_utterance=self._on_utterance,
            on_wake=lambda: self._jobs.put(("wake",)),
            on_emergency=self._on_emergency,
            on_interrupt=tts.stop_speaking,
            get_name=lambda: self.name,
            speaking_text=tts.current_text,
            awaiting_answer=self._awaiting_answer,
            device=device,
        )
        self._worker = threading.Thread(target=self._work, name="voice-worker", daemon=True)
        self._worker.start()
        # on its own thread: simple commands must not queue behind a loading model
        threading.Thread(target=llm.warm_up, name="voice-warm-up", daemon=True).start()
        if self._vocalize:
            self._jobs.put(("warm_up",))

    # ============================== inputs ==============================

    @property
    def name(self):
        return str(self._values.get("Assistant Name") or DEFAULT_NAME)

    def start(self):
        """Start listening to the microphone."""
        self.listener.start()

    def stop(self):
        """Stop listening. announce() keeps working."""
        self.listener.stop()
        self._pending = None

    def is_listening(self):
        return self.listener.running()

    def shutdown(self):
        self.listener.stop()
        self._closing.set()
        tts.stop_speaking()
        self._worker.join(timeout=2.0)

    def set_vocalize(self, on):
        """True: answer out loud. False: only listen and send commands."""
        was, self._vocalize = self._vocalize, bool(on)
        if not self._vocalize:
            tts.stop_speaking()
            self._pending = None
            self._settling.clear()
        elif not was:
            self._jobs.put(("warm_up",))

    def set_voice(self, name):
        """Returns False (and keeps the current voice) if it isn't installed."""
        if not tts.set_voice(name):
            return False
        self._values["Assistant Model"] = name
        return True

    def set_speed(self, speed):
        self._apply("Assistant Speed", speed)

    def set_volume(self, percent):
        self._apply("Volume", percent)

    def list_voices(self):
        return tts.list_voices()

    def announce(self, cmd):
        """Say something about an action done by gesture or touchscreen."""
        if isinstance(cmd, str):
            cmd = {"command": cmd}
        name = str(cmd.get("command", ""))
        if not name:
            return
        if name == "Emergency Stop":
            self._cancel_everything()       # always, even if voice raised it
        if time.monotonic() - self._recent.get(self._key(cmd), -1e9) < DUPLICATE_SECONDS:
            return
        self.desk.remember_moves([cmd])     # so "a bit higher" follows a gesture too
        if not self._vocalize:
            return
        if SLIDER.match(name):
            with self._lock:
                self._settling[name] = (time.monotonic() + SETTLE_SECONDS, dict(cmd))
        else:
            self._jobs.put(("announce", dict(cmd), self._generation))

    def submit_text(self, text, mode="direct"):
        """Act on typed text as if it had been heard (for testing)."""
        if commands.is_emergency(text):
            self._on_emergency(text)
        else:
            self._on_utterance(text, mode)

    # ============================== from the listener ==============================

    def _awaiting_answer(self):
        pending = self._pending
        return pending is not None and time.monotonic() < pending.expires

    def _on_utterance(self, text, mode, heard=None):
        self._jobs.put(("heard", text, mode, self._generation, time.monotonic(), heard or text))

    def _on_emergency(self, heard="emergency stop"):
        """Runs at once, ahead of anything waiting for the LLM."""
        with self._lock:
            self._cancel_everything()
            self._emit(commands.command("Emergency Stop"), self._generation, heard)
            self._jobs.put(("stopped",))

    def _cancel_everything(self):
        with self._lock:
            self._generation += 1
            self._pending = None
            self._settling.clear()
            self.desk.forget_moves()
            tts.stop_speaking()

    # ============================== worker thread ==============================

    def _work(self):
        last_check = time.monotonic()
        while not self._closing.is_set():
            try:
                job = self._jobs.get(timeout=0.1)
            except queue.Empty:
                job = None
            now = time.monotonic()
            try:
                if job:
                    self._run_job(job)
                    continue
                if now - last_check > 0.5:
                    last_check = now
                    self._refresh_settings()
                with self._lock:
                    due = [k for k, (when, _) in self._settling.items() if when <= now]
                    ready = [self._settling.pop(k)[1] for k in due]
                for cmd in ready:
                    self._speak_about(cmd, self._generation)
            except Exception as e:      # one bad request must not end the assistant
                print(f"Voice assistant error: {e!r}")

    def _run_job(self, job):
        kind = job[0]
        if kind == "heard":
            _, text, mode, generation, when, heard = job
            self._refresh_settings()
            if time.monotonic() - when > STALE_SECONDS:
                print(f'Too old, ignored: "{text}"')
            elif generation == self._generation:
                self._heard = heard
                self._handle(text, mode, generation, when)
        elif kind == "wake" and self._vocalize:
            generation = self._generation
            self._say(self.speaker.wake_line(), generation)
            self.listener.open_window(WINDOW_SECONDS, "direct")
        elif kind == "stopped" and self._vocalize:
            generation = self._generation
            self._say(self.speaker.say(
                self.name, "report", "All movement stopped.",
                (("stop", "stopped", "halt", "halted"),)), generation)
        elif kind == "announce":
            self._speak_about(job[1], job[2])
        elif kind == "warm_up":
            tts.preload()

    # ============================== understanding ==============================

    def _handle(self, text, mode, generation, when):
        pending = self._pending
        if pending and when > pending.expires:     # when: when it was heard
            pending = self._pending = None
        if pending and self._answer(pending, text, mode, generation):
            return

        outcome = commands.parse(self.desk, text, self._values, tts.list_voices(),
                                 addressed=mode != "overheard", named=mode == "direct")
        if outcome is not None:
            if mode != "overheard" or not self._needs_name(outcome):
                self._act(outcome, text, generation)
            return

        # no rule fits
        question = answers.is_question(text)
        relevant = self.desk.relevant(text)
        if mode == "overheard" and (not relevant or len(text.split()) > 14):
            return
        # after a reply, stray noise and chatter get no answer
        if mode == "follow_up" and not relevant:
            if question:
                self._tell(text, generation)
            return
        if (mode != "overheard" and answers.asks(text) and not commands.is_request(text)
                and self._tell(text, generation)):
            return

        # saving the current heights as something new harms nothing, name or not
        if mode == "overheard" and len(text.split()) <= 16:
            plain = commands.fix_hearing(commands.normalize(text))
            if plain.split()[:1] and plain.split()[0] in {"create", "save", "make"}:
                saved = commands.save_current_request(self.desk, plain)
                if saved and [c["command"] for c in saved.commands] == [
                        "Create New Preset From Current"]:
                    self._act(saved, text, generation)
                    return

        history = () if mode == "overheard" else self.speaker.history()
        meaning = llm.interpret(self.desk, text, self.name, mode, history)
        if meaning is None or generation != self._generation:
            return
        for_desk, kind = meaning["for_desk"], meaning["kind"]
        if mode != "direct" and for_desk == "no":
            return
        if kind != "command" and meaning["actions"] and commands.is_request(text):
            kind = "command"              # "can you ...?" is a request
        if kind != "command":             # questions and chat need the name
            if mode == "direct" or (mode == "follow_up" and question):
                self._converse(text, generation, asked=kind == "question")
            return
        outcome = commands.from_llm(self.desk, meaning["actions"], text,
                                    self._values, tts.list_voices())
        if not (outcome.commands or outcome.need or outcome.notes):
            if mode == "direct":
                self._sorry(text, generation)
            return
        # with no way to ask "did you mean me?", doubt means leave it alone
        if mode != "direct" and for_desk != "yes":
            return
        if mode == "overheard" and self._needs_name(outcome):
            return
        self._act(outcome, text, generation)

    @staticmethod
    def _needs_name(outcome):
        if any(c["command"] in commands.NAMED_ONLY for c in outcome.commands):
            return True
        return bool(outcome.need) and outcome.need.context.get("action") in (
            "delete", "rename", "setting")

    def _answer(self, pending, text, mode, generation):
        """Is this the answer to the open question? True if it was used."""
        if commands.is_cancel(text):
            self._pending = None
            self._say("Okay, leaving it.", generation)
            return True

        need = pending.need
        if need.slot == "name":
            other = commands.parse(self.desk, text, self._values, tts.list_voices(), True)
            if other and other.commands and other.commands[0]["command"] != "Preset":
                return False              # a new command, not a name
        outcome = commands.fill(self.desk, need, text, tts.list_voices())
        if outcome is None:
            return False
        self._pending = None
        self._heard = f"{pending.heard} | {self._heard}"
        self._act(outcome, text, generation)
        return True

    # ============================== acting and replying ==============================

    @staticmethod
    def _key(cmd):
        return json.dumps({k: v for k, v in cmd.items() if k != "text"},
                          sort_keys=True, default=str)

    def _emit(self, cmd, generation, heard):
        with self._lock:
            if generation != self._generation:
                return False
            self._recent[self._key(cmd)] = time.monotonic()
            payload = {**cmd, "text": heard}
            print(f"Command: {payload}")
            self.commandRecognized.emit(payload)
            return True

    def _act(self, outcome, heard, generation):
        self._pending = None
        now = outcome.commands
        turning_on = any(c["command"] == "Assistant Toggle" and c.get("value") is True
                         for c in now)
        was_vocal = self._vocalize
        self.desk.remember_moves(now)
        for cmd in now:
            if not self._emit(cmd, generation, self._heard):
                return
            if cmd["command"] in SETTING_KEYS:
                self._apply(cmd["command"], cmd.get("value"))
        if not (was_vocal or turning_on):
            return          # silent: anything needing a question is dropped

        text, must = commands.describe(now, outcome.notes)
        if outcome.need:
            self._ask(outcome.need, heard, generation, before=text)
        elif text and (self._vocalize or turning_on):
            self._finish(self.speaker.say(self.name, "report", text, must), heard, generation)

    def _ask(self, need, heard, generation, before=""):
        """Ask for the one thing that was missing. Spoken as written."""
        if generation != self._generation or not self._vocalize:
            return
        line = f"{before} {need.question}".strip()   # say what is already happening first
        pending = Pending(need, self._heard, time.monotonic() + 60)
        self._pending = pending
        seconds = self._say(line, generation)
        pending.expires = time.monotonic() + seconds + ANSWER_SECONDS
        self.speaker.remember(heard, line)
        self.listener.open_window(ANSWER_WINDOW, "follow_up")

    def _tell(self, heard, generation):
        """Answer a question from what the desk knows. False if it isn't one of those."""
        values = {**self._values, "Assistant Model": tts.get_voice()}
        known = answers.desk_answer(self.desk, heard, values, tts.list_voices(), self.name)
        if not known:
            return False
        if self._vocalize:
            self._finish(known, heard, generation)
        return True

    def _converse(self, heard, generation, asked=False):
        """Questions and chat. Nothing is done here, and the reply may not say it was."""
        if not self._vocalize:
            return
        asked = asked or answers.asks(heard)
        if commands.is_request(heard):
            self._sorry(heard, generation)      # don't answer a request with a status report
        elif asked and self._tell(heard, generation):
            return
        elif asked and self.desk.relevant(heard):
            # never let the model improvise facts about the desk
            self._finish("I'm not sure about that one.", heard, generation)
        elif not self.desk.relevant(heard) and (
                answers.is_question(heard) or answers.SMALL_TALK.search(heard)):
            self._finish(self.speaker.say(self.name, "chat", heard,
                                          fallback="That one's beyond me."), heard, generation)
        else:
            self._sorry(heard, generation)

    def _sorry(self, heard, generation):
        if self._vocalize:      # fixed wording: instant, and nothing to get wrong
            self._finish("Sorry, I didn't get that.", heard, generation)

    def _speak_about(self, cmd, generation):
        if not self._vocalize or generation != self._generation:
            return
        self._refresh_settings()
        text, must = commands.describe([cmd])
        self._say(self.speaker.say(self.name, "report", text, must), generation)

    def _finish(self, line, heard, generation):
        """Say a reply, then listen for a follow-up without needing the name."""
        if self._say(line, generation):
            self.speaker.remember(heard, line)
            self.listener.open_window(WINDOW_SECONDS, "follow_up")

    def _say(self, line, generation):
        """Returns the length of the audio in seconds."""
        if not line or not self._vocalize or generation != self._generation:
            return 0.0
        print(f"{self.name}: {line}")
        try:
            # a tiny minimum so callers know it was said even with no audio device
            return max(tts.speak_async(line), 0.01)
        except Exception as e:
            print(f"Could not speak: {e!r}")
            return 0.0

    # ============================== settings ==============================

    def _refresh_settings(self):
        """Take over whatever changed in settings.json."""
        current = self.desk.settings()
        for key in SETTING_KEYS:
            if key in current and current[key] != self._file_values.get(key):
                self._file_values[key] = current[key]
                self._apply(key, current[key])

    def _apply(self, key, value):
        try:
            if key == "Assistant Model":
                if value != tts.get_voice() and not tts.set_voice(value):
                    return
            elif key == "Assistant Speed":
                value = min(max(float(value), 0.5), 2.0)
                tts.set_speed(value)
            elif key == "Volume":
                value = min(max(float(value), 0), 100)
                value = int(value) if value == int(value) else value
                tts.set_volume(value)
        except (TypeError, ValueError):
            print(f"Ignored bad {key}: {value!r}")
            return
        self._values[key] = value


# ============================== run on its own ==============================

def main():
    app = QCoreApplication.instance() or QCoreApplication(sys.argv)  # noqa: F841 (keep alive)
    state = {"heights": {"Monitor": 0, "Shelf": 0, "Workbench": 0},
             "camera_on": True, "mic_on": True, "assistant_on": True}
    assistant = VoiceAssistant(get_state=lambda: state, vocalize=True)

    def pretend_controller(cmd):
        """Stands in for your controller, so follow-up commands make sense."""
        name, value = cmd["command"], cmd.get("value")
        m = re.fullmatch(r"(.+) Platform Set", name)
        preset = assistant.desk.preset_named(value) if name == "Preset" else None
        if m:
            state["heights"][m.group(1)] = value
        elif preset:
            for platform in state["heights"]:
                state["heights"][platform] = preset.get(assistant.desk.value_key(platform), 0)
        elif name == "Assistant Toggle":
            assistant.set_vocalize(value)

    assistant.commandRecognized.connect(pretend_controller, Qt.DirectConnection)
    try:
        if "--text" in sys.argv:
            print('Type what you would say. Start with "~" to leave out the name. '
                  "Empty line quits.")
            while True:
                text = input("> ").strip()
                if not text:
                    break
                mode = "overheard" if text.startswith("~") else "direct"
                assistant.submit_text(text.lstrip("~ "), mode)
        else:
            assistant.start()
            print("Ctrl+C to stop.")
            while True:
                time.sleep(0.2)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        assistant.shutdown()


if __name__ == "__main__":
    main()
