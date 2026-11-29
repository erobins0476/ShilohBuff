"""
What the desk can do, and the rule-based half of understanding speech.

No microphone, LLM or Qt in here, so it can be tested on its own.

Everything the assistant knows comes from the files one folder above this one
(presets.json, generalCommands.json, settings.json, read only, re-read when
they change) plus get_state() from your controller.

Commands are plain dicts:
    {"command": "Preset", "value": "Gaming Setup"}               activate preset
    {"command": "Monitor Platform Set", "value": 7}              target height
    {"command": "Camera Toggle", "value": False}                 True = on
    {"command": "Emergency Stop"}
    {"command": "Volume", "value": 80}                           0..100
    {"command": "Assistant Speed", "value": 1.2}                 0.5..2.0
    {"command": "Assistant Model", "value": "en_GB-alan-medium"}
    {"command": "Assistant Name", "value": "Jarvis"}
    {"command": "Desk Name", "value": "Lab Desk"}
    {"command": "Create New Preset", "preset": "Movie",
     "value": {"monitorValue": 8, "shelfValue": 0, "workbenchValue": 0}}
    {"command": "Create New Preset From Current", "preset": "Movie"}
    {"command": "Edit Preset Name", "preset": "Gaming Setup", "value": "Game Night"}
    {"command": "Edit Preset Values", "preset": "Gaming Setup", "value": {...all three}}
    {"command": "Delete Preset", "value": "Gaming Setup"}
The assistant adds "text" to each one it sends: the words that led to it.

Speech is first tried against strict rules (parse). A rule only fires when
every word in the sentence is accounted for, so anything unusual is left to
the LLM (from_llm), whose answer is checked here before it counts.
"""

import json
import os
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

DEFAULT_MAX_HEIGHT = 12   # used only if get_state() gives no "max_height"
BIT_INCHES = 2            # "a bit higher"
STEP_INCHES = 5           # "higher" / "lower"
VOLUME_STEP = 10
SPEED_STEP = 0.2
SPEED_RANGE = (0.5, 2.0)
FUZZY_PRESET = 0.82       # 0..1: how close a misheard preset name must be

# Commands that are only carried out after the user says yes
CONFIRM_COMMANDS = {"Assistant Name", "Desk Name", "Edit Preset Name", "Delete Preset"}

# Short names of Piper voices -> how a person might describe them
VOICE_INFO = {
    "alan": {"british", "english", "male", "man", "guy", "alan", "allen"},
    "cori": {"british", "english", "female", "woman", "lady", "cori", "corey", "cory"},
    "lessac": {"american", "female", "woman", "lady", "lessac"},
    "alba": {"british", "scottish", "female", "woman", "lady", "alba"},
    "jenny_dioco": {"british", "female", "woman", "lady", "jenny"},
    "northern_english_male": {"british", "northern", "male", "man", "guy"},
    "amy": {"american", "female", "woman", "lady", "amy"},
    "kristin": {"american", "female", "woman", "lady", "kristin", "kristen"},
    "hfc_female": {"american", "female", "woman", "lady"},
    "ryan": {"american", "male", "man", "guy", "ryan"},
}


# ============================== text helpers ==============================

UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
         "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
         "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
         "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
        "seventy": 70, "eighty": 80, "ninety": 90}
HOMOPHONES = {"to": "2", "too": "2", "for": "4", "won": "1", "ate": "8"}


def normalize(text):
    """Lower case, no punctuation, number words turned into digits."""
    t = text.lower().replace("’", "'").replace("work bench", "workbench")
    t = re.sub(r"[^a-z0-9.' ]+", " ", t)
    t = re.sub(r"\.(?!\d)", " ", t)
    words = t.split()

    out, i = [], 0
    while i < len(words):
        w = words[i]
        if w in TENS:
            n = TENS[w]
            if i + 1 < len(words) and 0 < UNITS.get(words[i + 1], 0) < 10:
                n += UNITS[words[i + 1]]
                i += 1
            out.append(str(n))
        elif w in UNITS:
            # "which one" / "that one" are not numbers
            if w == "one" and out and out[-1] in {"which", "that", "this"}:
                out.append(w)
            else:
                out.append(str(UNITS[w]))
        elif w == "hundred":
            if out and out[-1] in {"a", "1"}:
                out.pop()
            out.append("100")
        else:
            out.append(w)
        i += 1

    t = " ".join(out)
    t = re.sub(r"\b(\d+) and a half\b", r"\1.5", t)
    t = re.sub(r"\b(\d+) point (\d)\b", r"\1.\2", t)
    # "set the monitor to for" -> "... to 4" (only at the end of the sentence)
    t = re.sub(r"\b(to|at|by) (to|too|for|won|ate)(?=$| inch| please)",
               lambda m: f"{m.group(1)} {HOMOPHONES[m.group(2)]}", t)
    return t


def is_number(word):
    return bool(re.fullmatch(r"\d+(\.\d+)?", word))


def numbers_in(tokens):
    return [float(w) for w in tokens if is_number(w)]


def tidy(n):
    """7.0 -> 7, 7.5 stays 7.5."""
    n = round(float(n), 2)
    return int(n) if n == int(n) else n


def stem(word):
    """'gaming' and 'game' -> 'gam', 'soldering' -> 'solder'."""
    for end in ("ing", "es", "ed", "s"):
        if word.endswith(end) and len(word) - len(end) >= 3:
            word = word[: -len(end)]
            break
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


def clean_name(text):
    """The name someone dictated: 'call it movie setup please' -> 'Movie Setup'."""
    t = " ".join(text.split())
    t = re.sub(r"^(?:(?:um|uh|but|let's|lets|please)\s+)*"
               r"(?:(?:call it|call this|call the|name it|call that|the name is|it's called|called|named)\s+)?", "", t)
    t = re.sub(r"\s+(?:please|thanks|thank you)$", "", t)
    t = t.strip(" .")
    if not t or len(t) > 40 or t in {"it", "that", "this", "something", "preset"}:
        return None
    return " ".join(w[:1].upper() + w[1:] for w in t.split())


# Matches the words "emergency stop" in some form. Plain "stop" does nothing.
EMERGENCY = re.compile(
    r"\bemergency\b(?:\W+\w+){0,2}?\W+(?:stop|halt|shut ?down|shut ?off|freeze)\b"
    r"|\b(?:stop|halt|shut ?down|freeze)\b(?:\W+\w+){0,4}?\W+emergency\b"
    r"|\be[ -]stop\b"
)


def is_emergency(text):
    return bool(EMERGENCY.search(text.lower()))


# ============================== results ==============================

def command(name, value=None, preset=None):
    result = {"command": name}
    if preset is not None:
        result["preset"] = preset
    if value is not None:
        result["value"] = value
    return result


@dataclass
class Need:
    """Something is missing; ask for it. slot says what kind of answer."""
    slot: str                  # platform | preset | name | heights | voice
    question: str              # what to ask about (the LLM words it)
    context: dict = field(default_factory=dict)


@dataclass
class Outcome:
    commands: list = field(default_factory=list)
    need: Need = None
    notes: list = field(default_factory=list)   # facts for the spoken reply


def one(cmd, *notes):
    return Outcome(commands=[cmd], notes=list(notes))


def ask_for(slot, question, **context):
    return Outcome(need=Need(slot, question, context))


# ============================== the desk ==============================

