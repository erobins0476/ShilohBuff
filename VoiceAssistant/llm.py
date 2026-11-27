"""
The local LLM (Ollama). It does two jobs:

  interpret()  - is this speech meant for the desk, and what should it do?
                 (low temperature, answer forced into a fixed JSON shape)
  write()      - every line the desk says out loud
                 (higher temperature, told what it said recently so it varies)

The LLM never runs anything. commands.from_llm() checks its answer first.

Uses only the standard library. Ollama must be running.
"""

import json
import os
import re
import time
import urllib.request
from collections import deque
from datetime import datetime

import commands

# Set OLLAMA_URL to reach Ollama on another machine, e.g. from your laptop:
#   http://<orin-ip>:11434   (Ollama must then listen on 0.0.0.0)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
# Must match a name shown by `ollama list`
MODEL = os.environ.get("OLLAMA_MODEL", "hf.co/unsloth/Qwen3.5-2B-GGUF:Q4_K_M")
TIMEOUT_SECONDS = 60     # the first request also loads the model
KEEP_ALIVE = "60m"       # keep the model in memory this long after a request
SHOW_TIMING = True
HISTORY_TURNS = 3        # exchanges remembered for follow-up questions
HISTORY_SECONDS = 60     # forget them after this long
RECENT_LINES = 6         # spoken lines it is told not to repeat


def post(messages, response_format, temperature):
    """One request to Ollama. Returns the parsed JSON answer, or None on failure."""
    payload = {
        "model": MODEL,
        "messages": messages,
        "format": response_format,
        "stream": False,
        "think": False,
        "keep_alive": KEEP_ALIVE,
        "options": {"temperature": temperature},
    }
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    start = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            data = json.load(response)
        result = json.loads(data.get("message", {}).get("content", ""))
    except Exception as e:
        print(f"LLM error: {e}")
        return None
    if SHOW_TIMING:
        print(f"[LLM {time.monotonic() - start:.1f}s]")
    return result if isinstance(result, dict) else None


def clean(text):
    """Make a line safe to speak: no thinking text, markdown or emojis."""
    text = re.sub(r"<think>.*?</think>", "", str(text), flags=re.DOTALL)
    text = re.sub(r"[*_#`>|~]", "", text)
    text = re.sub(r"[\U0001F000-\U0001FAFF☀-➿]", "", text)
    return " ".join(text.split()).strip('"')


# ============================== understanding ==============================

def _interpret_format(targets):
    action = {
        "type": "object",
        "properties": {
            "do": {"type": "string", "enum": [
                "preset", "move", "toggle", "setting", "save_current", "create_preset",
                "edit_preset", "rename_preset", "delete_preset", "command"]},
            "target": {"type": "string", "enum": targets},
            "direction": {"type": "string", "enum": ["up", "down", "none"]},
            "amount": {"type": "string", "enum": ["bit", "some", "full", "none"]},
            "state": {"type": "string", "enum": ["on", "off", "none"]},
            "name": {"type": "string"},
        },
        "required": ["do", "target", "direction", "amount", "state", "name"],
    }
    return {
        "type": "object",
        "properties": {
            "for_desk": {"type": "string", "enum": ["yes", "no", "unsure"]},
            "kind": {"type": "string", "enum": ["command", "question", "chat"]},
            "actions": {"type": "array", "items": action},
        },
        "required": ["for_desk", "kind", "actions"],
    }


def _interpret_prompt(desk, name, mode):
    presets = "; ".join(
        f'"{p["name"]}" (' + ", ".join(
            f"{plat} {p.get(desk.value_key(plat), '?')}" for plat in desk.platforms()) + ")"
        for p in desk.presets()) or "none"
    heard = {
        "direct": f"The speaker said your name, {name}, so they are talking to you.",
        "follow_up": "This came right after you spoke, so it is probably a follow-up, "
                     "but it could be talk that is not for you.",
        "overheard": "The speaker did NOT say your name. You hear everything near the desk, "
                     "including other conversations and TV.",
    }[mode]
    return "\n".join([
        f"You are {name}, the voice of a desk with motorized platforms. Work out what the "
        "speaker wants. The words come from speech recognition and may contain mistakes.",
        heard,
        "",
        f"Platforms (height 0 to {desk.max_height()} inches): {', '.join(desk.platforms())}.",
        f"Presets: {presets}.",
        f"Toggles: {', '.join(desk.toggles())}.",
        f"Other commands: {', '.join(desk.other_commands()) or 'none'}.",
        "Settings: Volume, Assistant Speed, Assistant Model (your voice), Assistant Name, "
        "Desk Name.",
        "",
        'for_desk: "yes" if they want the desk to act or answer now; "no" if they are '
        'talking to someone else, describing something, or planning for later; "unsure" '
        "if you cannot tell.",
        'kind: "command" to make something happen, "question" to ask something, "chat" otherwise.',
        'actions: one entry per thing to do; empty for questions and chat. Use "none" or "" '
        "for fields that do not apply. If they did not say which platform, use target "
        '"none". Match presets by meaning.',
        "Examples:",
        '"i feel like playing some games" -> yes, command, preset Gaming Setup'
        if desk.preset_named("Gaming Setup") else "",
        '"the monitor is too low for me" -> yes, command, move Monitor up, amount some',
        '"i can\'t see what i\'m doing with that camera watching" -> unsure',
        '"my friend has a desk like this" -> no',
    ])


