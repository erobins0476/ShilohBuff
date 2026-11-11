"""
Ask the local LLM (Ollama) a question and get a short, speakable answer.

    from llm import ask
    ask("what is the capital of france")   # -> "The capital of France is Paris."

Uses only the Python standard library, so there is nothing extra to install.
Ollama must be running (it starts on boot after installing it).

Test on its own by typing questions:
    python VoiceAssistant/llm.py
"""

import json
import os
import re
import urllib.request

# Set OLLAMA_URL to reach Ollama on another machine, e.g. from your laptop:
#   http://<orin-ip>:11434   (Ollama must then listen on 0.0.0.0)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
# Must match a name shown by `ollama list`
MODEL = os.environ.get("OLLAMA_MODEL", "hf.co/unsloth/Qwen3.5-2B-GGUF:Q4_K_M")
TIMEOUT_SECONDS = 60     # the first question also loads the model, so allow time

SYSTEM_PROMPT = (
    "You are named 'computer', a helpful voice assistant. Your answers are read aloud, "
    "You are to take user input and carry out specific tasks based on what the user says. " \
    "You can be funny."
)

FALLBACK = "Sorry, I couldn't reach my brain just now."


def _clean(text):
    """Make the reply safe to speak: no thinking text, no markdown symbols."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"[*_#`>|]", "", text)
    return " ".join(text.split())


def ask(question):
    """Send one question to the LLM and return its answer as a string."""
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ],
        "stream": False,    # wait for the whole answer
        "think": False,     # skip step-by-step reasoning: faster, nothing odd spoken
    }
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            reply = json.load(response)
    except Exception as e:
        print(f"LLM error: {e}")
        return FALLBACK

    answer = _clean(reply.get("message", {}).get("content", ""))
    return answer or "Sorry, I don't have an answer for that."


if __name__ == "__main__":
    print(f"Model: {MODEL} at {OLLAMA_URL}")
    print('Type a question and press Enter. Empty line or "quit" to stop.')
    try:
        while True:
            question = input("You: ").strip()
            if question == "" or question.lower() == "quit":
                break
            print(f"Jarvis: {ask(question)}")
    except KeyboardInterrupt:
        print()