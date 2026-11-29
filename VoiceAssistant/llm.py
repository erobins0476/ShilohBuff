"""
The local LLM (Ollama). It does two jobs:

  interpret()    - is this speech meant for the desk, and what should it do?
                   (low temperature, answer forced into a fixed JSON shape)
  Speaker.say()  - word a line the desk says out loud, then CHECK it

A small model likes to pad, parrot its instructions and claim things that did
not happen. So it is given very little to read (a few examples, no list of
rules), and every line is checked by problem() before it is spoken. If two tries
fail the check, the plain sentence written by the code is spoken instead.

The LLM never runs anything. commands.from_llm() checks its answer first.

Uses only the standard library. Ollama must be running.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from collections import deque

import commands

# Set OLLAMA_URL to reach Ollama on another machine, e.g. from your laptop:
#   http://<orin-ip>:11434   (Ollama must then listen on 0.0.0.0)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
# Must match a name shown by `ollama list`
MODEL = os.environ.get("OLLAMA_MODEL", "hf.co/unsloth/Qwen3.5-2B-GGUF:Q4_K_M")
TIMEOUT_SECONDS = 60     # the first request also loads the model
KEEP_ALIVE = "60m"       # keep the model in memory this long after a request
SHOW_TIMING = True
SHOW_REJECTED = True     # print lines that failed the check, and why
LLM_PHRASING = True      # False: speak the plain sentences at once (faster, less varied)
# These are always spoken exactly as the code wrote them: a small model garbles
# questions and facts. Remove a kind to have the LLM reword it.
PLAIN_KINDS = {"ask", "confirm", "answer", "wake"}
HISTORY_TURNS = 2        # exchanges remembered for follow-up questions
HISTORY_SECONDS = 45     # forget them after this long
RECENT_LINES = 6         # try not to repeat these


def post(messages, response_format, temperature, max_tokens):
    """One request to Ollama. Returns the parsed JSON answer, or None on failure."""
    payload = {
        "model": MODEL,
        "messages": messages,
        "format": response_format,
        "stream": False,
        "think": False,
        "keep_alive": KEEP_ALIVE,
        "options": {"temperature": temperature, "num_predict": max_tokens},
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
    except urllib.error.HTTPError as e:
        print(f"LLM error {e.code}: {e.read().decode(errors='replace')}")
        return None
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
            "actions": {"type": "array", "items": action, "maxItems": 3},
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
        "Settings: Volume (the one speaker volume, never a platform), Assistant Speed, "
        "Assistant Model (your voice), Assistant Name, Desk Name.",
        "",
        'for_desk: "yes" if they want the desk to act or answer now; "no" if they are '
        'talking to someone else, describing something, or planning for later; "unsure" '
        "if you cannot tell.",
        'kind: "command" to make something happen, "question" only to learn something, '
        '"chat" otherwise. "can you ...", "could you ...", "is it possible to ..." and '
        '"would you mind ..." followed by an action are commands.',
        'actions: one entry per thing to do; empty for questions and chat. Use "none" or "" '
        "for fields that do not apply. If they did not say which platform, use target "
        '"none". Match presets by meaning.',
        "Examples:",
        '"can you turn the camera off" -> yes, command, toggle Camera Toggle off',
        '"i feel like playing some games" -> yes, command, preset Gaming Setup'
        if desk.preset_named("Gaming Setup") else "",
        '"the monitor is too low for me" -> yes, command, move Monitor up, amount some',
        '"i can\'t see what i\'m doing with that camera watching" -> unsure',
        '"my friend has a desk like this" -> no',
    ])


def interpret(desk, heard, name, mode, history=()):
    """{"for_desk", "kind", "actions"} or None if the LLM couldn't be reached."""
    system = _interpret_prompt(desk, name, mode)
    if history:
        context = " / ".join(f'they said "{said}", you said "{reply}"' for said, reply in history)
        system += f"\n\nJust before this: {context}"
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": heard}]
    result = post(messages, _interpret_format(commands.llm_targets(desk)), 0.1, 400)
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

