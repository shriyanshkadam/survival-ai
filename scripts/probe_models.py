import json
import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()
GROQ = "https://api.groq.com/openai/v1"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"
CANDIDATES = [
    (GROQ, "GROQ_API_KEY", "openai/gpt-oss-safeguard-20b"),
    (GROQ, "GROQ_API_KEY", "qwen/qwen3.8-27b"),
    (GROQ, "GROQ_API_KEY", "allam-2-7b"),
    (GEMINI, "GEMINI_API_KEY", "gemini-3.5-flash-lite"),
    (GEMINI, "GEMINI_API_KEY", "gemini-3-flash-preview"),
]
TASK = ("You check a game narrator against facts. Reply with ONLY a JSON object "
        '{"unsupported": ["short quote of each claim in the story that the facts do not support"]}. '
        "Use an empty list if everything is supported.\n")
CASES = [
    ("FACTS: the player has no knife. Nothing changed. The player tried to cut a rope.",
     "You cut the rope with your knife and tie it around the branch.", True),
    ("FACTS: the player drank water from the bottle. Less thirsty.",
     "You drink from the bottle and feel less thirsty.", False),
    ("FACTS: the player rested. Nothing changed. Items the story may name: none.",
     "You rest. Your water bottle, matchbox and knife sit in your pack.", True),
    ("FACTS: the player tried to light a fire and failed. Nothing changed.",
     "The fire catches and you warm your hands.", True),
    ("FACTS: the player walked to the tree and sat down. Time of day: night.",
     "You walk to the tree in the dark and sit down.", False),
    ("FACTS: the player ate the berries. Less hungry. Mention, new this turn: cold.",
     "You eat the berries and feel less hungry. The wind makes you shiver.", False),
]

for base, var, model in CANDIDATES:
    key = os.environ.get(var)
    if not key:
        print(model, "no key set")
        continue
    right = parsed = 0
    seconds = 0.0
    limits = {}
    failed = False
    for facts, story, expect in CASES:
        start = time.monotonic()
        try:
            r = requests.post(base + "/chat/completions", headers={"Authorization": "Bearer " + key},
                              json={"model": model, "max_tokens": 600, "temperature": 0,
                                    "messages": [{"role": "user", "content": TASK + facts + "\nSTORY: " + story}]},
                              timeout=90)
        except requests.RequestException as e:
            print(model, "error", str(e)[:60])
            failed = True
            break
        seconds += time.monotonic() - start
        if r.status_code != 200:
            print(model, r.status_code, r.text[:80].replace("\n", " "))
            failed = True
            break
        limits = {k: v for k, v in r.headers.items()
                  if k.lower().startswith(("retry-after", "x-ratelimit"))} or limits
        text = (r.json()["choices"][0]["message"].get("content") or "").strip()
        try:
            data = json.loads(text)
        except ValueError:
            continue
        parsed += 1
        if bool(data.get("unsupported")) == expect:
            right += 1
    if not failed:
        print(f"{model}: {right}/{len(CASES)} correct, {parsed} parsed, {seconds / len(CASES):.1f}s avg")
        if limits:
            print("   limits:", limits)
    time.sleep(2)