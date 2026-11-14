"""
Ask the local LLM (Ollama) something and get back a short, speakable reply,
plus a command to run if the user asked for one.

    from llm import ask
    ask("what is the capital of france")  # -> ("The capital of France is Paris.", None)
    ask("activate preset one")            # -> ("Activating preset one.", "One")

The commands the LLM may choose from come from the UI's presets file
(PRESETS_FILE) and controls file (CONTROLS_FILE). Each entry's "gesture"
value is its action, so a spoken request runs exactly like making that
gesture. Entries whose gesture is still "None" (not assigned in the UI yet)
are skipped. Both files are re-read on every question, so changes made in
the UI apply at once.
Ollama is forced to answer in JSON, and the action can only be one of those
names (or nothing), so it can't invent commands.

Uses only the Python standard library, so there is nothing extra to install.
Ollama must be running.

Test on its own by typing:
    python VoiceAssistant/llm.py
"""

import json
import os
import re
import time
import urllib.request
from datetime import datetime
from pathlib import Path

# Set OLLAMA_URL to reach Ollama on another machine, e.g. from your laptop:
#   http://<orin-ip>:11434   (Ollama must then listen on 0.0.0.0)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
# Must match a name shown by `ollama list`
MODEL = os.environ.get("OLLAMA_MODEL", "hf.co/unsloth/Qwen3.5-2B-GGUF:Q4_K_M")
TIMEOUT_SECONDS = 60     # the first question also loads the model, so allow time
KEEP_ALIVE = "60m"       # keep the model in memory this long after a request
                         # (Ollama's default is 5 minutes; reloading is slow)
SHOW_TIMING = True       # print how long each LLM answer took
ASSISTANT_NAME = os.environ.get("ASSISTANT_NAME", "Computer")   # its name
HISTORY_TURNS = 3        # question/answer pairs remembered within ONE
                         # conversation (0 = no memory at all). Call
                         # new_conversation() to forget everything; the voice
                         # loop does that each time it wakes from sleep.
HISTORY_SECONDS = 60     # also forget after this long with no requests

BASE_DIR = Path(__file__).resolve().parent
# The custom UI's files. Change these paths (or set PRESETS_FILE /
# CONTROLS_FILE) to wherever your UI keeps them.
PRESETS_FILE = Path(
    os.environ.get("PRESETS_FILE", BASE_DIR.parent / "presets.json")
)
CONTROLS_FILE = Path(
    os.environ.get("CONTROLS_FILE", BASE_DIR.parent / "generalCommands.json")
)
UNASSIGNED = {"", "none"}   # gesture values meaning "not set up in the UI yet"
NO_ACTION = "none"

FALLBACK = "Sorry, I couldn't reach my brain just now."

NUMBER_WORDS = {
    "One": "one", "Two": "two", "Three": "three", "Four": "four", "Five": "five",
    "Six": "six", "Seven": "seven", "Eight": "eight", "Nine": "nine", "Ten": "ten",
}
_warned = set()


