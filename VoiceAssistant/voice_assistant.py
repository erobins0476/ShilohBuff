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
    {"heights": {"Monitor": 0, "Shelf": 4, "Workbench": 12},  # inches
     "max_height": 12,
     "camera_on": True, "mic_on": True, "assistant_on": True}
While a platform is moving, report the height it is heading to, so that two
"a bit higher" in a row add up.

The command dicts are listed at the top of commands.py. The assistant never
moves the desk or writes a file: your controller does that.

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
from dataclasses import dataclass, field

from PySide6.QtCore import QCoreApplication, QObject, Qt, Signal

import commands
import llm
import tts
from voice_recognition import WINDOW_SECONDS, Listener

DEFAULT_NAME = "Computer"
ANSWER_SECONDS = 15.0     # how long a question stays open
ANSWER_WINDOW = 8.0       # time to start answering it
STALE_SECONDS = 15.0      # speech still waiting after this long is not acted on
SETTLE_SECONDS = 1.0      # announce sliders only once they stop changing
DUPLICATE_SECONDS = 3.0   # announce() ignores what voice just did itself
SLIDER = re.compile(r"^(Volume|Assistant Speed|.+ Platform (Set|Up|Down))$")
SETTING_KEYS = ("Assistant Name", "Assistant Model", "Assistant Speed", "Volume", "Desk Name")


@dataclass
class Pending:
    """A question the desk has asked and is waiting to have answered."""
    need: commands.Need = None                      # something missing, or...
    confirm: list = field(default_factory=list)     # ...commands awaiting a "yes"
    expires: float = 0.0