def interpret(desk, heard, name, mode, history=()):
    """{"for_desk", "kind", "actions"} or None if the LLM couldn't be reached."""
    messages = [{"role": "system", "content": _interpret_prompt(desk, name, mode)}]
    if history:
        context = " / ".join(f'they said "{said}", you said "{reply}"' for said, reply in history)
        messages.append({"role": "system", "content": f"Just before this: {context}"})
    messages.append({"role": "user", "content": heard})
    result = post(messages, _interpret_format(commands.llm_targets(desk)), 0.1)
    if result is None:
        return None
    actions = result.get("actions")
    return {
        "for_desk": result.get("for_desk", "unsure"),
        "kind": result.get("kind", "chat"),
        "actions": [a for a in actions if isinstance(a, dict)] if isinstance(actions, list) else [],
    }


# ============================== speaking ==============================

REPLY_FORMAT = {"type": "object", "properties": {"reply": {"type": "string"}},
                "required": ["reply"]}


class Speaker:
    """Writes the spoken lines and remembers them so they don't repeat."""

    def __init__(self):
        self.recent = deque(maxlen=RECENT_LINES)
        self._history = deque(maxlen=HISTORY_TURNS)   # (heard, reply)
        self._history_time = 0.0
        self._wake = deque()

    def history(self):
        if time.monotonic() - self._history_time > HISTORY_SECONDS:
            self._history.clear()
        return list(self._history)

    def remember(self, heard, reply):
        self._history_time = time.monotonic()
        self._history.append((heard, reply))

    def _persona(self, name):
        lines = [
            f"You are {name}, a friendly assistant built into a motorized desk. "
            "Write what you say out loud: one or two short, plain, natural sentences, "
            "with no lists, markdown, symbols or emojis.",
            "Only state facts you are given. Never claim to have done anything that "
            "you were not told is happening.",
            "Sound fresh each time. Do not reuse the openings or wording of your recent lines.",
        ]
        if self.recent:
            lines.append("Your recent lines: " + " | ".join(self.recent))
        return " ".join(lines)

    def write(self, name, task, heard=None, facts=None):
        """A spoken line for this task, or None if the LLM couldn't be reached."""
        content = [task]
        if facts:
            content.append(f"Facts: {facts}")
        if heard:
            content.append(f'The person said: "{heard}"')
        messages = [{"role": "system", "content": self._persona(name)},
                    {"role": "user", "content": "\n".join(content)}]
        line = ""
        for attempt in range(2):
            result = post(messages, REPLY_FORMAT, 0.8 + 0.2 * attempt)
            if result is None:
                return None
            line = clean(result.get("reply", ""))
            if line and line not in self.recent:
                break
        if not line:
            return None
        self.recent.append(line)
        return line

    # ---- wake acknowledgements, written ahead so there is no delay ----

    def refill_wake_lines(self, name):
        if len(self._wake) >= 3:
            return
        form = {"type": "object",
                "properties": {"lines": {"type": "array", "items": {"type": "string"}}},
                "required": ["lines"]}
        task = ("Someone just called your name and you are about to listen. Write six "
                "different, very short acknowledgements of one to five words.")
        result = post([{"role": "system", "content": self._persona(name)},
                       {"role": "user", "content": task}], form, 0.9)
        for line in (result or {}).get("lines", []):
            line = clean(line)
            if line and line not in self._wake and len(line.split()) <= 8:
                self._wake.append(line)

    def wake_line(self, name):
        if not self._wake:
            self.refill_wake_lines(name)
        return self._wake.popleft() if self._wake else None

    def forget_wake_lines(self):
        self._wake.clear()


def facts_about(desk, settings_values, voices):
    """Everything the desk knows right now, for answering questions."""
    state = desk.state()
    parts = [f"date and time: {datetime.now():%A %B %d %Y, %I:%M %p}"]
    if state.get("heights"):
        parts.append("current platform heights in inches: " + ", ".join(
            f"{k} {v}" for k, v in state["heights"].items())
            + f" (maximum {desk.max_height()})")
    for key, label in (("camera_on", "camera"), ("mic_on", "microphone"),
                       ("assistant_on", "spoken responses")):
        if key in state:
            parts.append(f"{label}: {'on' if state[key] else 'off'}")
    parts.append("presets: " + "; ".join(
        f"{p['name']} (" + ", ".join(
            f"{plat} {p.get(desk.value_key(plat), '?')}" for plat in desk.platforms()) + ")"
        for p in desk.presets()))
    parts.append("settings: " + ", ".join(f"{k} = {v}" for k, v in settings_values.items()))
    parts.append("installed voices: " + ", ".join(voices))
    return ". ".join(parts)