# kind -> (what to do, example inputs and replies). Examples steer a small model
# far better than rules, which it tends to repeat out loud.
STYLES = {
    "report": ("Say what the desk is doing in one short sentence.", [
        ("Monitor going to 3 inches.", "Sending the Monitor to 3 inches."),
        ("Switching to the Movie preset.", "Movie preset, coming right away."),
        ("Turning the mic off.", "Okay, mic going off."),
    ]),
    "ask": ("Ask this question in your own words, briefly.", [
        ("What should I call the new preset?", "What name should this preset get?"),
        ("Which preset?", "Which preset do you mean?"),
    ]),
    "confirm": ("Ask for a yes or no. It has not been done.", [
        ("Delete the Movie preset? Yes or no?", "Delete the Movie preset, yes or no?"),
        ("Rename the desk to Lab? Yes or no?", "Should I rename the desk to Lab?"),
    ]),
    "answer": ("Give this answer in one short, natural sentence.", [
        ("The Shelf is at 4 inches.", "The Shelf is sitting at 4 inches."),
        ("The camera is off.", "Right now the camera is off."),
    ]),
    "chat": ("Reply in one short, clever sentence.", [
        ("thank you", "Anytime."),
        ("how are you", "Level and steady, like any good desk."),
    ]),
}

# Padding, and talk about instructions or itself
PADDING = re.compile(
    r"\b(let me know|feel free|how (?:can|may) i|(?:can|may) i (?:help|assist)|assist|"
    r"anything else|(?:any|more|other) questions|ask away|please (?:let|tell|ask|wait)|"
    r"once (?:it|the|that|this)|when (?:it|you|the task)|ready to (?:answer|help|share)|"
    r"you (?:asked|told|provided|requested|have created)|was(?:n't| not)? told|told to|"
    r"as (?:you )?requested|since you|instructions?|rules?|facts?|information|provided|"
    r"based on|listed (?:earlier|above)|as an ai|emergency)\b")
# Saying it did something, in a reply that is not a command
CLAIM = re.compile(
    r"\b(?:i(?:'m| am| will|'ll| have|'ve)?(?: now| just)? "
    r"(?:turn|switch|chang|mov|set|creat|delet|sav|updat|stopp?|start|rais|lower|adjust|"
    r"open|clos|renam)\w*|computer (?:changed|turned|set|moved)|you are (?:now )?looking)\b")
DIRECTIONS = {"up", "down", "raise", "raising", "raised", "lower", "lowering", "lowered"}
MAX_WORDS = {"report": 12, "ask": 16, "confirm": 16, "answer": 18, "chat": 20}
FALLBACK_WAKE = ("Yes?", "Listening.", "Go ahead.")


def _numbers(text):
    return set(re.findall(r"\d+(?:\.\d+)?", commands.normalize(text)))


def _has(text, phrase):
    return re.search(rf"(?<![a-z0-9]){re.escape(commands.normalize(phrase))}(?![a-z0-9])",
                     commands.normalize(text)) is not None