class Desk:
    """Live view of the JSON files and the controller's state."""

    def __init__(self, data_dir=None, get_state=None):
        root = Path(data_dir) if data_dir else Path(__file__).resolve().parent.parent
        self.presets_file = Path(os.environ.get("PRESETS_FILE", root / "presets.json"))
        self.controls_file = Path(os.environ.get("CONTROLS_FILE", root / "generalCommands.json"))
        self.settings_file = Path(os.environ.get("SETTINGS_FILE", root / "settings.json"))
        self.get_state = get_state
        self._cache = {}
        self._warned = set()

    def _warn(self, key, message):
        if key not in self._warned:
            self._warned.add(key)
            print(message)

    def _load(self, path, kind):
        """File contents, re-read when changed. A half-written file keeps the last good copy."""
        try:
            stamp = path.stat().st_mtime_ns
            cached = self._cache.get(path)
            if cached and cached[0] == stamp:
                return cached[1]
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, kind):
                raise ValueError("unexpected contents")
            self._cache[path] = (stamp, data)
            return data
        except (OSError, ValueError) as e:
            self._warn(str(path), f"Could not read {path}: {e}")
            return self._cache.get(path, (0, kind()))[1]

    def presets(self):
        return [p for p in self._load(self.presets_file, list)
                if isinstance(p, dict) and p.get("name")]

    def control_names(self):
        return [c["name"] for c in self._load(self.controls_file, list)
                if isinstance(c, dict) and c.get("name")]

    def settings(self):
        return self._load(self.settings_file, dict)

    # ---- platforms, toggles, other commands (all from the JSON files) ----

    def platforms(self):
        found = []
        for name in self.control_names():
            m = re.fullmatch(r"(.+?) Platform (?:Select|Up|Down|Set)", name)
            if m and m.group(1) not in found:
                found.append(m.group(1))
        if not found:   # fall back to the "monitorValue" keys in the presets
            for p in self.presets():
                for key in p:
                    if key.endswith("Value") and key[:-5].title() not in found:
                        found.append(key[:-5].title())
        return found

    @staticmethod
    def value_key(platform):
        return platform.lower().replace(" ", "") + "Value"

    def toggles(self):
        return [n for n in self.control_names() if n.endswith(" Toggle")]

    def other_commands(self):
        return [n for n in self.control_names()
                if not n.endswith(" Toggle") and n != "Emergency Stop"
                and not re.fullmatch(r".+? Platform (?:Select|Up|Down|Set)", n)]

    # ---- state ----

    def state(self):
        if not self.get_state:
            return {}
        try:
            return dict(self.get_state() or {})
        except Exception as e:
            self._warn("state", f"get_state() failed: {e}")
            return {}

    def max_height(self):
        return self.state().get("max_height", DEFAULT_MAX_HEIGHT)

    def height(self, platform):
        heights = self.state().get("heights", {})
        for key, value in heights.items():
            if key.lower() == platform.lower():
                return value
        return None

    def toggle_state(self, toggle):
        key = {"camera": "camera_on", "microphone": "mic_on",
               "assistant": "assistant_on"}.get(toggle.split()[0].lower())
        return self.state().get(key) if key else None

    # ---- finding things in a sentence ----

    def preset_named(self, name):
        for p in self.presets():
            if p["name"].lower() == str(name).lower():
                return p
        return None

    FILLER = {"and", "the", "a", "all", "setup", "set", "up", "mode"}

    def _key_words(self, name):
        words = re.findall(r"[a-z0-9]+", normalize(name))
        return [stem(w) for w in words if w not in self.FILLER] or [stem(w) for w in words]

    def find_preset(self, text):
        """
        The preset whose key words all appear, in order, in the text.
        Returns (preset, positions of the matched words) or (None, set()).
        """
        said = [stem(w) for w in normalize(text).split()]
        best, best_pos, tie = None, set(), False
        for preset in self.presets():
            keys, positions, i = self._key_words(preset["name"]), set(), 0
            for pos, word in enumerate(said):
                if i < len(keys) and word == keys[i]:
                    positions.add(pos)
                    i += 1
            if i < len(keys):
                continue
            if len(positions) > len(best_pos):
                best, best_pos, tie = preset, positions, False
            elif len(positions) == len(best_pos):
                tie = True
        return (None, set()) if tie else (best, best_pos)

    def sounds_like_preset(self, text):
        """
        A preset whose name was slightly misheard ("solder in" for "soldering").
        Same return value as find_preset. Only used for switching to a preset,
        never for editing or deleting one.
        """
        said = normalize(text).split()
        scores = []
        for preset in self.presets():
            words = re.findall(r"[a-z0-9]+", normalize(preset["name"]))
            target = "".join(w for w in words if w not in self.FILLER)
            if len(target) < 6:
                continue
            best, best_pos = 0.0, set()
            for size in range(1, len(words) + 2):
                for i in range(len(said) - size + 1):
                    window = said[i:i + size]
                    if window[0] in self.FILLER or window[-1] in self.FILLER - {"up"}:
                        continue
                    heard = "".join(w for w in window if w not in self.FILLER)
                    score = SequenceMatcher(None, heard, target).ratio()
                    if score > best:
                        best, best_pos = score, set(range(i, i + size))
            if best >= FUZZY_PRESET:
                scores.append((best, preset, best_pos))
        scores.sort(key=lambda item: item[0], reverse=True)
        if not scores or (len(scores) > 1 and scores[0][0] == scores[1][0]):
            return None, set()
        return scores[0][1], scores[0][2]

    def platform_words(self):
        """{spoken word: platform}."""
        words = {}
        for p in self.platforms():
            low = p.lower()
            words[low] = p
            words["shelves" if low == "shelf" else low + "s"] = p
            if low == "workbench":
                words["bench"] = p
        return words

    def find_platforms(self, text):
        t = normalize(text)
        if re.search(r"\b(all (?:the )?platforms|all (?:of )?them|all 3|everything|"
                     r"every platform|all of it)\b", t):
            return self.platforms()
        words = self.platform_words()
        found = []
        for w in t.split():
            if w in words and words[w] not in found:
                found.append(words[w])
        return found

    def relevant(self, text):
        """Cheap filter for speech without the name: is it about the desk at all?"""
        said = {stem(w) for w in normalize(text).split()}
        keys = {"preset", "desk", "platform", "volume", "louder", "quieter", "softer",
                "faster", "slower", "camera", "microphone", "mic", "assistant", "voice",
                "raise", "lower", "lift", "height"}
        keys |= set(self.platform_words())
        for p in self.presets():
            keys |= set(self._key_words(p["name"]))
        for c in self.other_commands():
            keys |= set(normalize(c).split())
        return bool(said & {stem(k) for k in keys})

    def match_voices(self, text, installed):
        """Installed voices that fit a description like 'british male'."""
        said = set(normalize(text).replace("'s", "").split())
        described = set().union(*VOICE_INFO.values())
        wanted = said & described
        if not wanted:
            return []
        matches = []
        for voice in installed:
            parts = voice.split("-")
            short = parts[1] if len(parts) > 1 else voice
            tags = VOICE_INFO.get(short, {short})
            if wanted <= tags:
                matches.append(voice)
        return matches


# ============================== platform moves ==============================

UP_VERBS = {"raise", "lift", "elevate"}
DOWN_VERBS = {"lower", "drop", "retract"}
MOVE_VERBS = {"move", "set", "put", "bring", "push", "adjust", "go", "send", "take"}

BIT = re.compile(r"\b(a (?:little )?bit|a little|slightly|a tad|a touch|a smidge|"
                 r"a smidgen|a hair|a notch|nudge)\b")
FULL = re.compile(r"\b(all the way|fully|completely|max|maximum|full height|"
                  r"as (?:high|low|far) as (?:it can|they can|possible)|"
                  r"to the (?:top|bottom|max|maximum))\b")

