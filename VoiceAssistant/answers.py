"""
Questions the desk can answer from what it knows. The facts are worked out here
in code, so the LLM only has to say them, never to figure them out.
"""

import re
from dataclasses import dataclass
from datetime import datetime

from commands import normalize, spoken_list, tidy, voice_name


@dataclass
class Answer:
    text: str            # the full, correct answer
    must: tuple = ()     # what a rewording has to keep: groups of alternatives
    plain: bool = False  # say it exactly (lists are easy for a small model to garble)


QUESTION = re.compile(
    r"^(?:(?:and|so|um|uh|ok|okay|hey|also)\s+)*"
    r"(?:what|what's|whats|which|how|is|are|am|do|does|did|who|who's|when|where|why|"
    r"tell me|can you tell|could you tell|can you hear|do you|tell us|have you)\b")

SMALL_TALK = re.compile(r"\b(hello|hi|hey|thank you|thanks|good (?:morning|night|evening|job)|"
                        r"joke|how are you|bye|goodbye)\b")


# a question further into the sentence: "to help did you read my desk what's it called"
ASKING = re.compile(r"\b(what|what's|whats|which|how (?:high|many|loud|fast)|did you|"
                    r"do you (?:know|have)|can you (?:tell|hear|list)|could you (?:tell|list)|"
                    r"hear me|tell me|list|heights? (?:of|for))\b")


def is_question(heard):
    return bool(QUESTION.match(normalize(heard)))


def asks(heard):
    """Is something being asked, anywhere in it?"""
    return is_question(heard) or bool(ASKING.search(normalize(heard)))


def _inches(n):
    return f"{tidy(n)} inch" if tidy(n) == 1 else f"{tidy(n)} inches"


def desk_answer(desk, heard, values, installed, name):
    """An Answer, or None if this isn't one of the questions handled here."""
    t = normalize(heard)
    words = set(t.split())
    state = desk.state()
    heights = {p: desk.height(p) for p in desk.platforms() if desk.height(p) is not None}
    presets = desk.presets()
    now = datetime.now()

    if re.search(r"\b(weather|forecast|raining|rain today|news|stocks?|the score)\b", t):
        return Answer("I can't check live information like that.", (("can't", "cannot"),))
    if re.search(r"\b(can you hear|are you there|are you listening|did you hear|are you awake|you there)\b", t):
        return Answer("Yes, I can hear you.")
    if re.search(r"\b(what time|the time)\b", t):
        clock = now.strftime("%I:%M %p").lstrip("0")
        return Answer(f"It's {clock}.", ((clock.split()[0].replace(":", " "),),), plain=True)
    if re.search(r"\b(what's the date|what is the date|what day|today's date)\b", t):
        return Answer(f"Today is {now:%A, %B} {now.day}.", plain=True)
    if re.search(r"\b(what can you do|what do you do|how can you help)\b", t):
        return Answer("I move the platforms, run and edit presets, switch the camera and mic, "
                      "and change my voice settings.", plain=True)
    if "your name" in t or "who are you" in t:
        return Answer(f"My name is {name}.", ((name.lower(),),))
    desk_name = str(values.get("Desk Name") or "")
    if desk_name and re.search(r"\b(desk's name|desk name|name of (?:the|this|my) desk|desk called|"
                               r"rename (?:the |my |this )?desk|desk what's it called)\b", t):
        return Answer(f"The desk is called {desk_name}.", ((normalize(desk_name),),))

    preset, _ = desk.find_preset(t)
    about_preset = words & {"preset", "presets", "setup", "mode"}

    # which preset matches where the platforms are right now
    if about_preset and words & {"current", "currently", "active", "using", "selected", "am",
                                 "on", "now"} and not preset:
        if not heights:
            return Answer("I can't read the platform heights right now.")
        matching = [p["name"] for p in presets if all(
            p.get(desk.value_key(plat)) == height for plat, height in heights.items())]
        if not matching:
            return Answer("No preset matches the current heights.", (("no", "none"),))
        return Answer(f"You're on {spoken_list(matching)}.",
                      tuple((normalize(m),) for m in matching))
    if preset and (about_preset or words & {"height", "heights", "where", "high"}):
        parts = [f"{plat} {preset.get(desk.value_key(plat), 'unknown')}"
                 for plat in desk.platforms()]
        return Answer(f"{preset['name']}: {', '.join(parts)} inches.", plain=True)
    if about_preset and words & {"what", "which", "list", "many", "have"}:
        if not presets:
            return Answer("You don't have any presets yet.")
        return Answer(f"You have {spoken_list([p['name'] for p in presets])}.", plain=True)

    # "do you mind turning ..." is a request, not a question about how things are
    if words & {"mind", "possible", "turn", "turning", "raise", "lower", "move", "moving",
                "set", "change", "changing", "switch", "switching", "make", "put", "send",
                "enable", "disable"}:
        return None
    asked = desk.find_platforms(t)
    if asked or words & {"height", "heights", "platforms"} or "how high" in t:
        known = {p: heights[p] for p in (asked or desk.platforms()) if p in heights}
        if known:
            text = ", ".join(f"the {p} is at {_inches(h)}" for p, h in known.items())
            must = tuple((p.lower(),) for p in known) + tuple((str(tidy(h)),) for h in known.values())
            return Answer(text[0].upper() + text[1:] + ".", must)

    for word, key, label in (("camera", "camera_on", "camera"), ("microphone", "mic_on", "mic"),
                             ("mic", "mic_on", "mic")):
        if word in words and key in state:
            on = "on" if state[key] else "off"
            return Answer(f"The {label} is {on}.", ((label, word), (on,)))

    if words & {"volume", "loud"} and "Volume" in values:
        v = tidy(values["Volume"])
        return Answer(f"Volume is at {v} percent.", ((str(v),),))
    if words & {"speed", "fast"} and "Assistant Speed" in values:
        v = tidy(values["Assistant Speed"])
        return Answer(f"My speaking speed is {v}.", ((str(v),),))
    if words & {"voice", "voices"}:
        if words & {"voices", "available", "options", "other"}:
            return Answer(f"I have {spoken_list([voice_name(v) for v in installed])}.", plain=True)
        current = voice_name(values.get("Assistant Model", ""))
        if current:
            return Answer(f"I'm using the {current} voice.", ((current.lower(),),))
    return None