def problem(line, kind, source, must=(), heard=""):
    """Why this line should not be spoken, or None if it is fine."""
    low = line.lower().replace("’", "'")
    words = commands.normalize(line).split()
    said = set(commands.normalize(source).split()) | set(commands.normalize(heard or "").split())
    if not words:
        return "empty"
    if len(words) > max(MAX_WORDS[kind], len(source.split()) + 5):
        return "too long"
    if len(re.findall(r"[.!?](?:\s|$)", line)) > 2:
        return "too many sentences"
    padding = PADDING.search(low)
    if padding and not _has(source, padding.group(0)):
        return f'padding: "{padding.group(0)}"'
    if kind == "chat":
        claim = CLAIM.search(low)
        return f'claims an action: "{claim.group(0)}"' if claim else None

    extra = _numbers(line) - _numbers(source)
    if extra:
        return f"made-up number: {', '.join(sorted(extra))}"
    for group in must:
        if not any(_has(line, option) for option in group):
            return f"left out: {group[0]}"
    wrong = (DIRECTIONS & set(words)) - said
    if wrong:
        return f"made-up direction: {', '.join(wrong)}"
    for a, b in (("on", "off"), ("off", "on")):
        if (a,) in must and b in words and b not in said:
            return "says the opposite"
    if kind == "report" and "?" in line:
        return "asks instead of telling"
    if kind in ("ask", "confirm") and "?" not in line and "yes" not in words:
        return "not a question"
    if kind == "confirm" and re.search(r"\b(done|i have|i've|has been|is now)\b", low):
        return "says it already happened"
    if kind == "answer":
        claim = CLAIM.search(low)
        if claim and not _has(source, claim.group(0)):
            return f'claims an action: "{claim.group(0)}"'
    return None


class Speaker:
    """Words the spoken lines and remembers recent ones."""

    def __init__(self):
        self.recent = deque(maxlen=RECENT_LINES)
        self._history = deque(maxlen=HISTORY_TURNS)   # (heard, reply)
        self._history_time = 0.0
        self._wake = deque()
        self._wake_turn = 0

    def history(self):
        if time.monotonic() - self._history_time > HISTORY_SECONDS:
            self._history.clear()
        return list(self._history)

    def remember(self, heard, reply):
        self._history_time = time.monotonic()
        self._history.append((heard, reply))

    def _voice(self, name, task):
        return (f"You are {name}, the voice of a desk with motorized platforms: sharp, warm "
                f"and brief. Reply with only the words you say out loud. {task}")

    def say(self, name, kind, text, must=(), heard=None, fallback=None):
        """
        A line to speak. text is the correct plain sentence (for "chat" it is what
        the person said). Always returns something to say.
        """
        plain = fallback or text
        if not LLM_PHRASING or kind in PLAIN_KINDS:
            return plain
        task, examples = STYLES[kind]
        messages = [{"role": "system", "content": self._voice(name, task)}]
        for given, reply in examples:
            messages.append({"role": "user", "content": given})
            messages.append({"role": "assistant", "content": json.dumps({"reply": reply})})
        messages.append({"role": "user", "content": text})

        source = "" if kind == "chat" else text
        chosen = None
        for attempt in range(2):
            result = post(messages, REPLY_FORMAT, 0.6 + 0.2 * attempt, 80)
            if result is None:
                break
            line = clean(result.get("reply", ""))
            why = problem(line, kind, source, must, heard)
            if why:
                if SHOW_REJECTED:
                    print(f"(not said, {why}: {line!r})")
                continue
            chosen = line
            if line not in self.recent:
                break
        chosen = chosen or plain
        self.recent.append(chosen)
        return chosen

    # ---- wake acknowledgements, written ahead so there is no delay ----

    def refill_wake_lines(self, name):
        if len(self._wake) >= 3 or not LLM_PHRASING or "wake" in PLAIN_KINDS:
            return
        form = {"type": "object",
                "properties": {"lines": {"type": "array", "items": {"type": "string"}}},
                "required": ["lines"]}
        task = ("Someone said your name. Give six different replies of one to three words "
                "that show you are listening.")
        result = post([{"role": "system", "content": self._voice(name, task)},
                       {"role": "user", "content": name}], form, 0.9, 120)
        for line in (result or {}).get("lines", []):
            line = clean(line)
            if (line and line not in self._wake and len(line.split()) <= 3
                    and not PADDING.search(line.lower()) and not CLAIM.search(line.lower())):
                self._wake.append(line)

    def wake_line(self, name):
        if not self._wake:
            self.refill_wake_lines(name)
        if self._wake:
            return self._wake.popleft()
        self._wake_turn += 1
        return FALLBACK_WAKE[self._wake_turn % len(FALLBACK_WAKE)]

    def forget_wake_lines(self):
        self._wake.clear()