POLITE = {"please", "can", "could", "would", "will", "you", "hey", "okay", "ok", "now",
          "for", "me", "just", "go", "ahead", "and", "then", "the", "a", "my", "our",
          "this", "that", "thanks", "thank", "let's", "lets", "actually", "really"}
MOVE_WORDS = (POLITE | UP_VERBS | DOWN_VERBS | MOVE_VERBS |
              {"up", "down", "higher", "high", "it", "them", "its", "height", "inches",
               "inch", "level", "platform", "platforms", "by", "at", "to", "all", "of",
               "everything", "every", "more", "further", "some", "bit", "little",
               "slightly", "tad", "touch", "smidge", "smidgen", "hair", "notch", "nudge",
               "fully", "completely", "max", "maximum", "full", "way", "as", "low",
               "far", "possible", "they"})


def _last_content_word(tokens):
    for w in reversed(tokens):
        if w not in {"please", "thanks", "thank", "you", "now"}:
            return w
    return ""


def direction_of(text):
    """'up', 'down' or None (nothing said, or both)."""
    t = normalize(text)
    tokens = set(t.split())
    up = bool(tokens & (UP_VERBS | {"up", "higher"})) or "to the top" in t or "as high" in t
    down = bool(tokens & (DOWN_VERBS | {"down"})) or "to the bottom" in t or "as low" in t
    return "up" if up and not down else "down" if down and not up else None


def amount_of(text):
    """'full', 'bit', 'some' (higher/lower/more) or None if no cue at all."""
    t = normalize(text)
    tokens = t.split()
    if FULL.search(t):
        return "full"
    if BIT.search(t):
        return "bit"
    if {"higher", "more", "further"} & set(tokens):
        return "some"
    if "lower" in tokens:
        # "lower" is the verb ("lower it") or the comparative ("move it lower")
        i = len(tokens) - 1 - tokens[::-1].index("lower")
        before = set(tokens[:i])
        if before & (MOVE_VERBS - {"go"} | {"drop"} | DOWN_VERBS):
            return "some"
        if "go" in before and tokens[i - 1] != "ahead":
            return "some"
        if _last_content_word(tokens) == "lower" and i > 0 and tokens[i - 1] not in POLITE - {"go"}:
            return "some"
        return "full"
    if direction_of(t):
        return "full"
    return None


def _exact_number(tokens):
    """(number, is_relative) for the single number in a move, or (None, False)."""
    for i, w in enumerate(tokens):
        if is_number(w):
            before = tokens[i - 1] if i else ""
            if before in {"to", "at"}:
                return float(w), False
            relative = before == "by" or direction_of(" ".join(tokens)) is not None
            return float(w), relative
    return None, False


def build_moves(desk, platforms, direction, amount, number=None, relative=False):
    """Turn a request into '<Platform> Platform Set' commands with target heights."""
    top = desk.max_height()
    outcome = Outcome()
    for platform in platforms:
        current = desk.height(platform)
        if number is not None and not relative:
            target = number
        elif number is not None or amount in ("bit", "some"):
            if direction is None:
                return None
            if current is None:
                outcome.notes.append(f"I don't know the {platform} height, so it stays put.")
                continue
            step = number if number is not None else (BIT_INCHES if amount == "bit" else STEP_INCHES)
            target = current + step if direction == "up" else current - step
        elif amount == "full" and direction:
            target = top if direction == "up" else 0
        else:
            return None
        clamped = min(max(target, 0), top)
        if clamped != target:
            outcome.notes.append(f"The {platform} only goes from 0 to {tidy(top)}.")
        outcome.commands.append(command(f"{platform} Platform Set", tidy(clamped)))
    return outcome


def _ask_platform(desk, direction, amount, number, relative):
    options = ", ".join(desk.platforms())
    return ask_for("platform", f"Which platform: {options}?",
                   direction=direction, amount=amount, number=number, relative=relative)


def _parse_move_clause(desk, clause, addressed):
    tokens = clause.split()
    if not tokens:
        return None
    words = desk.platform_words()
    stripped = re.sub(r"\bto the (top|bottom)\b", "", clause).split()
    if any(w not in MOVE_WORDS and w not in words and not is_number(w) for w in stripped):
        return None

    platforms = desk.find_platforms(clause)
    numbers = numbers_in(tokens)
    direction, amount = direction_of(clause), amount_of(clause)
    verbs = set(tokens) & (UP_VERBS | DOWN_VERBS | (MOVE_VERBS - {"go"}))

    if platforms:
        if direction is None and not numbers:
            return None
    else:
        clear = set(tokens) & (UP_VERBS | DOWN_VERBS | {"higher"})
        about_it = bool(verbs and set(tokens) & {"it", "them"} and (direction or numbers))
        if not addressed:
            about_it = False                 # "put it down" may be meant for a person
            clear = clear - {"drop", "retract"}
        if not (clear or about_it):
            return None

    if len(numbers) > 1:
        # "monitor to 5 and shelf to 3": pair them up in order
        if len(numbers) != len(platforms) or direction:
            return None
        outcome = Outcome()
        for platform, number in zip(platforms, numbers):
            part = build_moves(desk, [platform], None, None, number, False)
            outcome.commands += part.commands
            outcome.notes += part.notes
        return outcome

    number, relative = _exact_number(tokens)
    if number is not None and direction is None:
        relative = False
    if not platforms:
        return _ask_platform(desk, direction, amount, number, relative)
    return build_moves(desk, platforms, direction, amount, number, relative)


def parse_move(desk, text, addressed=False):
    text = strip_polite(text)
    clauses = re.split(
        r"\b(?:and|then)\s+(?:then\s+|also\s+)?(?=(?:raise|lower|lift|drop|retract|move|"
        r"set|put|bring|push|send|take)\b)", text)
    total = Outcome()
    for clause in clauses:
        part = _parse_move_clause(desk, clause.strip(), addressed)
        if part is None:
            return None
        total.commands += part.commands
        total.notes += part.notes
        total.need = total.need or part.need
    return total


# ============================== presets ==============================

PRESET_VERBS = {"activate", "switch", "load", "run", "use", "set", "start", "give", "put",
                "do", "turn", "on", "up", "to", "into", "preset", "mode", "setup", "setting"}


PRESET_CUES = {"setup", "mode", "preset", "activate", "switch", "load", "run", "start"}


# A request to switch, for sentences with extra words in them
PRESET_REQUEST = re.compile(
    r"\b(activate|load|switch|run|enable|open|pull up|bring up|turn on|give me|"
    r"go (?:back )?(?:to|into)|change (?:over )?to|move (?:it |us |me |the desk )?(?:to|into)|"
    r"(?:set|put) (?:it|me|us|the desk|the|my)|"
    r"i want|i need|i'd like|i would like|let's (?:do|have|use|go))\b")
STRONG_REQUEST = {"activate", "load", "switch"}
# Any of these means it is not simply "switch to that preset"
NOT_ACTIVATION = {
    "not", "don't", "dont", "never", "no", "stop", "delete", "remove", "erase", "rename",
    "edit", "update", "save", "create", "make", "add", "overwrite", "modify", "what",
    "what's", "how", "which", "when", "why", "who", "is", "are", "was", "does", "did",
    "tell", "about", "explain", "called", "named", "instead", "later", "tomorrow",
    "yesterday", "tonight", "soon", "by", "heights", "list", "camera", "microphone", "mic", "volume", "voice", "height", "inches"}