def _read_json(path):
    """Load a JSON file, or return None (with one warning) if it can't be read."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        if str(path) not in _warned:
            _warned.add(str(path))
            print(f"Could not read {path}: {e}")
        return None


def _preset_to_command(p):
    """One UI preset -> {"name", "description", "examples"} for the prompt."""
    gesture = p["gesture"]
    examples = [p["name"].lower()]
    if gesture in NUMBER_WORDS:
        examples += [f"preset {NUMBER_WORDS[gesture]}", f"platform {NUMBER_WORDS[gesture]}"]
    description = (
        f'Desk preset "{p["name"]}" (monitor {p.get("monitorValue")}, '
        f'shelf {p.get("shelfValue")}, workbench {p.get("workbenchValue")})'
    )
    return {"name": gesture, "label": p["name"], "kind": "preset",
            "description": description, "examples": examples}


def _control_to_command(c):
    """One UI control (e.g. Microphone Toggle) -> prompt entry."""
    return {
        "name": c["gesture"],
        "label": c["name"],
        "kind": "control",
        "description": f'System control "{c["name"]}"',
        "examples": [c["name"].lower()],
    }


def _assigned(entry):
    """True if a UI entry has a name and a real gesture assigned."""
    return (
        isinstance(entry, dict)
        and entry.get("name")
        and str(entry.get("gesture", "")).strip().lower() not in UNASSIGNED
    )


def _load_commands():
    """Presets and controls from the UI files."""
    commands = []
    for p in _read_json(PRESETS_FILE) or []:
        if _assigned(p):
            commands.append(_preset_to_command(p))
    for c in _read_json(CONTROLS_FILE) or []:
        if _assigned(c):
            commands.append(_control_to_command(c))

    # If two entries share a gesture, keep the first so each action is unique
    seen, unique = set(), []
    for cmd in commands:
        if cmd["name"] in seen:
            note = f'Note: gesture "{cmd["name"]}" is used twice; ignoring {cmd["description"]}'
            if note not in _warned:     # print each duplicate only once
                _warned.add(note)
                print(note)
            continue
        seen.add(cmd["name"])
        unique.append(cmd)
    return unique


def _response_format(names):
    """JSON shape Ollama must follow. "enum" means action can ONLY be one of these."""
    return {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": names + [NO_ACTION]},
            "reply": {"type": "string"},
        },
        "required": ["action", "reply"],
    }


def _system_prompt(commands):
    """Instructions for the model, rebuilt each time so date and presets are current."""
    now = datetime.now().strftime("%A, %B %d, %Y, %I:%M %p")
    lines = [
        f"Today is {now}.",
        f"Your name is {ASSISTANT_NAME}. You are a helpful voice assistant "
        "built into a motorized desk. Your replies are read aloud, so "
        "keep them to one or two short, plain sentences, with no lists, "
        "markdown, symbols, or emojis.",
        "The user's words come from speech recognition and often contain "
        "mistakes. Guess what they most likely meant: for example \"present\", "
        "\"precept\", \"priest\" or \"pre set\" usually mean \"preset\", and \"to\", \"too\" "
        "or \"for\" may be the numbers two or four. If it most likely matches "
        "a command below, run it.",
        "Earlier messages are only context for follow-ups like \"what about "
        "Germany?\". Always answer the newest message, and never repeat an "
        "earlier reply.",
        "",
        "You can run these commands (name: what it does; example phrases):",
    ]
    for c in commands:
        examples = ", ".join(f'"{e}"' for e in c.get("examples", []))
        lines.append(f'- {c["name"]}: {c["description"]}; e.g. {examples}')
    lines += [
        "",
        "Always answer with JSON containing two fields:",
        f'- "action": the exact command name if the user asks for one of the '
        f'commands above, otherwise "{NO_ACTION}". Match by meaning, not '
        'just exact words: for example, wanting to game means the gaming preset.',
        '- "reply": what to say out loud. For a preset, briefly confirm it by '
        'its name, for example "Switching to Gaming Setup."',
        "When a request matches a command, YOU run it by setting \"action\" to "
        "its name; the system then carries it out. Never tell the user to say "
        "a different phrase or use a command themselves.",
        "Only use the commands listed. You cannot do anything else in the "
        "real world; never claim to have done something that is not a listed "
        "command. If the request is unclear, use "
        f'"{NO_ACTION}" and ask a short question.',
    ]
    return "\n".join(lines)


_history = []   # recent messages, so follow-ups like "yes" make sense
_last_time = 0.0   # when the last request was made


def _clean(text):
    """Make the reply safe to speak: no thinking text, no markdown symbols."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"[*_#`>|]", "", text)
    return " ".join(text.split())


# Words speech recognition produces when the user says "preset", and the
# number words it produces for each number (including common mishearings).
PRESET_WORDS = r"(?:preset|presets|present|presents|precept|priest|priests|pre set|pre-set|platform)"
SPOKEN_NUMBERS = {
    "One": ["one", "won", "1"], "Two": ["two", "to", "too", "2"],
    "Three": ["three", "3"], "Four": ["four", "for", "fore", "4"],
    "Five": ["five", "5"], "Six": ["six", "sex", "6"],
    "Seven": ["seven", "7"], "Eight": ["eight", "ate", "8"],
    "Nine": ["nine", "9"], "Ten": ["ten", "10"],
}


# Real English words that are only a guess when paired: "present to the class"
# is not a command, but "activate present to" is.
UNSURE_PRESET = {"present", "presents"}
UNSURE_NUMBER = {"to", "too", "for", "fore", "won", "ate", "sex"}
COMMAND_VERBS = r"\b(?:activate|switch|go|set|run|start|load|use|change|select|do|turn on)\b"


# Words in a preset name that people don't need to say
NAME_FILLER = {"&", "and", "the", "a", "all", "setup", "set", "up", "mode"}
# Extra words that mean "do the preset", for one-word names like "gaming"
SETUP_WORDS = r"\b(?:set ?up|mode|preset)\b"


def _key_words(name):
    """'Workbench & Top Shelf' -> ['workb', 'top', 'shelf'] (5-letter stems)."""
    words = re.findall(r"[a-z]+", name.lower())
    return [w[:5] for w in words if w not in NAME_FILLER]


def _name_match(text, presets):
    """
    "can you clear the desk" -> the Clear Desk preset.
    All of a preset's key words must appear, in order. Returns the gesture
    name, or None if nothing (or more than one preset equally) matches.
    """
    said = [w[:5] for w in re.findall(r"[a-z]+", text.lower())]
    best, best_size, tie = None, 0, False
    for gesture, c in presets.items():
        keys = _key_words(c["label"])
        if not keys:
            continue
        i = 0
        for w in said:                  # are the key words there, in order?
            if i < len(keys) and w == keys[i]:
                i += 1
        if i < len(keys):
            continue
        if len(keys) == 1:              # one word alone is too easy to say by accident
            short = len(said) <= 4
            if not (short or re.search(COMMAND_VERBS, text.lower())
                    or re.search(SETUP_WORDS, text.lower())):
                continue
        if len(keys) > best_size:
            best, best_size, tie = gesture, len(keys), False
        elif len(keys) == best_size:
            tie = True
    return None if tie else best


def _quick_match(text, commands):
    """
    "preset two", "present to", "clear the desk"... -> run that preset
    directly, without asking the LLM. Returns (reply, action) or None.
    """
    words = text.lower()
    presets = {c["name"]: c for c in commands if c.get("kind") == "preset"}

    gesture = _name_match(text, presets)
    if gesture:
        return f"Switching to {presets[gesture]['label']}.", gesture

    for gesture, spoken in SPOKEN_NUMBERS.items():
        if gesture not in presets:
            continue
        pattern = (rf"\b({PRESET_WORDS})\s+(?:number\s+)?"
                   rf"({'|'.join(spoken)})\b(\s*(?:please)?\s*$)?")
        for m in re.finditer(pattern, words):
            preset_word, number, at_end = m.group(1), m.group(2), m.group(3)
            unsure = preset_word in UNSURE_PRESET and number in UNSURE_NUMBER
            if unsure and at_end is None and not re.search(COMMAND_VERBS, words):
                continue    # probably ordinary speech, let the LLM decide
            return f"Switching to {presets[gesture]['label']}.", gesture
    return None


def ask(text):
    """
    Send what the user said to the LLM.
    Returns (reply, action): reply is a string to speak, action is a command
    gesture name from the UI files, or None if no command was asked for.
    """
    commands = _load_commands()     # re-read so UI edits apply right away

    # A new conversation if it's been a while since the last request
    if time.monotonic() - _last_time > HISTORY_SECONDS:
        _history.clear()

    # "preset <number>" is the most common command and the one speech
    # recognition garbles most, so handle it directly, without the LLM
    quick = _quick_match(text, commands)
    if quick:
        # Record it, so a follow-up like "now the other one" has context
        reply, action = quick
        _remember(text, json.dumps({"action": action, "reply": reply}))
        return quick

    names = [c["name"] for c in commands]
    system = _system_prompt(commands)

    try:
        content, reply, action = _call(system, _history, text, names)
        # Small models sometimes just copy their previous reply. If that
        # happens, ask again without the history so it judges this request alone.
        previous = _previous_reply()
        if previous and reply == previous:
            _history.clear()
            content, reply, action = _call(system, [], text, names)
    except Exception as e:
        print(f"LLM error: {e}")
        return FALLBACK, None

    _remember(text, content)
    return reply, action


def new_conversation():
    """Forget the conversation, so the next request starts fresh."""
    _history.clear()


def _remember(text, content):
    """Add one exchange to the history, keeping only the last few turns."""
    global _last_time
    _last_time = time.monotonic()
    if HISTORY_TURNS <= 0:
        _history.clear()
        return
    _history.append({"role": "user", "content": text})
    _history.append({"role": "assistant", "content": content})
    del _history[:-HISTORY_TURNS * 2]


def _previous_reply():
    """The last spoken reply in the history, or None."""
    for message in reversed(_history):
        if message["role"] == "assistant":
            try:
                return _clean(str(json.loads(message["content"]).get("reply", "")))
            except Exception:
                return None
    return None


def _call(system, history, text, names):
    """One request to Ollama. Returns (raw JSON text, reply, action)."""
    messages = [{"role": "system", "content": system}]
    messages += history
    messages.append({"role": "user", "content": text})

    content = _post(messages, _response_format(names))
    result = json.loads(content)

    reply = _clean(str(result.get("reply", "")))
    action = result.get("action")
    if action not in names:     # double-check; never trust it blindly
        action = None
    if not reply:
        reply = "Okay." if action else "Sorry, I don't have an answer for that."
    return content, reply, action


def _post(messages, response_format):
    """Send messages to Ollama, forcing a JSON shape. Returns the raw JSON text."""
    payload = {
        "model": MODEL,
        "messages": messages,
        "format": response_format,  # force the JSON shape
        "stream": False,            # wait for the whole answer
        "think": False,             # skip step-by-step reasoning
        "keep_alive": KEEP_ALIVE,   # keep the model loaded between requests
        "options": {"temperature": 0.2},   # steadier, more predictable picks
    }
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    start = time.monotonic()
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        data = json.load(response)
    content = data.get("message", {}).get("content", "")
    if SHOW_TIMING:
        # Ollama reports its times in nanoseconds
        load = data.get("load_duration", 0) / 1e9
        prompt = data.get("prompt_eval_duration", 0) / 1e9
        gen = data.get("eval_duration", 0) / 1e9
        tokens = data.get("eval_count", 0)
        rate = tokens / gen if gen else 0
        print(f"[LLM {time.monotonic() - start:.1f}s: load {load:.1f}s, "
              f"reading prompt {prompt:.1f}s ({data.get('prompt_eval_count', 0)} tokens), "
              f"writing {gen:.1f}s ({rate:.0f} tokens/s)]")
    return content


# ---------------- Always-listening commands ----------------
# Speech heard WITHOUT the wake word goes to check_command(). It only ever
# runs desk presets, and only when the speaker seems to be talking to the desk:
#   1. Cheap filter (no LLM): the sentence must name a preset or a preset
#      number. Everything else is ignored instantly.
#   2. Clearly a command ("clear the desk", "can you switch to preset two",
#      or a short phrase like "gaming setup")?  Run it.
#   3. Otherwise a quick yes / no / unsure check by the LLM:
#      yes -> run it, unsure -> ask "Did you want ...?", no -> ignore.

# Starts that make a sentence an instruction ("can you ...", "switch to ...")
REQUEST_START = re.compile(
    r"^(?:(?:hey|okay|ok|please|so|now|and)\s+)*"
    r"(?:can you|could you|would you|will you|please|go to|go|switch|change|"
    r"set|activate|run|start|load|use|select|turn|put|bring|give me|let's|lets)\b"
)
SHORT_COMMAND_WORDS = 4      # this short and naming a preset = a command
MAX_REQUEST_WORDS = 10       # longer "can you ..." sentences get the LLM check

CHECK_PROMPT = (
    "You are the listening filter of a voice-controlled motorized desk. "
    "You hear everything said near the desk, including conversations with "
    "other people, phone calls and TV. The words come from speech "
    "recognition and may contain mistakes. Decide whether the speaker is "
    "directly asking the desk to switch to the \"{label}\" preset right now.\n"
    "Answer \"yes\" if it is an instruction or request to the desk.\n"
    "Answer \"no\" if they are talking about the desk or the preset, talking "
    "to someone else, describing something, or planning to do it later.\n"
    "Answer \"unsure\" if you really cannot tell."
)
CHECK_FORMAT = {
    "type": "object",
    "properties": {"verdict": {"type": "string", "enum": ["yes", "no", "unsure"]}},
    "required": ["verdict"],
}


def _sounds_like_command(text, label):
    """True if the sentence is clearly an instruction, without asking the LLM."""
    t = " ".join(re.findall(r"[a-z']+", text.lower()))
    words = t.split()
    if len(words) <= SHORT_COMMAND_WORDS:
        return True                     # "clear desk", "preset two", "gaming mode"
    if len(words) <= MAX_REQUEST_WORDS and REQUEST_START.match(t):
        return True                     # "can you clear the desk please"
    keys = _key_words(label)
    if keys and words[0][:5] == keys[0]:
        return True                     # starts with the preset: "clear the desk please"
    return False


def _classify(text, label):
    """Ask the LLM whether this overheard sentence is meant for the desk."""
    messages = [
        {"role": "system", "content": CHECK_PROMPT.format(label=label)},
        {"role": "user", "content": text},
    ]
    try:
        return json.loads(_post(messages, CHECK_FORMAT)).get("verdict", "unsure")
    except Exception as e:
        print(f"LLM error: {e}")
        return "unsure"                 # can't check -> ask the user


def check_command(text):
    """
    For speech heard without the wake word. Returns None if it should be
    ignored, otherwise a dict:
        {"action": "Six", "reply": "Switching to Clear Desk.",
         "confirm": False, "question": "Did you want Clear Desk?"}
    confirm True means: ask the question first and only run it on a yes.
    """
    commands = _load_commands()
    quick = _quick_match(text, commands)
    if not quick:
        return None                     # doesn't name a preset: ignore
    reply, action = quick
    label = next(c["label"] for c in commands if c["name"] == action)

    verdict = "yes" if _sounds_like_command(text, label) else _classify(text, label)
    if verdict == "no":
        return None

    new_conversation()                  # an overheard command starts fresh
    if verdict == "yes":
        _remember(text, json.dumps({"action": action, "reply": reply}))
    return {"action": action, "reply": reply, "confirm": verdict != "yes",
            "question": f"Did you want {label}?"}


if __name__ == "__main__":
    print(f"Model: {MODEL} at {OLLAMA_URL}")
    print(f"Presets file:  {PRESETS_FILE}")
    print(f"Controls file: {CONTROLS_FILE}")
    for c in _load_commands():
        print(f"  {c['name']}: {c['description']}")
    print('Type something and press Enter. Empty line or "quit" to stop.')
    print('Start a line with ~ to test it as OVERHEARD speech (no wake word).')
    try:
        while True:
            text = input("You: ").strip()
            if text == "" or text.lower() == "quit":
                break
            if text.startswith("~"):
                result = check_command(text[1:].strip())
                if result is None:
                    print("[overheard] ignored")
                elif result["confirm"]:
                    print(f"[overheard] would ask: {result['question']}")
                else:
                    print(f"[overheard] [action] {result['action']}  ({result['reply']})")
                continue
            reply, action = ask(text)
            if action:
                print(f"[action] {action}")
            print(f"Assistant: {reply}")
    except KeyboardInterrupt:
        print()