class VoiceAssistant(QObject):
    commandRecognized = Signal(object)    # a command dict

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
            awaiting_answer=lambda: self._pending is not None,
            device=device,
        )
        self._worker = threading.Thread(target=self._work, name="voice-worker", daemon=True)
        self._worker.start()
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
            self._on_emergency()
        else:
            self._on_utterance(text, mode)

    # ============================== from the listener ==============================

    def _on_utterance(self, text, mode):
        self._jobs.put(("heard", text, mode, self._generation, time.monotonic()))

    def _on_emergency(self):
        """Runs at once, ahead of anything waiting for the LLM."""
        with self._lock:
            self._cancel_everything()
            self._emit(commands.command("Emergency Stop"), self._generation)
            self._jobs.put(("stopped",))

    def _cancel_everything(self):
        with self._lock:
            self._generation += 1
            self._pending = None
            self._settling.clear()
            tts.stop_speaking()

    # ============================== worker thread ==============================

    def _work(self):
        last_job = last_check = time.monotonic()
        last_refill = 0.0
        while not self._closing.is_set():
            try:
                job = self._jobs.get(timeout=0.1)
            except queue.Empty:
                job = None
            now = time.monotonic()
            try:
                if job:
                    self._run_job(job)
                    last_job = time.monotonic()
                    continue
                if now - last_check > 0.5:
                    last_check = now
                    self._refresh_settings()
                with self._lock:
                    due = [k for k, (when, _) in self._settling.items() if when <= now]
                    ready = [self._settling.pop(k)[1] for k in due]
                for cmd in ready:
                    self._speak_about(cmd, self._generation)
                if self._vocalize and now - last_job > 5 and now - last_refill > 30:
                    last_refill = now
                    self.speaker.refill_wake_lines(self.name)
            except Exception as e:      # one bad request must not end the assistant
                print(f"Voice assistant error: {e!r}")

    def _run_job(self, job):
        kind = job[0]
        if kind == "heard":
            _, text, mode, generation, when = job
            self._refresh_settings()
            if time.monotonic() - when > STALE_SECONDS:
                print(f'Too old, ignored: "{text}"')
            elif generation == self._generation:
                self._handle(text, mode, generation)
        elif kind == "wake" and self._vocalize:
            generation = self._generation
            line = self.speaker.wake_line(self.name)
            if line:
                self._say(line, generation)
                self.listener.open_window(WINDOW_SECONDS, "direct")
        elif kind == "stopped" and self._vocalize:
            generation = self._generation
            line = self.speaker.write(
                self.name, "All movement has just been stopped for safety. Say so very "
                "briefly. Do not use the word emergency.")
            self._say(line, generation)
        elif kind == "announce":
            self._speak_about(job[1], job[2])
        elif kind == "warm_up":
            tts.preload()
            self.speaker.refill_wake_lines(self.name)

    # ============================== understanding ==============================

    def _handle(self, text, mode, generation):
        pending = self._pending
        if pending and time.monotonic() > pending.expires:
            pending = self._pending = None
        if pending and self._answer(pending, text, mode, generation):
            return

        outcome = commands.parse(self.desk, text, self._values, tts.list_voices(),
                                 addressed=mode != "overheard")
        if outcome is not None:
            self._act(outcome, text, generation)
            return

        # no rule fits: ask the LLM
        if mode == "overheard" and not self.desk.relevant(text):
            return
        history = () if mode == "overheard" else self.speaker.history()
        meaning = llm.interpret(self.desk, text, self.name, mode, history)
        if meaning is None or generation != self._generation:
            return
        for_desk, kind = meaning["for_desk"], meaning["kind"]
        if mode != "direct" and for_desk == "no":
            return
        if kind != "command":
            if mode != "overheard":       # questions and chat need the name
                self._converse(text, generation)
            return
        outcome = commands.from_llm(self.desk, meaning["actions"], text,
                                    self._values, tts.list_voices())
        if not (outcome.commands or outcome.need or outcome.notes):
            if mode != "overheard":
                self._converse(text, generation, nothing_done=True)
            return
        if for_desk == "unsure" and mode != "direct":
            if outcome.commands:
                self._ask_to_confirm(outcome.commands, text, generation)
            return
        self._act(outcome, text, generation)

    def _answer(self, pending, text, mode, generation):
        """Is this the answer to the open question? True if it was used."""
        short = len(text.split()) <= 5
        if pending.confirm:
            answer = commands.yes_or_no(text)
            if answer == "yes":
                self._pending = None
                self._act(commands.Outcome(commands=pending.confirm), text, generation,
                          confirmed=True)
                return True
        else:
            answer = commands.yes_or_no(text) if short else None
        if answer == "no" and short:
            self._pending = None
            if self._vocalize:
                self._say(self.speaker.write(
                    self.name, "Briefly accept that you will not do it.", text), generation)
            return True
        if pending.confirm:
            return False

        need = pending.need
        if need.slot == "name":
            if mode == "overheard":       # don't take a name from background talk
                return False
            other = commands.parse(self.desk, text, self._values, tts.list_voices(), True)
            if other and other.commands and not self.desk.preset_named(
                    other.commands[0]["command"]):
                return False              # a new command, not a name
        outcome = commands.fill(self.desk, need, text, tts.list_voices())
        if outcome is None:
            return False
        self._pending = None
        self._act(outcome, text, generation)
        return True

    # ============================== acting and replying ==============================

    @staticmethod
    def _key(cmd):
        return json.dumps(cmd, sort_keys=True, default=str)

    def _emit(self, cmd, generation):
        with self._lock:
            if generation != self._generation:
                return False
            self._recent[self._key(cmd)] = time.monotonic()
            print(f"Command: {cmd}")
            self.commandRecognized.emit(dict(cmd))
            return True

    def _act(self, outcome, heard, generation, confirmed=False):
        self._pending = None
        now, later = [], []
        for cmd in outcome.commands:
            needs_yes = cmd["command"] in commands.CONFIRM_COMMANDS and not confirmed
            (later if needs_yes else now).append(cmd)

        turning_on = any(c["command"] == "Assistant Toggle" and c.get("value") == "on"
                         for c in now)
        was_vocal = self._vocalize
        for cmd in now:
            if not self._emit(cmd, generation):
                return
            if cmd["command"] in SETTING_KEYS:
                self._apply(cmd["command"], cmd.get("value"))
        if not (was_vocal or turning_on):
            return          # silent: anything needing a question is dropped

        facts = [commands.describe(c) for c in now] + outcome.notes
        if outcome.need:
            self._ask(Pending(need=outcome.need),
                      f"Ask one short question to find out {outcome.need.question}.",
                      heard, "; ".join(facts), generation)
        elif later:
            self._ask_to_confirm(later, heard, generation, facts)
        elif facts:
            line = self.speaker.write(self.name, "Briefly tell them what is happening now.",
                                      heard, "; ".join(facts))
            self._finish(line, heard, generation)

    def _ask_to_confirm(self, cmds, heard, generation, facts=()):
        if not self._vocalize:
            return
        wanted = "; ".join(commands.describe(c) for c in cmds)
        self._ask(Pending(confirm=list(cmds)),
                  "Ask them to say yes or no before you do this. It has NOT happened "
                  f"yet: {wanted}.", heard, "; ".join(facts), generation)

    def _ask(self, pending, task, heard, facts, generation):
        line = self.speaker.write(self.name, task, heard, facts or None)
        if not line or generation != self._generation or not self._vocalize:
            return
        pending.expires = time.monotonic() + 60       # until we know how long it takes
        self._pending = pending
        seconds = self._say(line, generation)
        pending.expires = time.monotonic() + seconds + ANSWER_SECONDS
        self.speaker.remember(heard, line)
        self.listener.open_window(ANSWER_WINDOW, "follow_up")

    def _converse(self, heard, generation, nothing_done=False):
        if not self._vocalize:
            return
        task = ("You could not match that to anything the desk can do, so nothing was done. "
                "Say so briefly and ask them to put it another way." if nothing_done else
                "Reply to them. For questions about the desk, use only the facts. If you "
                "don't know, say so.")
        facts = llm.facts_about(self.desk, self._values, tts.list_voices())
        self._finish(self.speaker.write(self.name, task, heard, facts), heard, generation)

    def _speak_about(self, cmd, generation):
        if not self._vocalize or generation != self._generation:
            return
        self._refresh_settings()
        line = self.speaker.write(
            self.name, "Someone used the touchscreen or a hand gesture. Briefly announce "
            "what is happening.", facts=commands.describe(cmd))
        self._say(line, generation)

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
        if key == "Assistant Name" and value != self._values.get(key) and hasattr(self, "speaker"):
            self.speaker.forget_wake_lines()
        self._values[key] = value


# ============================== run on its own ==============================

def main():
    app = QCoreApplication.instance() or QCoreApplication(sys.argv)  # noqa: F841 (keep alive)
    state = {"heights": {"Monitor": 0, "Shelf": 0, "Workbench": 0}, "max_height": 12,
             "camera_on": True, "mic_on": True, "assistant_on": True}
    assistant = VoiceAssistant(get_state=lambda: state, vocalize=True)

    def pretend_controller(cmd):
        """Stands in for your controller, so follow-up commands make sense."""
        name, value = cmd["command"], cmd.get("value")
        m = re.fullmatch(r"(.+) Platform Set", name)
        preset = assistant.desk.preset_named(name)
        if m:
            state["heights"][m.group(1)] = value
        elif preset:
            for platform in state["heights"]:
                state["heights"][platform] = preset.get(assistant.desk.value_key(platform), 0)
        elif name == "Assistant Toggle":
            assistant.set_vocalize(value == "on")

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