def parse_preset_activation(desk, text, addressed=False):
    preset, positions = desk.find_preset(text)
    misheard = False
    if not preset and addressed:
        preset, positions = desk.sounds_like_preset(text)
        misheard = True
    if not preset:
        return None

    words = text.split()
    rest = [w for i, w in enumerate(words) if i not in positions]
    name_words = set(normalize(preset["name"]).split())
    cued = bool(set(words) & PRESET_CUES) or "set up" in text
    single = len(desk._key_words(preset["name"])) == 1
    activate = one(command("Preset", preset["name"]))

    # nothing but the name and the usual request words
    if all(w in POLITE or w in PRESET_VERBS or w in name_words for w in rest):
        # "the project" or "my game" in conversation must not move the desk
        if not cued and (single and (misheard or not addressed)):
            return None
        return activate

    # other words as well: only when talking to the desk and clearly asking
    if not addressed or set(rest) & NOT_ACTIVATION or numbers_in(rest):
        return None
    before = " ".join(words[:min(positions)])
    if not PRESET_REQUEST.search(before):
        return None
    if (single or misheard) and not (cued or set(words) & STRONG_REQUEST):
        return None
    return activate


_PLATFORM = r"(?:monitor|shelf|workbench|bench)"


def fix_heights(text):
    """ "shelf hype for" is "shelf height 4"."""
    t = re.sub(rf"\b({_PLATFORM}) (?:hype|high|hi|hide|hight|hate) "
               r"(?=(?:to |at |of )?(?:\d|(?:for|to|won|ate)\b))", r"\1 height ", text)
    t = re.sub(rf"\b({_PLATFORM}(?: height)?(?: to| at| of)?) (for|won|ate|to|too)"
               rf"(?=$| and\b| called\b| named\b| inch| {_PLATFORM}\b)",
               lambda m: f"{m.group(1)} {HOMOPHONES[m.group(2)]}", t)
    return re.sub(r"\b(for|won|ate) (?=inch)", lambda m: HOMOPHONES[m.group(1)] + " ", t)


def parse_heights(desk, text):
    """{platform: inches} from 'monitor at 8 shelf 0 workbench all the way up'."""
    t = fix_heights(normalize(text))
    top = desk.max_height()
    t = re.sub(r"\b(all the way up|fully up|max|maximum)\b", str(tidy(top)), t)
    t = re.sub(r"\b(all the way down|fully down|down|retracted|flat)\b", "0", t)
    tokens = t.split()
    words = desk.platform_words()

    spots = [(i, words[w]) for i, w in enumerate(tokens) if w in words]
    heights = {}
    everything = re.search(r"\b(everything|all (?:3|of them|platforms))\b.*?\b(\d+(?:\.\d+)?)\b", t)
    before = re.search(r"\b(\d+(?:\.\d+)?)(?: inch(?:es)?)?(?: (?:for|on|to|across))? "
                       r"(?:everything|all(?: of them| 3| platforms)?|each(?: one)?)\b", t)
    if not spots and (before or everything):
        value = float(before.group(1) if before else everything.group(2))
        return {p: min(max(value, 0), top) for p in desk.platforms()}

    # "monitor 8 shelf 0" (number after) or "8 for the monitor" (number before)
    number_first = bool(spots) and any(is_number(w) for w in tokens[:spots[0][0]])
    for n, (i, platform) in enumerate(spots):
        if number_first:
            start = spots[n - 1][0] + 1 if n else 0
            found = [float(w) for w in tokens[start:i] if is_number(w)][-1:]
        else:
            end = spots[n + 1][0] if n + 1 < len(spots) else len(tokens)
            found = [float(w) for w in tokens[i + 1:end] if is_number(w)][:1]
        if found:
            heights[platform] = min(max(found[0], 0), top)
    # "monitor and shelf at 4": platforms named together share the number
    for n in range(len(spots) - 2, -1, -1):
        (i, platform), (j, following) = spots[n], spots[n + 1]
        if (not number_first and platform not in heights and following in heights
                and set(tokens[i + 1:j]) <= {"and", "the"}):
            heights[platform] = heights[following]
    return heights


def _values(desk, heights, base=None):
    """presets.json style values; None if a platform is still unknown."""
    values = {}
    for platform in desk.platforms():
        key = desk.value_key(platform)
        if platform in heights:
            values[key] = tidy(heights[platform])
        elif base and key in base:
            values[key] = base[key]
        else:
            return None
    return values


def create_from_current(desk, name):
    if not name:
        return ask_for("name", "What should I call the preset?", action="save_current")
    existing = desk.preset_named(name)
    if existing:        # "save this to gaming setup" -> overwrite its heights
        return edit_from_current(desk, existing)
    return one(command("Create New Preset From Current", preset=name))


def edit_from_current(desk, preset):
    heights = {p: desk.height(p) for p in desk.platforms() if desk.height(p) is not None}
    values = _values(desk, heights)
    if values is None:
        return Outcome(notes=["I don't know the current heights, so the preset is unchanged."])
    return one(command("Edit Preset Values", values, preset["name"]))


def create_preset(desk, name, heights):
    if not name:
        return ask_for("name", "What should I call the preset?", action="create", heights=heights)
    values = _values(desk, heights)
    if values is None:
        missing = [p for p in desk.platforms() if p not in heights]
        return ask_for("heights", f"What height for the {spoken_list(missing)}?",
                       action="create", name=name, heights=heights)
    existing = desk.preset_named(name)
    if existing:
        return one(command("Edit Preset Values", values, existing["name"]))
    return one(command("Create New Preset", values, name))


def edit_preset(desk, preset, heights):
    if not preset:
        return ask_for("preset", "Which preset should I change?", action="edit", heights=heights)
    if not heights:
        return ask_for("heights", f"What heights for {preset['name']}?",
                       action="edit", name=preset["name"], heights={})
    values = _values(desk, heights, base=preset)
    if values is None:
        return None
    return one(command("Edit Preset Values", values, preset["name"]))


def delete_preset(desk, preset):
    if not preset:
        return ask_for("preset", "Which preset should I delete?", action="delete")
    return one(command("Delete Preset", preset["name"]))


def rename_preset(desk, preset, new_name):
    if not preset:
        return ask_for("preset", "Which preset should I rename?", action="rename", new=new_name)
    if not new_name:
        return ask_for("name", f"What should {preset['name']} be called?",
                       action="rename", preset=preset["name"])
    return one(command("Edit Preset Name", new_name, preset["name"]))


def save_current_request(desk, text):
    """ "create a new preset from my current settings called X", in any word order."""
    t = re.sub(r"\bpresent\b", "preset", text)
    t = re.sub(r"\bprint settings\b", "current settings", t)
    words = set(t.split())
    if not (words & {"create", "save", "make", "add", "store"}
            and "current" in words and words & {"preset", "settings", "setup", "heights"}):
        return None
    if words & {"don't", "dont", "not", "never", "delete", "rename"}:
        return None
    named = re.search(r"\b(?:called|named|call it|name it)\b(.*)$", t)
    if named:
        name = named.group(1)
    else:       # "create round robins preset from current settings"
        between = re.search(r"\b(?:create|make|add|save)\b(.*?)\bpreset\b", t)
        skip = {"a", "an", "new", "the", "my", "this", "these", "current", "settings", "as",
                "setup", "heights"}
        name = " ".join(w for w in between.group(1).split() if w not in skip) if between else ""
        after = re.search(r"\bas (?:a (?:new )?preset )?(?!a\b)(.+)$", t)
        if not name and after and "preset" not in after.group(1).split():
            name = after.group(1)
    return create_from_current(desk, clean_name(name.strip()))


def new_preset_request(desk, text):
    """
    "create a preset called X with monitor 4 ..." or "create a preset with
    monitor 4 ... called X". Takes everything the sentence already gives.
    """
    t = fix_heights(re.sub(r"\bpresent\b", "preset", text))
    start = re.match(r"^(?:create|make|add|save)\b(.*?)\bpreset\b(.*)$", t)
    if not start:
        return None
    between, rest = start.group(1), start.group(2).strip()
    words = "|".join(map(re.escape, desk.platform_words())) or "(?!)"
    # where the heights begin
    heights_at = re.compile(
        rf"(?:^| )(?:with|where|everything|all (?:3|of them|platforms)|"
        rf"(?:and |the )?(?:{words})(?=(?: and (?:the )?(?:{words}))*(?: height\b|"
        rf"(?: to| at| of)? (?:\d|all the way|fully|max|up\b|down\b))))\b")

    named = re.search(r"(?:^| )(?:called|named|call it|name it)(?: |$)", rest)
    if named:
        before, after = rest[:named.start()], rest[named.end():]
        later = heights_at.search(after)
        name = after[:later.start()] if later else after
        spoken = before + (after[later.start():] if later else "")
    else:
        split = heights_at.search(rest)
        name = rest[:split.start()] if split else rest
        spoken = rest[split.start():] if split else ""
        if not name.strip():        # "create a movie preset with ..."
            skip = {"a", "an", "new", "the", "my", "another"}
            name = " ".join(w for w in between.split() if w not in skip)
    return create_preset(desk, clean_name(name.strip()), parse_heights(desk, spoken))


def strip_polite(text):
    t = re.sub(r"^(?:(?:hey|okay|ok|please|now|so|and|can you|could you|would you|will you|"
               r"i want you to|go ahead and)\s+)+", "", text)
    return re.sub(r"(?:\s+(?:please|thanks|thank you|for me))+$", "", t)


NAME_PATTERNS = [
    ("Assistant Name", r"^(?:change|set) (?:your|the assistant'?s?) name(?: to)?(?: (.+))?$"),
    ("Assistant Name", r"^(?:rename yourself|call yourself|your (?:new )?name is now)"
                       r"(?: to)?(?: (.+))?$"),
    ("Desk Name", r"^(?:change|set) (?:the |my |this )?desk'?s? name(?: to)?(?: (.+))?$"),
    ("Desk Name", r"^(?:rename|change the name of) (?:the |my |this )?desk(?: to(?: (.+))?)?$"),
]


def parse_management(desk, text, addressed):
    """Renaming things, and saving / creating / editing / deleting presets."""
    t = strip_polite(text)

    for setting, pattern in NAME_PATTERNS:
        m = re.match(pattern, t)
        if m:
            new = clean_name(m.group(1) or "")
            if not new:
                return ask_for("name", f"What should the new {setting.lower()} be?",
                               action="setting", setting=setting)
            return one(command(setting, new))

    about_desk = addressed or re.search(r"\b(preset|setup|settings|positions?|heights?|desk)\b", t)

    # update an existing preset to how the desk is right now
    m = re.match(r"^(?:update|overwrite|change|edit|save over) (.+?) (?:to|with|using) "
                 r"(?:the |these |my )?current\b.*$", t)
    if m:
        preset, _ = desk.find_preset(m.group(1))
        if preset:
            return edit_from_current(desk, preset)

    # new preset from the current heights
    m = (re.match(r"^(?:save|create|make|add) (?:a )?(?:new )?preset (?:from|using|with|of) "
                  r"(?:the |these |my )?current(?: (?:settings?|setup|positions?|heights?))?"
                  r"(?: (?:called|named|as))?(?: (.+))?$", t)
         or re.match(r"^(?:save|store|remember) (?:this|these|it|the current|current|my current)"
                     r"(?: (?:desk )?(?:settings?|setup|positions?|heights?|layout|configuration))?"
                     r"(?: (?:as|to|into))?(?: (?:a )?(?:new )?preset)?(?: (?:called|named))?"
                     r"(?: (.+))?$", t))
    if m and about_desk:
        return create_from_current(desk, clean_name(m.group(1) or ""))

    if addressed:
        saved = save_current_request(desk, t)
        if saved:
            return saved

    made = new_preset_request(desk, t)
    if made:
        return made

    m = re.match(r"^(?:delete|remove|erase|get rid of) (.+)$", t)
    if m:
        preset, _ = desk.find_preset(m.group(1))
        if preset or re.search(r"\bpreset\b", m.group(1)):
            return delete_preset(desk, preset)

    m = re.match(r"^(?:rename|change the name of) (.+?)(?: to (.+))?$", t)
    if m:
        preset, _ = desk.find_preset(m.group(1))
        if preset or re.search(r"\bpreset\b", m.group(1)):
            return rename_preset(desk, preset, clean_name(m.group(2) or ""))

    m = re.match(r"^(?:edit|change|update|modify|set) (.+)$", t)
    if m:
        preset, positions = desk.find_preset(m.group(1))
        if preset:
            # heights come from the words that are not the preset's name
            rest = " ".join(w for i, w in enumerate(m.group(1).split()) if i not in positions)
            heights = parse_heights(desk, rest)
            if heights or re.match(r"^(?:edit|modify) ", t):
                return edit_preset(desk, preset, heights)
    return None


# ============================== settings and toggles ==============================

def _clamp_volume(v):
    return int(min(max(round(v), 0), 100))


def _clamp_speed(v):
    return tidy(min(max(v, SPEED_RANGE[0]), SPEED_RANGE[1]))


def volume_command(values, direction=None, number=None):
    if number is not None:
        return command("Volume", _clamp_volume(number))
    if direction is None:
        return None
    step = VOLUME_STEP if direction == "up" else -VOLUME_STEP
    return command("Volume", _clamp_volume(values.get("Volume", 70) + step))


def speed_command(values, direction=None, number=None):
    if number is not None:
        return command("Assistant Speed", _clamp_speed(number))
    if direction is None:
        return None
    step = SPEED_STEP if direction == "up" else -SPEED_STEP
    return command("Assistant Speed", _clamp_speed(values.get("Assistant Speed", 1.0) + step))


def parse_settings(desk, text, values, installed):
    tokens = text.split()
    said = set(tokens)
    number = numbers_in(tokens)[0] if len(numbers_in(tokens)) == 1 else None
    common = POLITE | {"turn", "up", "down", "your", "it", "be", "make", "bit", "little",
                       "set", "to", "at", "change", "percent"}

    # volume
    words = common | {"volume", "louder", "quieter", "softer", "voice", "speak", "talk",
                      "increase", "decrease", "raise", "lower", "system", "speaker", "desk",
                      "i", "want", "need", "level", "of", "put"}
    if said & {"volume", "louder", "quieter", "softer"} and all(
            w in words or is_number(w) for w in tokens):
        direction = None
        if said & {"louder", "up", "increase", "raise"}:
            direction = "up"
        if said & {"quieter", "softer", "down", "decrease", "lower"}:
            direction = "down"
        result = volume_command(values, direction, number)
        return one(result) if result else None

    # speaking speed
    words = common | {"speed", "faster", "slower", "speak", "talk", "speaking", "talking",
                      "speech", "voice", "increase", "decrease"}
    about_speech = said & {"speak", "talk", "speaking", "talking", "speech", "voice"}
    if all(w in words or is_number(w) for w in tokens) and (
            (about_speech and said & {"faster", "slower", "speed"})
            or tokens in (["faster"], ["slower"])):
        direction = None
        if said & {"faster", "up", "increase"}:
            direction = "up"
        if said & {"slower", "down", "decrease"}:
            direction = "down"
        result = speed_command(values, direction, number)
        return one(result) if result else None

    # which voice
    allowed = (POLITE | {"switch", "change", "use", "set", "to", "voice", "your", "sound",
                         "like", "accent", "an", "with"}
               | set().union(*VOICE_INFO.values()))
    asked = ("voice" in said and said & {"switch", "change", "use", "set"}) or "sound like" in text
    if asked and all(w.replace("'s", "") in allowed for w in tokens):
        matches = desk.match_voices(text, installed)
        if len(matches) == 1:
            return one(command("Assistant Model", matches[0]))
        if said & {"voice"}:
            choices = matches or installed
            return ask_for("voice", f"Which voice: {_voice_list(choices)}?",
                           choices=choices)
    return None


def _voice_list(voices):
    described = []
    for v in voices:
        short = v.split("-")[1] if "-" in v else v
        tags = VOICE_INFO.get(short, set())
        accent = next((a for a in ("scottish", "british", "american") if a in tags), "")
        gender = next((g for g in ("female", "male") if g in tags), "")
        described.append(f"{short} ({accent} {gender})".replace("( )", "").strip())
    return ", ".join(described) or "none installed"


TOGGLE_WORDS = {
    "camera": {"camera"},
    "microphone": {"microphone", "mic", "mike"},
    "assistant": {"assistant", "voice", "vocal", "responses", "response", "speech", "replies"},
}
ON_WORDS = {"on", "enable", "activate", "unmute", "start", "open", "resume", "reactivate"}
OFF_WORDS = {"off", "disable", "deactivate", "mute", "stop", "close", "shut"}
# extra words allowed in a toggle request that is clearly meant for the desk
CHATTY = {"back", "again", "i", "want", "need", "like", "i'd", "would", "to", "get",
          "have", "um", "uh", "so", "well", "alright", "up", "down"}


def toggle_command(desk, toggle, state):
    """state: 'on', 'off' or None (just flip it)."""
    if state not in ("on", "off"):
        current = desk.toggle_state(toggle)
        if current is None:
            return None
        state = "off" if current else "on"
    return command(toggle, state == "on")


def parse_toggle(desk, text, addressed=False):
    tokens = text.split()
    said = set(tokens)
    for toggle in desk.toggles():
        key = toggle.split()[0].lower()
        names = TOGGLE_WORDS.get(key, {key})
        if not said & names:
            continue
        allowed = (POLITE | names | ON_WORDS | OFF_WORDS |
                   {"turn", "switch", "toggle", "your", "responses", "response"})
        if addressed:
            allowed |= CHATTY
        if not all(w in allowed for w in tokens):
            continue
        on, off = said & ON_WORDS, said & OFF_WORDS
        if "unmute" in said:
            on, off = True, False
        if on and off or not (on or off or "toggle" in said):
            return None
        result = toggle_command(desk, toggle, "on" if on else "off" if off else None)
        return one(result) if result else None

    if said & {"mute", "unmute"} and "yourself" in said and said <= POLITE | {"mute", "unmute", "yourself"}:
        toggle = next((t for t in desk.toggles() if t.startswith("Assistant")), None)
        if toggle:
            return one(command(toggle, "unmute" in said))
    return None


def parse_other(desk, text):
    """Any other command added to generalCommands.json, said by its name."""
    said = [w for w in text.split() if w not in POLITE]
    for name in desk.other_commands():
        if said == [w for w in normalize(name).split() if w not in POLITE]:
            return one(command(name))
    return None


# ============================== entry points ==============================

# Words in front of a request that don't change what is being asked. Many are
# questions in form only: "can you", "is it possible to", "would you mind".
REQUEST_LEAD = re.compile(
    r"^(?:(?:and|um|uh|so|also|again|now|please|hey|ok|okay|she|yeah|"
    r"can you|could you|will you|would you|can we|could we|can i (?:have|get)|"
    r"could i (?:have|get)|are you able to|do you think you (?:can|could)|"
    r"is it possible (?:for you )?to|i need you to|i want you to|i'd like you to|"
    r"actually|i would like you to|i want to|i need to|i'd like to|let's|how about|go ahead and)\s+)+")
MIND = re.compile(r"^(?:would|do) you mind (\w+ing)\b")
GERUNDS = {"turning": "turn", "setting": "set", "moving": "move", "switching": "switch",
           "raising": "raise", "lowering": "lower", "activating": "activate",
           "creating": "create", "saving": "save", "renaming": "rename",
           "deleting": "delete", "changing": "change", "opening": "open", "making": "make"}
# a request that starts part way through: "...i did not ask that can you rename..."
MID_REQUEST = re.compile(
    r"\b(?:can you|could you|would you|will you|i need you to|i want you to)\b(?= \S+ \S+)")
# starts like this: asking how things are, not asking for something
INFORMATION = re.compile(
    r"^(?:what|what's|whats|which|how(?! about)|is|are|am|did|does|who|when|where|why|"
    r"do you (?:know|have)|have you|tell me|tell us|hear me|can you (?:tell|hear)|"
    r"(?:give|show|read|list)(?: me| us)?(?: all)?(?: of)?(?: the| my| your)? "
    r"(?:heights?|presets|voices|options)|list)\b")


def fix_hearing(text):
    """Strip lead-in words and repair common recognition slips in a request."""
    # "where you create..." is a misheard "will you create..."
    t = re.sub(r"^(?:where|were|well) you (?=(?:create|make|save|set|turn|move|raise|lower|"
               r"activate|switch|delete|rename|change)\b)", "", text)
    t = MIND.sub(lambda m: GERUNDS.get(m.group(1), m.group(1)), t)
    starts = list(MID_REQUEST.finditer(t))
    if starts and not t[starts[-1].end():].split()[0] in {"tell", "hear"}:
        t = t[starts[-1].start():]
    if not re.match(r"^(?:(?:so|and|ok|okay) )?can you (?:tell|hear)\b", t):
        t = REQUEST_LEAD.sub("", t)
    t = re.sub(r"^(?:said|sent|sat|semi) (?=(?:the|my|volume|shelf|monitor|workbench)\b)", "set ", t)
    t = re.sub(r"^changed (?=(?:the|my|your|this) )", "change ", t)
    t = re.sub(r"\b(monitor|shelf|workbench) (?:hi|hide) (?=to )", r"\1 height ", t)
    t = re.sub(r"\bvolume (?:to )?2 (?=\d\d\b)", "volume to ", t)       # "volume two 75"
    t = re.sub(r"\bcold (?=preset\b)", "called ", t)
    t = re.sub(r"\bsound level\b", "volume", t)
    return re.sub(r"\s+on (?:the|a)$", "", t)       # left over from "... on the computer"


ASKING_FOR = {"move", "activate", "switch", "load", "go", "set", "put", "run", "use", "open", "reveal",
              "review", "show", "give", "want", "need", "turn", "do", "start", "change",
              "enable", "bring", "pull", "engage", "select"}
NOT_NOW = {"not", "don't", "dont", "never", "stop", "cancel", "later", "tomorrow", "tonight",
           "yesterday"}
EDITING = {"delete", "remove", "erase", "rename", "edit", "update", "save", "create", "make",
           "add", "overwrite", "modify"}


# describing how things are or what already happened, not asking for it
STATEMENT = re.compile(
    r"\b(?:camera|mic|microphone|volume|shelf|monitor|workbench|bench|setup|preset) (?:is|was|are)\b"
    r"|\bi (?:already |just )?(?:turned|switched|set|moved|raised|lowered|put|changed)\b")


def spot_request(desk, text, values):
    """
    Key words, for a sentence said to the desk by name that no strict rule fits.
    Extra or misheard words around them don't matter.
    """
    words = text.split()
    said = set(words)
    if INFORMATION.match(text) or STATEMENT.search(text) or said & NOT_NOW or said & EDITING:
        return None
    numbers = numbers_in(words)
    number = numbers[0] if len(numbers) == 1 else None

    if desk.find_preset(text)[0] and said & {"camera", "mic", "microphone", "volume"}:
        return None
    if said & {"volume", "louder", "quieter"}:
        way = "up" if said & {"up", "louder", "raise", "increase"} else \
              "down" if said & {"down", "quieter", "lower", "decrease"} else None
        result = volume_command(values, way, number)
        return one(result) if result else None

    for toggle in desk.toggles():
        key = toggle.split()[0].lower()
        if key == "assistant" or not said & TOGGLE_WORDS.get(key, {key}):
            continue
        direct = re.findall(r"\b(?:turn|switch|camera|mic|microphone) (?:back )?(on|off)\b", text)
        states = set(direct) or ({"on"} if said & ON_WORDS else set()) | (
            {"off"} if said & OFF_WORDS else set())
        return one(command(toggle, states == {"on"})) if len(states) == 1 else None

    platforms = desk.find_platforms(text)
    preset, _ = desk.find_preset(text)
    verbs = said & (MOVE_VERBS | UP_VERBS | DOWN_VERBS)
    if platforms and (number is not None or direction_of(text)) and (
            verbs or said & {"to", "height", "need", "want"}):
        if number is None:
            return build_moves(desk, platforms, direction_of(text), amount_of(text))
        _, relative = _exact_number(words)
        way = direction_of(text)
        return build_moves(desk, platforms, way, None, number, relative and way is not None)
    if numbers:
        return None

    if not preset:
        preset, _ = desk.sounds_like_preset(text)
    if not preset:
        return None
    name_words = set(normalize(preset["name"]).split())
    asked = said & ASKING_FOR or all(w in name_words | POLITE for w in words)
    single = len(desk._key_words(preset["name"])) == 1
    sure = said & (PRESET_CUES | STRONG_REQUEST) or "set up" in text
    if not asked or (single and not sure):
        return None
    return one(command("Preset", preset["name"]))


# "... and (will you also) turn off ..." starts a second request
NEXT_REQUEST = re.compile(
    r" (?:and|then) (?=(?:(?:then|also|actually|please|will you|can you|could you|would you) )*"
    r"(?:turn|activate|switch|set|raise|lower|move|put|load|go to|change|make|enable|disable|"
    r"open|close|mute|unmute|bring)\b)")


def parse(desk, heard, values, installed, addressed=False, named=False):
    """Rule-based understanding. None means "let the LLM have a look"."""
    if is_emergency(heard):
        return one(command("Emergency Stop"))
    text = normalize(heard)
    if not text:
        return None
    clauses = NEXT_REQUEST.split(text) if addressed else [text]
    if len(clauses) > 1 and not re.match(r"(?:create|save|add)\b", fix_hearing(clauses[0])):
        total, done = Outcome(), 0
        for clause in clauses:
            part = _parse_one(desk, clause, values, installed, addressed, named)
            if part is None:
                if desk.relevant(clause):
                    return None     # don't do half: let the LLM read all of it
                continue
            done += 1
            total.commands += part.commands
            total.notes += part.notes
            total.need = total.need or part.need
        if done:
            return total
    return _parse_one(desk, text, values, installed, addressed, named)


def _parse_one(desk, text, values, installed, addressed, named):
    if addressed:
        text = fix_hearing(text)
        if not text:
            return None
    outcome = (parse_preset_activation(desk, text, addressed)
            or parse_management(desk, text, addressed)
            or parse_settings(desk, text, values, installed)
            or parse_toggle(desk, text, addressed)
            or parse_other(desk, text)
            or parse_move(desk, text, addressed))
    if outcome is None and named:
        outcome = spot_request(desk, text, values)
    return outcome


def is_request(heard):
    """Does this ask for something to be done, even if worded as a question?"""
    text = normalize(heard)
    fixed = fix_hearing(text)
    if not fixed or INFORMATION.match(fixed):
        return False
    return fixed != text or fixed.split()[0] in ASKING_FOR | MOVE_VERBS | UP_VERBS | \
        DOWN_VERBS | EDITING


YES = {"yes", "yeah", "yep", "yup", "sure", "correct", "affirmative", "confirm",
       "okay", "ok", "do it", "go ahead", "go for it", "please do", "that's right"}
NO = re.compile(r"\b(no|nope|nah|cancel|don't|dont|never ?mind|stop|forget it|wrong)\b")


def yes_or_no(text):
    t = normalize(text)
    if NO.search(t):
        return "no"
    words = t.split()
    if t in YES or (words and words[0] in YES and len(words) <= 4) or (
            words[:1] in (["yes"], ["confirm"]) and len(words) <= 6):
        return "yes"
    return None


def fill(desk, need, heard, installed):
    """Use the answer to a question. None if the answer doesn't fit."""
    text = normalize(heard)
    ctx = need.context
    action = ctx.get("action")

    if need.slot == "platform":
        platforms = desk.find_platforms(text)
        if not platforms or len(text.split()) > 8:
            return None
        return build_moves(desk, platforms, ctx["direction"], ctx["amount"],
                           ctx["number"], ctx["relative"])

    if need.slot == "preset":
        preset, _ = desk.find_preset(text)
        if not preset:
            return None
        if action == "delete":
            return delete_preset(desk, preset)
        if action == "rename":
            return rename_preset(desk, preset, ctx.get("new"))
        return edit_preset(desk, preset, ctx.get("heights", {}))

    if need.slot == "name":
        name = clean_name(strip_polite(heard.lower()))
        if not name or len(name.split()) > 6:
            return None
        if action == "save_current":
            return create_from_current(desk, name)
        if action == "create":
            return create_preset(desk, name, ctx.get("heights", {}))
        if action == "rename":
            return rename_preset(desk, desk.preset_named(ctx["preset"]), name)
        return one(command(ctx["setting"], name))

    if need.slot == "heights":
        heights = dict(ctx.get("heights", {}))
        said = parse_heights(desk, text)
        if not said:
            # bare numbers answer the missing platforms in order
            missing = [p for p in desk.platforms() if p not in heights]
            numbers = numbers_in(text.split())
            if len(numbers) != len(missing):
                return None
            top = desk.max_height()
            said = {p: min(max(n, 0), top) for p, n in zip(missing, numbers)}
        heights.update(said)
        if action == "create":
            return create_preset(desk, ctx["name"], heights)
        return edit_preset(desk, desk.preset_named(ctx["name"]), heights)

    if need.slot == "voice":
        matches = [v for v in desk.match_voices(text, installed) if v in ctx["choices"]]
        if len(matches) != 1:
            return None
        return one(command("Assistant Model", matches[0]))
    return None


def llm_targets(desk):
    """Every name the LLM is allowed to use. Emergency Stop is deliberately absent."""
    return (["none", "all"] + [p["name"] for p in desk.presets()] + desk.platforms()
            + desk.toggles() + desk.other_commands()
            + ["Volume", "Assistant Speed", "Assistant Model", "Assistant Name", "Desk Name"])


def from_llm(desk, actions, heard, values, installed):
    """Check the LLM's actions against what was really said and build commands."""
    total = Outcome()
    text = normalize(heard)
    tokens = text.split()
    numbers = numbers_in(tokens)
    mentioned = desk.find_platforms(text)

    for action in actions[:4]:
        do = action.get("do")
        target = action.get("target", "none")
        direction = action.get("direction")
        direction = direction if direction in ("up", "down") else None
        name = str(action.get("name", "") or "")
        # a name is only believed if its words were really said
        name = clean_name(name.lower()) if name and all(
            w in tokens for w in normalize(name).split()) else None
        preset = desk.preset_named(target)
        part = None

        if preset and do in ("preset", "command", "setting", "toggle"):
            part = one(command("Preset", preset["name"]))

        elif do == "move":
            if set(tokens) & {"volume", "louder", "quieter", "speed"} and not mentioned:
                number = numbers[0] if len(numbers) == 1 else None
                result = volume_command(values, direction_of(text), number) \
                    if "volume" in tokens else None
                if result and result not in total.commands:
                    total.commands.append(result)
                continue
            if not (mentioned or direction_of(text) or amount_of(text)
                    or set(tokens) & (MOVE_VERBS | {"it", "them"})):
                continue                            # nothing said about moving
            way = direction_of(text) or direction
            amount = amount_of(text)
            if amount is None:
                amount = action.get("amount") if action.get("amount") in ("bit", "some", "full") else "some"
            number, relative = (None, False)
            if numbers:
                number, relative = _exact_number(tokens)
            if way is None and number is None:
                continue
            if not mentioned:                       # never guess the platform
                part = _ask_platform(desk, way, amount, number, relative)
            else:
                chosen = [target] if target in mentioned else mentioned
                if len(numbers) > 1:
                    heights = parse_heights(desk, text)
                    part = Outcome(commands=[command(f"{p} Platform Set", tidy(h))
                                             for p, h in heights.items() if p in chosen])
                else:
                    part = build_moves(desk, chosen, way, amount, number, relative)

        elif (do == "toggle" and target in desk.toggles() and set(tokens) & TOGGLE_WORDS.get(
                target.split()[0].lower(), {target.split()[0].lower()})):
            result = toggle_command(desk, target, action.get("state"))
            part = one(result) if result else None

        elif do == "setting":
            number = numbers[0] if len(numbers) == 1 else None
            result = None
            if target == "Volume":
                result = volume_command(values, direction, number)
            elif target == "Assistant Speed":
                result = speed_command(values, direction, number)
            elif target == "Assistant Model":
                matches = desk.match_voices(text, installed)
                if len(matches) == 1:
                    result = command("Assistant Model", matches[0])
                else:
                    choices = matches or installed
                    part = ask_for("voice", f"Which voice: {_voice_list(choices)}?",
                                   choices=choices)
            elif target in ("Assistant Name", "Desk Name"):
                if name:
                    result = command(target, name)
                else:
                    part = ask_for("name", f"What should the new {target.lower()} be?",
                                   action="setting", setting=target)
            part = part or (one(result) if result else None)

        elif do == "save_current":
            part = create_from_current(desk, name)
        elif do == "create_preset":
            part = create_preset(desk, name, parse_heights(desk, text))
        elif do in ("edit_preset", "delete_preset", "rename_preset"):
            # destructive: the preset must have been named out loud
            said, _ = desk.find_preset(text)
            chosen = said if said and (not preset or preset["name"] == said["name"]) else None
            if do == "delete_preset":
                part = delete_preset(desk, chosen)
            elif do == "rename_preset":
                part = rename_preset(desk, chosen, name)
            else:
                part = edit_preset(desk, chosen, parse_heights(desk, text))
        elif do == "command" and target in desk.other_commands():
            part = one(command(target))

        if part:
            total.commands += [c for c in part.commands if c not in total.commands]
            total.notes += part.notes
            total.need = total.need or part.need
    return total


def spoken_list(items):
    items = [str(i) for i in items]
    if len(items) < 3:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def voice_name(model):
    """ "en_GB-alan-medium" -> "Alan"."""
    parts = str(model).split("-")
    return (parts[1] if len(parts) > 1 else parts[0]).replace("_", " ").title()


def _wording(cmd):
    """(what is happening, what to ask permission for, words a rewording must keep)."""
    name, value, preset = cmd.get("command"), cmd.get("value"), cmd.get("preset")

    def keep(*words):
        return tuple((normalize(str(w)),) for w in words)

    def key(title):           # one distinctive word of a preset name is enough
        words = [w for w in normalize(title).split() if w not in Desk.FILLER]
        return ((normalize(title), *words),)

    if name == "Emergency Stop":
        return "stopping all movement", "stop all movement", (("stop", "stopping", "stopped", "halt"),)
    m = re.fullmatch(r"(.+?) Platform (Set|Up|Down|Select)", str(name))
    if m:
        platform, kind = m.groups()
        if kind == "Set" and value is not None:
            unit = "inch" if value == 1 else "inches"
            return (f"{platform} going to {value} {unit}", f"move the {platform} to {value} {unit}",
                    keep(platform, value))
        way = {"Up": "going up", "Down": "going down", "Select": "selected", "Set": "moving"}[kind]
        return f"{platform} {way}", f"move the {platform}", keep(platform)
    if str(name).endswith(" Toggle"):
        thing = {"microphone": "mic", "assistant": "voice replies"}.get(
            name[:-7].lower(), name[:-7].lower())
        options = (tuple({thing, name[:-7].lower()}),)
        if value is None:
            return f"toggling the {thing}", f"toggle the {thing}", options
        state = "on" if value else "off"
        return f"turning the {thing} {state}", f"turn the {thing} {state}", options + ((state,),)
    if name == "Volume":
        return f"volume set to {value}", f"set the volume to {value}", keep(value)
    if name == "Assistant Speed":
        return f"speaking speed set to {value}", f"set the speed to {value}", keep(value)
    if name == "Assistant Model":
        voice = voice_name(value)
        return f"switching to the {voice} voice", f"use the {voice} voice", keep(voice)
    if name == "Assistant Name":
        return f"my name is now {value}", f"change my name to {value}", keep(value)
    if name == "Desk Name":
        return f"the desk is now called {value}", f"rename the desk to {value}", keep(value)
    if name == "Preset":
        return f"switching to {value}", f"switch to {value}", key(value)
    if name == "Create New Preset":
        return f"saving a new preset called {preset}", f"create the preset {preset}", keep(preset)
    if name == "Create New Preset From Current":
        return f"saving these heights as {preset}", f"save these heights as {preset}", keep(preset)
    if name == "Edit Preset Name":
        return f"renaming {preset} to {value}", f"rename {preset} to {value}", keep(value)
    if name == "Edit Preset Values":
        return f"updating {preset}", f"update {preset}", key(preset)
    if name == "Delete Preset":
        return f"deleting {value}", f"delete the {value} preset", key(value)
    return str(name), str(name), ()


def _sentence(parts):
    text = ", and ".join(parts)
    return text[:1].upper() + text[1:]


def describe(cmds, notes=()):
    """(plain sentence, words to keep) for commands that are being carried out."""
    worded = [_wording(c) for c in cmds]
    text = _sentence([w[0] for w in worded]) + "." if worded else ""
    must = tuple(group for w in worded for group in w[2])
    return " ".join([text, *notes]).strip(), must


def permission(cmds):
    """(plain yes/no question, words to keep) for commands waiting for a yes."""
    worded = [_wording(c) for c in cmds]
    question = "Should I " + ", and ".join(w[1] for w in worded) + "?"
    return question, tuple(group for w in worded for group in w[2] if group[0] not in ("on", "off"))
